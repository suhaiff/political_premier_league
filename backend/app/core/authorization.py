from uuid import UUID

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser, get_authenticated_user
from app.core.database import get_db
from app.models.identity import ProfileRole, Role
from app.models.seasons import ProfileTeamAssignment


def _has_active_role(
    db: Session,
    profile_id: UUID,
    role_name: str,
    *,
    season_id: UUID | None = None,
) -> bool:
    """Return whether a profile currently holds an active global or season-scoped role."""
    season_filter = (
        ProfileRole.season_id.is_(None)
        if season_id is None
        else ProfileRole.season_id == season_id
    )
    return (
        db.query(ProfileRole.id)
        .join(Role, Role.id == ProfileRole.role_id)
        .filter(
            ProfileRole.profile_id == profile_id,
            ProfileRole.ends_at.is_(None),
            season_filter,
            Role.name == role_name,
        )
        .first()
        is not None
    )


def require_admin():
    """Require an active global administrator role."""

    def dependency(
        current: AuthenticatedUser = Depends(get_authenticated_user),
        db: Session = Depends(get_db),
    ) -> AuthenticatedUser:
        if not _has_active_role(db, current.user_id, "admin"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator role required")
        return current

    return dependency


def require_viewer():
    """Require an active global viewer role."""

    def dependency(
        current: AuthenticatedUser = Depends(get_authenticated_user),
        db: Session = Depends(get_db),
    ) -> AuthenticatedUser:
        if not _has_active_role(db, current.user_id, "viewer"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewer role required")
        return current

    return dependency


def require_owner():
    """Require an active season owner role and at least one active team assignment in the season."""

    def dependency(
        season_id: UUID,
        current: AuthenticatedUser = Depends(get_authenticated_user),
        db: Session = Depends(get_db),
    ) -> AuthenticatedUser:
        has_role = _has_active_role(db, current.user_id, "owner", season_id=season_id)
        team_assignment = (
            db.query(ProfileTeamAssignment.id)
            .filter(
                ProfileTeamAssignment.profile_id == current.user_id,
                ProfileTeamAssignment.season_id == season_id,
                ProfileTeamAssignment.ends_at.is_(None),
            )
            .first()
        )
        if not has_role or not team_assignment:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner role required for this season")
        return current

    return dependency


def require_owner_team():
    """Require an active owner role and active team assignment for the exact requested season team."""

    def dependency(
        season_team_id: UUID,
        season_id: UUID | None = None,
        current: AuthenticatedUser = Depends(get_authenticated_user),
        db: Session = Depends(get_db),
    ) -> AuthenticatedUser:
        team_filters = [
            ProfileTeamAssignment.profile_id == current.user_id,
            ProfileTeamAssignment.season_team_id == season_team_id,
            ProfileTeamAssignment.ends_at.is_(None),
        ]
        if season_id is not None:
            team_filters.append(ProfileTeamAssignment.season_id == season_id)

        team_assignment = (
            db.query(ProfileTeamAssignment.season_id)
            .filter(*team_filters)
            .first()
        )
        if not team_assignment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Owner role required for this season team",
            )

        resolved_season_id = season_id if season_id is not None else team_assignment[0]
        if not _has_active_role(db, current.user_id, "owner", season_id=resolved_season_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Owner role required for this season team",
            )
        return current

    return dependency


def require_player():
    """Require an active season player role."""

    def dependency(
        season_id: UUID,
        current: AuthenticatedUser = Depends(get_authenticated_user),
        db: Session = Depends(get_db),
    ) -> AuthenticatedUser:
        if not _has_active_role(db, current.user_id, "player", season_id=season_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Player role required for this season")
        return current

    return dependency
