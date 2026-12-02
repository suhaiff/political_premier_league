from collections.abc import Generator
from functools import lru_cache

from fastapi import HTTPException, status
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, get_settings


class Base(DeclarativeBase):
    """Declarative base for future SQLAlchemy models."""


SessionLocal = sessionmaker(autocommit=False, autoflush=False)


def normalize_database_url(database_url: str) -> str:
    """Normalize common PostgreSQL URL schemes for psycopg 3."""
    if database_url.startswith("postgres://"):
        return database_url.replace("postgres://", "postgresql+psycopg://", 1)
    if database_url.startswith("postgresql://"):
        return database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return database_url


@lru_cache
def _get_cached_engine(database_url: str) -> Engine:
    """Create one engine per normalized database URL; no connection is opened here."""
    engine = create_engine(database_url, pool_pre_ping=True, future=True)
    SessionLocal.configure(bind=engine)
    return engine


def get_engine(settings: Settings | None = None) -> Engine:
    """Get a lazy, reusable SQLAlchemy engine for the active configuration."""
    active_settings = settings or get_settings()
    if not active_settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured")

    return _get_cached_engine(normalize_database_url(active_settings.database_url))


def get_db() -> Generator[Session, None, None]:
    """Provide a FastAPI-compatible SQLAlchemy session."""
    try:
        get_engine()
    except RuntimeError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from None

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
