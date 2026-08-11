from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.importer import import_foods
from app.models import Food
from tests.xlsx_factory import source_row, write_source_workbook

pytestmark = pytest.mark.integration


def test_import_is_idempotent_and_updates_changed_database_row(
    migrated_engine: Engine, tmp_path: Path
) -> None:
    path = write_source_workbook(
        tmp_path / "foods.xlsx",
        [source_row("D000001"), source_row("D000002", **{"식품명": "비빔밥"})],
    )

    with Session(migrated_engine) as session, session.begin():
        first = import_foods(session, path, batch_size=1)
    with Session(migrated_engine) as session, session.begin():
        second = import_foods(session, path, batch_size=1)

    changed = write_source_workbook(
        tmp_path / "changed.xlsx",
        [source_row("D000001", **{"에너지(㎉)": "600.25"})],
    )
    with Session(migrated_engine) as session, session.begin():
        third = import_foods(session, changed)
    with Session(migrated_engine) as session:
        count = session.scalar(select(func.count()).select_from(Food))
        calorie = session.scalar(select(Food.calorie).where(Food.food_cd == "D000001"))

    assert first.inserted == 2
    assert first.updated == first.skipped == first.failed == 0
    assert second.skipped == 2
    assert second.inserted == second.updated == second.failed == 0
    assert third.updated == 1
    assert count == 2
    assert calorie == Decimal("600.25")


def test_import_reports_identical_and_conflicting_source_duplicates(
    migrated_engine: Engine, tmp_path: Path
) -> None:
    path = write_source_workbook(
        tmp_path / "duplicates.xlsx",
        [
            source_row("D000003"),
            source_row("D000003"),
            source_row("D000003", **{"식품명": "서로 다른 음식"}),
        ],
    )

    with Session(migrated_engine) as session, session.begin():
        summary = import_foods(session, path)
    with Session(migrated_engine) as session:
        food_name = session.scalar(select(Food.food_name).where(Food.food_cd == "D000003"))

    assert summary.inserted == 1
    assert summary.duplicates == 2
    assert summary.failed == 1
    assert summary.issues[0].row_number == 4
    assert "conflicting duplicate" in summary.issues[0].reason
    assert food_name == "닭갈비"
