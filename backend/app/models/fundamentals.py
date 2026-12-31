"""Provider-normalized fundamental observations."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FundamentalObservation(Base):
    """One provider's metric observation for a security and fiscal period.

    Fiscal-period and metric labels retain provider wording. Their conventions
    can be mapped to a shared taxonomy in a later analytics story.
    """

    __tablename__ = "fundamental_observations"
    __table_args__ = (
        UniqueConstraint(
            "security_id",
            "fiscal_period",
            "metric_name",
            "provider_name",
            name="uq_fundamental_provider_observation",
        ),
        CheckConstraint("length(trim(fiscal_period)) > 0", name="ck_fundamental_period_nonempty"),
        CheckConstraint("length(trim(metric_name)) > 0", name="ck_fundamental_metric_nonempty"),
        CheckConstraint("length(currency) = 3", name="ck_fundamental_currency_length"),
        Index("ix_fundamental_security_period", "security_id", "fiscal_period"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    security_id: Mapped[int] = mapped_column(
        ForeignKey("securities.id", ondelete="RESTRICT"), nullable=False
    )
    fiscal_period: Mapped[str] = mapped_column(String(30), nullable=False)
    reported_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False)
    metric_value: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="NPR", server_default="NPR")
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
