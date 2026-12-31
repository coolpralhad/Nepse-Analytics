import numpy as np
import pandas as pd
import pytest

from app.analytics.volume import average_true_range, on_balance_volume


def test_obv_adds_subtracts_and_holds_volume_for_unchanged_close():
    close = pd.Series([10, 11, 11, 9], index=list("abcd"), dtype=float)
    volume = pd.Series([100, 20, 5, 10], index=list("abcd"), dtype=float)
    close_before = close.copy()
    volume_before = volume.copy()

    result = on_balance_volume(close, volume)

    assert result.tolist() == [0.0, 20.0, 20.0, 10.0]
    pd.testing.assert_series_equal(close, close_before)
    pd.testing.assert_series_equal(volume, volume_before)


def test_obv_leaves_missing_rows_missing_and_resumes_without_filling():
    result = on_balance_volume([10, 11, None, 13, 12], [5, 7, 9, 8, 4])
    assert result.iloc[:2].tolist() == [0.0, 7.0]
    assert np.isnan(result.iloc[2])
    assert result.iloc[3:].tolist() == [7.0, 3.0]


def test_atr_uses_true_range_and_wilder_warmup():
    result = average_true_range(
        high=[10, 12, 13, 12],
        low=[8, 10, 11, 9],
        close=[9, 11, 12, 10],
        window=3,
    )
    assert result.iloc[:2].isna().all()
    assert result.iloc[2] == pytest.approx(7 / 3)
    assert result.iloc[3] == pytest.approx(23 / 9)


def test_atr_does_not_fill_incomplete_ohlc_rows():
    result = average_true_range(
        high=[10, 12, None, 12, 13],
        low=[8, 10, None, 9, 10],
        close=[9, 11, None, 10, 12],
        window=2,
    )
    assert np.isnan(result.iloc[0])
    assert result.iloc[1] == pytest.approx(2.5)
    assert np.isnan(result.iloc[2])
    assert result.iloc[3] == pytest.approx(2.75)
    assert result.iloc[4] == pytest.approx(2.875)


def test_obv_and_atr_reject_bad_arguments():
    with pytest.raises(ValueError, match="nonnegative"):
        on_balance_volume([10, 11], [1, -1])
    with pytest.raises(ValueError, match="positive integer"):
        average_true_range([2], [1], [1.5], window=0)
    with pytest.raises(ValueError, match="finite values"):
        on_balance_volume([10, np.inf], [1, 2])
    with pytest.raises(ValueError, match="matching indexes"):
        on_balance_volume(pd.Series([1], index=[1]), pd.Series([1], index=[2]))



