
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.ingestion.providers.base import MarketDataProvider
from app.ingestion.providers.exceptions import (
    UnsupportedProviderOperationError,
)
from app.ingestion.schemas.market_data import (
    ProviderCompanyRecord,
    ProviderMetadata,
    ProviderOHLCVRecord,
)


class DummyProvider(MarketDataProvider):
    """A test provider; does not connect to an external service."""

    @property
    def metadata(self):
        return ProviderMetadata(
            provider_name="Dummy Test Provider",
            provider_version="1.0",
            retrieved_at=datetime.now(timezone.utc),
        )

    async def fetch_company_master(self):
        return [
            ProviderCompanyRecord(
                provider_symbol="NABIL",
                company_name="Nabil Bank Limited",
            )
        ]

    async def fetch_daily_ohlcv(self, symbol, start_date, end_date):
        return [
            ProviderOHLCVRecord(
                symbol=symbol,
                trading_date=start_date,
                open_price=Decimal("500"),
                high_price=Decimal("520"),
                low_price=Decimal("495"),
                close_price=Decimal("510"),
                volume=10000,
            )
        ]


@pytest.mark.asyncio
async def test_provider_company_master():
    provider = DummyProvider()

    records = await provider.fetch_company_master()

    assert len(records) == 1
    assert records[0].provider_symbol == "NABIL"


@pytest.mark.asyncio
async def test_provider_daily_ohlcv():
    provider = DummyProvider()

    records = await provider.fetch_daily_ohlcv(
        symbol="NABIL",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 2),
    )

    assert len(records) == 1
    assert records[0].close_price == Decimal("510")


def test_invalid_ohlcv_is_rejected():
    with pytest.raises(ValueError):
        ProviderOHLCVRecord(
            symbol="NABIL",
            trading_date=date(2026, 1, 1),
            open_price=Decimal("500"),
            high_price=Decimal("490"),
            low_price=Decimal("495"),
            close_price=Decimal("510"),
            volume=10000,
        )


@pytest.mark.asyncio
async def test_optional_fundamentals():
    provider = DummyProvider()

    with pytest.raises(UnsupportedProviderOperationError):
        await provider.fetch_fundamentals("NABIL")

