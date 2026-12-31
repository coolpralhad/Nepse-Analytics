"""Return and realized-volatility calculations over ordered prices."""

import math
from collections.abc import Sequence

import pandas as pd

from app.analytics.technical import _series, _window


def daily_returns(prices: pd.Series | Sequence[float]) -> pd.Series:
    """Return simple close-to-close returns without filling missing prices.

    A return requires both the current and immediately preceding prices. A
    missing price therefore leaves its own return and the following return
    missing; calculation resumes once adjacent prices are available again.
    Prices must be positive when present.
    """
    series = _series(prices)
    if (series.dropna() <= 0).any():
        raise ValueError("prices must be positive")
    return series.pct_change(fill_method=None)


def annualized_volatility(
    prices: pd.Series | Sequence[float],
    window: int,
    periods_per_year: int = 252,
) -> pd.Series:
    """Return annualized sample volatility of simple returns.

    A complete rolling window of `window` returns is required. Missing returns
    are not filled. Annualization multiplies sample standard deviation by the
    square root of `periods_per_year` (252 by default).
    """
    window = _window(window)
    if window < 2:
        raise ValueError("window must be at least 2 for sample volatility")
    if isinstance(periods_per_year, bool) or not isinstance(periods_per_year, int) or periods_per_year < 1:
        raise ValueError("periods_per_year must be a positive integer")
    returns = daily_returns(prices)
    return returns.rolling(window=window, min_periods=window).std(ddof=1) * math.sqrt(periods_per_year)
