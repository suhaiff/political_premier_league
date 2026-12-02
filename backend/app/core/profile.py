from uuid import UUID

from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser
from app.models.identity import Profile, ProfileRole, Role


def synchronize_profile(db: Session, identity: AuthenticatedUser) -> Profile:
    profile = db.get(Profile, identity.user_id)

    claims_metadata = identity.claims.get("user_metadata")
    metadata = claims_metadata if isinstance(claims_metadata, dict) else {}

    display_name: str | None = None
    for key in ("full_name", "name"):
        candidate = metadata.get(key)
        if isinstance(candidate, str) and candidate.strip():
            display_name = candidate.strip()
            break
    if display_name is None and identity.email:
        display_name = identity.email.split("@", 1)[0] or None

    avatar_url = metadata.get("avatar_url")
    if not isinstance(avatar_url, str):
        avatar_url = None

    if profile is None:
        profile = Profile(
            id=identity.user_id,
            display_name=display_name,
            avatar_url=avatar_url,
        )
        db.add(profile)
    else:
        has_existing_display_name = isinstance(profile.display_name, str) and bool(profile.display_name.strip())
        if not has_existing_display_name and display_name:
            profile.display_name = display_name
        if avatar_url:
            profile.avatar_url = avatar_url

    db.flush()
    return profile


def get_profile_roles(db: Session, profile_id: UUID) -> list[dict[str, object]]:
    assignments = (
        db.query(ProfileRole, Role)
        .join(Role, Role.id == ProfileRole.role_id)
        .filter(
            ProfileRole.profile_id == profile_id,
            ProfileRole.ends_at.is_(None),
        )
        .all()
    )

    return [
        {
            "name": role.name,
            "scope": role.scope,
            "season_id": str(profile_role.season_id) if profile_role.season_id else None,
        }
        for profile_role, role in assignments
    ]
