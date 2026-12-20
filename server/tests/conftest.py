import os
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Тесты должны работать без запущенного PostgreSQL, поэтому до импорта
# приложения переключаем настройки на временную SQLite-базу.
_TEST_DB_TEMP = tempfile.TemporaryDirectory(prefix="task_planner_tests_")
_TEST_DB_DIR = Path(_TEST_DB_TEMP.name)
_TEST_DB_PATH = _TEST_DB_DIR / "test.db"

_PG_TEST = os.getenv("PLANNER_TEST_DATABASE_URL")
if _PG_TEST:
    from sqlalchemy.engine import make_url

    url = make_url(_PG_TEST)
    if url.database != "planner_test" or url.host not in ("127.0.0.1", "localhost"):
        raise RuntimeError("Only a dedicated local planner_test database is allowed")
os.environ["DATABASE_URL"] = _PG_TEST or f"sqlite:///{_TEST_DB_PATH.as_posix()}"
os.environ["APP_DEBUG"] = "false"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["REMINDERS_WORKER_ENABLED"] = "false"

from server.app import models  # noqa: F401
from server.app.core.ratelimit import reset_limiter
from server.app.database import Base, engine
from server.main import app


@pytest.fixture(scope="session", autouse=True)
def _database() -> None:
    if _PG_TEST:
        from alembic.config import Config
        from sqlalchemy import inspect

        from alembic import command

        if inspect(engine).get_table_names():
            raise RuntimeError("PostgreSQL test database must be empty")
        command.upgrade(Config("alembic.ini"), "head")
    else:
        Base.metadata.create_all(bind=engine)

    yield

    try:
        if not _PG_TEST:
            Base.metadata.drop_all(bind=engine)
    finally:
        engine.dispose()
        _TEST_DB_TEMP.cleanup()


@pytest.fixture(autouse=True)
def _reset_rate_limit() -> None:
    reset_limiter()


def make_user() -> tuple[str, str, str]:
    suffix = uuid.uuid4().hex[:12]

    return (
        f"test_{suffix}@example.com",
        f"test_{suffix}",
        "test_password_123",
    )


def authenticated_client() -> TestClient:
    client = TestClient(app)

    email, nick_name, password = make_user()

    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": password,
            "nick_name": nick_name,
        },
    )

    assert response.status_code == 201, response.text

    response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    assert response.status_code == 200, response.text

    token = response.json()["access_token"]

    client.headers.update({"Authorization": f"Bearer {token}"})

    return client


@pytest.fixture()
def auth_client() -> TestClient:
    return authenticated_client()


@pytest.fixture()
def other_client() -> TestClient:
    return authenticated_client()
