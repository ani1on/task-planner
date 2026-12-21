import pytest

from server.app.config import Settings


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg2"])
def test_managed_postgres_url_uses_installed_driver(scheme):
    address = "planner:p%40ss@db:5432/planner?sslmode=require"
    config = Settings(database_url=f"{scheme}://{address}")
    assert config.database_url == f"postgresql+psycopg2://{address}"


def test_sqlite_url_is_unchanged():
    url = "sqlite:///:memory:"
    assert Settings(database_url=url).database_url == url
