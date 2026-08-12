from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from testcontainers.community.postgres import PostgresContainer

from alembic import command
from app.database import get_session
from app.main import create_app

PROJECT_ROOT = Path(__file__).parents[2]


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    with PostgresContainer("postgres:17-alpine", driver="psycopg") as postgres:
        yield postgres.get_connection_url()


@pytest.fixture(scope="session")
def migrated_engine(postgres_url: str) -> Iterator[Engine]:
    config = Config(PROJECT_ROOT / "alembic.ini")
    config.set_main_option("sqlalchemy.url", postgres_url)
    command.upgrade(config, "head")
    engine = create_engine(postgres_url)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(autouse=True)
def clean_foods(migrated_engine: Engine) -> Iterator[None]:
    with migrated_engine.begin() as connection:
        connection.execute(text("TRUNCATE TABLE foods RESTART IDENTITY"))
    yield
    with migrated_engine.begin() as connection:
        connection.execute(text("TRUNCATE TABLE foods RESTART IDENTITY"))


@pytest.fixture
def client(migrated_engine: Engine) -> Iterator[TestClient]:
    test_sessions = sessionmaker(bind=migrated_engine, expire_on_commit=False)

    def override_session() -> Iterator[Session]:
        with test_sessions() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_session] = override_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
