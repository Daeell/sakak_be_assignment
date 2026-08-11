from decimal import Decimal
from pathlib import Path

import pytest

from app.importer import (
    HeaderMismatchError,
    RowValidationError,
    iter_xlsx_rows,
    normalize_food,
)
from tests.xlsx_factory import SOURCE_HEADERS, source_row, write_source_workbook


def test_xlsx_row_maps_headers_and_normalizes_missing_values(tmp_path: Path) -> None:
    path = write_source_workbook(
        tmp_path / "foods.xlsx",
        [source_row(**{"탄수화물(g)": "1g 미만", "콜레스테롤(㎎)": "-"})],
    )

    parsed = normalize_food(next(iter_xlsx_rows(path)))

    assert parsed.row_number == 2
    assert parsed.food.food_cd == "D000001"
    assert parsed.food.food_name == "닭갈비"
    assert parsed.food.maker_name == "전국(대표)"
    assert parsed.food.research_year == 2019
    assert parsed.food.serving_size == Decimal("400")
    assert parsed.food.carbohydrate is None
    assert parsed.food.cholesterol is None
    assert parsed.warnings == ("탄수화물(g): '1g 미만' mapped to NULL",)


def test_xlsx_reader_rejects_missing_required_header(tmp_path: Path) -> None:
    path = write_source_workbook(
        tmp_path / "missing-header.xlsx",
        [source_row()],
        headers=SOURCE_HEADERS[:-1],
    )

    with pytest.raises(HeaderMismatchError, match="트랜스 지방산"):
        list(iter_xlsx_rows(path))


@pytest.mark.parametrize(
    "changes",
    [
        {"단백질(g)": "not-a-number"},
        {"식품명": "   "},
        {"1회제공량": "-"},
        {"나트륨(㎎)": "-1"},
    ],
)
def test_xlsx_row_rejects_malformed_or_invalid_values(
    tmp_path: Path, changes: dict[str, str]
) -> None:
    path = write_source_workbook(tmp_path / "invalid.xlsx", [source_row(**changes)])

    with pytest.raises(RowValidationError, match="row 2"):
        normalize_food(next(iter_xlsx_rows(path)))
