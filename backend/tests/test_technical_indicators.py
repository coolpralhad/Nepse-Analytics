import numpy as np
import pandas as pd
import pytest

from app.analytics.technical import (
    exponential_moving_average,
    relative_strength_index,
    simple_moving_average,
)


def test_simple_moving_average_requires_full_window():
    result = simple_moving_average([10, 20, 30, 40], window=3)
    assert result.isna().tolist() == [True, True, False, False]
    assert result.iloc[2:].tolist() == [20.0, 30.0]


def test_simple_moving_average_does_not_fill_missing_prices():
    result = simple_moving_average([10, None, 30, 40, 50], window=3)
    assert result.iloc[:4].isna().all()
    assert result.iloc[4] == 40.0


def test_exponential_moving_average_warmup_and_missing_points():
    result = exponential_moving_average([10, 20, 30, None, 50], window=3)
    assert result.iloc[:2].isna().all()
    assert result.iloc[2] == 22.5
    assert np.isnan(result.iloc[3])
    assert result.iloc[4] == pytest.approx(36.25)


def test_rsi_flat_gain_and_loss_edges():
    flat = relative_strength_index([5, 5, 5, 5, 5], window=3)
    rising = relative_strength_index([1, 2, 3, 4, 5], window=3)
    falling = relative_strength_index([5, 4, 3, 2, 1], window=3)

    assert flat.iloc[-1] == 50
    assert rising.iloc[-1] == 100
    assert falling.iloc[-1] == 0
    assert flat.iloc[:3].isna().all()


def test_indicators_reject_nonpositive_windows_and_infinity():
    with pytest.raises(ValueError, match="positive integer"):
        simple_moving_average([1, 2], window=0)
    with pytest.raises(ValueError, match="finite values"):
        exponential_moving_average([1, np.inf], window=2)
