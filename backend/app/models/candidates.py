import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CandidateCategory(Base):
    __tablename__ = "candidate_categories"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))

    __table_args__ = (
        CheckConstraint(
            "code IN ('BATTER','BOWLER','ALL_ROUNDER','WICKETKEEPER')",
            name="candidate_categories_code_check",
        ),
    )


class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    initials: Mapped[str | None] = mapped_column(String(16))
    photo_url: Mapped[str | None] = mapped_column(String(2048))
    country: Mapped[str | None] = mapped_column(String(128))
    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidate_categories.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
    )
    political_party_metadata: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))

    __table_args__ = (
        CheckConstraint("btrim(full_name) <> ''", name="candidates_name_check"),
    )


class SeasonCandidateRegistration(Base):
    __tablename__ = "season_candidate_registrations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    season_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("seasons.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
    )
    ranking: Mapped[str] = mapped_column(String(1), nullable=False)
    base_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    overall_rating: Mapped[int | None] = mapped_column()
    batting_rating: Mapped[int | None] = mapped_column()
    bowling_rating: Mapped[int | None] = mapped_column()
    is_overseas_eligible: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=text("false"))
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="AVAILABLE", server_default=text("'AVAILABLE'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))

    __table_args__ = (
        UniqueConstraint("season_id", "candidate_id", name="scr_season_candidate_unique"),
        UniqueConstraint("id", "season_id", name="scr_season_key"),
        CheckConstraint("ranking IN ('A','B','C')", name="scr_ranking_check"),
        CheckConstraint("base_price >= 0", name="scr_base_price_check"),
        CheckConstraint("overall_rating IS NULL OR overall_rating BETWEEN 1 AND 99", name="scr_overall_rating_check"),
        CheckConstraint("batting_rating IS NULL OR batting_rating BETWEEN 1 AND 99", name="scr_batting_rating_check"),
        CheckConstraint("bowling_rating IS NULL OR bowling_rating BETWEEN 1 AND 99", name="scr_bowling_rating_check"),
        CheckConstraint(
            "status IN ('AVAILABLE','SOLD','UNSOLD','GIFTED','ASSIGNED','TRANSFERRED','RELEASED')",
            name="scr_status_check",
        ),
    )
