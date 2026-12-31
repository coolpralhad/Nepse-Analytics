from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.db.base import Base
from app.ingestion.providers.base import MarketDataProvider
from app.ingestion.schemas.fundamentals import ProviderFundamentalRecord
from app.ingestion.schemas.market_data import ProviderCompanyRecord, ProviderMetadata
from app.ingestion.services.fundamentals import FundamentalDataIngestionService
from app.models.fundamentals import FundamentalObservation
from app.models.master import Company, Security


class FundamentalProvider(MarketDataProvider):
    def __init__(self, records, name="Fundamental Mock"):
        self.records = records
        self.name = name
        self.metadata_calls = 0

    @property
    def metadata(self):
        self.metadata_calls += 1
        return ProviderMetadata(
            provider_name=self.name,
            source_url="https://example.invalid/fundamentals",
            retrieved_at=datetime(2026, 1, 31, tzinfo=timezone.utc) + timedelta(seconds=self.metadata_calls),
        )

    async def fetch_company_master(self):
        return []

    async def fetch_daily_ohlcv(self, symbol, start_date, end_date):
        return []

    async def fetch_fundamentals(self, symbol):
        return self.records


@pytest.fixture
def fundamental_session():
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


def observation(value="25.5", symbol="NABIL", metric="EPS"):
    return ProviderFundamentalRecord(
        symbol=symbol,
        fiscal_period=" FY 2082/83 ",
        reported_date=date(2026, 1, 15),
        metric_name=f" {metric} ",
        metric_value=Decimal(value),
        currency="npr",
    )


def test_fundamental_record_normalizes_text_and_currency():
    record = observation()
    assert record.fiscal_period == "FY 2082/83"
    assert record.metric_name == "EPS"
    assert record.currency == "NPR"


@pytest.mark.parametrize("currency", ["", "NPRR", "n1p"])
def test_fundamental_record_rejects_invalid_currency(currency):
    with pytest.raises(ValidationError):
        ProviderFundamentalRecord(
            symbol="NABIL", fiscal_period="FY 2082/83", metric_name="EPS",
            metric_value=Decimal("1"), currency=currency,
        )


@pytest.mark.asyncio
async def test_fundamental_ingestion_inserts_skips_and_updates(fundamental_session):
    service = FundamentalDataIngestionService(fundamental_session)
    bounds = [observation()]
    first = await service.ingest_fundamentals(FundamentalProvider(bounds), " nabil ")
    same = await service.ingest_fundamentals(FundamentalProvider(bounds), "NABIL")
    corrected = await service.ingest_fundamentals(
        FundamentalProvider([observation("26.0")]), "NABIL"
    )

    row = fundamental_session.query(FundamentalObservation).one()
    assert (first.inserted, same.skipped, corrected.updated) == (1, 1, 1)
    assert row.metric_value == Decimal("26.000000")
    assert row.currency == "NPR"
    assert row.source_url == "https://example.invalid/fundamentals"


@pytest.mark.asyncio
async def test_fundamentals_are_scoped_by_provider_and_reject_symbol_mismatch(fundamental_session):
    service = FundamentalDataIngestionService(fundamental_session)
    first = await service.ingest_fundamentals(FundamentalProvider([observation()]), "NABIL")
    second = await service.ingest_fundamentals(
        FundamentalProvider([observation()], name="Second Provider"), "NABIL"
    )
    mismatch = await service.ingest_fundamentals(
        FundamentalProvider([observation(symbol="OTHER")]), "NABIL"
    )

    assert first.inserted == second.inserted == 1
    assert mismatch.failed == 1
    assert fundamental_session.query(FundamentalObservation).count() == 2


@pytest.mark.asyncio
async def test_fundamental_commit_failure_rolls_back(fundamental_session):
    def fail_commit(session):
        raise RuntimeError("simulated database failure")

    event.listen(fundamental_session, "before_commit", fail_commit)
    result = await FundamentalDataIngestionService(fundamental_session).ingest_fundamentals(
        FundamentalProvider([observation()]), "NABIL"
    )
    event.remove(fundamental_session, "before_commit", fail_commit)

    assert result.inserted == 0
    assert result.failed == 1
    assert fundamental_session.query(FundamentalObservation).count() == 0

@pytest.mark.asyncio
async def test_unchanged_fundamental_refreshes_provenance_without_update_count(fundamental_session):
    service = FundamentalDataIngestionService(fundamental_session)
    provider = FundamentalProvider([observation()])

    first = await service.ingest_fundamentals(provider, "NABIL")
    second = await service.ingest_fundamentals(provider, "NABIL")

    row = fundamental_session.query(FundamentalObservation).one()
    assert first.inserted == 1
    assert second.skipped == 1
    assert second.updated == 0
    assert row.retrieved_at.replace(tzinfo=timezone.utc) == datetime(
        2026, 1, 31, tzinfo=timezone.utc
    ) + timedelta(seconds=2)


@pytest.mark.asyncio
async def test_duplicate_fundamental_records_keep_last_value_and_report_skip(fundamental_session):
    service = FundamentalDataIngestionService(fundamental_session)
    result = await service.ingest_fundamentals(
        FundamentalProvider([observation("25.5"), observation("27.0")]), "NABIL"
    )

    row = fundamental_session.query(FundamentalObservation).one()
    assert result.fetched == 2
    assert result.inserted == 1
    assert result.skipped == 1
    assert row.metric_value == Decimal("27.000000")
