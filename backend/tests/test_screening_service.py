from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.market_data import DailyOHLCV
from app.models.master import Company, Security
from app.screening import ScreeningRule, SecurityScreeningService


@pytest.fixture
def screening_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        company = Company(name="Screening Test Company")
        session.add(company)
        session.flush()
        security = Security(company_id=company.id, symbol="TST")
        empty_security = Security(company_id=company.id, symbol="EMPTY")
        session.add_all([security, empty_security])
        session.flush()
        for offset, close in enumerate([100, 102, 101, 105, 107]):
            value = Decimal(str(close))
            session.add(DailyOHLCV(
                security_id=security.id,
                trading_date=date(2026, 1, 1) + timedelta(days=offset),
                open_price=value,
                high_price=value + 1,
                low_price=value - 1,
                close_price=value,
                volume=1000,
                turnover=value * Decimal(1000),
                provider_name="Screening test provider",
            ))
        session.commit()
        yield session
    engine.dispose()


def test_security_screening_service_evaluates_latest_calculated_row(screening_session):
    result = SecurityScreeningService(screening_session).evaluate_security(
        " tst ",
        [ScreeningRule("close", "gt", 100), ScreeningRule("volume", "gte", 500)],
        as_of=date(2026, 1, 4),
    )

    assert result.symbol == "TST"
    assert result.complete is True
    assert result.meets_all_rules is True
    assert [item.observed_value for item in result.evaluations] == [105, 1000]


def test_security_screening_service_preserves_unavailable_indicator_state(screening_session):
    result = SecurityScreeningService(screening_session).evaluate_security(
        "TST", [ScreeningRule("rsi_14", "gt", 0)]
    )
    empty = SecurityScreeningService(screening_session).evaluate_security(
        "EMPTY", [ScreeningRule("close", "gt", 0)]
    )

    assert result.complete is False
    assert result.unavailable_rules == ("rsi_14",)
    assert empty.complete is False
    assert empty.unavailable_rules == ("close",)


def test_security_screening_service_rejects_unknown_symbols_and_empty_rules(screening_session):
    service = SecurityScreeningService(screening_session)
    with pytest.raises(ValueError, match="No unique NEPSE security"):
        service.evaluate_security("UNKNOWN", [ScreeningRule("close", "gt", 0)])
    with pytest.raises(ValueError, match="at least one"):
        service.evaluate_security("TST", [])
