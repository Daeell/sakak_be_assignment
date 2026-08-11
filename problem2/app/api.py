from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_session
from app.schemas import ErrorResponse, FoodCreate, FoodPage, FoodRead, FoodSearch, FoodUpdate
from app.services import create_food, delete_food, get_food, search_foods, update_food

router = APIRouter(prefix="/api/v1/foods", tags=["foods"])
SessionDependency = Annotated[Session, Depends(get_session)]
FoodId = Annotated[int, Path(ge=1, le=9_223_372_036_854_775_807)]
ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "Food not found"},
    409: {"model": ErrorResponse, "description": "Food code already exists"},
    422: {"model": ErrorResponse, "description": "Request validation failed"},
}


@router.get("", response_model=FoodPage, responses={422: ERROR_RESPONSES[422]})
def list_foods(
    query: Annotated[FoodSearch, Query()],
    session: SessionDependency,
) -> FoodPage:
    foods, total = search_foods(session, query)
    return FoodPage(
        items=[FoodRead.model_validate(food) for food in foods],
        page=query.page,
        size=query.size,
        total=total,
        total_pages=(total + query.size - 1) // query.size,
    )


@router.post(
    "",
    response_model=FoodRead,
    status_code=status.HTTP_201_CREATED,
    responses={409: ERROR_RESPONSES[409], 422: ERROR_RESPONSES[422]},
)
def create_food_endpoint(
    data: FoodCreate,
    response: Response,
    session: SessionDependency,
) -> FoodRead:
    food = create_food(session, data)
    response.headers["location"] = f"/api/v1/foods/{food.id}"
    return FoodRead.model_validate(food)


@router.get(
    "/{food_id}",
    response_model=FoodRead,
    responses={404: ERROR_RESPONSES[404], 422: ERROR_RESPONSES[422]},
)
def read_food(
    food_id: FoodId,
    session: SessionDependency,
) -> FoodRead:
    return FoodRead.model_validate(get_food(session, food_id))


@router.patch(
    "/{food_id}",
    response_model=FoodRead,
    responses=ERROR_RESPONSES,
)
def patch_food(
    food_id: FoodId,
    data: FoodUpdate,
    session: SessionDependency,
) -> FoodRead:
    return FoodRead.model_validate(update_food(session, food_id, data))


@router.delete(
    "/{food_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={404: ERROR_RESPONSES[404], 422: ERROR_RESPONSES[422]},
)
def remove_food(
    food_id: FoodId,
    session: SessionDependency,
) -> Response:
    delete_food(session, food_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
