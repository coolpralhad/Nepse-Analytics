from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.db.base import Base
from app.ingestion.providers.base import MarketDataProvider
from app.ingestion.schemas.market_data import (
    ProviderCompanyRecord,
    ProviderMetadata,
    ProviderOHLCVRecord,
    ProviderRecordError,
)
from app.ingestion.services.market_data import MarketDataIngestionService
from app.ingestion.services.historical_import import HistoricalOHLCVImportService
from app.ingestion.services.company_master import CompanyMasterSyncService
from app.models.master import Company, Security
from app.models.market_data import DailyOHLCV


class MockProvider(MarketDataProvider):
    def __init__(self, records):
        self.records = records
        self.requests = []

    @property
    def metadata(self):
        return ProviderMetadata(
            provider_name="Mock Provider",
            source_url="https://example.invalid/market-data",
            retrieved_at=datetime(2026, 1, 31, 12, 0, tzinfo=timezone.utc),
        )

    async def fetch_company_master(self):
        return [
            ProviderCompanyRecord(
                provider_symbol="NABIL",
                company_name="Nabil Bank Limited",
            )
        ]

    async def fetch_daily_ohlcv(self, symbol, start_date, end_date):
        self.requests.append((symbol, start_date, end_date))
        return self.records


class BulkMockProvider(MockProvider):
    def __init__(self, records, errors=()):
        super().__init__(records)
        self.errors = list(errors)

    @property
    def supports_bulk_daily_ohlcv(self):
        return True

    @property
    def last_errors(self):
        return tuple(self.errors)

    async def fetch_daily_ohlcv_bulk(self, start_date, end_date):
        self.bulk_range = (start_date, end_date)
        return self.records


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        company = Company(name="Nabil Bank Limited")
        session.add(company)
        session.flush()
        session.add(Security(company_id=company.id, symbol="NABIL"))
        session.commit()
        yield session
    engine.dispose()


def ohlcv(
    day=date(2026, 1, 5),
    close="510",
    symbol="NABIL",
    high="520",
    volume=10000,
    turnover="5100000",
):
    return ProviderOHLCVRecord(
        symbol=symbol,
        trading_date=day,
        open_price=Decimal("500"),
        high_price=Decimal(high),
        low_price=Decimal("495"),
        close_price=Decimal(close),
        volume=volume,
        turnover=Decimal(turnover),
    )


@pytest.mark.parametrize(
    "record_values",
    [
        {"high": "490"},
        {"volume": -1},
        {"turnover": "-1"},
    ],
)
def test_invalid_ohlcv_values_are_rejected(record_values):
    with pytest.raises(ValidationError):
        ohlcv(**record_values)


@pytest.mark.asyncio
async def test_ingestion_inserts_and_normalizes_symbol(db_session):
    provider = MockProvider([ohlcv()])
    result = await MarketDataIngestionService(db_session).ingest_daily_ohlcv(
        provider, " nabil ", date(2026, 1, 1), date(2026, 1, 31)
    )

    row = db_session.query(DailyOHLCV).one()
    assert provider.requests == [
        ("NABIL", date(2026, 1, 1), date(2026, 1, 31))
    ]
    assert (result.fetched, result.inserted, result.updated, result.failed) == (
        1, 1, 0, 0
    )
    assert row.provider_name == "Mock Provider"
    assert row.source_url == "https://example.invalid/market-data"
    assert row.retrieved_at.replace(tzinfo=timezone.utc) == datetime(
        2026, 1, 31, 12, 0, tzinfo=timezone.utc
    )


@pytest.mark.asyncio
async def test_unknown_symbol_is_reported(db_session):
    provider = MockProvider([ohlcv(symbol="UNKNOWN")])
    result = await MarketDataIngestionService(db_session).ingest_daily_ohlcv(
        provider, "UNKNOWN", date(2026, 1, 1), date(2026, 1, 31)
    )

    assert result.inserted == 0
    assert result.failed == 1
    assert "No unique NEPSE security" in result.errors[0].message


@pytest.mark.asyncio
async def test_mismatched_symbol_and_out_of_range_records_are_rejected(db_session):
    provider = MockProvider(
        [
            ohlcv(symbol="OTHER"),
            ohlcv(day=date(2026, 2, 1)),
            ohlcv(),
        ]
    )
    result = await MarketDataIngestionService(db_session).ingest_daily_ohlcv(
        provider, "NABIL", date(2026, 1, 1), date(2026, 1, 31)
    )

    assert result.fetched == 3
    assert result.failed == 2
    assert result.inserted == 1
    assert len(result.errors) == 2


@pytest.mark.asyncio
async def test_duplicate_provider_dates_keep_last_record(db_session):
    provider = MockProvider([ohlcv(close="510"), ohlcv(close="515")])
    result = await MarketDataIngestionService(db_session).ingest_daily_ohlcv(
        provider, "NABIL", date(2026, 1, 1), date(2026, 1, 31)
    )

    row = db_session.query(DailyOHLCV).one()
    assert result.inserted == 1
    assert result.skipped == 1
    assert row.close_price == Decimal("515.0000")


@pytest.mark.asyncio
async def test_reingestion_skips_unchanged_and_updates_correction(db_session):
    service = MarketDataIngestionService(db_session)
    bounds = (date(2026, 1, 1), date(2026, 1, 31))

    first = await service.ingest_daily_ohlcv(
        MockProvider([ohlcv(close="510")]), "NABIL", *bounds
    )
    same = await service.ingest_daily_ohlcv(
        MockProvider([ohlcv(close="510")]), "NABIL", *bounds
    )
    corrected = await service.ingest_daily_ohlcv(
        MockProvider([ohlcv(close="512")]), "NABIL", *bounds
    )

    assert first.inserted == 1
    assert same.skipped == 1
    assert corrected.updated == 1
    assert db_session.query(DailyOHLCV).one().close_price == Decimal("512.0000")


@pytest.mark.asyncio
async def test_commit_failure_rolls_back_and_reports_failure(db_session):
    def fail_commit(session):
        raise RuntimeError("simulated database failure")

    event.listen(db_session, "before_commit", fail_commit)
    result = await MarketDataIngestionService(db_session).ingest_daily_ohlcv(
        MockProvider([ohlcv()]), "NABIL", date(2026, 1, 1), date(2026, 1, 31)
    )

    event.remove(db_session, "before_commit", fail_commit)
    assert result.inserted == 0
    assert result.failed == 1
    assert db_session.query(DailyOHLCV).count() == 0
    assert "simulated database failure" in result.errors[0].message


@pytest.mark.asyncio
async def test_historical_import_runs_symbols_and_aggregates_results(db_session):
    provider = MockProvider([ohlcv()])
    result = await HistoricalOHLCVImportService(db_session).import_range(
        provider,
        [" nabil ", "NABIL", "UNKNOWN"],
        date(2026, 1, 1),
        date(2026, 1, 31),
    )

    assert list(result.symbol_results) == ["NABIL", "UNKNOWN"]
    assert result.inserted == 1
    assert result.failed == 1
    assert len(result.errors) == 1
    assert [request[0] for request in provider.requests] == ["NABIL", "UNKNOWN"]


@pytest.mark.asyncio
async def test_historical_import_rejects_empty_symbol_list(db_session):
    with pytest.raises(ValueError, match="at least one symbol"):
        await HistoricalOHLCVImportService(db_session).import_range(
            MockProvider([]), [], date(2026, 1, 1), date(2026, 1, 31)
        )


@pytest.mark.asyncio
async def test_historical_import_uses_bulk_provider_path(db_session):
    provider = BulkMockProvider([ohlcv()])
    result = await HistoricalOHLCVImportService(db_session).import_range(
        provider,
        ["NABIL"],
        date(2026, 1, 1),
        date(2026, 1, 31),
    )

    assert provider.bulk_range == (date(2026, 1, 1), date(2026, 1, 31))
    assert provider.requests == []
    assert result.inserted == 1


@pytest.mark.asyncio
async def test_bulk_import_reports_provider_symbols_missing_from_master(db_session):
    provider = BulkMockProvider([ohlcv(), ohlcv(symbol="UNMAPPED")])
    result = await HistoricalOHLCVImportService(db_session).import_range(
        provider,
        ["NABIL"],
        date(2026, 1, 1),
        date(2026, 1, 31),
    )

    assert result.inserted == 1
    assert result.fetched == 2
    assert result.failed == 1
    assert "UNMAPPED" in result.symbol_results
    assert "no local security-master" in result.symbol_results["UNMAPPED"].errors[0].message


@pytest.mark.asyncio
async def test_bulk_import_reports_provider_validation_errors(db_session):
    provider = BulkMockProvider(
        [ohlcv()],
        errors=[
            ProviderRecordError(
                provider_symbol="NABIL",
                trading_date=date(2026, 1, 6),
                message="bad OHLC relationship",
            )
        ],
    )
    result = await HistoricalOHLCVImportService(db_session).import_range(
        provider,
        ["NABIL"],
        date(2026, 1, 1),
        date(2026, 1, 31),
    )

    assert result.inserted == 1
    assert result.failed == 1
    assert result.errors[0].message == "bad OHLC relationship"


def test_company_master_sync_creates_company_and_security(db_session):
    records = [
        ProviderCompanyRecord(
            provider_symbol="XYZ",
            company_name="Example Company Limited",
            sector_name="Commercial Bank",
            sector_code="1",
            listed_date=date(2020, 5, 12),
        )
    ]
    result = CompanyMasterSyncService(db_session).sync(records)

    security = db_session.query(Security).filter_by(symbol="XYZ").one()
    assert result.companies_created == 1
    assert result.securities_created == 1
    assert security.company.name == "Example Company Limited"
    assert security.company.sector.name == "Commercial Bank"
    assert security.listed_date == date(2020, 5, 12)
