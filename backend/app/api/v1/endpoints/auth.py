from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser, get_authenticated_user
from app.core.database import get_db
from app.core.profile import get_profile_roles, synchronize_profile

router = APIRouter(prefix="/auth", tags=["auth"])


class ProfileResponse(BaseModel):
    id: str
    display_name: str | None
    avatar_url: str | None


class RoleAssignmentResponse(BaseModel):
    name: Literal["admin", "owner", "player", "viewer"]
    scope: Literal["GLOBAL", "SEASON"]
    season_id: str | None = None


class AuthMeResponse(BaseModel):
    user_id: str
    email: str | None
    profile: ProfileResponse
    roles: list[RoleAssignmentResponse]


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=255)
    avatar_url: str | None = Field(default=None, max_length=2048)


@router.get("/me", response_model=AuthMeResponse)
def get_auth_me(
    current: AuthenticatedUser = Depends(get_authenticated_user),
    db: Session = Depends(get_db),
) -> AuthMeResponse:
    profile = synchronize_profile(db, current)
    db.commit()

    roles = get_profile_roles(db, profile.id)
    return AuthMeResponse(
        user_id=str(current.user_id),
        email=current.email,
        profile=ProfileResponse(
            id=str(profile.id),
            display_name=profile.display_name,
            avatar_url=profile.avatar_url,
        ),
        roles=[RoleAssignmentResponse.model_validate(role) for role in roles],
    )


@router.patch("/me", response_model=AuthMeResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    current: AuthenticatedUser = Depends(get_authenticated_user),
    db: Session = Depends(get_db),
) -> AuthMeResponse:
    profile = synchronize_profile(db, current)

    if payload.display_name is not None:
        profile.display_name = payload.display_name.strip() or None
    if payload.avatar_url is not None:
        profile.avatar_url = payload.avatar_url.strip() or None

    db.commit()
    db.refresh(profile)

    roles = get_profile_roles(db, profile.id)
    return AuthMeResponse(
        user_id=str(current.user_id),
        email=current.email,
        profile=ProfileResponse(
            id=str(profile.id),
            display_name=profile.display_name,
            avatar_url=profile.avatar_url,
        ),
        roles=[RoleAssignmentResponse.model_validate(role) for role in roles],
    )
