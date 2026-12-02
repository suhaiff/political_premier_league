from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.database import get_db
from app.main import app


class SuccessfulResult:
    def scalar_one(self) -> int:
        return 1


class SuccessfulSession:
    def execute(self, statement) -> SuccessfulResult:
        return SuccessfulResult()


class UnavailableSession:
    def execute(self, statement):
        raise OperationalError("SELECT 1", {}, Exception("connection failed"))


@pytest.fixture(autouse=True)
def clear_dependency_overrides() -> Iterator[None]:
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


def override_database_session(session: object) -> None:
    def dependency() -> Iterator[object]:
        yield session

    app.dependency_overrides[get_db] = dependency


def test_database_health_returns_connected() -> None:
    override_database_session(SuccessfulSession())

    with TestClient(app) as client:
        response = client.get("/api/v1/health/db")

    assert response.status_code == 200
    assert response.json() == {"database": "connected", "status": "ready"}


def test_database_health_returns_safe_503_when_unavailable() -> None:
    override_database_session(UnavailableSession())

    with TestClient(app) as client:
        response = client.get("/api/v1/health/db")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database is unavailable"}
