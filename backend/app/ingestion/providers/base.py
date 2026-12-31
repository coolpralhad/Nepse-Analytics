
from abc import ABC, abstractmethod
from datetime import date
from typing import Sequence

from app.ingestion.schemas.market_data import (
    ProviderCompanyRecord,
    ProviderFundamentalRecord,
    ProviderMetadata,
    ProviderOHLCVRecord,
    ProviderRecordError,
)
from app.ingestion.providers.exceptions import (
    UnsupportedProviderOperationError,
)


class MarketDataProvider(ABC):
    """
    Standard interface for all NEPSE market data providers.

    Every provider must implement company master and daily OHLCV
    retrieval using the normalized project data models.
    """

    @property
    @abstractmethod
    def metadata(self) -> ProviderMetadata:
        """Return provider identification and retrieval metadata."""
        pass

    @abstractmethod
    async def fetch_company_master(
        self,
    ) -> Sequence[ProviderCompanyRecord]:
        """Fetch the provider's available company/security master data."""
        pass

    @abstractmethod
    async def fetch_daily_ohlcv(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> Sequence[ProviderOHLCVRecord]:
        """Fetch daily OHLCV records for a security."""
        pass

    @property
    def supports_bulk_daily_ohlcv(self) -> bool:
        """Whether this provider can fetch all symbols for a date range."""
        return False

    @property
    def last_errors(self) -> Sequence[ProviderRecordError]:
        """Record-level errors from the most recent bulk fetch, if any."""
        return ()

    async def fetch_daily_ohlcv_bulk(
        self,
        start_date: date,
        end_date: date,
    ) -> Sequence[ProviderOHLCVRecord]:
        """Fetch normalized daily OHLCV for all available symbols."""
        raise UnsupportedProviderOperationError(
            f"{self.metadata.provider_name} does not support bulk OHLCV"
        )

    async def fetch_fundamentals(
        self,
        symbol: str,
    ) -> Sequence[ProviderFundamentalRecord]:
        """
        Fetch fundamental information.

        Providers that do not support fundamentals can retain
        this default implementation.
        """
        raise UnsupportedProviderOperationError(
            f"{self.metadata.provider_name} does not support fundamentals"
        )
