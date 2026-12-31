"""Persist provider fundamentals for known NEPSE securities."""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ingestion.providers.base import MarketDataProvider
from app.ingestion.schemas.market_data import ProviderFundamentalRecord
from app.models.fundamentals import FundamentalObservation
from app.models.master import Security


@dataclass(frozen=True)
class FundamentalIngestionError:
    message: str
    fiscal_period: str | None = None
    metric_name: str | None = None
    provider_symbol: str | None = None


@dataclass
class FundamentalIngestionResult:
    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    skipped: int = 0
    failed: int = 0
    errors: list[FundamentalIngestionError] = field(default_factory=list)


class FundamentalDataIngestionService:
    """Fetch, map, and persist provider-labeled fundamental observations."""

    def __init__(self, session: Session):
        self.session = session

    async def ingest_fundamentals(
        self, provider: MarketDataProvider, symbol: str
    ) -> FundamentalIngestionResult:
        requested_symbol = symbol.strip().upper() if symbol else ""
        if not requested_symbol:
            raise ValueError("symbol must not be empty")
        try:
            records = await provider.fetch_fundamentals(requested_symbol)
        except Exception as exc:
            return FundamentalIngestionResult(
                failed=1,
                errors=[FundamentalIngestionError(f"Provider fetch failed: {exc}", provider_symbol=requested_symbol)],
            )
        return self.ingest_records(provider, requested_symbol, records)

    def ingest_records(
        self,
        provider: MarketDataProvider,
        symbol: str,
        records: Sequence[ProviderFundamentalRecord],
    ) -> FundamentalIngestionResult:
        if not symbol or not symbol.strip():
            raise ValueError("symbol must not be empty")
        requested_symbol = symbol.strip().upper()
        result = FundamentalIngestionResult(fetched=len(records))
        security = self._resolve_security(requested_symbol)
        if security is None:
            result.failed = len(records) or 1
            result.errors.append(FundamentalIngestionError(
                f"No unique NEPSE security found for {requested_symbol}",
                provider_symbol=requested_symbol,
            ))
            return result

        records_by_key: dict[tuple[str, str], ProviderFundamentalRecord] = {}
        for record in records:
            record_symbol = record.symbol.strip().upper()
            if record_symbol != requested_symbol:
                result.failed += 1
                result.errors.append(FundamentalIngestionError(
                    f"Provider returned {record.symbol} while requesting {requested_symbol}",
                    fiscal_period=record.fiscal_period,
                    metric_name=record.metric_name,
                    provider_symbol=record.symbol,
                ))
                continue
            key = (record.fiscal_period, record.metric_name)
            if key in records_by_key:
                result.skipped += 1
            records_by_key[key] = record

        try:
            metadata = provider.metadata
        except Exception as exc:
            result.failed += len(records_by_key) or 1
            result.errors.append(FundamentalIngestionError(f"Provider metadata failed: {exc}"))
            return result

        try:
            for (period, metric), record in records_by_key.items():
                existing = self.session.scalar(select(FundamentalObservation).where(
                    FundamentalObservation.security_id == security.id,
                    FundamentalObservation.fiscal_period == period,
                    FundamentalObservation.metric_name == metric,
                    FundamentalObservation.provider_name == metadata.provider_name,
                ))
                values = {
                    "reported_date": record.reported_date,
                    "metric_value": record.metric_value,
                    "currency": record.currency,
                    "source_url": metadata.source_url,
                    "retrieved_at": metadata.retrieved_at,
                }
                if existing is None:
                    self.session.add(FundamentalObservation(
                        security_id=security.id,
                        fiscal_period=period,
                        metric_name=metric,
                        provider_name=metadata.provider_name,
                        **values,
                    ))
                    result.inserted += 1
                elif self._same_values(existing, {
                    "reported_date": values["reported_date"],
                    "metric_value": values["metric_value"],
                    "currency": values["currency"],
                }):
                    # Keep the latest retrieval provenance without counting an
                    # unchanged fundamental value as a correction.
                    for key in ("source_url", "retrieved_at"):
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
            result.errors.append(FundamentalIngestionError(f"Database transaction failed: {exc}"))
            result.inserted = 0
            result.updated = 0
        return result

    def _resolve_security(self, symbol: str) -> Security | None:
        matches = self.session.scalars(select(Security).where(
            Security.exchange == "NEPSE",
            func.upper(Security.symbol) == symbol,
        )).all()
        return matches[0] if len(matches) == 1 else None

    @staticmethod
    def _same_values(row: FundamentalObservation, values: dict[str, object]) -> bool:
        for key, value in values.items():
            current = getattr(row, key)
            if isinstance(current, datetime) and isinstance(value, datetime):
                current = FundamentalDataIngestionService._as_utc(current)
                value = FundamentalDataIngestionService._as_utc(value)
            if current != value:
                return False
        return True

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

