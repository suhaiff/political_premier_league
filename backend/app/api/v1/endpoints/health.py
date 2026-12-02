from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    application_name: str = Field(alias="applicationName")
    status: Literal["healthy"]
    api_version: str = Field(alias="apiVersion")

    model_config = {"populate_by_name": True}


class DatabaseHealthResponse(BaseModel):
    database: Literal["connected"]
    status: Literal["ready"]


@router.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        application_name=settings.app_name,
        status="healthy",
        api_version=settings.api_version,
    )


@router.get("/health/db", response_model=DatabaseHealthResponse)
def get_database_health(db: Session = Depends(get_db)) -> DatabaseHealthResponse:
    try:
        db.execute(text("SELECT 1")).scalar_one()
    except (SQLAlchemyError, RuntimeError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from None

    return DatabaseHealthResponse(database="connected", status="ready")
