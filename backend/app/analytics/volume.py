"""Volume and volatility indicators over ordered OHLCV series."""

from collections.abc import Sequence

import numpy as np
import pandas as pd

from app.analytics.technical import _series, _window


def on_balance_volume(
    close: pd.Series | Sequence[float],
    volume: pd.Series | Sequence[float],
) -> pd.Series:
    """Return cumulative signed volume, initialized to zero on the first bar.

    Volume is added when close rises, subtracted when it falls, and unchanged
    when the close is unchanged. A result is missing where close or volume is
    missing. Missing contributions do not alter the accumulated value, and the
    next valid close comparison uses the immediately preceding close when one
    is available. Inputs are not filled or modified.
    """
    closes = _series(close)
    volumes = _series(volume)
    if not closes.index.equals(volumes.index):
        raise ValueError("close and volume must have matching indexes")
    if (volumes.dropna() < 0).any():
        raise ValueError("volume must be nonnegative")

    valid = closes.notna() & volumes.notna()
    change = closes.diff()
    contribution = pd.Series(0.0, index=closes.index)
    contribution = contribution.mask(change > 0, volumes)
    contribution = contribution.mask(change < 0, -volumes)
    contribution = contribution.where(valid)
    accumulated = contribution.fillna(0).cumsum()
    return accumulated.where(valid)


def average_true_range(
    high: pd.Series | Sequence[float],
    low: pd.Series | Sequence[float],
    close: pd.Series | Sequence[float],
    window: int = 14,
) -> pd.Series:
    """Return Wilder-smoothed Average True Range.

    True range is the maximum of high-low, |high-previous close|, and
    |low-previous close|. The first complete bar uses high-low. The first ATR
    is seeded with the arithmetic mean of the first `window` valid true-range
    observations; later values use Wilder smoothing,
    `(previous_atr*(window-1)+true_range)/window`. Incomplete bars output
    missing and do not change the smoothing state.
    """
    window = _window(window)
    highs = _series(high)
    lows = _series(low)
    closes = _series(close)
    if not (highs.index.equals(lows.index) and highs.index.equals(closes.index)):
        raise ValueError("high, low, and close must have matching indexes")

    valid = highs.notna() & lows.notna() & closes.notna()
    for prices in (highs, lows, closes):
        if (prices.dropna() <= 0).any():
            raise ValueError("OHLC prices must be positive")
    high_low_present = highs.notna() & lows.notna()
    if (highs[high_low_present] < lows[high_low_present]).any():
        raise ValueError("high must be greater than or equal to low")
    if ((closes[valid] < lows[valid]) | (closes[valid] > highs[valid])).any():
        raise ValueError("close must lie between low and high")

    previous_close = closes.shift(1)
    ranges = pd.concat(
        [
            highs - lows,
            (highs - previous_close).abs(),
            (lows - previous_close).abs(),
        ],
        axis=1,
    )
    true_range = ranges.max(axis=1).where(valid)
    atr_values = np.full(len(true_range), np.nan, dtype="float64")
    seed: list[float] = []
    previous_atr: float | None = None
    for position, value in enumerate(true_range.to_numpy()):
        if np.isnan(value):
            continue
        true_range_value = float(value)
        if previous_atr is None:
            seed.append(true_range_value)
            if len(seed) == window:
                previous_atr = float(np.mean(seed))
                atr_values[position] = previous_atr
            continue
        previous_atr = (
            previous_atr * (window - 1) + true_range_value
        ) / window
        atr_values[position] = previous_atr
    return pd.Series(atr_values, index=true_range.index)



