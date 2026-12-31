from decimal import Decimal

import pytest

from app.portfolio.risk import DEFAULT_CAPITAL_NPR, PositionSizer


def test_position_size_uses_smaller_risk_and_allocation_limit():
    result = PositionSizer().calculate(
        entry_price="500", stop_price="475", risk_percent="2"
    )

    assert DEFAULT_CAPITAL_NPR == Decimal("1500000")
    assert result.risk_budget == Decimal("30000")
    assert result.risk_limited_shares == 1200
    assert result.allocation_limited_shares == 3000
    assert result.shares == 1200
    assert result.position_value == Decimal("600000")
    assert result.planned_loss_at_stop == Decimal("30000")
    assert result.remaining_capital == Decimal("900000")


def test_position_size_respects_allocation_cap_when_risk_allows_more():
    result = PositionSizer().calculate(
        entry_price=500,
        stop_price=475,
        risk_percent=10,
        max_allocation_percent=25,
    )

    assert result.risk_limited_shares == 6000
    assert result.allocation_limited_shares == 750
    assert result.shares == 750
    assert result.position_value == Decimal("375000")
    assert result.planned_loss_at_stop == Decimal("18750")


@pytest.mark.parametrize(
    "values, message",
    [
        ({"entry_price": 0, "stop_price": -1, "risk_percent": 2}, "entry_price"),
        ({"entry_price": 100, "stop_price": 100, "risk_percent": 2}, "below entry_price"),
        ({"entry_price": 100, "stop_price": 90, "risk_percent": 0}, "risk_percent"),
        ({"entry_price": 100, "stop_price": 90, "risk_percent": 2, "capital": -1}, "capital"),
        ({"entry_price": 100, "stop_price": 90, "risk_percent": 2, "max_allocation_percent": 101}, "max_allocation_percent"),
    ],
)
def test_position_sizer_rejects_invalid_inputs(values, message):
    with pytest.raises(ValueError, match=message):
        PositionSizer().calculate(**values)
