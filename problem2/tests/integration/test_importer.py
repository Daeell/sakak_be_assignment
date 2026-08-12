from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.importer import ImportRejectedError, import_foods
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


def test_import_rejects_conflicting_source_duplicates_atomically_across_batches(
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

    with (
        pytest.raises(ImportRejectedError) as rejected,
        Session(migrated_engine) as session,
        session.begin(),
    ):
        import_foods(session, path, batch_size=1)
    with Session(migrated_engine) as session:
        count = session.scalar(select(func.count()).select_from(Food))

    summary = rejected.value.summary
    assert summary.inserted == 1
    assert summary.duplicates == 2
    assert summary.failed == 1
    assert summary.issues[0].row_number == 4
    assert "conflicting duplicate" in summary.issues[0].reason
    assert count == 0


def test_import_keeps_failure_location_after_many_warnings(
    migrated_engine: Engine, tmp_path: Path
) -> None:
    rows = [source_row(f"D{number:06d}", **{"탄수화물(g)": "1g 미만"}) for number in range(1, 22)]
    rows.append(source_row("D000022", **{"단백질(g)": "invalid"}))
    path = write_source_workbook(tmp_path / "warnings-before-failure.xlsx", rows)

    with (
        pytest.raises(ImportRejectedError) as rejected,
        Session(migrated_engine) as session,
        session.begin(),
    ):
        import_foods(session, path)

    summary = rejected.value.summary
    assert summary.warnings == 21
    assert summary.failed == 1
    assert summary.issues[0].row_number == 23
    assert "단백질(g)" in summary.issues[0].reason
