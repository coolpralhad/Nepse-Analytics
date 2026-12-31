"""Deterministic technical indicators over ordered price series."""

from collections.abc import Sequence

import numpy as np
import pandas as pd


def _series(values: pd.Series | Sequence[float]) -> pd.Series:
    result = values.copy() if isinstance(values, pd.Series) else pd.Series(values, dtype="float64")
    result = pd.to_numeric(result, errors="raise").astype("float64")
    finite = result.dropna().to_numpy()
    if not np.isfinite(finite).all():
        raise ValueError("indicator input must contain only finite values or missing values")
    return result


def _window(window: int) -> int:
    if isinstance(window, bool) or not isinstance(window, int) or window < 1:
        raise ValueError("window must be a positive integer")
    return window


def simple_moving_average(
    values: pd.Series | Sequence[float], window: int
) -> pd.Series:
    """Return a simple moving average requiring `window` consecutive values.

    Missing values are left missing. A result is produced only when all values
    in its full rolling window are present; the input is never forward-filled.
    """
    window = _window(window)
    series = _series(values)
    return series.rolling(window=window, min_periods=window).mean()


def exponential_moving_average(
    values: pd.Series | Sequence[float], window: int
) -> pd.Series:
    """Return the recursive EMA with alpha=2/(window+1).

    The output stays missing until `window` non-missing observations have
    occurred. Missing input points remain missing in the returned series and
    are not filled; the recursive state resumes at the next available point.
    """
    window = _window(window)
    series = _series(values)
    result = series.ewm(span=window, adjust=False, min_periods=window, ignore_na=True).mean()
    return result.where(series.notna())


def relative_strength_index(
    values: pd.Series | Sequence[float], window: int = 14
) -> pd.Series:
    """Return Wilder-style RSI on a 0..100 scale.

    Wilder smoothing uses alpha=1/window. The first output requires `window`
    price changes. Missing prices do not produce an output or get filled.
    A flat series yields 50; gains with no losses yield 100; losses with no
    gains yield 0.
    """
    window = _window(window)
    series = _series(values)
    change = series.diff()
    gain = change.clip(lower=0)
    loss = -change.clip(upper=0)
    average_gain = gain.ewm(alpha=1 / window, adjust=False, min_periods=window, ignore_na=True).mean()
    average_loss = loss.ewm(alpha=1 / window, adjust=False, min_periods=window, ignore_na=True).mean()

    rsi = 100 - (100 / (1 + average_gain / average_loss))
    both_zero = average_gain.eq(0) & average_loss.eq(0)
    no_losses = average_loss.eq(0) & average_gain.gt(0)
    no_gains = average_gain.eq(0) & average_loss.gt(0)
    rsi = rsi.mask(both_zero, 50).mask(no_losses, 100).mask(no_gains, 0)
    return rsi.where(change.notna())

