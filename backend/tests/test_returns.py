import numpy as np
import pytest

from app.analytics.returns import annualized_volatility, daily_returns


def test_daily_returns_use_adjacent_prices_without_filling_gaps():
    result = daily_returns([100, 110, 99, None, 108.9, 119.79])
    assert np.isnan(result.iloc[0])
    assert result.iloc[1] == pytest.approx(0.1)
    assert result.iloc[2] == pytest.approx(-0.1)
    assert np.isnan(result.iloc[3])
    assert np.isnan(result.iloc[4])
    assert result.iloc[5] == pytest.approx(0.1)


def test_annualized_volatility_requires_full_return_window():
    result = annualized_volatility([100, 110, 99, 108.9], window=2)
    expected = np.std([0.1, -0.1], ddof=1) * np.sqrt(252)
    assert result.iloc[:2].isna().all()
    assert result.iloc[2] == pytest.approx(expected)
    assert result.iloc[3] == pytest.approx(expected)


def test_volatility_rejects_invalid_window_periods_and_prices():
    with pytest.raises(ValueError, match="at least 2"):
        annualized_volatility([1, 2], window=1)
    with pytest.raises(ValueError, match="positive integer"):
        annualized_volatility([1, 2], window=2, periods_per_year=0)
    with pytest.raises(ValueError, match="prices must be positive"):
        daily_returns([10, 0, 12])
