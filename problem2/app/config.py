from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://foods:foods@localhost:5432/foods"


def escape_alembic_url(database_url: str) -> str:
    return database_url.replace("%", "%%")


@lru_cache
def get_settings() -> Settings:
    return Settings()
