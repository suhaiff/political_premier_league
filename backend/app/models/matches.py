import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Fixture(Base):
    __tablename__ = "fixtures"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    season_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("seasons.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False)
    fixture_code: Mapped[str | None] = mapped_column(String(64))
    round_number: Mapped[int] = mapped_column(nullable=False)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    venue: Mapped[str | None] = mapped_column(String(255))
    home_team_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    away_team_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    scheduling_status: Mapped[str] = mapped_column(String(32), nullable=False, default="SCHEDULED", server_default=text("'SCHEDULED'"))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["home_team_id", "season_id"], ["season_team_participations.id", "season_team_participations.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="fixtures_home_team_season_fk"),
        ForeignKeyConstraint(["away_team_id", "season_id"], ["season_team_participations.id", "season_team_participations.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="fixtures_away_team_season_fk"),
        UniqueConstraint("season_id", "fixture_code", name="fixtures_code_unique"),
        UniqueConstraint("id", "season_id", name="fixtures_season_key"),
        CheckConstraint("round_number >= 1", name="fixtures_round_check"),
        CheckConstraint("home_team_id <> away_team_id", name="fixtures_different_teams_check"),
        CheckConstraint("scheduling_status IN ('SCHEDULED','RESCHEDULED','POSTPONED','CANCELLED','ARCHIVED')", name="fixtures_status_check"),
    )


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    fixture_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    season_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("seasons.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False)
    execution_status: Mapped[str] = mapped_column(String(32), nullable=False, default="NOT_STARTED", server_default=text("'NOT_STARTED'"))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    abandoned_reason: Mapped[str | None] = mapped_column(String(255))
    no_result_reason: Mapped[str | None] = mapped_column(String(255))
    winner_team_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    result_summary: Mapped[str | None] = mapped_column(String(255))
    correction_version: Mapped[int] = mapped_column(nullable=False, default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["fixture_id", "season_id"], ["fixtures.id", "fixtures.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="matches_fixture_season_fk"),
        ForeignKeyConstraint(["winner_team_id", "season_id"], ["season_team_participations.id", "season_team_participations.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="matches_winner_team_season_fk"),
        UniqueConstraint("fixture_id", name="matches_fixture_unique"),
        UniqueConstraint("id", "season_id", name="matches_season_key"),
        CheckConstraint("execution_status IN ('NOT_STARTED','TOSS','FIRST_INNINGS','INNINGS_BREAK','SECOND_INNINGS','SUPER_OVER','PAUSED','COMPLETED','ABANDONED','NO_RESULT')", name="matches_status_check"),
        CheckConstraint("correction_version >= 0", name="matches_correction_version_check"),
    )
