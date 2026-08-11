import logging
import re
from collections.abc import Awaitable, Callable
from typing import Annotated, Any
from uuid import uuid4

from fastapi import Depends, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response

from app.api import router
from app.database import get_session
from app.errors import APIError
from app.schemas import ErrorResponse

logger = logging.getLogger(__name__)
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
HealthSession = Annotated[Session, Depends(get_session)]


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", uuid4().hex))


def _add_response_headers(request: Request, response: Response) -> None:
    response.headers["x-request-id"] = _request_id(request)
    response.headers["x-content-type-options"] = "nosniff"
    response.headers["x-frame-options"] = "DENY"
    response.headers["referrer-policy"] = "no-referrer"


def _error_response(request: Request, error: APIError) -> JSONResponse:
    response = JSONResponse(
        status_code=error.status_code,
        content={
            "error": {
                "code": error.code,
                "message": error.message,
                "details": jsonable_encoder(error.details),
                "request_id": _request_id(request),
            }
        },
    )
    _add_response_headers(request, response)
    return response


def _validation_details(error: RequestValidationError) -> list[dict[str, Any]]:
    return [
        {key: value for key, value in detail.items() if key != "input"} for detail in error.errors()
    ]


def create_app() -> FastAPI:
    app = FastAPI(title="Food Nutrition API", version="0.1.0")

    @app.middleware("http")
    async def add_request_context(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        supplied_id = request.headers.get("x-request-id", "")
        request.state.request_id = (
            supplied_id if REQUEST_ID_PATTERN.fullmatch(supplied_id) else uuid4().hex
        )
        response = await call_next(request)
        _add_response_headers(request, response)
        return response

    @app.exception_handler(APIError)
    def handle_api_error(request: Request, error: APIError) -> JSONResponse:
        return _error_response(request, error)

    @app.exception_handler(RequestValidationError)
    def handle_validation_error(
        request: Request,
        error: RequestValidationError,
    ) -> JSONResponse:
        return _error_response(
            request,
            APIError(
                status_code=422,
                code="validation_error",
                message="Request validation failed.",
                details=_validation_details(error),
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    def handle_http_error(
        request: Request,
        error: StarletteHTTPException,
    ) -> JSONResponse:
        return _error_response(
            request,
            APIError(
                status_code=error.status_code,
                code="http_error",
                message=str(error.detail),
            ),
        )

    @app.exception_handler(Exception)
    def handle_unexpected_error(request: Request, error: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled request error",
            exc_info=error,
            extra={"request_id": _request_id(request)},
        )
        return _error_response(
            request,
            APIError(500, "internal_error", "An internal error occurred."),
        )

    @app.get(
        "/health",
        tags=["operations"],
        responses={503: {"model": ErrorResponse, "description": "Database unavailable"}},
    )
    def health(session: HealthSession) -> dict[str, str]:
        try:
            session.execute(select(1))
        except SQLAlchemyError as error:
            raise APIError(503, "database_unavailable", "Database is unavailable.") from error
        return {"status": "ok"}

    app.include_router(router)
    return app


app = create_app()
