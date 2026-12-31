"""Explainable market and sector breadth over consecutive trading sessions."""

from datetime import date

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.market_data import DailyOHLCV
from app.models.master import Company, Sector, Security


SUMMARY_COLUMNS = [
    "trading_date",
    "context_type",
    "sector_name",
    "observations",
    "advances",
    "declines",
    "unchanged",
    "equal_weighted_return",
    "median_return",
]


class MarketContextService:
    """Summarize cross-sectional breadth without fabricating daily bars.

    A security contributes a return only when it has a close on both the
    current and immediately preceding market dates represented in the DB.
    Sector rows use the current security-master sector classification.
    """

    def __init__(self, session: Session):
        self.session = session

    def summarize(self, start_date: date, end_date: date) -> pd.DataFrame:
        """Return market and sector breadth for a bounded date interval."""
        if start_date > end_date:
            raise ValueError("start_date must be on or before end_date")

        market_dates = list(self.session.scalars(
            select(DailyOHLCV.trading_date)
            .where(
                DailyOHLCV.trading_date >= start_date,
                DailyOHLCV.trading_date <= end_date,
            )
            .distinct()
            .order_by(DailyOHLCV.trading_date)
        ).all())
        if not market_dates:
            return pd.DataFrame(columns=SUMMARY_COLUMNS)

        prior_market_date = self.session.scalar(
            select(func.max(DailyOHLCV.trading_date)).where(
                DailyOHLCV.trading_date < start_date
            )
        )
        query_start = prior_market_date or market_dates[0]
        rows = self.session.execute(
            select(
                DailyOHLCV.security_id,
                DailyOHLCV.trading_date,
                DailyOHLCV.close_price,
                Sector.name,
            )
            .join(Security, DailyOHLCV.security_id == Security.id)
            .join(Company, Security.company_id == Company.id)
            .outerjoin(Sector, Company.sector_id == Sector.id)
            .where(
                DailyOHLCV.trading_date >= query_start,
                DailyOHLCV.trading_date <= end_date,
                Security.exchange == "NEPSE",
            )
            .order_by(DailyOHLCV.trading_date, DailyOHLCV.security_id)
        ).all()
        prices = pd.DataFrame(
            [
                {
                    "security_id": row.security_id,
                    "trading_date": row.trading_date,
                    "close": float(row.close_price),
                    "sector_name": row.name,
                }
                for row in rows
            ],
            columns=["security_id", "trading_date", "close", "sector_name"],
        )

        calendar = ([prior_market_date] if prior_market_date is not None else []) + market_dates
        expected_previous = {
            current: previous
            for previous, current in zip(calendar, calendar[1:])
        }
        prices["previous_date"] = prices.groupby("security_id")["trading_date"].shift(1)
        prices["previous_close"] = prices.groupby("security_id")["close"].shift(1)
        prices["expected_previous_date"] = prices["trading_date"].map(expected_previous)
        comparable = prices.loc[
            prices["trading_date"].between(start_date, end_date)
            & prices["previous_date"].eq(prices["expected_previous_date"])
            & prices["expected_previous_date"].notna()
        ].copy()
        comparable["return"] = comparable["close"] / comparable["previous_close"] - 1
        comparable["sector_name"] = comparable["sector_name"].fillna("Unclassified")

        summaries: list[dict[str, object]] = []
        for trading_date in market_dates:
            day = comparable.loc[comparable["trading_date"] == trading_date]
            summaries.append(self._summarize_group(day, trading_date, "market", None))
            for sector_name, sector_day in day.groupby("sector_name", sort=True):
                summaries.append(
                    self._summarize_group(sector_day, trading_date, "sector", sector_name)
                )
        return pd.DataFrame(summaries, columns=SUMMARY_COLUMNS)

    @staticmethod
    def _summarize_group(
        rows: pd.DataFrame,
        trading_date: date,
        context_type: str,
        sector_name: str | None,
    ) -> dict[str, object]:
        returns = rows["return"]
        return {
            "trading_date": trading_date,
            "context_type": context_type,
            "sector_name": sector_name,
            "observations": int(len(returns)),
            "advances": int((returns > 0).sum()),
            "declines": int((returns < 0).sum()),
            "unchanged": int((returns == 0).sum()),
            "equal_weighted_return": float(returns.mean()) if len(returns) else None,
            "median_return": float(returns.median()) if len(returns) else None,
        }
