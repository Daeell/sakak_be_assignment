from decimal import Decimal
from pathlib import Path

import pytest

from app.importer import (
    HeaderMismatchError,
    RowValidationError,
    iter_xlsx_rows,
    normalize_food,
)
from tests.xlsx_factory import (
    SOURCE_HEADERS,
    set_incorrect_dimension,
    source_row,
    write_source_workbook,
)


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


def test_xlsx_reader_resets_incorrect_source_dimension_and_maps_every_field(
    tmp_path: Path,
) -> None:
    path = set_incorrect_dimension(
        write_source_workbook(tmp_path / "incorrect-dimension.xlsx", [source_row()])
    )

    parsed = normalize_food(next(iter_xlsx_rows(path)))

    assert parsed.food.model_dump() == {
        "food_cd": "D000001",
        "group_name": "구이류",
        "food_name": "닭갈비",
        "research_year": 2019,
        "maker_name": "전국(대표)",
        "ref_name": "외식영양성분자료집",
        "serving_size": Decimal("400"),
        "calorie": Decimal("595.61"),
        "carbohydrate": Decimal("44.9"),
        "protein": Decimal("45.9"),
        "fat": Decimal("25.8"),
        "sugars": Decimal("21.2"),
        "sodium": Decimal("1535.83"),
        "cholesterol": Decimal("193.4"),
        "saturated_fatty_acids": Decimal("6"),
        "trans_fat": Decimal("0.2"),
    }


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
