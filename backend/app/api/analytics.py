"""Analytics API routes."""

from datetime import date
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.analytics.service import TechnicalAnalysisService
from app.api.dependencies import get_db


router = APIRouter(prefix="/analytics", tags=["analytics"])


def _json_safe_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert a Pandas frame to JSON-safe records, preserving missing values."""
    safe_frame = frame.copy()
    safe_frame = safe_frame.where(pd.notna(safe_frame), None)
    records = safe_frame.to_dict(orient="records")
    return [
        {
            key: value.isoformat() if isinstance(value, date) else value
            for key, value in record.items()
        }
        for record in records
    ]


@router.get("/securities/{symbol}/technical")
def technical_analysis(
    symbol: str,
    start_date: date | None = None,
    end_date: date | None = None,
    sma_window: int = Query(default=20, ge=1),
    ema_window: int = Query(default=20, ge=1),
    rsi_window: int = Query(default=14, ge=1),
    atr_window: int = Query(default=14, ge=1),
    volatility_window: int = Query(default=20, ge=2),
    periods_per_year: int = Query(default=252, ge=1),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return persisted OHLCV and reproducible technical indicators."""
    try:
        frame = TechnicalAnalysisService(session).analyze_security(
            symbol,
            start_date=start_date,
            end_date=end_date,
            sma_window=sma_window,
            ema_window=ema_window,
            rsi_window=rsi_window,
            atr_window=atr_window,
            volatility_window=volatility_window,
            periods_per_year=periods_per_year,
        )
    except ValueError as exc:
        message = str(exc)
        if message.startswith("No unique NEPSE security"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=message)

    normalized_symbol = symbol.strip().upper()
    return {
        "symbol": normalized_symbol,
        "start_date": start_date.isoformat() if start_date else None,
        "end_date": end_date.isoformat() if end_date else None,
        "row_count": len(frame),
        "rows": _json_safe_records(frame),
    }
