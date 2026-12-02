import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint, Index, Numeric, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Season(Base):
    __tablename__ = "seasons"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    slug: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    year: Mapped[int] = mapped_column(nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    starts_on: Mapped[date | None] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        CheckConstraint("status IN ('DRAFT','AUCTION','ACTIVE','COMPLETED','ARCHIVED')", name="seasons_status_check"),
        CheckConstraint("year >= 2026", name="seasons_year_check"),
        CheckConstraint("starts_on IS NULL OR ends_on IS NULL OR ends_on >= starts_on", name="seasons_dates_check"),
    )


class Franchise(Base):
    __tablename__ = "franchises"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    slug: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    city: Mapped[str | None] = mapped_column(String(255))
    short_name: Mapped[str] = mapped_column(String(16), nullable=False, unique=True)
    logo_url: Mapped[str | None] = mapped_column(String(2048))
    brand_color: Mapped[str | None] = mapped_column(String(16))
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        CheckConstraint("btrim(name) <> ''", name="franchises_name_check"),
    )


class SeasonTeamParticipation(Base):
    __tablename__ = "season_team_participations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    season_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("seasons.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False)
    franchise_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("franchises.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(255))
    opening_purse: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    remaining_purse: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    maximum_squad_size: Mapped[int] = mapped_column(nullable=False)
    overseas_limit: Mapped[int] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        UniqueConstraint("season_id", "franchise_id", name="stp_season_franchise_unique"),
        UniqueConstraint("id", "season_id", name="stp_season_key"),
        CheckConstraint("opening_purse >= 0 AND remaining_purse >= 0", name="stp_purse_check"),
        CheckConstraint("maximum_squad_size BETWEEN 1 AND 30", name="stp_max_squad_check"),
        CheckConstraint("overseas_limit BETWEEN 0 AND 12", name="stp_overseas_check"),
    )


class ProfileTeamAssignment(Base):
    __tablename__ = "profile_team_assignments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("profiles.id", onupdate="CASCADE", ondelete="CASCADE"), nullable=False)
    season_team_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    season_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    is_primary: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=text("false"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("profiles.id", onupdate="CASCADE", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["season_team_id", "season_id"],
            ["season_team_participations.id", "season_team_participations.season_id"],
            onupdate="CASCADE",
            ondelete="RESTRICT",
            name="pta_team_season_fk",
        ),
        CheckConstraint("ends_at IS NULL OR ends_at >= starts_at", name="pta_dates_check"),
        Index(
            "uq_active_profile_team",
            "profile_id",
            "season_team_id",
            unique=True,
            postgresql_where=text("ends_at IS NULL"),
        ),
        Index(
            "uq_primary_owner_team",
            "season_team_id",
            unique=True,
            postgresql_where=text("is_primary = true AND ends_at IS NULL"),
        ),
        Index("idx_pta_profile_season", "profile_id", "season_id"),
    )
