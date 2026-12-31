"""Evaluate configured screens against a security's latest indicator row."""

from datetime import date
from typing import Sequence

from sqlalchemy.orm import Session

from app.analytics.service import TechnicalAnalysisService
from app.screening.engine import ScreeningEngine, ScreeningResult, ScreeningRule


class SecurityScreeningService:
    """Compose stored OHLCV analytics with explainable screening rules."""

    def __init__(self, session: Session):
        self.analytics = TechnicalAnalysisService(session)
        self.engine = ScreeningEngine()

    def evaluate_security(
        self,
        symbol: str,
        rules: Sequence[ScreeningRule],
        *,
        start_date: date | None = None,
        as_of: date | None = None,
        sma_window: int = 20,
        ema_window: int = 20,
        rsi_window: int = 14,
        atr_window: int = 14,
        volatility_window: int = 20,
        periods_per_year: int = 252,
    ) -> ScreeningResult:
        """Evaluate the latest available row up to `as_of` for one symbol."""
        if not rules:
            raise ValueError("at least one screening rule is required")
        frame = self.analytics.analyze_security(
            symbol,
            start_date=start_date,
            end_date=as_of,
            sma_window=sma_window,
            ema_window=ema_window,
            rsi_window=rsi_window,
            atr_window=atr_window,
            volatility_window=volatility_window,
            periods_per_year=periods_per_year,
        )
        observations = frame.iloc[-1].to_dict() if not frame.empty else {}
        return self.engine.evaluate(observations, rules, symbol=symbol)
