# Market Data Ingestion Pipeline

This guide describes the provider-independent OHLCV workflow and the current
ShareSansar reconciliation state.

## Components

- `MarketDataProvider` defines the asynchronous provider contract.
- `ProviderOHLCVRecord` validates prices, OHLC relationships, volume, and
  turnover before persistence.
- `MarketDataIngestionService` resolves a unique NEPSE security and persists
  normalized records with provider provenance.
- `HistoricalOHLCVImportService` processes multiple symbols and aggregates
  insert, update, skip, and failure counts.
- `ShareSansarProvider` queries the public date-filtered page by trading date.
- `app.ingestion.import_historical` is the monthly-chunk command-line entry
  point.
- Alembic manages schema changes. Current database and repository revision is
  `c45f4ef2239a`, which adds the fundamentals observation table.

## Matching and ingestion behavior

1. Requested symbols are trimmed and uppercased.
2. Provider symbols map case-insensitively to exactly one local `NEPSE`
   security. Unknown or ambiguous mappings are reported.
3. Mismatched symbols and records outside the requested dates are rejected.
4. Invalid OHLCV rows are rejected; their source values are not repaired or
   forward-filled.
5. Duplicate dates within one provider response keep the last occurrence.
6. Identical OHLCV values are counted as skipped. Provider provenance is
   refreshed; corrected OHLCV values update the row.
7. A failed transaction rolls back that symbol's batch. Other symbols can
   succeed independently.

Each stored row retains `provider_name`, `source_url`, and `retrieved_at`.
Database `created_at` and `updated_at` remain separate local timestamps.

## Historical reconciliation checkpoint

The non-EIC date-by-date ShareSansar comparison over 2010-01-03 through
2026-12-23 completed. EIC was excluded by user direction. Valid missing source
rows were inserted. Remaining differences include invalid source OHLC rows,
failed date requests, and symbols without a resolvable local security record.

The database currently contains 575,813 OHLCV rows, including 575,328 rows for
non-EIC securities. These counts include the historical data already present
before the last reconciliation run.

## Tests

From the `backend` directory:

```powershell
..\.venv\Scripts\python.exe -m pytest .\tests
```

The suite has 52 passing tests when the PostgreSQL integration test receives
`NEPSE_TEST_DATABASE_URL`. That test creates a randomized temporary schema and
drops it at teardown. Without the variable, the PostgreSQL-specific test is
skipped; the Alembic revision regression check still runs.

## Historical import CLI

Run a small range first and inspect the printed counts:

```powershell
..\.venv\Scripts\python.exe -m app.ingestion.import_historical --start-date 2026-12-01 --end-date 2026-12-23
```

The CLI defaults to 1.5 seconds between ShareSansar date requests and runs in
calendar-month chunks. The non-EIC reconciliation used a targeted filter; the
current CLI does not expose an EIC exclusion option.

## Database migration

Check the applied revision and pending model changes:

```powershell
..\.venv\Scripts\python.exe -m alembic current
..\.venv\Scripts\python.exe -m alembic check
```

The fundamentals migration `c45f4ef2239a` is applied locally. Review future
migration files before applying them to another database.
