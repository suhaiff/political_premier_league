import time
import uuid
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi.testclient import TestClient

from app.core.auth import (
    AuthenticatedUser,
    get_authenticated_user,
    get_supabase_issuer,
    get_supabase_jwks_url,
    verify_supabase_access_token,
)
from app.core.config import Settings
from app.core.database import get_db
from app.core.profile import synchronize_profile
from app.main import app
from app.models.identity import Profile, ProfileRole

TEST_SECRET = "test-secret-at-least-32-bytes-long"


class FakeProfile:
    def __init__(
        self,
        profile_id: uuid.UUID | None = None,
        display_name: str | None = "Test User",
        avatar_url: str | None = None,
    ) -> None:
        self.id = profile_id or uuid.UUID("11111111-1111-1111-1111-111111111111")
        self.display_name = display_name
        self.avatar_url = avatar_url


class FakeQuery:
    def __init__(self, result=None, all_results=None):
        self.result = result
        self.all_results = all_results if all_results is not None else []

    def join(self, *args, **kwargs):
        return self

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return self.result

    def all(self):
        return self.all_results


class FakeDb:
    def __init__(self, profile: FakeProfile | None = None, roles: list | None = None):
        self.profile = profile
        self.roles = roles if roles is not None else []
        self.added = None
        self.added_items: list[object] = []

    def get(self, model, identity):
        return self.profile

    def add(self, item):
        self.added = item
        self.added_items.append(item)

    def flush(self):
        if self.profile is None:
            self.profile = self.added

    def commit(self):
        return None

    def refresh(self, item):
        return None

    def query(self, *args):
        return FakeQuery(all_results=self.roles)


@pytest.fixture(autouse=True)
def clear_dependency_overrides():
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


def test_missing_authorization_header() -> None:
    def fake_db():
        yield FakeDb(FakeProfile())

    app.dependency_overrides[get_db] = fake_db

    with TestClient(app) as client:
        response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication required"}


def test_invalid_token_is_rejected() -> None:
    settings = Settings(supabase_jwt_secret=TEST_SECRET, supabase_jwt_audience="authenticated")

    with pytest.raises(Exception):
        verify_supabase_access_token("not-a-jwt", settings)


def test_expired_token_is_rejected() -> None:
    settings = Settings(supabase_jwt_secret=TEST_SECRET, supabase_jwt_audience="authenticated")
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": int(time.time()) - 60, "aud": "authenticated"},
        TEST_SECRET,
        algorithm="HS256",
    )

    with pytest.raises(Exception):
        verify_supabase_access_token(token, settings)


def test_valid_symmetric_token_is_verified() -> None:
    user_id = uuid.uuid4()
    settings = Settings(supabase_jwt_secret=TEST_SECRET, supabase_jwt_audience="authenticated")
    token = jwt.encode(
        {"sub": str(user_id), "email": "test@example.com", "exp": int(time.time()) + 300, "aud": "authenticated"},
        TEST_SECRET,
        algorithm="HS256",
    )

    identity = verify_supabase_access_token(token, settings)

    assert identity.user_id == user_id
    assert identity.email == "test@example.com"


def test_profile_synchronization_updates_display_name() -> None:
    profile = FakeProfile()
    db = FakeDb(profile)
    identity = AuthenticatedUser(
        user_id=profile.id,
        email="test@example.com",
        claims={"user_metadata": {"full_name": "New Name", "avatar_url": None}},
    )

    synchronized = synchronize_profile(db, identity)

    assert synchronized is profile


def test_profile_synchronization_creates_profile() -> None:
    db = FakeDb(None)
    identity = AuthenticatedUser(
        user_id=uuid.uuid4(),
        email="test@example.com",
        claims={"user_metadata": {"full_name": "Test User"}},
    )

    synchronized = synchronize_profile(db, identity)

    assert synchronized.id == identity.user_id


def test_valid_authenticated_me_endpoint() -> None:
    from app.core.auth import get_authenticated_user

    profile = FakeProfile()

    def fake_db():
        yield FakeDb(profile)

    def fake_identity():
        return AuthenticatedUser(
            user_id=profile.id,
            email="test@example.com",
            claims={"user_metadata": {"full_name": "Test User"}},
        )

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_authenticated_user] = fake_identity

    with TestClient(app) as client:
        response = client.get("/api/v1/auth/me")

    assert response.status_code == 200
    assert response.json()["user_id"] == str(profile.id)
    assert response.json()["roles"] == []


def test_supabase_jwks_and_issuer_derivation() -> None:
    settings = Settings(supabase_url="https://example.supabase.co/")
    assert get_supabase_jwks_url(settings) == "https://example.supabase.co/auth/v1/.well-known/jwks.json"
    assert get_supabase_issuer(settings) == "https://example.supabase.co/auth/v1"

    override_settings = Settings(
        supabase_url="https://example.supabase.co/",
        supabase_jwks_url="https://custom.example.com/jwks.json/",
        supabase_jwt_issuer="https://custom.example.com/auth/v1/",
    )
    assert get_supabase_jwks_url(override_settings) == "https://custom.example.com/jwks.json"
    assert get_supabase_issuer(override_settings) == "https://custom.example.com/auth/v1"


@pytest.mark.parametrize("algorithm", ["ES256", "RS256"])
def test_jwks_asymmetric_token_verification(monkeypatch: pytest.MonkeyPatch, algorithm: str) -> None:
    if algorithm == "ES256":
        private_key = ec.generate_private_key(ec.SECP256R1())
    else:
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    public_key = private_key.public_key()
    user_id = uuid.uuid4()
    issuer = "https://example.supabase.co/auth/v1"
    token = jwt.encode(
        {
            "sub": str(user_id),
            "email": "asymmetric@example.com",
            "aud": "authenticated",
            "iss": issuer,
            "exp": int(time.time()) + 300,
        },
        private_key,
        algorithm=algorithm,
        headers={"kid": "test-key-id"},
    )

    class FakeJWKClient:
        def get_signing_key_from_jwt(self, raw_token: str):
            return SimpleNamespace(key=public_key)

    monkeypatch.setattr("app.core.auth.get_jwks_client", lambda url: FakeJWKClient())

    settings = Settings(
        supabase_url="https://example.supabase.co",
        supabase_jwt_audience="authenticated",
    )
    identity = verify_supabase_access_token(token, settings)

    assert identity.user_id == user_id
    assert identity.email == "asymmetric@example.com"


def test_jwks_rejects_algorithm_confusion_and_wrong_claims(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()

    class FakeJWKClient:
        def get_signing_key_from_jwt(self, raw_token: str):
            return SimpleNamespace(key=public_key)

    monkeypatch.setattr("app.core.auth.get_jwks_client", lambda url: FakeJWKClient())
    settings = Settings(
        supabase_url="https://example.supabase.co",
        supabase_jwt_audience="authenticated",
    )

    none_alg_token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "exp": int(time.time()) + 300,
        },
        None,
        algorithm="none",
    )
    with pytest.raises(Exception):
        verify_supabase_access_token(none_alg_token, settings)

    hs256_token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "exp": int(time.time()) + 300,
        },
        "some-symmetric-secret-not-accepted-by-jwks",
        algorithm="HS256",
    )
    with pytest.raises(Exception):
        verify_supabase_access_token(hs256_token, settings)


def test_jwt_requires_exp_aud_iss_and_valid_uuid_sub() -> None:
    settings = Settings(
        supabase_jwt_secret=TEST_SECRET,
        supabase_jwt_audience="authenticated",
        supabase_jwt_issuer="https://example.supabase.co/auth/v1",
    )
    now = int(time.time())

    missing_exp = jwt.encode(
        {"sub": str(uuid.uuid4()), "aud": "authenticated", "iss": "https://example.supabase.co/auth/v1"},
        TEST_SECRET,
        algorithm="HS256",
    )
    wrong_aud = jwt.encode(
        {"sub": str(uuid.uuid4()), "aud": "anon", "iss": "https://example.supabase.co/auth/v1", "exp": now + 300},
        TEST_SECRET,
        algorithm="HS256",
    )
    wrong_iss = jwt.encode(
        {"sub": str(uuid.uuid4()), "aud": "authenticated", "iss": "https://evil.example.com/auth/v1", "exp": now + 300},
        TEST_SECRET,
        algorithm="HS256",
    )
    missing_iss = jwt.encode(
        {"sub": str(uuid.uuid4()), "aud": "authenticated", "exp": now + 300},
        TEST_SECRET,
        algorithm="HS256",
    )
    missing_sub = jwt.encode(
        {"aud": "authenticated", "iss": "https://example.supabase.co/auth/v1", "exp": now + 300},
        TEST_SECRET,
        algorithm="HS256",
    )
    non_uuid_sub = jwt.encode(
        {"sub": "not-a-uuid", "aud": "authenticated", "iss": "https://example.supabase.co/auth/v1", "exp": now + 300},
        TEST_SECRET,
        algorithm="HS256",
    )

    for bad_token in (missing_exp, wrong_aud, wrong_iss, missing_iss, missing_sub, non_uuid_sub):
        with pytest.raises(Exception):
            verify_supabase_access_token(bad_token, settings)


def test_unconfigured_jwt_settings_fail_closed() -> None:
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "aud": "authenticated", "exp": int(time.time()) + 300},
        TEST_SECRET,
        algorithm="HS256",
    )
    with pytest.raises(Exception):
        verify_supabase_access_token(token, Settings())


def test_profile_synchronization_never_grants_roles() -> None:
    db = FakeDb(None)
    identity = AuthenticatedUser(
        user_id=uuid.uuid4(),
        email="firstuser@example.com",
        claims={"user_metadata": {"full_name": "First User"}, "app_metadata": {"role": "admin"}},
    )

    synchronized = synchronize_profile(db, identity)

    assert isinstance(synchronized, Profile)
    assert all(not isinstance(item, ProfileRole) for item in db.added_items)


@pytest.mark.parametrize(
    "malicious_payload",
    [
        {"display_name": "Attacker", "role": "admin"},
        {"display_name": "Attacker", "roles": [{"name": "admin", "scope": "GLOBAL"}]},
        {"id": str(uuid.uuid4())},
        {"user_id": str(uuid.uuid4())},
        {"profile_id": str(uuid.uuid4())},
        {"assigned_by": str(uuid.uuid4()), "is_admin": True},
        {"season_id": str(uuid.uuid4()), "season_team_id": str(uuid.uuid4())},
    ],
)
def test_profile_update_rejects_role_identity_and_auth_fields(malicious_payload: dict) -> None:
    original_id = uuid.UUID("11111111-1111-1111-1111-111111111111")
    profile = FakeProfile(profile_id=original_id, display_name="Viewer User", avatar_url=None)
    viewer_role = (
        SimpleNamespace(season_id=None),
        SimpleNamespace(name="viewer", scope="GLOBAL"),
    )
    fake_db_instance = FakeDb(profile, roles=[viewer_role])

    def fake_db():
        yield fake_db_instance

    def fake_identity():
        return AuthenticatedUser(
            user_id=original_id,
            email="viewer@example.com",
            claims={"user_metadata": {"full_name": "Viewer User"}},
        )

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_authenticated_user] = fake_identity

    with TestClient(app) as client:
        response = client.patch("/api/v1/auth/me", json=malicious_payload)

    assert response.status_code == 422
    assert profile.id == original_id
    assert profile.display_name == "Viewer User"
    assert fake_db_instance.roles == [viewer_role]


def test_profile_update_allows_only_display_name_and_avatar_url() -> None:
    original_id = uuid.UUID("11111111-1111-1111-1111-111111111111")
    profile = FakeProfile(profile_id=original_id, display_name="Viewer User", avatar_url=None)
    viewer_role = (
        SimpleNamespace(season_id=None),
        SimpleNamespace(name="viewer", scope="GLOBAL"),
    )
    fake_db_instance = FakeDb(profile, roles=[viewer_role])

    def fake_db():
        yield fake_db_instance

    def fake_identity():
        return AuthenticatedUser(
            user_id=original_id,
            email="viewer@example.com",
            claims={"user_metadata": {"full_name": "Viewer User"}},
        )

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_authenticated_user] = fake_identity

    with TestClient(app) as client:
        response = client.patch(
            "/api/v1/auth/me",
            json={"display_name": "  Updated Viewer  ", "avatar_url": "https://example.com/avatar.png"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == str(original_id)
    assert body["profile"]["id"] == str(original_id)
    assert body["profile"]["display_name"] == "Updated Viewer"
    assert body["profile"]["avatar_url"] == "https://example.com/avatar.png"
    assert body["roles"] == [{"name": "viewer", "scope": "GLOBAL", "season_id": None}]


def test_new_profile_uses_metadata_display_name() -> None:
    db = FakeDb(None)
    identity = AuthenticatedUser(
        user_id=uuid.uuid4(),
        email="fallback@example.com",
        claims={"user_metadata": {"full_name": "  Metadata Display Name  ", "avatar_url": "https://example.com/a.png"}},
    )

    synchronized = synchronize_profile(db, identity)

    assert synchronized.display_name == "Metadata Display Name"
    assert synchronized.avatar_url == "https://example.com/a.png"


def test_new_profile_falls_back_to_email_prefix_when_metadata_has_no_name() -> None:
    db = FakeDb(None)
    identity = AuthenticatedUser(
        user_id=uuid.uuid4(),
        email="captain.player@example.com",
        claims={"user_metadata": {"full_name": "   ", "name": ""}},
    )

    synchronized = synchronize_profile(db, identity)

    assert synchronized.display_name == "captain.player"


def test_existing_profile_preserves_custom_display_name_and_updates_permitted_avatar() -> None:
    profile = FakeProfile(display_name="Custom Saved Name", avatar_url="https://example.com/old.png")
    db = FakeDb(profile)
    identity = AuthenticatedUser(
        user_id=profile.id,
        email="user@example.com",
        claims={"user_metadata": {"full_name": "JWT Metadata Name", "avatar_url": "https://example.com/new.png"}},
    )

    synchronized = synchronize_profile(db, identity)

    assert synchronized.display_name == "Custom Saved Name"
    assert synchronized.avatar_url == "https://example.com/new.png"


def test_existing_profile_populates_missing_display_name() -> None:
    profile = FakeProfile(display_name=None, avatar_url=None)
    db = FakeDb(profile)
    identity = AuthenticatedUser(
        user_id=profile.id,
        email="backfill@example.com",
        claims={"user_metadata": {}},
    )

    synchronized = synchronize_profile(db, identity)

    assert synchronized.display_name == "backfill"


def test_custom_display_name_survives_repeated_auth_me_calls() -> None:
    profile_id = uuid.UUID("11111111-1111-1111-1111-111111111111")
    profile = FakeProfile(profile_id=profile_id, display_name="Initial Name", avatar_url=None)
    fake_db_instance = FakeDb(profile)

    def fake_db():
        yield fake_db_instance

    def fake_identity():
        return AuthenticatedUser(
            user_id=profile_id,
            email="prefix@example.com",
            claims={"user_metadata": {"full_name": "JWT Metadata Name"}},
        )

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_authenticated_user] = fake_identity

    with TestClient(app) as client:
        patch_response = client.patch("/api/v1/auth/me", json={"display_name": "My Custom Name"})
        assert patch_response.status_code == 200
        assert patch_response.json()["profile"]["display_name"] == "My Custom Name"

        for _ in range(2):
            me_response = client.get("/api/v1/auth/me")
            assert me_response.status_code == 200
            assert me_response.json()["profile"]["display_name"] == "My Custom Name"
            assert me_response.json()["profile"]["id"] == str(profile_id)
            assert me_response.json()["roles"] == []
