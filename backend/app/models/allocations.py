import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, Numeric, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SeasonCandidateAllocation(Base):
    __tablename__ = "season_candidate_allocations"

    season_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    candidate_registration_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    season_team_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    allocation_type: Mapped[str] = mapped_column(String(32), nullable=False, server_default=text("'UNALLOCATED'"))
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["candidate_registration_id", "season_id"],
            ["season_candidate_registrations.id", "season_candidate_registrations.season_id"],
            onupdate="CASCADE",
            ondelete="RESTRICT",
            name="sca_candidate_season_fk",
        ),
        ForeignKeyConstraint(
            ["season_team_id", "season_id"],
            ["season_team_participations.id", "season_team_participations.season_id"],
            onupdate="CASCADE",
            ondelete="RESTRICT",
            name="sca_team_season_fk",
        ),
        ForeignKeyConstraint(
            ["transaction_id", "season_id"],
            ["auction_transactions.id", "auction_transactions.season_id"],
            onupdate="CASCADE",
            ondelete="RESTRICT",
            name="sca_transaction_season_fk",
        ),
        CheckConstraint(
            "((allocation_type IN ('AUCTION_PURCHASE','MANUAL_GIFT','MANUAL_ASSIGNMENT','TRANSFER','REJOIN') AND season_team_id IS NOT NULL) OR (allocation_type = 'UNALLOCATED' AND season_team_id IS NULL))",
            name="sca_state_check",
        ),
    )


class SeasonSquadMembership(Base):
    __tablename__ = "season_squad_memberships"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    season_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    season_team_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    candidate_registration_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default=text("'ACTIVE'"))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    release_reason: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["season_team_id", "season_id"],
            ["season_team_participations.id", "season_team_participations.season_id"],
            onupdate="CASCADE",
            ondelete="RESTRICT",
            name="ssm_team_season_fk",
        ),
        ForeignKeyConstraint(
            ["candidate_registration_id", "season_id"],
            ["season_candidate_registrations.id", "season_candidate_registrations.season_id"],
            onupdate="CASCADE",
            ondelete="RESTRICT",
            name="ssm_candidate_season_fk",
        ),
        ForeignKeyConstraint(
            ["transaction_id", "season_id"],
            ["auction_transactions.id", "auction_transactions.season_id"],
            onupdate="CASCADE",
            ondelete="RESTRICT",
            name="ssm_transaction_season_fk",
        ),
        CheckConstraint("status IN ('ACTIVE','RELEASED','SUSPENDED')", name="ssm_status_check"),
        CheckConstraint("released_at IS NULL OR released_at >= joined_at", name="ssm_join_release_check"),
        Index(
            "uq_active_candidate_squad",
            "candidate_registration_id",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
        Index(
            "uq_active_team_candidate_squad",
            "season_team_id",
            "candidate_registration_id",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
        Index("idx_ssm_season_candidate", "season_id", "candidate_registration_id"),
    )


class PurseTransaction(Base):
    __tablename__ = "purse_transactions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    season_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("seasons.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False)
    season_team_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    auction_transaction_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    transaction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    amount_delta: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255))
    actor_profile_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("profiles.id", onupdate="CASCADE", ondelete="SET NULL"))
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["season_team_id", "season_id"],
            ["season_team_participations.id", "season_team_participations.season_id"],
            onupdate="CASCADE",
            ondelete="RESTRICT",
            name="purse_team_season_fk",
        ),
        ForeignKeyConstraint(
            ["auction_transaction_id", "season_id"],
            ["auction_transactions.id", "auction_transactions.season_id"],
            onupdate="CASCADE",
            ondelete="RESTRICT",
            name="purse_auction_transaction_season_fk",
        ),
        UniqueConstraint("id", "season_id", name="purse_season_key"),
        UniqueConstraint("season_id", "idempotency_key", name="purse_idempotency_unique"),
        CheckConstraint("transaction_type IN ('PURCHASE','REFUND','TRANSFER_IN','TRANSFER_OUT','MANUAL_ADJUSTMENT')", name="purse_transaction_type_check"),
        CheckConstraint("amount_delta <> 0", name="purse_delta_not_zero_check"),
        Index("idx_purse_team_created", "season_team_id", "created_at"),
    )
