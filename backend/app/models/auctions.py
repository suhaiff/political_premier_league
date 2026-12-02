import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, Numeric, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Auction(Base):
    __tablename__ = "auctions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    season_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("seasons.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT", server_default=text("'DRAFT'"))
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    bid_deadline_seconds: Mapped[int | None]
    bid_increment: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("profiles.id", onupdate="CASCADE", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        UniqueConstraint("season_id", name="auctions_season_unique"),
        UniqueConstraint("id", "season_id", name="auctions_season_key"),
        CheckConstraint("status IN ('DRAFT','ACTIVE','PAUSED','COMPLETED','CANCELLED')", name="auctions_status_check"),
        CheckConstraint("bid_deadline_seconds IS NULL OR bid_deadline_seconds > 0", name="auctions_deadline_check"),
        CheckConstraint("bid_increment IS NULL OR bid_increment > 0", name="auctions_increment_check"),
    )


class AuctionLot(Base):
    __tablename__ = "auction_lots"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    auction_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    season_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    candidate_registration_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    lot_number: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING", server_default=text("'PENDING'"))
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    current_bid: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    highest_season_team_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    bid_version: Mapped[int] = mapped_column(nullable=False, default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["auction_id", "season_id"], ["auctions.id", "auctions.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="auction_lots_auction_season_fk"),
        ForeignKeyConstraint(["candidate_registration_id", "season_id"], ["season_candidate_registrations.id", "season_candidate_registrations.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="auction_lots_candidate_season_fk"),
        ForeignKeyConstraint(["highest_season_team_id", "season_id"], ["season_team_participations.id", "season_team_participations.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="auction_lots_team_season_fk"),
        UniqueConstraint("auction_id", "lot_number", name="auction_lots_auction_number_unique"),
        UniqueConstraint("candidate_registration_id", name="auction_lots_candidate_unique"),
        UniqueConstraint("id", "season_id", name="auction_lots_season_key"),
        UniqueConstraint("id", "auction_id", "season_id", name="auction_lots_full_season_key"),
        CheckConstraint("lot_number >= 1", name="auction_lots_number_check"),
        CheckConstraint("current_bid IS NULL OR current_bid >= 0", name="auction_lots_bid_check"),
        CheckConstraint("status IN ('PENDING','ACTIVE','SOLD','UNSOLD','CANCELLED')", name="auction_lots_status_check"),
        Index("idx_auction_lots_status", "auction_id", "status"),
    )


class AuctionBid(Base):
    __tablename__ = "auction_bids"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    auction_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    lot_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    season_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    season_team_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    bidder_profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("profiles.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(String(255))
    sequence_number: Mapped[int] = mapped_column(nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["lot_id", "auction_id", "season_id"], ["auction_lots.id", "auction_lots.auction_id", "auction_lots.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="auction_bids_lot_season_fk"),
        ForeignKeyConstraint(["season_team_id", "season_id"], ["season_team_participations.id", "season_team_participations.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="auction_bids_team_season_fk"),
        UniqueConstraint("lot_id", "sequence_number", name="auction_bids_lot_sequence_unique"),
        UniqueConstraint("auction_id", "idempotency_key", name="auction_bids_idempotency_unique"),
        UniqueConstraint("id", "season_id", name="auction_bids_season_key"),
        CheckConstraint("amount >= 0", name="auction_bids_amount_check"),
        CheckConstraint("status IN ('ACCEPTED','REJECTED')", name="auction_bids_status_check"),
        CheckConstraint("status = 'ACCEPTED' OR rejection_reason IS NOT NULL", name="auction_bids_rejection_check"),
        Index("idx_auction_bids_lot_created", "lot_id", "created_at"),
    )


class AuctionTransaction(Base):
    __tablename__ = "auction_transactions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    season_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("seasons.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False)
    candidate_registration_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    season_team_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    lot_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    bid_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    transaction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    allocation_status: Mapped[str] = mapped_column(String(16), nullable=False)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    actor_profile_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("profiles.id", onupdate="CASCADE", ondelete="SET NULL"))
    reason: Mapped[str | None] = mapped_column(String(255))
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    related_transaction_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reversed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("profiles.id", onupdate="CASCADE", ondelete="SET NULL"))

    __table_args__ = (
        ForeignKeyConstraint(["candidate_registration_id", "season_id"], ["season_candidate_registrations.id", "season_candidate_registrations.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="auction_transactions_candidate_season_fk"),
        ForeignKeyConstraint(["season_team_id", "season_id"], ["season_team_participations.id", "season_team_participations.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="auction_transactions_team_season_fk"),
        ForeignKeyConstraint(["lot_id", "season_id"], ["auction_lots.id", "auction_lots.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="auction_transactions_lot_season_fk"),
        ForeignKeyConstraint(["bid_id", "season_id"], ["auction_bids.id", "auction_bids.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="auction_transactions_bid_season_fk"),
        ForeignKeyConstraint(["related_transaction_id", "season_id"], ["auction_transactions.id", "auction_transactions.season_id"], onupdate="CASCADE", ondelete="RESTRICT", name="auction_transactions_related_season_fk"),
        UniqueConstraint("id", "season_id", name="auction_transactions_season_key"),
        UniqueConstraint("season_id", "idempotency_key", name="auction_transactions_idempotency_unique"),
        CheckConstraint("transaction_type IN ('AUCTION_PURCHASE','MANUAL_GIFT','MANUAL_ASSIGNMENT','UNSOLD','RELEASE','TRANSFER_OUT','TRANSFER_IN','REVERSAL','REJOIN')", name="auction_transactions_type_check"),
        CheckConstraint("allocation_status IN ('ACTIVE','UNALLOCATED','SUPERSEDED','REVERSED')", name="auction_transactions_status_check"),
        CheckConstraint("amount IS NULL OR amount >= 0", name="auction_transactions_amount_check"),
        CheckConstraint("(allocation_status = 'ACTIVE' AND season_team_id IS NOT NULL) OR (allocation_status IN ('UNALLOCATED','SUPERSEDED','REVERSED'))", name="auction_transactions_team_check"),
        Index("idx_auction_transactions_candidate", "season_id", "candidate_registration_id", "created_at"),
    )
