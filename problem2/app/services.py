from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.errors import APIError
from app.models import Food
from app.schemas import FoodCreate, FoodSearch, FoodUpdate


def _like_pattern(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def search_foods(session: Session, query: FoodSearch) -> tuple[list[Food], int]:
    filters: list[ColumnElement[bool]] = []
    if query.food_name is not None:
        filters.append(Food.food_name.ilike(_like_pattern(query.food_name), escape="\\"))
    if query.research_year is not None:
        filters.append(Food.research_year == query.research_year)
    if query.maker_name is not None:
        filters.append(Food.maker_name.ilike(_like_pattern(query.maker_name), escape="\\"))
    if query.food_code is not None:
        filters.append(Food.food_cd == query.food_code)

    total = session.scalar(select(func.count()).select_from(Food).where(*filters)) or 0
    statement = (
        select(Food)
        .where(*filters)
        .order_by(Food.id)
        .offset((query.page - 1) * query.size)
        .limit(query.size)
    )
    return list(session.scalars(statement)), total


def get_food(session: Session, food_id: int) -> Food:
    food = session.get(Food, food_id)
    if food is None:
        raise APIError(
            status_code=404,
            code="food_not_found",
            message="Food was not found.",
            details={"food_id": food_id},
        )
    return food


def _food_code_conflict(food_cd: str) -> APIError:
    return APIError(
        status_code=409,
        code="food_code_conflict",
        message="Food code already exists.",
        details={"food_cd": food_cd},
    )


def create_food(session: Session, data: FoodCreate) -> Food:
    food = Food(**data.model_dump())
    session.add(food)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise _food_code_conflict(data.food_cd) from error
    session.refresh(food)
    return food


def update_food(session: Session, food_id: int, data: FoodUpdate) -> Food:
    food = get_food(session, food_id)
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(food, field, value)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise _food_code_conflict(str(changes["food_cd"])) from error
    session.refresh(food)
    return food


def delete_food(session: Session, food_id: int) -> None:
    session.delete(get_food(session, food_id))
    session.commit()
