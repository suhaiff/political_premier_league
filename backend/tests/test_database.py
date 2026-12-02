import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core import database


def test_normalize_database_url_supports_postgresql_schemes() -> None:
    assert database.normalize_database_url("postgresql://user:pass@host/db") == "postgresql+psycopg://user:pass@host/db"
    assert database.normalize_database_url("postgres://user:pass@host/db") == "postgresql+psycopg://user:pass@host/db"


def test_missing_database_url_does_not_create_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    database._get_cached_engine.cache_clear()

    def unexpected_create_engine(*args, **kwargs):
        raise AssertionError("create_engine must not be called")

    monkeypatch.setattr(database, "create_engine", unexpected_create_engine)

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        database.get_engine(Settings(database_url=None))


def test_get_engine_configures_pool_pre_ping(monkeypatch: pytest.MonkeyPatch) -> None:
    database._get_cached_engine.cache_clear()
    settings = Settings(database_url="postgresql://user:pass@localhost:5432/ppl")

    class FakeEngine:
        pass

    fake_engine = FakeEngine()
    calls: dict[str, object] = {}

    def fake_create_engine(url: str, **kwargs):
        calls["url"] = url
        calls["kwargs"] = kwargs
        return fake_engine

    monkeypatch.setattr(database, "create_engine", fake_create_engine)

    engine = database.get_engine(settings)

    assert engine is fake_engine
    assert calls["url"] == "postgresql+psycopg://user:pass@localhost:5432/ppl"
    assert calls["kwargs"] == {"pool_pre_ping": True, "future": True}


def test_get_db_yields_and_closes_session(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_engine = object()
    monkeypatch.setattr(database, "get_engine", lambda: fake_engine)

    session_generator = database.get_db()
    session = next(session_generator)

    assert isinstance(session, Session)

    with pytest.raises(StopIteration):
        next(session_generator)


def test_get_db_returns_safe_error_when_database_is_unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing_engine():
        raise RuntimeError("DATABASE_URL is not configured")

    monkeypatch.setattr(database, "get_engine", missing_engine)

    with pytest.raises(HTTPException) as exc_info:
        next(database.get_db())

    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == "Database is unavailable"
