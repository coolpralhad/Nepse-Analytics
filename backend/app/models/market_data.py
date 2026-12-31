
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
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


class DailyOHLCV(Base):
    __tablename__ = "daily_ohlcv"

    __table_args__ = (
        UniqueConstraint(
            "security_id",
            "trading_date",
            name="uq_daily_ohlcv_security_date",
        ),
        CheckConstraint(
            "open_price > 0 AND high_price > 0 "
            "AND low_price > 0 AND close_price > 0",
            name="ck_daily_ohlcv_positive_prices",
        ),
        CheckConstraint(
            "high_price >= open_price "
            "AND high_price >= close_price "
            "AND high_price >= low_price",
            name="ck_daily_ohlcv_high_valid",
        ),
        CheckConstraint(
            "low_price <= open_price "
            "AND low_price <= close_price",
            name="ck_daily_ohlcv_low_valid",
        ),
        CheckConstraint(
            "volume >= 0",
            name="ck_daily_ohlcv_volume_nonnegative",
        ),
        CheckConstraint(
            "turnover IS NULL OR turnover >= 0",
            name="ck_daily_ohlcv_turnover_nonnegative",
        ),
        Index(
            "ix_daily_ohlcv_trading_date",
            "trading_date",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    security_id: Mapped[int] = mapped_column(
        ForeignKey("securities.id", ondelete="RESTRICT"),
        nullable=False,
    )

    trading_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    open_price: Mapped[Decimal] = mapped_column(
        Numeric(18, 4),
        nullable=False,
    )

    high_price: Mapped[Decimal] = mapped_column(
        Numeric(18, 4),
        nullable=False,
    )

    low_price: Mapped[Decimal] = mapped_column(
        Numeric(18, 4),
        nullable=False,
    )

    close_price: Mapped[Decimal] = mapped_column(
        Numeric(18, 4),
        nullable=False,
    )

    volume: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    turnover: Mapped[Decimal | None] = mapped_column(
        Numeric(24, 4),
        nullable=True,
    )

    provider_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    source_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    retrieved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
