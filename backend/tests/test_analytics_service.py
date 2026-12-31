from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.analytics.service import TechnicalAnalysisService
from app.db.base import Base
from app.models.market_data import DailyOHLCV
from app.models.master import Company, Security


@pytest.fixture
def analytics_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        company = Company(name="Analytics Test Company")
        session.add(company)
        session.flush()
        security = Security(company_id=company.id, symbol="TST")
        session.add(security)
        session.add(Security(company_id=company.id, symbol="EMPTY"))
        session.flush()
        bars = [
            (date(2026, 1, 8), "99"),
            (date(2026, 1, 5), "100"),
            (date(2026, 1, 7), "108.9"),
            (date(2026, 1, 6), "110"),
        ]
        for day, close in bars:
            close_value = Decimal(close)
            session.add(DailyOHLCV(
                security_id=security.id,
                trading_date=day,
                open_price=close_value,
                high_price=close_value + Decimal("2"),
                low_price=close_value - Decimal("2"),
                close_price=close_value,
                volume=10 * (day.day - 4),
                turnover=close_value * Decimal(10),
                provider_name="Analytics test provider",
            ))
        session.commit()
        yield session
    engine.dispose()


def test_technical_analysis_service_orders_bars_and_composes_indicators(analytics_session):
    frame = TechnicalAnalysisService(analytics_session).analyze_security(
        " tst ",
        sma_window=2,
        ema_window=2,
        rsi_window=2,
        atr_window=2,
        volatility_window=2,
    )

    assert frame["trading_date"].tolist() == [
        date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7), date(2026, 1, 8)
    ]
    assert frame.loc[1, "sma_2"] == 105
    assert frame.loc[1, "daily_return"] == pytest.approx(0.1)
    assert frame.loc[0, "obv"] == 0
    assert frame.loc[1, "obv"] > frame.loc[0, "obv"]
    assert frame.loc[2, "annualized_volatility_2"] >= 0


def test_technical_analysis_service_filters_dates_and_handles_no_rows(analytics_session):
    service = TechnicalAnalysisService(analytics_session)
    filtered = service.analyze_security(
        "TST", start_date=date(2026, 1, 7), end_date=date(2026, 1, 8),
        sma_window=2, ema_window=2, rsi_window=2, atr_window=2,
        volatility_window=2,
    )
    empty = service.analyze_security("EMPTY")

    assert filtered["trading_date"].tolist() == [date(2026, 1, 7), date(2026, 1, 8)]
    assert empty.empty
    assert "rsi_14" in empty.columns
    with pytest.raises(ValueError, match="No unique NEPSE security"):
        service.analyze_security("MISSING")


def test_technical_analysis_service_validates_symbol_and_date_bounds(analytics_session):
    service = TechnicalAnalysisService(analytics_session)
    with pytest.raises(ValueError, match="symbol must not be empty"):
        service.analyze_security(" ")
    with pytest.raises(ValueError, match="start_date must be on or before end_date"):
        service.analyze_security("TST", start_date=date(2026, 2, 1), end_date=date(2026, 1, 1))


