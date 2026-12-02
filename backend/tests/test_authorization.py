import uuid
from dataclasses import dataclass

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.auth import AuthenticatedUser, get_authenticated_user
from app.core.authorization import (
    require_admin,
    require_owner,
    require_owner_team,
    require_player,
    require_viewer,
)
from app.core.database import get_db


class QuerySequence:
    def __init__(self, results):
        self.results = list(results)

    def join(self, *args, **kwargs):
        return self

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        if not self.results:
            return None
        return self.results.pop(0)


class FakeDb:
    def __init__(self, results):
        self.query_sequence = QuerySequence(results)

    def query(self, *args):
        return self.query_sequence


def identity() -> AuthenticatedUser:
    return AuthenticatedUser(user_id=uuid.uuid4(), email="test@example.com", claims={})


def test_admin_authorization() -> None:
    dependency = require_admin()
    assert dependency(identity(), FakeDb([object()])).user_id


def test_admin_authorization_rejected_without_role() -> None:
    dependency = require_admin()
    with pytest.raises(HTTPException) as exc:
        dependency(identity(), FakeDb([None]))
    assert exc.value.status_code == 403


def test_owner_authorization() -> None:
    season_id = uuid.uuid4()
    dependency = require_owner()
    assert dependency(season_id, identity(), FakeDb([object(), object()])).user_id


def test_owner_cross_season_authorization_rejected() -> None:
    dependency = require_owner()
    with pytest.raises(HTTPException) as exc:
        dependency(uuid.uuid4(), identity(), FakeDb([object(), None]))
    assert exc.value.status_code == 403


def test_player_authorization() -> None:
    dependency = require_player()
    assert dependency(uuid.uuid4(), identity(), FakeDb([object()])).user_id


def test_player_cross_season_authorization_rejected() -> None:
    dependency = require_player()
    with pytest.raises(HTTPException) as exc:
        dependency(uuid.uuid4(), identity(), FakeDb([None]))
    assert exc.value.status_code == 403


def test_viewer_authorization() -> None:
    dependency = require_viewer()
    assert dependency(identity(), FakeDb([object()])).user_id


def test_viewer_authorization_rejected_without_role() -> None:
    dependency = require_viewer()
    with pytest.raises(HTTPException) as exc:
        dependency(identity(), FakeDb([None]))
    assert exc.value.status_code == 403


@dataclass
class AuthorizationFixture:
    engine: object
    admin_id: uuid.UUID
    viewer_id: uuid.UUID
    owner_a_id: uuid.UUID
    owner_b_id: uuid.UUID
    player_id: uuid.UUID
    ended_owner_id: uuid.UUID
    season_1_id: uuid.UUID
    season_2_id: uuid.UUID
    team_a1_id: uuid.UUID
    team_a2_id: uuid.UUID
    team_b1_id: uuid.UUID
    team_a_ended_id: uuid.UUID
    team_s2_id: uuid.UUID


def _build_authorization_fixture() -> AuthorizationFixture:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as conn:
        for ddl in (
            "CREATE TABLE profiles (id TEXT PRIMARY KEY, display_name TEXT, avatar_url TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)",
            "CREATE TABLE roles (id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, scope TEXT NOT NULL, description TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)",
            "CREATE TABLE seasons (id TEXT PRIMARY KEY, name TEXT, slug TEXT, year INTEGER, status TEXT, starts_on TEXT, ends_on TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)",
            "CREATE TABLE franchises (id TEXT PRIMARY KEY, name TEXT, slug TEXT, city TEXT, short_name TEXT, logo_url TEXT, brand_color TEXT, is_active INTEGER DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)",
            "CREATE TABLE season_team_participations (id TEXT PRIMARY KEY, season_id TEXT NOT NULL, franchise_id TEXT NOT NULL, display_name TEXT, opening_purse NUMERIC, remaining_purse NUMERIC, maximum_squad_size INTEGER, overseas_limit INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)",
            "CREATE TABLE profile_roles (id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, role_id TEXT NOT NULL, season_id TEXT, starts_at TEXT DEFAULT CURRENT_TIMESTAMP, ends_at TEXT, assigned_by TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)",
            "CREATE TABLE profile_team_assignments (id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, season_team_id TEXT NOT NULL, season_id TEXT NOT NULL, is_primary INTEGER DEFAULT 0, starts_at TEXT DEFAULT CURRENT_TIMESTAMP, ends_at TEXT, assigned_by TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)",
        ):
            conn.execute(text(ddl))

        fixture = AuthorizationFixture(
            engine=engine,
            admin_id=uuid.uuid4(),
            viewer_id=uuid.uuid4(),
            owner_a_id=uuid.uuid4(),
            owner_b_id=uuid.uuid4(),
            player_id=uuid.uuid4(),
            ended_owner_id=uuid.uuid4(),
            season_1_id=uuid.uuid4(),
            season_2_id=uuid.uuid4(),
            team_a1_id=uuid.uuid4(),
            team_a2_id=uuid.uuid4(),
            team_b1_id=uuid.uuid4(),
            team_a_ended_id=uuid.uuid4(),
            team_s2_id=uuid.uuid4(),
        )

        role_ids = {
            "admin": uuid.uuid4(),
            "viewer": uuid.uuid4(),
            "owner": uuid.uuid4(),
            "player": uuid.uuid4(),
        }
        for role_name, scope in (("admin", "GLOBAL"), ("viewer", "GLOBAL"), ("owner", "SEASON"), ("player", "SEASON")):
            conn.execute(
                text("INSERT INTO roles (id, name, scope) VALUES (:id, :name, :scope)"),
                {"id": role_ids[role_name].hex, "name": role_name, "scope": scope},
            )

        for uid, name in (
            (fixture.admin_id, "Admin"),
            (fixture.viewer_id, "Viewer"),
            (fixture.owner_a_id, "Owner A"),
            (fixture.owner_b_id, "Owner B"),
            (fixture.player_id, "Player"),
            (fixture.ended_owner_id, "Ended Owner"),
        ):
            conn.execute(
                text("INSERT INTO profiles (id, display_name) VALUES (:id, :name)"),
                {"id": uid.hex, "name": name},
            )

        for sid, year in ((fixture.season_1_id, 2026), (fixture.season_2_id, 2027)):
            conn.execute(
                text("INSERT INTO seasons (id, name, slug, year, status) VALUES (:id, :name, :slug, :year, 'ACTIVE')"),
                {"id": sid.hex, "name": f"Season {year}", "slug": f"s-{year}", "year": year},
            )

        franchise_id = uuid.uuid4()
        conn.execute(
            text("INSERT INTO franchises (id, name, slug, short_name) VALUES (:id, 'Test Franchise', 'tf', 'TF')"),
            {"id": franchise_id.hex},
        )

        for tid, sid in (
            (fixture.team_a1_id, fixture.season_1_id),
            (fixture.team_a2_id, fixture.season_1_id),
            (fixture.team_b1_id, fixture.season_1_id),
            (fixture.team_a_ended_id, fixture.season_1_id),
            (fixture.team_s2_id, fixture.season_2_id),
        ):
            conn.execute(
                text(
                    "INSERT INTO season_team_participations "
                    "(id, season_id, franchise_id, opening_purse, remaining_purse, maximum_squad_size, overseas_limit) "
                    "VALUES (:id, :sid, :fid, 1000, 1000, 25, 8)"
                ),
                {"id": tid.hex, "sid": sid.hex, "fid": franchise_id.hex},
            )

        role_rows = [
            (fixture.admin_id, role_ids["admin"], None, None),
            (fixture.viewer_id, role_ids["viewer"], None, None),
            (fixture.owner_a_id, role_ids["owner"], fixture.season_1_id, None),
            (fixture.owner_b_id, role_ids["owner"], fixture.season_1_id, None),
            (fixture.player_id, role_ids["player"], fixture.season_1_id, None),
            (fixture.ended_owner_id, role_ids["owner"], fixture.season_1_id, "2026-01-01T00:00:00Z"),
        ]
        for pid, rid, sid, ends_at in role_rows:
            conn.execute(
                text(
                    "INSERT INTO profile_roles (id, profile_id, role_id, season_id, ends_at) "
                    "VALUES (:id, :pid, :rid, :sid, :ends_at)"
                ),
                {
                    "id": uuid.uuid4().hex,
                    "pid": pid.hex,
                    "rid": rid.hex,
                    "sid": sid.hex if sid else None,
                    "ends_at": ends_at,
                },
            )

        team_rows = [
            (fixture.owner_a_id, fixture.team_a1_id, fixture.season_1_id, True, None),
            (fixture.owner_a_id, fixture.team_a2_id, fixture.season_1_id, False, None),
            (fixture.owner_a_id, fixture.team_a_ended_id, fixture.season_1_id, False, "2026-01-01T00:00:00Z"),
            (fixture.owner_b_id, fixture.team_b1_id, fixture.season_1_id, True, None),
            (fixture.ended_owner_id, fixture.team_a1_id, fixture.season_1_id, False, None),
        ]
        for pid, tid, sid, is_primary, ends_at in team_rows:
            conn.execute(
                text(
                    "INSERT INTO profile_team_assignments "
                    "(id, profile_id, season_team_id, season_id, is_primary, ends_at) "
                    "VALUES (:id, :pid, :tid, :sid, :is_primary, :ends_at)"
                ),
                {
                    "id": uuid.uuid4().hex,
                    "pid": pid.hex,
                    "tid": tid.hex,
                    "sid": sid.hex,
                    "is_primary": 1 if is_primary else 0,
                    "ends_at": ends_at,
                },
            )

    return fixture


def _build_protected_test_app(fixture: AuthorizationFixture, current_user_id: list[uuid.UUID | None]) -> FastAPI:
    test_app = FastAPI()

    def override_db():
        with Session(fixture.engine) as session:
            yield session

    def override_user():
        uid = current_user_id[0]
        if uid is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        return AuthenticatedUser(user_id=uid, email="test@example.com", claims={})

    test_app.dependency_overrides[get_db] = override_db
    test_app.dependency_overrides[get_authenticated_user] = override_user

    @test_app.get("/protected/viewer-read")
    def viewer_read(_: AuthenticatedUser = Depends(require_viewer())) -> dict[str, str]:
        return {"status": "ok"}

    @test_app.post("/protected/admin-write")
    def admin_write(_: AuthenticatedUser = Depends(require_admin())) -> dict[str, str]:
        return {"status": "written"}

    @test_app.patch("/protected/seasons/{season_id}/owner-write")
    def owner_season_write(_: AuthenticatedUser = Depends(require_owner())) -> dict[str, str]:
        return {"status": "written"}

    @test_app.post("/protected/seasons/{season_id}/teams/{season_team_id}/owner-write")
    def owner_team_write(_: AuthenticatedUser = Depends(require_owner_team())) -> dict[str, str]:
        return {"status": "written"}

    @test_app.delete("/protected/teams/{season_team_id}/owner-write")
    def owner_team_only_write(_: AuthenticatedUser = Depends(require_owner_team())) -> dict[str, str]:
        return {"status": "written"}

    @test_app.post("/protected/seasons/{season_id}/player-write")
    def player_write(_: AuthenticatedUser = Depends(require_player())) -> dict[str, str]:
        return {"status": "written"}

    return test_app


def test_owner_team_authorization_multi_team_and_cross_team_rejection() -> None:
    fixture = _build_authorization_fixture()
    current_user_id: list[uuid.UUID | None] = [fixture.owner_a_id]
    test_app = _build_protected_test_app(fixture, current_user_id)

    with TestClient(test_app) as client:
        # Owner A is assigned to both team_a1 and team_a2 in season_1
        assert client.post(
            f"/protected/seasons/{fixture.season_1_id}/teams/{fixture.team_a1_id}/owner-write"
        ).status_code == 200
        assert client.post(
            f"/protected/seasons/{fixture.season_1_id}/teams/{fixture.team_a2_id}/owner-write"
        ).status_code == 200
        assert client.delete(
            f"/protected/teams/{fixture.team_a2_id}/owner-write"
        ).status_code == 200

        # Owner A is rejected for Owner B's team within the SAME season
        assert client.post(
            f"/protected/seasons/{fixture.season_1_id}/teams/{fixture.team_b1_id}/owner-write"
        ).status_code == 403
        assert client.delete(
            f"/protected/teams/{fixture.team_b1_id}/owner-write"
        ).status_code == 403

        # Owner A is rejected for an ended team assignment
        assert client.post(
            f"/protected/seasons/{fixture.season_1_id}/teams/{fixture.team_a_ended_id}/owner-write"
        ).status_code == 403

        # Owner A is rejected for cross-season mismatch even with their own team_a1
        assert client.post(
            f"/protected/seasons/{fixture.season_2_id}/teams/{fixture.team_a1_id}/owner-write"
        ).status_code == 403

        # Ended owner role is rejected even with active team assignment
        current_user_id[0] = fixture.ended_owner_id
        assert client.post(
            f"/protected/seasons/{fixture.season_1_id}/teams/{fixture.team_a1_id}/owner-write"
        ).status_code == 403


def test_viewer_write_rejection_enforced_in_fastapi() -> None:
    fixture = _build_authorization_fixture()
    current_user_id: list[uuid.UUID | None] = [fixture.viewer_id]
    test_app = _build_protected_test_app(fixture, current_user_id)

    with TestClient(test_app) as client:
        # Viewer can read viewer-scoped endpoint
        assert client.get("/protected/viewer-read").status_code == 200

        # Viewer is rejected (403) on all protected write operations
        assert client.post("/protected/admin-write").status_code == 403
        assert client.patch(f"/protected/seasons/{fixture.season_1_id}/owner-write").status_code == 403
        assert client.post(
            f"/protected/seasons/{fixture.season_1_id}/teams/{fixture.team_a1_id}/owner-write"
        ).status_code == 403
        assert client.delete(f"/protected/teams/{fixture.team_a1_id}/owner-write").status_code == 403
        assert client.post(f"/protected/seasons/{fixture.season_1_id}/player-write").status_code == 403

        # Unauthenticated requests are rejected (401)
        current_user_id[0] = None
        assert client.post("/protected/admin-write").status_code == 401
        assert client.post(
            f"/protected/seasons/{fixture.season_1_id}/teams/{fixture.team_a1_id}/owner-write"
        ).status_code == 401

        # Authorized admin and player succeed on their respective protected endpoints
        current_user_id[0] = fixture.admin_id
        assert client.post("/protected/admin-write").status_code == 200
        assert client.post(
            f"/protected/seasons/{fixture.season_1_id}/teams/{fixture.team_a1_id}/owner-write"
        ).status_code == 403

        current_user_id[0] = fixture.player_id
        assert client.post(f"/protected/seasons/{fixture.season_1_id}/player-write").status_code == 200
        assert client.post("/protected/admin-write").status_code == 403
