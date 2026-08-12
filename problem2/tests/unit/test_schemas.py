from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas import FoodCreate, FoodUpdate
from tests.factories import food_payload


def test_food_create_trims_boundary_whitespace_and_keeps_decimal() -> None:
    food = FoodCreate.model_validate(food_payload(food_cd="  D000001  ", food_name="  닭갈비  "))

    assert food.food_cd == "D000001"
    assert food.food_name == "닭갈비"
    assert food.calorie == Decimal("123.45")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("food_cd", "   "),
        ("food_name", ""),
        ("research_year", 1899),
        ("serving_size", 0),
        ("protein", -1),
    ],
)
def test_food_create_rejects_invalid_required_or_numeric_values(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        FoodCreate.model_validate(food_payload(**{field: value}))


def test_food_create_accepts_missing_optional_nutrients() -> None:
    food = FoodCreate.model_validate(
        food_payload(calorie=None, protein=None, cholesterol=None, trans_fat=None)
    )

    assert food.calorie is None
    assert food.protein is None
    assert food.cholesterol is None
    assert food.trans_fat is None


def test_food_code_rejects_non_ascii_case_expansion() -> None:
    with pytest.raises(ValidationError):
        FoodCreate.model_validate(food_payload(food_cd="ß" * 50))


def test_food_update_rejects_empty_body() -> None:
    with pytest.raises(ValidationError, match="at least one field"):
        FoodUpdate.model_validate({})


def test_food_update_rejects_null_for_required_database_field() -> None:
    with pytest.raises(ValidationError, match="cannot be null"):
        FoodUpdate.model_validate({"food_name": None})


def test_food_update_accepts_partial_nullable_change() -> None:
    update = FoodUpdate.model_validate({"food_name": "  새 이름 ", "sodium": None})

    assert update.model_dump(exclude_unset=True) == {"food_name": "새 이름", "sodium": None}
