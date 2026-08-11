from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.database import get_session
from app.schemas import ErrorResponse, FoodPage, FoodRead, FoodSearch
from app.services import get_food, search_foods

router = APIRouter(prefix="/api/v1/foods", tags=["foods"])
SessionDependency = Annotated[Session, Depends(get_session)]
ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "Food not found"},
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


@router.get(
    "/{food_id}",
    response_model=FoodRead,
    responses=ERROR_RESPONSES,
)
def read_food(
    food_id: Annotated[int, Path(ge=1)],
    session: SessionDependency,
) -> FoodRead:
    return FoodRead.model_validate(get_food(session, food_id))
