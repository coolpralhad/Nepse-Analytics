from decimal import Decimal

import pytest

from app.portfolio.monitoring import PortfolioMonitor, PortfolioPosition


def test_portfolio_snapshot_calculates_equity_and_pnl():
    position = PortfolioPosition(
        symbol=" nabil ", shares=100,
        average_entry_price=Decimal("500"), current_price=Decimal("550"),
    )
    snapshot = PortfolioMonitor().snapshot(
        cash=Decimal("100000"), positions=[position], realized_pnl=Decimal("2000")
    )

    assert position.symbol == "NABIL"
    assert snapshot.cost_basis == Decimal("50000")
    assert snapshot.market_value == Decimal("55000")
    assert snapshot.unrealized_pnl == Decimal("5000")
    assert snapshot.total_equity == Decimal("155000")
    assert snapshot.total_pnl == Decimal("7000")


def test_portfolio_monitor_enforces_one_holding_and_unique_symbols():
    first = PortfolioPosition("NABIL", 1, Decimal("10"), Decimal("11"))
    second = PortfolioPosition("nabil", 2, Decimal("10"), Decimal("9"))

    with pytest.raises(ValueError, match="max_holdings"):
        PortfolioMonitor().snapshot(cash=100, positions=[first, second])
    with pytest.raises(ValueError, match="symbols must be unique"):
        PortfolioMonitor().snapshot(
            cash=100, positions=[first, second], max_holdings=2
        )


def test_portfolio_monitor_rejects_invalid_cash_or_position():
    with pytest.raises(ValueError, match="cash must be nonnegative"):
        PortfolioMonitor().snapshot(cash=-1, positions=[])
    with pytest.raises(ValueError, match="shares must be a positive integer"):
        PortfolioPosition("NABIL", 0, Decimal("10"), Decimal("10"))
