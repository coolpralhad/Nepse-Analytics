"""Market data ingestion orchestration."""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ingestion.providers.base import MarketDataProvider
from app.ingestion.schemas.market_data import ProviderOHLCVRecord
from app.models.market_data import DailyOHLCV
from app.models.master import Security


@dataclass(frozen=True)
class IngestionError:
    """A record or operation that could not be ingested."""

    message: str
    trading_date: date | None = None
    provider_symbol: str | None = None


@dataclass
class MarketDataIngestionResult:
    """Summary of one daily OHLCV ingestion operation."""

    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    skipped: int = 0
    failed: int = 0
    errors: list[IngestionError] = field(default_factory=list)


class MarketDataIngestionService:
    """Fetch, normalize, and persist daily OHLCV for a NEPSE security."""

    def __init__(self, session: Session):
        self.session = session

    async def ingest_daily_ohlcv(
        self,
        provider: MarketDataProvider,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> MarketDataIngestionResult:
        if not symbol or not symbol.strip():
            raise ValueError("symbol must not be empty")
        if start_date > end_date:
            raise ValueError("start_date must be on or before end_date")

        requested_symbol = symbol.strip().upper()
        try:
            records = await provider.fetch_daily_ohlcv(
                requested_symbol, start_date, end_date
            )
        except Exception as exc:
            return MarketDataIngestionResult(
                failed=1,
                errors=[IngestionError(message=f"Provider fetch failed: {exc}")],
            )

        return await self.ingest_records(
            provider, requested_symbol, start_date, end_date, records
        )

    async def ingest_records(
        self,
        provider: MarketDataProvider,
        symbol: str,
        start_date: date,
        end_date: date,
        records: Sequence[ProviderOHLCVRecord],
    ) -> MarketDataIngestionResult:
        """Validate and persist provider records already fetched for a symbol."""
        if not symbol or not symbol.strip():
            raise ValueError("symbol must not be empty")
        if start_date > end_date:
            raise ValueError("start_date must be on or before end_date")

        result = MarketDataIngestionResult(fetched=len(records))
        requested_symbol = symbol.strip().upper()
        security = self._resolve_security(requested_symbol)
        if security is None:
            result.failed = len(records) or 1
            result.errors.append(
                IngestionError(
                    message=f"No unique NEPSE security found for {requested_symbol}",
                    provider_symbol=requested_symbol,
                )
            )
            return result

        # Deduplicate within the response by trading date. The last provider
        # occurrence wins, making a provider correction deterministic.
        records_by_date: dict[date, ProviderOHLCVRecord] = {}
        for record in records:
            record_symbol = record.symbol.strip().upper()
            if record_symbol != requested_symbol:
                result.failed += 1
                result.errors.append(
                    IngestionError(
                        message=(
                            f"Provider returned {record.symbol} while "
                            f"requesting {requested_symbol}"
                        ),
                        trading_date=record.trading_date,
                        provider_symbol=record.symbol,
                    )
                )
                continue
            if not start_date <= record.trading_date <= end_date:
                result.failed += 1
                result.errors.append(
                    IngestionError(
                        message="Record trading_date is outside requested range",
                        trading_date=record.trading_date,
                        provider_symbol=record.symbol,
                    )
                )
                continue
            if record.trading_date in records_by_date:
                result.skipped += 1
            records_by_date[record.trading_date] = record

        try:
            metadata = provider.metadata
        except Exception as exc:
            result.failed += len(records_by_date) or 1
            result.errors.append(
                IngestionError(message=f"Provider metadata failed: {exc}")
            )
            return result
        try:
            for trading_date, record in records_by_date.items():
                existing = self.session.scalar(
                    select(DailyOHLCV).where(
                        DailyOHLCV.security_id == security.id,
                        DailyOHLCV.trading_date == trading_date,
                    )
                )
                values = {
                    "open_price": record.open_price,
                    "high_price": record.high_price,
                    "low_price": record.low_price,
                    "close_price": record.close_price,
                    "volume": record.volume,
                    "turnover": record.turnover,
                    "provider_name": metadata.provider_name,
                    "source_url": metadata.source_url,
                    "retrieved_at": metadata.retrieved_at,
                }
                if existing is None:
                    self.session.add(
                        DailyOHLCV(
                            security_id=security.id,
                            trading_date=trading_date,
                            **values,
                        )
                    )
                    result.inserted += 1
                elif self._same_values(existing, {
                    "open_price": values["open_price"],
                    "high_price": values["high_price"],
                    "low_price": values["low_price"],
                    "close_price": values["close_price"],
                    "volume": values["volume"],
                    "turnover": values["turnover"],
                }):
                    # The market observation is unchanged. Refresh only source
                    # provenance while reporting the observation as skipped.
                    for key in ("provider_name", "source_url", "retrieved_at"):
                        setattr(existing, key, values[key])
                    result.skipped += 1
                else:
                    for key, value in values.items():
                        setattr(existing, key, value)
                    result.updated += 1
            self.session.commit()
        except Exception as exc:
            self.session.rollback()
            result.failed += result.inserted + result.updated
            result.errors.append(
                IngestionError(message=f"Database transaction failed: {exc}")
            )
            result.inserted = 0
            result.updated = 0
        return result

    def _resolve_security(self, symbol: str) -> Security | None:
        matches: Sequence[Security] = self.session.scalars(
            select(Security).where(
                Security.exchange == "NEPSE",
                func.upper(Security.symbol) == symbol,
            )
        ).all()
        if len(matches) != 1:
            return None
        return matches[0]

    @staticmethod
    def _same_values(row: DailyOHLCV, values: dict[str, object]) -> bool:
        for key, value in values.items():
            existing = getattr(row, key)
            if isinstance(existing, datetime) and isinstance(value, datetime):
                existing = MarketDataIngestionService._as_utc(existing)
                value = MarketDataIngestionService._as_utc(value)
            if existing != value:
                return False
        return True

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        # SQLite drops timezone metadata for DateTime(timezone=True), while
        # PostgreSQL returns an aware datetime. Treat naive stored values as UTC.
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

