"""Portfolio valuation and P&L snapshots with an explicit holdings cap."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Sequence


MoneyLike = Decimal | int | float | str


def _money(value: MoneyLike, name: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not result.is_finite():
        raise ValueError(f"{name} must be a finite number")
    return result


@dataclass(frozen=True)
class PortfolioPosition:
    symbol: str
    shares: int
    average_entry_price: Decimal
    current_price: Decimal

    def __post_init__(self):
        if not self.symbol or not self.symbol.strip():
            raise ValueError("symbol must not be empty")
        if isinstance(self.shares, bool) or not isinstance(self.shares, int) or self.shares <= 0:
            raise ValueError("shares must be a positive integer")
        entry = _money(self.average_entry_price, "average_entry_price")
        current = _money(self.current_price, "current_price")
        if entry <= 0 or current <= 0:
            raise ValueError("position prices must be positive")
        object.__setattr__(self, "symbol", self.symbol.strip().upper())
        object.__setattr__(self, "average_entry_price", entry)
        object.__setattr__(self, "current_price", current)

    @property
    def cost_basis(self) -> Decimal:
        return self.average_entry_price * self.shares

    @property
    def market_value(self) -> Decimal:
        return self.current_price * self.shares

    @property
    def unrealized_pnl(self) -> Decimal:
        return self.market_value - self.cost_basis


@dataclass(frozen=True)
class PortfolioSnapshot:
    cash: Decimal
    positions: tuple[PortfolioPosition, ...]
    realized_pnl: Decimal
    cost_basis: Decimal
    market_value: Decimal
    unrealized_pnl: Decimal
    total_equity: Decimal
    total_pnl: Decimal


class PortfolioMonitor:
    """Build an in-memory portfolio valuation without applying fee models."""

    def snapshot(
        self,
        *,
        cash: MoneyLike,
        positions: Sequence[PortfolioPosition],
        realized_pnl: MoneyLike = Decimal("0"),
        max_holdings: int = 1,
    ) -> PortfolioSnapshot:
        if isinstance(max_holdings, bool) or not isinstance(max_holdings, int) or max_holdings < 1:
            raise ValueError("max_holdings must be a positive integer")
        if len(positions) > max_holdings:
            raise ValueError("portfolio exceeds max_holdings")
        symbols = [position.symbol for position in positions]
        if len(symbols) != len(set(symbols)):
            raise ValueError("portfolio symbols must be unique")

        cash_value = _money(cash, "cash")
        realized = _money(realized_pnl, "realized_pnl")
        if cash_value < 0:
            raise ValueError("cash must be nonnegative")
        normalized_positions = tuple(positions)
        cost_basis = sum((position.cost_basis for position in normalized_positions), Decimal("0"))
        market_value = sum((position.market_value for position in normalized_positions), Decimal("0"))
        unrealized = market_value - cost_basis
        return PortfolioSnapshot(
            cash=cash_value,
            positions=normalized_positions,
            realized_pnl=realized,
            cost_basis=cost_basis,
            market_value=market_value,
            unrealized_pnl=unrealized,
            total_equity=cash_value + market_value,
            total_pnl=realized + unrealized,
        )
