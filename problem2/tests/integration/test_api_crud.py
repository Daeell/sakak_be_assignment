import json
from typing import Any, cast

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.models import Food
from tests.factories import food_payload
from tests.integration.test_api_search import FOOD_FIELDS

pytestmark = pytest.mark.integration


def json_payload(**changes: Any) -> dict[str, Any]:
    return cast(dict[str, Any], jsonable_encoder(food_payload(**changes)))


def assert_error(response: Any, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code
    error = cast(dict[str, Any], response.json()["error"])
    assert set(error) == {"code", "message", "details", "request_id"}
    assert error["code"] == code
    assert error["message"]
    assert error["request_id"] == response.headers["x-request-id"]
    return error


def create_food(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/v1/foods", json=json_payload(**changes))
    assert response.status_code == 201
    return cast(dict[str, Any], response.json())


def test_create_food_returns_location_exact_contract_and_persists(
    client: TestClient,
    migrated_engine: Engine,
) -> None:
    payload = json_payload(food_cd=" d000501 ", food_name=" 새 음식 ")

    response = client.post("/api/v1/foods", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert set(body) == FOOD_FIELDS
    assert body["food_cd"] == "D000501"
    assert body["food_name"] == "새 음식"
    assert response.headers["location"] == f"/api/v1/foods/{body['id']}"
    with Session(migrated_engine) as session:
        assert session.scalar(select(func.count()).select_from(Food)) == 1


def test_create_food_allows_omitted_nullable_nutrients(client: TestClient) -> None:
    payload = json_payload()
    for field in (
        "calorie",
        "carbohydrate",
        "protein",
        "fat",
        "sugars",
        "sodium",
        "cholesterol",
        "saturated_fatty_acids",
        "trans_fat",
    ):
        payload.pop(field)

    response = client.post("/api/v1/foods", json=payload)

    assert response.status_code == 201
    assert response.json()["calorie"] is None
    assert response.json()["trans_fat"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {},
        json_payload() | {"food_name": "   "},
        json_payload() | {"food_name": "invalid\u0000name"},
        json_payload() | {"food_cd": "not allowed!"},
        json_payload() | {"research_year": 1899},
        json_payload() | {"serving_size": 0},
        json_payload() | {"protein": -1},
        json_payload() | {"unexpected": "value"},
        json_payload() | {"id": 123},
    ],
)
def test_create_food_rejects_invalid_payload(client: TestClient, payload: dict[str, Any]) -> None:
    assert_error(client.post("/api/v1/foods", json=payload), 422, "validation_error")


def test_create_food_rejects_malformed_json(client: TestClient) -> None:
    response = client.post(
        "/api/v1/foods",
        content="{",
        headers={"content-type": "application/json"},
    )

    assert_error(response, 422, "validation_error")


def test_validation_error_does_not_echo_unencodable_input(client: TestClient) -> None:
    payload = json_payload()
    payload["food_name"] = "bad\ud800"

    response = client.post(
        "/api/v1/foods",
        content=json.dumps(payload),
        headers={"content-type": "application/json"},
    )

    assert_error(response, 422, "validation_error")
    assert "bad" not in response.text


def test_create_food_rejects_duplicate_code_without_extra_row(
    client: TestClient,
    migrated_engine: Engine,
) -> None:
    create_food(client, food_cd="D000601")

    error = assert_error(
        client.post("/api/v1/foods", json=json_payload(food_cd=" d000601 ")),
        409,
        "food_code_conflict",
    )

    assert error["details"] == {"food_cd": "D000601"}
    with Session(migrated_engine) as session:
        assert session.scalar(select(func.count()).select_from(Food)) == 1


def test_patch_changes_only_supplied_fields_and_can_clear_nutrient(client: TestClient) -> None:
    created = create_food(client, food_cd="D000701", protein="9.99")

    response = client.patch(
        f"/api/v1/foods/{created['id']}",
        json={"food_name": " 수정 음식 ", "protein": None},
    )

    assert response.status_code == 200
    assert response.json()["food_name"] == "수정 음식"
    assert response.json()["protein"] is None
    assert response.json()["food_cd"] == "D000701"
    assert response.json()["calorie"] == created["calorie"]


def test_patch_rejects_empty_body_and_missing_target(client: TestClient) -> None:
    assert_error(client.patch("/api/v1/foods/999", json={}), 422, "validation_error")
    assert_error(
        client.patch("/api/v1/foods/999", json={"food_name": "valid"}),
        404,
        "food_not_found",
    )


def test_patch_rejects_food_code_collision_and_preserves_rows(client: TestClient) -> None:
    first = create_food(client, food_cd="D000801", food_name="first")
    second = create_food(client, food_cd="D000802", food_name="second")

    assert_error(
        client.patch(
            f"/api/v1/foods/{second['id']}",
            json={"food_cd": "d000801", "food_name": "changed"},
        ),
        409,
        "food_code_conflict",
    )

    assert client.get(f"/api/v1/foods/{first['id']}").json()["food_name"] == "first"
    unchanged = client.get(f"/api/v1/foods/{second['id']}").json()
    assert unchanged["food_cd"] == "D000802"
    assert unchanged["food_name"] == "second"


def test_patch_accepts_own_normalized_food_code(client: TestClient) -> None:
    created = create_food(client, food_cd="D000901")

    response = client.patch(
        f"/api/v1/foods/{created['id']}",
        json={"food_cd": " d000901 "},
    )

    assert response.status_code == 200
    assert response.json()["food_cd"] == "D000901"


def test_delete_food_returns_empty_204_then_not_found(client: TestClient) -> None:
    created = create_food(client)
    url = f"/api/v1/foods/{created['id']}"

    response = client.delete(url)

    assert response.status_code == 204
    assert response.content == b""
    assert_error(client.get(url), 404, "food_not_found")
    assert_error(client.delete(url), 404, "food_not_found")


@pytest.mark.parametrize("method", ["get", "patch", "delete"])
@pytest.mark.parametrize("food_id", [0, 9_223_372_036_854_775_808])
def test_food_id_path_rejects_out_of_range_value(
    client: TestClient,
    method: str,
    food_id: int,
) -> None:
    request = getattr(client, method)
    kwargs = {"json": {"food_name": "valid"}} if method == "patch" else {}
    assert_error(request(f"/api/v1/foods/{food_id}", **kwargs), 422, "validation_error")


def test_routing_errors_and_request_id_use_common_envelope(client: TestClient) -> None:
    missing = client.get("/missing", headers={"x-request-id": "trace-123"})
    method = client.put("/api/v1/foods")

    assert assert_error(missing, 404, "http_error")["request_id"] == "trace-123"
    assert_error(method, 405, "http_error")
