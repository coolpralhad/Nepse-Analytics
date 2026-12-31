
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Sector(Base):
    __tablename__ = "sectors"

    __table_args__ = (
        UniqueConstraint("name", name="uq_sectors_name"),
        UniqueConstraint("code", name="uq_sectors_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    companies: Mapped[list["Company"]] = relationship(
        back_populates="sector"
    )


class Company(Base):
    __tablename__ = "companies"

    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'DELISTED')",
            name="ck_companies_status",
        ),
        Index("ix_companies_name", "name"),
        Index("ix_companies_sector_id", "sector_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    short_name: Mapped[str | None] = mapped_column(String(100))

    sector_id: Mapped[int | None] = mapped_column(
        ForeignKey("sectors.id", ondelete="SET NULL")
    )

    website: Mapped[str | None] = mapped_column(String(255))
    listed_date: Mapped[date | None] = mapped_column(Date)

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="ACTIVE",
        server_default="ACTIVE"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    sector: Mapped["Sector | None"] = relationship(
        back_populates="companies"
    )

    securities: Mapped[list["Security"]] = relationship(
        back_populates="company"
    )


class Security(Base):
    __tablename__ = "securities"

    __table_args__ = (
        UniqueConstraint(
            "exchange",
            "symbol",
            name="uq_securities_exchange_symbol",
        ),
        UniqueConstraint("isin", name="uq_securities_isin"),
        CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'DELISTED')",
            name="ck_securities_status",
        ),
        CheckConstraint(
            "security_type IN ('EQUITY', 'PREFERENCE_SHARE', 'DEBENTURE', 'MUTUAL_FUND', 'OTHER')",
            name="ck_securities_type",
        ),
        Index("ix_securities_company_id", "company_id"),
        Index("ix_securities_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="RESTRICT"),
        nullable=False,
    )

    symbol: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    exchange: Mapped[str] = mapped_column(
        String(20), nullable=False, default="NEPSE",
        server_default="NEPSE"
    )

    security_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="EQUITY",
        server_default="EQUITY"
    )

    isin: Mapped[str | None] = mapped_column(String(20))

    listed_date: Mapped[date | None] = mapped_column(Date)
    delisted_date: Mapped[date | None] = mapped_column(Date)

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="ACTIVE",
        server_default="ACTIVE"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    company: Mapped["Company"] = relationship(
        back_populates="securities"
    )
