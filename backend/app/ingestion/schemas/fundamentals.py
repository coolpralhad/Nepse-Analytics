"""Persistence foundation for normalized provider fundamental records."""

import re
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProviderFundamentalRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=30)
    fiscal_period: str = Field(min_length=1, max_length=30)
    reported_date: date | None = None
    metric_name: str = Field(min_length=1, max_length=100)
    metric_value: Decimal = Field(allow_inf_nan=False)
    currency: str = Field(default="NPR", min_length=3, max_length=3)

    @field_validator("symbol", "fiscal_period", "metric_name", mode="before")
    @classmethod
    def trim_required_text(cls, value):
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value):
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("currency")
    @classmethod
    def require_three_letter_currency(cls, value):
        if not re.fullmatch(r"[A-Z]{3}", value):
            raise ValueError("currency must be a three-letter code")
        return value
