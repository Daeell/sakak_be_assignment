from collections.abc import Iterator
from typing import Any, cast

from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_session
from app.main import create_app


def test_health_sanitizes_database_failure() -> None:
    class BrokenSession:
        def execute(self, *args: Any, **kwargs: Any) -> None:
            raise SQLAlchemyError("private database detail")

    def broken_session() -> Iterator[Session]:
        yield cast(Session, BrokenSession())

    app = create_app()
    app.dependency_overrides[get_session] = broken_session
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "private database detail" not in response.text


def test_unexpected_errors_hide_traceback_and_reject_unsafe_request_id() -> None:
    def boom() -> None:
        raise RuntimeError("private stack detail")

    app = create_app()
    app.add_api_route("/boom", boom)
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/boom", headers={"x-request-id": "unsafe request id"})

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]
    assert response.headers["x-request-id"] != "unsafe request id"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "private stack detail" not in response.text
