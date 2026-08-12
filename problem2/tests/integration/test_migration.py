import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Food
from app.schemas import FoodCreate
from tests.factories import food_payload
from tests.integration.conftest import PROJECT_ROOT

pytestmark = pytest.mark.integration


def test_database_is_at_latest_revision_with_required_schema(migrated_engine: Engine) -> None:
    config = Config(PROJECT_ROOT / "alembic.ini")
    head = ScriptDirectory.from_config(config).get_current_head()

    inspector = inspect(migrated_engine)
    columns = {column["name"]: column for column in inspector.get_columns("foods")}
    indexes = {index["name"] for index in inspector.get_indexes("foods")}
    constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("foods")}
    checks = {constraint["name"] for constraint in inspector.get_check_constraints("foods")}
    with migrated_engine.connect() as connection:
        revision = connection.scalar(text("SELECT version_num FROM alembic_version"))
        pg_trgm = connection.scalar(
            text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm')")
        )

    assert revision == head
    assert set(columns) == {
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
    assert columns["calorie"]["nullable"] is True
    assert columns["food_cd"]["nullable"] is False
    assert constraints == {"uq_foods_food_cd"}
    assert {
        "ix_foods_research_year",
        "ix_foods_food_name_trgm",
        "ix_foods_maker_name_trgm",
    } <= indexes
    assert {
        "ck_foods_required_text_not_blank",
        "ck_foods_food_cd_canonical",
        "ck_foods_research_year",
        "ck_foods_serving_size_positive",
        "ck_foods_nutrients_nonnegative",
    } <= checks
    assert pg_trgm is True


@pytest.mark.parametrize(
    "changes",
    [
        {"food_cd": "d000001"},
        {"food_cd": "D000001 "},
        {"group_name": "\t"},
    ],
)
def test_database_rejects_noncanonical_values(
    migrated_engine: Engine,
    changes: dict[str, object],
) -> None:
    values = FoodCreate.model_validate(food_payload()).model_dump()
    values.update(changes)

    with (
        pytest.raises(IntegrityError),
        Session(migrated_engine) as session,
        session.begin(),
    ):
        session.add(Food(**values))
        session.flush()


def test_database_unique_constraint_rejects_duplicate_food_code(
    migrated_engine: Engine,
) -> None:
    values = FoodCreate.model_validate(food_payload()).model_dump()

    with Session(migrated_engine) as session, session.begin():
        session.add(Food(**values))
    with (
        pytest.raises(IntegrityError),
        Session(migrated_engine) as session,
        session.begin(),
    ):
        session.add(Food(**values))
