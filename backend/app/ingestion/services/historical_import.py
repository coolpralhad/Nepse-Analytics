"""Batch historical OHLCV imports through the ingestion service."""

from dataclasses import dataclass, field
from datetime import date
from typing import Iterable

from sqlalchemy.orm import Session

from app.ingestion.providers.base import MarketDataProvider
from app.ingestion.schemas.market_data import ProviderOHLCVRecord
from app.ingestion.services.market_data import (
    IngestionError,
    MarketDataIngestionResult,
    MarketDataIngestionService,
)


@dataclass
class HistoricalImportResult:
    """Per-symbol outcomes for one historical import request."""

    symbol_results: dict[str, MarketDataIngestionResult] = field(
        default_factory=dict
    )

    @property
    def fetched(self) -> int:
        return sum(result.fetched for result in self.symbol_results.values())

    @property
    def inserted(self) -> int:
        return sum(result.inserted for result in self.symbol_results.values())

    @property
    def updated(self) -> int:
        return sum(result.updated for result in self.symbol_results.values())

    @property
    def skipped(self) -> int:
        return sum(result.skipped for result in self.symbol_results.values())

    @property
    def failed(self) -> int:
        return sum(result.failed for result in self.symbol_results.values())

    @property
    def errors(self) -> list[IngestionError]:
        return [
            error
            for result in self.symbol_results.values()
            for error in result.errors
        ]


class HistoricalOHLCVImportService:
    """Import a date range for multiple symbols sequentially."""

    def __init__(self, session: Session):
        self.ingestion_service = MarketDataIngestionService(session)

    async def import_range(
        self,
        provider: MarketDataProvider,
        symbols: Iterable[str],
        start_date: date,
        end_date: date,
    ) -> HistoricalImportResult:
        if start_date > end_date:
            raise ValueError("start_date must be on or before end_date")

        normalized_symbols: list[str] = []
        seen: set[str] = set()
        for symbol in symbols:
            normalized = symbol.strip().upper()
            if not normalized:
                raise ValueError("symbols must not contain empty values")
            if normalized not in seen:
                seen.add(normalized)
                normalized_symbols.append(normalized)

        if not normalized_symbols:
            raise ValueError("at least one symbol is required")

        result = HistoricalImportResult()
        if provider.supports_bulk_daily_ohlcv:
            try:
                records = await provider.fetch_daily_ohlcv_bulk(
                    start_date, end_date
                )
            except Exception as exc:
                for symbol in normalized_symbols:
                    result.symbol_results[symbol] = MarketDataIngestionResult(
                        failed=1,
                        errors=[
                            IngestionError(
                                message=f"Bulk provider fetch failed: {exc}",
                                provider_symbol=symbol,
                            )
                        ],
                    )
                return result

            records_by_symbol: dict[str, list[ProviderOHLCVRecord]] = {}
            for record in records:
                records_by_symbol.setdefault(
                    record.symbol.strip().upper(), []
                ).append(record)
            unmatched_symbols = set(records_by_symbol) - set(normalized_symbols)
            for symbol in sorted(unmatched_symbols):
                unmatched_records = records_by_symbol[symbol]
                result.symbol_results[symbol] = MarketDataIngestionResult(
                    fetched=len(unmatched_records),
                    failed=len(unmatched_records),
                    errors=[
                        IngestionError(
                            message="Provider symbol has no local security-master record",
                            trading_date=record.trading_date,
                            provider_symbol=symbol,
                        )
                        for record in unmatched_records
                    ],
                )
            for symbol in normalized_symbols:
                symbol_records = records_by_symbol.get(symbol, [])
                if not symbol_records:
                    continue
                result.symbol_results[symbol] = (
                    await self.ingestion_service.ingest_records(
                        provider,
                        symbol,
                        start_date,
                        end_date,
                        symbol_records,
                    )
                )
            for provider_error in provider.last_errors:
                error_symbol = (
                    provider_error.provider_symbol or "__provider__"
                ).strip().upper()
                target = result.symbol_results.setdefault(
                    error_symbol, MarketDataIngestionResult()
                )
                target.failed += 1
                target.errors.append(
                    IngestionError(
                        message=provider_error.message,
                        trading_date=provider_error.trading_date,
                        provider_symbol=provider_error.provider_symbol,
                    )
                )
            return result

        for symbol in normalized_symbols:
            result.symbol_results[symbol] = (
                await self.ingestion_service.ingest_daily_ohlcv(
                    provider, symbol, start_date, end_date
                )
            )
        return result
