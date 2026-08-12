from decimal import Decimal
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.models import Food
from app.schemas import FoodCreate
from tests.factories import food_payload

pytestmark = pytest.mark.integration

FOOD_FIELDS = {
    "id",
    "food_cd",
    "group_name",
    "food_name",
    "research_year",
    "maker_name",
    "ref_name",
    "serving_size",
    "calorie",
    "carbohydrate",
    "protein",
    "fat",
    "sugars",
    "sodium",
    "cholesterol",
    "saturated_fatty_acids",
    "trans_fat",
}


@pytest.fixture
def seeded_foods(migrated_engine: Engine) -> list[Food]:
    rows = [
        food_payload(
            food_cd="D000101",
            food_name="Spicy Chicken Bowl",
            research_year=2019,
            maker_name="Seoul Kitchen",
        ),
        food_payload(
            food_cd="D000102",
            food_name="spicy tofu stew",
            research_year=2020,
            maker_name="Busan Foods",
        ),
        food_payload(
            food_cd="D000103",
            food_name="Bibimbap 100% Special",
            research_year=2020,
            maker_name="SEOUL LAB",
        ),
        food_payload(
            food_cd="D000104", food_name="Plain Rice", research_year=2021, maker_name="Jeju"
        ),
    ]
    with Session(migrated_engine, expire_on_commit=False) as session, session.begin():
        foods = [Food(**FoodCreate.model_validate(row).model_dump()) for row in rows]
        session.add_all(foods)
        session.flush()
    return foods


def assert_error(response: Any, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code
    error = cast(dict[str, Any], response.json()["error"])
    assert set(error) == {"code", "message", "details", "request_id"}
    assert error["code"] == code
    assert error["message"]
    assert error["request_id"] == response.headers["x-request-id"]
    return error


def test_health_and_openapi_describe_food_code_alias(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-request-id"]

    schema = client.get("/openapi.json").json()
    parameters = schema["paths"]["/api/v1/foods"]["get"]["parameters"]
    food_code = next(parameter for parameter in parameters if parameter["name"] == "food_code")
    assert "food_cd" in food_code["description"]
    assert schema["paths"]["/health"]["get"]["responses"]["503"]["description"]


@pytest.mark.parametrize(
    ("params", "expected_codes"),
    [
        ({"food_name": " SPICY "}, ["D000101", "D000102"]),
        ({"maker_name": " seoul "}, ["D000101", "D000103"]),
        ({"research_year": 2020}, ["D000102", "D000103"]),
        ({"food_code": " d000102 "}, ["D000102"]),
        ({"food_code": "D00010"}, []),
        (
            {"food_name": " spicy ", "research_year": 2020, "maker_name": " BUSAN "},
            ["D000102"],
        ),
        ({"food_name": "%"}, ["D000103"]),
    ],
)
def test_food_search_filters_are_normalized_and_combined(
    client: TestClient,
    seeded_foods: list[Food],
    params: dict[str, Any],
    expected_codes: list[str],
) -> None:
    response = client.get("/api/v1/foods", params=params)

    assert response.status_code == 200
    assert [item["food_cd"] for item in response.json()["items"]] == expected_codes


def test_food_search_paginates_in_id_order(client: TestClient, seeded_foods: list[Food]) -> None:
    first = client.get("/api/v1/foods", params={"page": 1, "size": 3}).json()
    second = client.get("/api/v1/foods", params={"page": 2, "size": 3}).json()
    empty = client.get("/api/v1/foods", params={"page": 3, "size": 3}).json()

    assert [item["food_cd"] for item in first["items"]] == [
        "D000101",
        "D000102",
        "D000103",
    ]
    assert all(set(item) == FOOD_FIELDS for item in first["items"])
    assert [item["food_cd"] for item in second["items"]] == ["D000104"]
    assert empty["items"] == []
    assert first | {"items": []} == {
        "items": [],
        "page": 1,
        "size": 3,
        "total": 4,
        "total_pages": 2,
    }
    assert empty | {"items": []} == {
        "items": [],
        "page": 3,
        "size": 3,
        "total": 4,
        "total_pages": 2,
    }


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page": 1_000_000_001},
        {"size": 0},
        {"size": 101},
        {"food_name": "   "},
        {"food_name": "invalid\u0000name"},
        {"maker_name": ""},
        {"food_code": "   "},
        {"research_year": ""},
        {"unknown": "value"},
    ],
)
def test_food_search_rejects_invalid_parameters(client: TestClient, params: dict[str, Any]) -> None:
    assert_error(client.get("/api/v1/foods", params=params), 422, "validation_error")


def test_food_search_accepts_maximum_page_size(client: TestClient) -> None:
    response = client.get("/api/v1/foods", params={"size": 100})

    assert response.status_code == 200
    assert response.json()["size"] == 100


def test_food_detail_has_exact_contract(client: TestClient, seeded_foods: list[Food]) -> None:
    response = client.get(f"/api/v1/foods/{seeded_foods[0].id}")

    assert response.status_code == 200
    assert set(response.json()) == FOOD_FIELDS
    assert response.json()["calorie"] == str(Decimal("123.45"))


def test_food_detail_returns_consistent_not_found_error(client: TestClient) -> None:
    error = assert_error(client.get("/api/v1/foods/999999"), 404, "food_not_found")

    assert error["details"] == {"food_id": 999999}
