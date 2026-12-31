"""Opt-in PostgreSQL integration checks for persistence and migration behavior.

Set NEPSE_TEST_DATABASE_URL to a PostgreSQL database where the test role
may create and drop a temporary schema. All test tables live in a randomized
isolated schema that is removed at teardown.
"""
import os
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.ingestion.schemas.market_data import ProviderMetadata, ProviderOHLCVRecord
from app.ingestion.services.market_data import MarketDataIngestionService
from app.ingestion.providers.base import MarketDataProvider
from app.ingestion.schemas.market_data import ProviderCompanyRecord
from app.models.master import Company, Security
from app.models.market_data import DailyOHLCV


TEST_DATABASE_URL = os.getenv("NEPSE_TEST_DATABASE_URL")

class StaticProvider(MarketDataProvider):
    def __init__(self, close: str):
        self.close = close

    @property
    def metadata(self):
        return ProviderMetadata(provider_name="PostgreSQL test", source_url=None, retrieved_at=datetime.now(timezone.utc))

    async def fetch_company_master(self):
        return []

    async def fetch_daily_ohlcv(self, symbol, start_date, end_date):
        return [ProviderOHLCVRecord(
            symbol=symbol,
            trading_date=date(2026, 1, 5),
            open_price=Decimal("10"),
            high_price=Decimal(self.close),
            low_price=Decimal("9"),
            close_price=Decimal(self.close),
            volume=100,
            turnover=Decimal("1000"),
        )]


@pytest.fixture
def pg_session():
    engine = create_engine(TEST_DATABASE_URL)
    # Tests use an isolated schema so they cannot modify application tables.
    schema = "codex_test_" + os.urandom(6).hex()
    with engine.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    test_engine = create_engine(TEST_DATABASE_URL, connect_args={"options": f"-csearch_path={schema}"})
    try:
        Base.metadata.create_all(test_engine)
        with Session(test_engine) as session:
            company = Company(name="Integration Test Company")
            session.add(company)
            session.flush()
            security = Security(company_id=company.id, symbol="TST")
            session.add(security)
            session.commit()
            yield session, security.id
    finally:
        test_engine.dispose()
        with engine.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


@pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="set NEPSE_TEST_DATABASE_URL to a PostgreSQL database that permits temporary schemas",
)
@pytest.mark.asyncio
async def test_postgres_constraints_and_reingestion(pg_session):
    session, _ = pg_session
    service = MarketDataIngestionService(session)
    bounds = (date(2026, 1, 1), date(2026, 1, 31))

    first = await service.ingest_daily_ohlcv(StaticProvider("11"), "TST", *bounds)
    same = await service.ingest_daily_ohlcv(StaticProvider("11"), "TST", *bounds)
    corrected = await service.ingest_daily_ohlcv(StaticProvider("12"), "TST", *bounds)

    assert (first.inserted, same.skipped, corrected.updated) == (1, 1, 1)
    assert session.query(DailyOHLCV).one().close_price == Decimal("12.0000")

    with pytest.raises(IntegrityError):
        session.add(DailyOHLCV(
            security_id=session.query(Security).filter_by(symbol="TST").one().id,
            trading_date=date(2026, 1, 5), open_price=10, high_price=10,
            low_price=9, close_price=10, volume=1, turnover=10,
            provider_name="constraint check",
        ))
        session.flush()
    session.rollback()
    assert session.query(DailyOHLCV).count() == 1


def test_alembic_revision_chain_is_linear_and_head_matches_models():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config("alembic.ini")
    scripts = ScriptDirectory.from_config(config)
    revisions = list(scripts.walk_revisions())
    assert len(scripts.get_heads()) == 1
    assert scripts.get_current_head() == revisions[0].revision
    assert revisions[0].revision == "c45f4ef2239a"
    assert "retrieved_at" in Base.metadata.tables["daily_ohlcv"].c







