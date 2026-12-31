"""Build a reproducible technical-analysis frame from persisted OHLCV."""

from datetime import date

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.returns import annualized_volatility, daily_returns
from app.analytics.technical import (
    exponential_moving_average,
    relative_strength_index,
    simple_moving_average,
)
from app.analytics.volume import average_true_range, on_balance_volume
from app.models.market_data import DailyOHLCV
from app.models.master import Security


class TechnicalAnalysisService:
    """Query one security's daily bars and calculate indicator columns.

    Only stored trading dates are returned. The service never inserts missing
    sessions or forward-fills prices, volume, or turnover.
    """

    def __init__(self, session: Session):
        self.session = session

    def analyze_security(
        self,
        symbol: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        sma_window: int = 20,
        ema_window: int = 20,
        rsi_window: int = 14,
        atr_window: int = 14,
        volatility_window: int = 20,
        periods_per_year: int = 252,
    ) -> pd.DataFrame:
        """Return ordered OHLCV and indicator columns for a NEPSE symbol."""
        requested_symbol = symbol.strip().upper() if symbol else ""
        if not requested_symbol:
            raise ValueError("symbol must not be empty")
        if start_date is not None and end_date is not None and start_date > end_date:
            raise ValueError("start_date must be on or before end_date")

        securities = self.session.scalars(
            select(Security).where(
                Security.exchange == "NEPSE",
                func.upper(Security.symbol) == requested_symbol,
            )
        ).all()
        if len(securities) != 1:
            raise ValueError(f"No unique NEPSE security found for {requested_symbol}")

        statement = select(DailyOHLCV).where(
            DailyOHLCV.security_id == securities[0].id
        )
        if start_date is not None:
            statement = statement.where(DailyOHLCV.trading_date >= start_date)
        if end_date is not None:
            statement = statement.where(DailyOHLCV.trading_date <= end_date)
        rows = self.session.scalars(
            statement.order_by(DailyOHLCV.trading_date)
        ).all()

        frame = pd.DataFrame(
            [
                {
                    "trading_date": row.trading_date,
                    "open": float(row.open_price),
                    "high": float(row.high_price),
                    "low": float(row.low_price),
                    "close": float(row.close_price),
                    "volume": float(row.volume),
                    "turnover": float(row.turnover) if row.turnover is not None else float("nan"),
                }
                for row in rows
            ],
            columns=["trading_date", "open", "high", "low", "close", "volume", "turnover"],
        )
        close = frame["close"]
        frame[f"sma_{sma_window}"] = simple_moving_average(close, sma_window)
        frame[f"ema_{ema_window}"] = exponential_moving_average(close, ema_window)
        frame[f"rsi_{rsi_window}"] = relative_strength_index(close, rsi_window)
        frame["obv"] = on_balance_volume(close, frame["volume"])
        frame[f"atr_{atr_window}"] = average_true_range(
            frame["high"], frame["low"], close, atr_window
        )
        frame["daily_return"] = daily_returns(close)
        frame[f"annualized_volatility_{volatility_window}"] = annualized_volatility(
            close, volatility_window, periods_per_year
        )
        return frame

