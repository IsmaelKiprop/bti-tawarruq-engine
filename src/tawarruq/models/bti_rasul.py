"""Records for the Buruuj Rasul financing and deposit workflows."""
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from tawarruq.database import Base


class BuruujRasulFacility(Base):
    __tablename__ = "buruuj_rasul_facilities"
    __table_args__ = (UniqueConstraint("institution_id", "request_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    institution_id: Mapped[str] = mapped_column(String(36), ForeignKey("institutions.id"), index=True)
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("customers.id"))
    request_id: Mapped[str] = mapped_column(String(128))
    product: Mapped[str] = mapped_column(String(16))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    profit_rate: Mapped[Decimal] = mapped_column(Numeric(12, 8))
    profit_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    tenor: Mapped[int]
    currency: Mapped[str] = mapped_column(String(8))
    casa_account: Mapped[str] = mapped_column(String(64))
    commodity: Mapped[str] = mapped_column(String(128))
    supplier: Mapped[str] = mapped_column(String(128))
    purchaser: Mapped[str] = mapped_column(String(128))
    product_code: Mapped[str] = mapped_column(String(30))
    delivery_mode: Mapped[str] = mapped_column(String(16))
    maturity_date: Mapped[date | None] = mapped_column(Date)
    sedania_fee_bps: Mapped[int] = mapped_column(Integer, default=0)
    buruuj_fee_bps: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="in_progress")
    evidence_json: Mapped[str] = mapped_column(Text, default="{}")
    as_sidq_ref: Mapped[str | None] = mapped_column(String(100), unique=True)
    as_sidq_result: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RasulPosting(Base):
    __tablename__ = "rasul_postings"
    __table_args__ = (UniqueConstraint("facility_id", "kind"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    facility_id: Mapped[str] = mapped_column(String(36), ForeignKey("buruuj_rasul_facilities.id"), index=True)
    institution_id: Mapped[str] = mapped_column(String(36), ForeignKey("institutions.id"), index=True)
    kind: Mapped[str] = mapped_column(String(32))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    external_reference: Mapped[str | None] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
