"""Position sizing from explicit capital, stop, and risk constraints."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_FLOOR


DEFAULT_CAPITAL_NPR = Decimal("1500000")


@dataclass(frozen=True)
class PositionSize:
    shares: int
    entry_price: Decimal
    stop_price: Decimal
    capital: Decimal
    risk_budget: Decimal
    position_value: Decimal
    planned_loss_at_stop: Decimal
    remaining_capital: Decimal
    risk_limited_shares: int
    allocation_limited_shares: int


class PositionSizer:
    """Calculate whole-share long position size under two explicit caps."""

    def calculate(
        self,
        *,
        entry_price: Decimal | int | float | str,
        stop_price: Decimal | int | float | str,
        risk_percent: Decimal | int | float | str,
        capital: Decimal | int | float | str = DEFAULT_CAPITAL_NPR,
        max_allocation_percent: Decimal | int | float | str = Decimal("100"),
    ) -> PositionSize:
        """Return shares capped by stop-risk budget and capital allocation.

        Transaction costs, slippage, taxes, and partial fills are excluded.
        This sizes one candidate position and does not manage an existing
        portfolio or enforce the portfolio's simultaneous-holdings limit.
        """
        entry = self._decimal(entry_price, "entry_price")
        stop = self._decimal(stop_price, "stop_price")
        funds = self._decimal(capital, "capital")
        risk_pct = self._decimal(risk_percent, "risk_percent")
        allocation_pct = self._decimal(max_allocation_percent, "max_allocation_percent")
        if entry <= 0:
            raise ValueError("entry_price must be positive")
        if stop <= 0 or stop >= entry:
            raise ValueError("stop_price must be positive and below entry_price for a long position")
        if funds <= 0:
            raise ValueError("capital must be positive")
        if not Decimal("0") < risk_pct <= Decimal("100"):
            raise ValueError("risk_percent must be greater than 0 and at most 100")
        if not Decimal("0") < allocation_pct <= Decimal("100"):
            raise ValueError("max_allocation_percent must be greater than 0 and at most 100")

        risk_budget = funds * risk_pct / Decimal("100")
        allocation_budget = funds * allocation_pct / Decimal("100")
        risk_per_share = entry - stop
        risk_shares = int((risk_budget / risk_per_share).to_integral_value(rounding=ROUND_FLOOR))
        allocation_shares = int((allocation_budget / entry).to_integral_value(rounding=ROUND_FLOOR))
        shares = min(risk_shares, allocation_shares)
        position_value = entry * shares
        planned_loss = risk_per_share * shares
        return PositionSize(
            shares=shares,
            entry_price=entry,
            stop_price=stop,
            capital=funds,
            risk_budget=risk_budget,
            position_value=position_value,
            planned_loss_at_stop=planned_loss,
            remaining_capital=funds - position_value,
            risk_limited_shares=risk_shares,
            allocation_limited_shares=allocation_shares,
        )

    @staticmethod
    def _decimal(value: Decimal | int | float | str, name: str) -> Decimal:
        try:
            result = Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{name} must be a finite number") from exc
        if not result.is_finite():
            raise ValueError(f"{name} must be a finite number")
        return result
