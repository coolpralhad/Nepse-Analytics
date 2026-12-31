from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.analytics.context import MarketContextService
from app.db.base import Base
from app.models.market_data import DailyOHLCV
from app.models.master import Company, Sector, Security


@pytest.fixture
def context_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        bank = Sector(name="Commercial Bank", code="BANK")
        development = Sector(name="Development Bank", code="DEV")
        session.add_all([bank, development])
        session.flush()
        company_a = Company(name="Company A", sector_id=bank.id)
        company_b = Company(name="Company B", sector_id=development.id)
        company_c = Company(name="Company C")
        company_d = Company(name="Company D", sector_id=development.id)
        session.add_all([company_a, company_b, company_c, company_d])
        session.flush()
        securities = [
            Security(company_id=company_a.id, symbol="AAA"),
            Security(company_id=company_b.id, symbol="BBB"),
            Security(company_id=company_c.id, symbol="CCC"),
            Security(company_id=company_d.id, symbol="DDD"),
        ]
        session.add_all(securities)
        session.flush()
        daily = [
            (0, date(2026, 1, 5), "100"),
            (0, date(2026, 1, 6), "110"),
            (0, date(2026, 1, 7), "99"),
            (1, date(2026, 1, 5), "100"),
            (1, date(2026, 1, 6), "90"),
            (2, date(2026, 1, 5), "50"),
            # CCC skips Jan 6 and must not contribute a multi-session return on Jan 7.
            (2, date(2026, 1, 7), "55"),
            (3, date(2026, 1, 5), "100"),
            (3, date(2026, 1, 6), "100"),
        ]
        for security_index, day, close in daily:
            value = Decimal(close)
            session.add(DailyOHLCV(
                security_id=securities[security_index].id,
                trading_date=day,
                open_price=value,
                high_price=value,
                low_price=value,
                close_price=value,
                volume=1,
                turnover=value,
                provider_name="Context test provider",
            ))
        session.commit()
        yield session
    engine.dispose()


def test_market_context_counts_only_consecutive_observations(context_session):
    result = MarketContextService(context_session).summarize(
        date(2026, 1, 6), date(2026, 1, 7)
    )
    market = result[result["context_type"] == "market"].set_index("trading_date")
    sector = result[
        (result["context_type"] == "sector")
        & (result["sector_name"] == "Commercial Bank")
    ].set_index("trading_date")

    assert market.loc[date(2026, 1, 6), "observations"] == 3
    assert market.loc[date(2026, 1, 6), "advances"] == 1
    assert market.loc[date(2026, 1, 6), "declines"] == 1
    assert market.loc[date(2026, 1, 6), "unchanged"] == 1
    assert market.loc[date(2026, 1, 7), "observations"] == 1
    assert market.loc[date(2026, 1, 7), "equal_weighted_return"] == pytest.approx(-0.1)
    assert sector.loc[date(2026, 1, 6), "equal_weighted_return"] == pytest.approx(0.1)
    assert sector.loc[date(2026, 1, 7), "declines"] == 1


def test_market_context_returns_empty_frame_for_empty_range_and_validates_dates(context_session):
    service = MarketContextService(context_session)
    assert service.summarize(date(2026, 2, 1), date(2026, 2, 28)).empty
    with pytest.raises(ValueError, match="start_date must be on or before end_date"):
        service.summarize(date(2026, 1, 7), date(2026, 1, 6))

