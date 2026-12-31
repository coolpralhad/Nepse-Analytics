"""Command-line historical OHLCV import from ShareSansar."""

import argparse
import asyncio
from datetime import date

from sqlalchemy import select

from app.db.session import SessionLocal
from app.ingestion.providers.sharesansar import ShareSansarProvider
from app.ingestion.services.historical_import import (
    HistoricalOHLCVImportService,
)
from app.ingestion.services.company_master import CompanyMasterSyncService
from app.models.master import Security


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("date must use YYYY-MM-DD") from exc


def _month_chunks(start_date: date, end_date: date):
    current = start_date
    while current <= end_date:
        if current.month == 12:
            next_month = date(current.year + 1, 1, 1)
        else:
            next_month = date(current.year, current.month + 1, 1)
        chunk_end = min(end_date, date.fromordinal(next_month.toordinal() - 1))
        yield current, chunk_end
        current = date.fromordinal(chunk_end.toordinal() + 1)


async def _run_import(
    start_date: date,
    end_date: date,
    request_interval_seconds: float,
) -> int:
    with SessionLocal() as session:
        provider = ShareSansarProvider(
            request_interval_seconds=request_interval_seconds
        )
        symbols = list(
            session.scalars(select(Security.symbol).order_by(Security.symbol)).all()
        )
        if not symbols:
            company_records = await provider.fetch_company_master()
            sync_result = CompanyMasterSyncService(session).sync(company_records)
            print(
                "Seeded security master from ShareSansar: "
                f"companies_created={sync_result.companies_created}, "
                f"securities_created={sync_result.securities_created}"
            )
            symbols = list(
                session.scalars(
                    select(Security.symbol).order_by(Security.symbol)
                ).all()
            )
        if not symbols:
            raise RuntimeError("ShareSansar company list returned no securities")
        importer = HistoricalOHLCVImportService(session)
        totals = {"fetched": 0, "inserted": 0, "updated": 0, "skipped": 0, "failed": 0}
        errors = []
        for chunk_start, chunk_end in _month_chunks(start_date, end_date):
            result = await importer.import_range(
                provider, symbols, chunk_start, chunk_end
            )
            if (
                result.fetched == 0
                and result.failed == len(symbols)
                and result.errors
                and all(
                    error.message.startswith("Bulk provider fetch failed:")
                    for error in result.errors
                )
            ):
                print(
                    f"Stopped at {chunk_start}: bulk provider request failed: "
                    f"{result.errors[0].message}"
                )
                return 1
            for name in totals:
                totals[name] += getattr(result, name)
            errors.extend(result.errors)
            print(
                f"{chunk_start}..{chunk_end}: fetched={result.fetched}, "
                f"inserted={result.inserted}, updated={result.updated}, "
                f"skipped={result.skipped}, failed={result.failed}"
            )

        print(
            "Total: "
            + ", ".join(f"{name}={value}" for name, value in totals.items())
        )
        for error in errors[:100]:
            print(
                f"ERROR symbol={error.provider_symbol} date={error.trading_date}: "
                f"{error.message}"
            )
        if len(errors) > 100:
            print(f"... {len(errors) - 100} additional errors omitted")
        return 1 if totals["failed"] else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Import ShareSansar daily OHLCV for all local NEPSE securities."
    )
    parser.add_argument(
        "--start-date",
        required=True,
        type=_parse_date,
        help="first date to import (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--end-date",
        type=_parse_date,
        default=date.today(),
        help="last date to import (YYYY-MM-DD; defaults to today)",
    )
    parser.add_argument(
        "--request-interval-seconds",
        type=float,
        default=1.5,
        help="minimum spacing between page date-search requests (default: 1.5)",
    )
    args = parser.parse_args()
    if args.start_date > args.end_date:
        parser.error("--start-date must be on or before --end-date")
    if args.request_interval_seconds < 0:
        parser.error("--request-interval-seconds must not be negative")
    try:
        return asyncio.run(
            _run_import(
                args.start_date,
                args.end_date,
                args.request_interval_seconds,
            )
        )
    except Exception as exc:
        parser.exit(1, f"Import failed: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
