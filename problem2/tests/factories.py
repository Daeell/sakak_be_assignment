from decimal import Decimal
from typing import Any


def food_payload(**changes: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "food_cd": "D999999",
        "group_name": "구이류",
        "food_name": "테스트 음식",
        "research_year": 2021,
        "maker_name": "서울",
        "ref_name": "테스트 자료집",
        "serving_size": Decimal("100.00"),
        "calorie": Decimal("123.45"),
        "carbohydrate": Decimal("20.10"),
        "protein": Decimal("8.20"),
        "fat": Decimal("3.30"),
        "sugars": Decimal("4.40"),
        "sodium": Decimal("500.50"),
        "cholesterol": Decimal("10.10"),
        "saturated_fatty_acids": Decimal("1.20"),
        "trans_fat": Decimal("0.10"),
    }
    payload.update(changes)
    return payload
