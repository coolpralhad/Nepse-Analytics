
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.ingestion.schemas.fundamentals import ProviderFundamentalRecord


class ProviderCompanyRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_symbol: str = Field(min_length=1, max_length=30)
    company_name: str = Field(min_length=1, max_length=200)
    short_name: str | None = None
    sector_name: str | None = None
    sector_code: str | None = None
    website: str | None = None
    listed_date: date | None = None


class ProviderOHLCVRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=30)
    trading_date: date

    open_price: Decimal = Field(gt=0)
    high_price: Decimal = Field(gt=0)
    low_price: Decimal = Field(gt=0)
    close_price: Decimal = Field(gt=0)

    volume: int = Field(ge=0)
    turnover: Decimal | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_price_relationships(self):
        if self.high_price < max(
            self.open_price,
            self.close_price,
            self.low_price,
        ):
            raise ValueError("High price must be the highest price")

        if self.low_price > min(
            self.open_price,
            self.close_price,
            self.high_price,
        ):
            raise ValueError("Low price must be the lowest price")

        return self


class ProviderMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_name: str
    provider_version: str | None = None
    source_url: str | None = None
    retrieved_at: datetime


class ProviderRecordError(BaseModel):
    """A provider row rejected during bulk normalization."""

    provider_symbol: str | None = None
    trading_date: date | None = None
    message: str

