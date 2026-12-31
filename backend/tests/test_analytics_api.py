"""HTTP tests for the technical-analysis API."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_db
from app.db.base import Base
from app.main import app
from app.models.market_data import DailyOHLCV
from app.models.master import Company, Security


@pytest.fixture
def api_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        company = Company(name="API Test Company")
        session.add(company)
        session.flush()
        security = Security(company_id=company.id, symbol="TST")
        empty_security = Security(company_id=company.id, symbol="EMPTY")
        session.add_all([security, empty_security])
        session.flush()
        for day, close in [
            (date(2026, 1, 5), "100"),
            (date(2026, 1, 6), "110"),
            (date(2026, 1, 7), "99"),
        ]:
            value = Decimal(close)
            session.add(DailyOHLCV(
                security_id=security.id,
                trading_date=day,
                open_price=value,
                high_price=value + Decimal("2"),
                low_price=value - Decimal("2"),
                close_price=value,
                volume=1000,
                turnover=value * Decimal("1000"),
                provider_name="API test provider",
            ))
        session.commit()
        yield session
    engine.dispose()


@pytest.fixture
def client(api_session):
    def override_get_db():
        yield api_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_technical_analysis_api_returns_rows_and_missing_values_as_null(client):
    response = client.get(
        "/analytics/securities/tst/technical",
        params={
            "start_date": "2026-01-05",
            "end_date": "2026-01-07",
            "sma_window": 2,
            "ema_window": 2,
            "rsi_window": 2,
            "atr_window": 2,
            "volatility_window": 2,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "TST"
    assert payload["row_count"] == 3
    assert payload["rows"][0]["trading_date"] == "2026-01-05"
    assert payload["rows"][0]["sma_2"] is None
    assert payload["rows"][1]["sma_2"] == 105


def test_technical_analysis_api_handles_empty_and_unknown_symbols(client):
    empty = client.get("/analytics/securities/empty/technical")
    unknown = client.get("/analytics/securities/missing/technical")

    assert empty.status_code == 200
    assert empty.json()["row_count"] == 0
    assert unknown.status_code == 404


def test_technical_analysis_api_validates_bounds_and_windows(client):
    invalid_range = client.get(
        "/analytics/securities/TST/technical",
        params={"start_date": "2026-02-01", "end_date": "2026-01-31"},
    )
    invalid_window = client.get(
        "/analytics/securities/TST/technical",
        params={"volatility_window": 1},
    )

    assert invalid_range.status_code == 422
    assert invalid_window.status_code == 422
