from alembic.config import Config

from app.config import escape_alembic_url


def test_alembic_url_preserves_percent_encoded_credentials() -> None:
    database_url = "postgresql+psycopg://user:p%40ss@localhost:5432/foods"
    config = Config()

    config.set_main_option("sqlalchemy.url", escape_alembic_url(database_url))

    assert config.get_main_option("sqlalchemy.url") == database_url
