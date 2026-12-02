import pathlib

import app.models  # noqa: F401
from app.core.database import Base


def test_mvp_metadata_contains_nineteen_tables() -> None:
    assert len(Base.metadata.tables) == 19


def test_mvp_model_names_are_registered() -> None:
    expected = {
        "profiles",
        "roles",
        "profile_roles",
        "seasons",
        "franchises",
        "season_team_participations",
        "profile_team_assignments",
        "candidates",
        "candidate_categories",
        "season_candidate_registrations",
        "auctions",
        "auction_lots",
        "auction_bids",
        "auction_transactions",
        "season_candidate_allocations",
        "season_squad_memberships",
        "purse_transactions",
        "fixtures",
        "matches",
    }
    assert set(Base.metadata.tables) == expected


def test_season_team_has_composite_supporting_key() -> None:
    table = Base.metadata.tables["season_team_participations"]
    unique_names = {constraint.name for constraint in table.constraints if hasattr(constraint, "name")}
    assert "stp_season_key" in unique_names


def test_candidate_has_season_unique_registration() -> None:
    table = Base.metadata.tables["season_candidate_registrations"]
    names = {constraint.name for constraint in table.constraints if hasattr(constraint, "name")}
    assert "scr_season_candidate_unique" in names
    assert "scr_season_key" in names


def test_active_squad_indexes_exist() -> None:
    table = Base.metadata.tables["season_squad_memberships"]
    index_names = {index.name for index in table.indexes}
    assert "uq_active_candidate_squad" in index_names
    assert "uq_active_team_candidate_squad" in index_names


def test_candidate_allocation_primary_key_is_season_scoped() -> None:
    table = Base.metadata.tables["season_candidate_allocations"]
    assert table.primary_key is not None
    assert [column.name for column in table.primary_key.columns] == [
        "season_id",
        "candidate_registration_id",
    ]


def test_purse_constraints_exist() -> None:
    team_table = Base.metadata.tables["season_team_participations"]
    purse_table = Base.metadata.tables["purse_transactions"]

    team_names = {constraint.name for constraint in team_table.constraints if hasattr(constraint, "name")}
    purse_names = {constraint.name for constraint in purse_table.constraints if hasattr(constraint, "name")}

    assert "stp_purse_check" in team_names
    assert "purse_delta_not_zero_check" in purse_names
    assert "purse_idempotency_unique" in purse_names


def test_generated_uuid_primary_keys_have_postgresql_defaults() -> None:
    for table_name in (
        "roles",
        "profile_roles",
        "seasons",
        "franchises",
        "season_team_participations",
        "profile_team_assignments",
        "candidate_categories",
        "candidates",
        "season_candidate_registrations",
        "auctions",
        "auction_lots",
        "auction_bids",
        "auction_transactions",
        "season_squad_memberships",
        "purse_transactions",
        "fixtures",
        "matches",
    ):
        table = Base.metadata.tables[table_name]
        assert table.c.id.server_default is not None


def test_auction_and_match_season_foreign_keys_exist() -> None:
    auction_lot = Base.metadata.tables["auction_lots"]
    match = Base.metadata.tables["matches"]

    auction_lot_targets = {
        tuple(column.name for column in foreign_key.constraint.columns)
        for foreign_key in auction_lot.foreign_keys
    }
    winner_target = next(
        foreign_key
        for foreign_key in match.foreign_keys
        if foreign_key.parent.name == "winner_team_id"
    )

    assert ("auction_id", "season_id") in auction_lot_targets
    assert winner_target.column.table.name == "season_team_participations"


def test_initial_migration_contains_upgrade_and_downgrade() -> None:
    migration_path = pathlib.Path(__file__).parents[1] / "alembic" / "versions" / "7a233bde3798_create_mvp_schema.py"
    source = migration_path.read_text()

    assert "def upgrade() -> None:" in source
    assert "def downgrade() -> None:" in source
    assert "Base.metadata.create_all" in source
    assert "Base.metadata.drop_all" in source
    assert "purse_transactions" in source
