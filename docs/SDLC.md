# NEPSE Analytics Engine --- SDLC & Delivery Plan

**Document:** Software Development Life Cycle (SDLC) Plan\
**Version:** 1.0\
**Status:** Working baseline\
**Market:** Nepal Stock Exchange (NEPSE)\
**Checkpoint:** 2026-12-31

## 1. Purpose

This document records the agreed development lifecycle, frozen
architecture baseline, delivery roadmap, quality gates, and current
implementation checkpoint for the NEPSE Analytics Engine.

The initial product is for personal NEPSE swing-trading analytics, with
a possible future audience of 2--10 users.

## 2. Product scope

### Objectives

-   Maintain company, sector, and security reference data.
-   Ingest and validate historical daily OHLCV market data.
-   Store fundamental data with source provenance.
-   Calculate technical and fundamental analytics.
-   Screen securities and produce explainable signals.
-   Support risk management, backtesting, and portfolio monitoring.

### Initial trading assumptions

-   Capital assumption: NPR 1,500,000.
-   Style: aggressive swing trading.
-   Maximum simultaneous holdings: 1.
-   Strategy: combination of technical, fundamental, and market-context
    analysis.

These are analytical assumptions, not performance guarantees.

### MVP exclusions

-   No automatic brokerage execution.
-   No unauthorized scraping or circumvention of provider restrictions.
-   No assumption that free intraday data is available.
-   No guarantee of data completeness or trading outcomes.

## 3. Frozen technology and architecture baseline

  -----------------------------------------------------------------------
  Layer                               Technology
  ----------------------------------- -----------------------------------
  Frontend                            Next.js + TypeScript

  Backend                             Python + FastAPI

  Database                            PostgreSQL

  ORM and migrations                  SQLAlchemy + Alembic

  Data processing                     Pandas + NumPy

  Architecture                        Modular monolith

  Deployment                          Local first; cloud later

  Data strategy                       Provider-independent adapters;
                                      free-first, permitted sources
  -----------------------------------------------------------------------

### Architecture principles

1.  Keep a modular monolith; do not introduce microservices for the MVP.
2.  Keep provider-specific code behind a stable adapter interface.
3.  Normalize provider data before persistence.
4.  Preserve source identity and retrieval/ingestion timestamps where
    applicable.
5.  Keep secrets out of source control and logs.
6.  Prefer open-source tools and free permitted data sources.
7.  Manage schema changes through Alembic; preserve applied migration
    history.
8.  Architecture or technology changes require an explicit change
    request. Material architecture changes require an Architecture
    Decision Record (ADR).

## 4. SDLC methodology

Use iterative, sprint-based delivery with small, verifiable increments.

### Lifecycle stages

1.  **Discover and specify:** define user stories, acceptance criteria,
    assumptions, and exclusions.
2.  **Design:** agree on models, interfaces, dependencies, and failure
    handling.
3.  **Implement:** make small, reviewable changes within the existing
    architecture.
4.  **Verify:** run focused tests, relevant regression tests, migration
    checks, and smoke tests.
5.  **Integrate:** preserve a working application state and use
    reviewable Git changes.
6.  **Document and release:** update setup instructions, decisions,
    limitations, and release notes.
7.  **Operate and improve:** monitor ingestion quality, errors, and data
    freshness.

### Definition of Ready

A story is ready when it has a clear outcome, scope, acceptance
criteria, known dependencies, an architecture-consistent design, and a
verification plan.

### Definition of Done

A story is done only when acceptance criteria are met, relevant tests
pass, migrations are reviewed and applied where needed, secrets are
protected, error handling is adequate, documentation is updated, and the
user has reviewed the result.

## 5. Repository and environment

Project root:

`D:\Personal\Works\Nepal\nepse-analytics`

Known backend structure:

``` text
nepse-analytics/
â”œâ”€â”€ .env                         # local secrets; never commit
â”œâ”€â”€ .venv/
â””â”€â”€ backend/
    â”œâ”€â”€ alembic.ini
    â”œâ”€â”€ app/
    â”‚   â”œâ”€â”€ core/
    â”‚   â”œâ”€â”€ db/
    â”‚   â”œâ”€â”€ models/
    â”‚   â””â”€â”€ ingestion/
    â”‚       â”œâ”€â”€ providers/
    â”‚       â”œâ”€â”€ schemas/
    â”‚       â””â”€â”€ services/
    â”œâ”€â”€ migrations/
    â”‚   â””â”€â”€ versions/
    â””â”€â”€ tests/
```

This is the known backend structure, not a claim that all planned
frontend/backend modules already exist.

Environment facts confirmed during development:

-   Windows, PowerShell, and VS Code.
-   Python 3.13 virtual environment at project root: `.venv`.
-   PostgreSQL 17.4 installed locally.
-   Database name: `nepse_analytics`.
-   PostgreSQL service observed as `postgresql-x64-17`.
-   `.env` is at project root.
-   Never place credentials in this document, source code, fixtures, or
    commits.

## 6. Delivery roadmap

### Phase 1 --- Data foundation

**Goal:** reliable reference data, provider contracts, and historical
daily market-data ingestion.

Sprint 1 stories:

  ------------------------------------------------------------------------------
  ID           User story            Priority           Points Status at
                                                               checkpoint
  ------------ ------------- ---------------- ---------------- -----------------
  US-001       Initialize                  P0                2 Reported complete
               Git                                             
               repository                                      
               and project                                     
               structure                                       

  US-002       Configure                   P0                2 Reported complete
               Python                                          
               development                                     
               environment                                     

  US-003       Configure                   P0                3 Reported complete
               PostgreSQL                                      

  US-004       Design                      P0                3 Implemented;
               company                                         migration applied
               master schema                                   

  US-005       Implement                   P0                5 Implemented; 4
               provider                                        tests reported
               adapter                                         passing
               interface                                       

  US-006       Implement                   P0                5 Implemented; migration applied; mock tests passing
               market data                                     
               ingestion                                       

  US-007       Implement                   P0                5 Implemented; schema and pipeline validation covered by passing tests

  US-008       Import                      P0                5 Non-EIC ShareSansar count reconciliation completed; valid missing rows were imported; invalid source rows, request failures, and unresolved provider symbols remain

  US-009       Automated                   P0                3 59 tests pass, including PostgreSQL integration and the Alembic revision check

  US-010       Document                    P1                2 Pipeline guide added; user review pending
  ------------------------------------------------------------------------------

**Phase 1 acceptance outcomes**

-   Company, sector, and security master data are represented
    consistently.
-   Provider adapters conform to a stable interface.
-   Daily OHLCV can be fetched, normalized, mapped, validated, and
    persisted.
-   Duplicate `(security_id, trading_date)` records are prevented.
-   Re-ingestion and provider corrections have explicit, tested
    behavior.
-   Source and retrieval/ingestion provenance are retained.
-   Tests cover success, invalid data, missing symbols, duplicates, and
    transaction rollback.

### Phase 2 --- Fundamentals foundation

-   Define normalized fundamental data models and metric conventions.
-   Support provider adapters without coupling domain models to one source.
-   Track fiscal period, reported date, currency, provider, and retrieval metadata.
-   Validate missing, duplicate, and inconsistent observations.
-   Document source limitations and update frequency.

**Implementation checkpoint (2026-12-29):** The provider-normalized
observation model, ingestion service, and input validation are implemented.
Alembic revision `c45f4ef2239a` is applied locally. Fiscal period and metric
labels remain provider-defined; cross-provider mapping awaits a documented
taxonomy. Currency uses a three-letter code (default `NPR`), reported date is
optional, and retrieval time is required. Identical values are skipped while
provenance refreshes; corrections update the observation. Unit and PostgreSQL
integration tests pass, and Alembic reports no schema drift.

### Phase 3 --- Analytics engine

-   Historical price and volume calculations.
-   Technical indicators and trend/momentum measures.
-   Fundamental ratios where source data supports them.
-   Sector and overall market context.
-   Reproducible calculations with explicit lookback windows and
    missing-data behavior.
-   Unit tests against known sample inputs.

**Implementation checkpoint (2026-12-29, in progress):** Implemented SMA,
EMA, RSI, daily returns, annualized rolling volatility, OBV, Wilder ATR, and
market/sector breadth summaries. `TechnicalAnalysisService` composes indicators
from persisted OHLCV. `MarketContextService` counts advances, declines, and
unchanged securities and reports equal-weighted and median returns only when
rows exist on consecutive database trading sessions. Sector summaries use
current master classifications. The full suite passes, including PostgreSQL
integration coverage.

### Phase 4 --- Screening and explainable signals

-   Configurable screening criteria.
-   Combined technical, fundamental, and market-context filters.
-   Explainable signal components rather than opaque buy/sell labels.
-   Display data freshness and limitations.
-   Never imply that a signal guarantees profit.

**Implementation checkpoint (2026-12-29, in progress):** `ScreeningEngine`
evaluates explicit caller-provided rules, and `SecurityScreeningService`
composes them with the latest calculated OHLCV row. Each rule explains its
value, threshold, and status; missing observations are unavailable. No default
thresholds or buy/sell labels are embedded. Saved screens and API integration
remain future work.

### Phase 5 --- Risk management, backtesting, and portfolio monitoring

-   Position sizing and risk calculations.
-   Stop/exit planning and exposure constraints.
-   Backtesting with documented assumptions, transaction costs, and data
    limitations.
-   Portfolio positions, cash, realized/unrealized P&L, and performance
    monitoring.
-   Respect the initial one-holding constraint unless explicitly
    changed.

### Phase 6 --- Frontend and user experience

-   Dashboard and market overview.
-   Company/security pages.
-   Screener and signal explanation views.
-   Charts and historical data views.
-   Portfolio and risk views.
-   Clear source, freshness, and limitation indicators.

Frontend work may overlap when stable APIs are available; it must not
force premature data-architecture changes.

### Phase 7 --- Hardening and deployment

-   Configuration and secret management.
-   Database backup/restore procedure.
-   Logging, health checks, and operational monitoring.
-   Authentication and authorization appropriate to intended users.
-   Automated test/build pipeline.
-   Deployment and rollback documentation.
-   Cloud cost review before selecting services.

## 7. Completed story --- US-006 Market Data Ingestion Service

### Scope

1.  Accept a `MarketDataProvider`, symbol, and date range.
2.  Fetch records asynchronously through `fetch_daily_ohlcv`.
3.  Resolve provider symbols to local `Security` records.
4.  Validate and normalize records.
5.  Persist through the existing synchronous SQLAlchemy session.
6.  Prevent duplicates for the same security and trading date.
7.  Define how corrected historical records update existing rows.
8.  Commit successful work and roll back failed transactions.
9.  Return structured ingestion counts and error information.

### Existing components confirmed

-   `backend/app/ingestion/providers/base.py`: asynchronous
    `MarketDataProvider`.
-   `backend/app/ingestion/schemas/market_data.py`: Pydantic provider
    schemas, including `ProviderOHLCVRecord` and `ProviderMetadata`.
-   `backend/app/models/market_data.py`: `DailyOHLCV` SQLAlchemy model.
-   `backend/app/db/session.py`: synchronous SQLAlchemy engine and
    `SessionLocal`.
-   `backend/app/ingestion/services/market_data.py`: file existed and
    was empty at last inspection.
-   `backend/app/ingestion/services/__init__.py`: file existed and was
    empty at last inspection.

### Database checkpoint

Current confirmed Alembic revision:

`c45f4ef2239a (head)`

Known migrations:

-   `fdc833d6d640`: company master schema.
-   `83fc7a750dee`: daily OHLCV table.
-   `b720c4fe911a`: provider retrieval timestamp on daily OHLCV.
-   `c45f4ef2239a`: fundamental observations table.

The OHLCV table has a unique constraint on
`(security_id, trading_date)`, price/volume/turnover checks, and a
foreign key to `securities.id`.

**Migration caution:** inspect the current repository and Alembic state
before changing models. Do not assume proposed timestamp fields were
implemented unless verified. For model changes, create and review a new
migration. Never rewrite an already-applied migration.

### US-006 verification checklist

-   [x] Service uses the existing provider interface.
-   [x] Symbol matching is deterministic and handles unknown symbols.
-   [x] Invalid records follow an explicit reject/report policy.
-   [x] Duplicate records within one provider response are handled.
-   [x] Re-ingestion does not create duplicate rows.
-   [x] Corrected historical values follow an explicit update policy.
-   [x] Transaction rollback is tested.
-   [x] Result counts distinguish inserted, updated, skipped, and failed
    records.
-   [x] Mock-provider tests pass.
-   [x] No real provider is integrated until the mock workflow is
    verified.

## 8. Data quality and provenance

-   Preserve raw provider payloads when permitted and useful.
-   Use appropriate decimal/numeric types for financial prices and
    turnover.
-   Record provider identity and source URL where available.
-   Distinguish provider retrieval time from local ingestion/update
    time.
-   Validate OHLC relationships, nonnegative volume/turnover, date
    range, symbol mapping, and duplicates.
-   Treat missing values explicitly; do not invent or silently
    forward-fill observations.
-   Log enough context to investigate failures, without credentials.
-   Respect provider terms, rate limits, and permitted use.

## 9. Testing strategy

  -----------------------------------------------------------------------
  Test level                          Purpose
  ----------------------------------- -----------------------------------
  Unit tests                          Schemas, normalization,
                                      calculations, and business rules

  Service tests                       Orchestration with mock providers
                                      and controlled sessions

  Database integration tests          Constraints, transactions, upserts,
                                      and migrations

  API tests                           FastAPI routes and response
                                      contracts

  Regression tests                    Protect completed functionality

  Manual smoke tests                  Startup, health endpoints, docs,
                                      and core workflows
  -----------------------------------------------------------------------

Run focused tests during implementation and the relevant full suite
before marking a story done. Inspect migrations before applying them.

## 10. Git and change management

-   Use small, descriptive commits at verified checkpoints.
-   Never commit `.env`, `.venv`, local database files, caches, or
    generated market-data dumps.
-   Keep migrations in version control.
-   Do not delete or edit applied migrations to change database history.
-   For material architecture changes, create an ADR recording context,
    options, decision, and consequences.
-   For scope changes, record the request, reason, impact, and approval
    before changing the frozen baseline.

## 11. Security and operations

-   Keep database credentials and API keys in local environment
    configuration or a secret store.
-   Never paste secrets into source control, logs, or AI prompts.
-   Use least-privilege database credentials where practical.
-   Validate external provider inputs.
-   Apply request timeouts and provider rate limits.
-   Make ingestion jobs observable and safe to retry.
-   Back up the database before risky schema or data operations.

## 12. AI-assisted development workflow

When using Codex in VS Code:

1.  Ask it to inspect the repository before editing.
2.  Provide one user story and acceptance criteria at a time.
3.  Require a plan listing intended file changes.
4.  Review the diff before accepting changes.
5.  Do not allow broad refactors or architecture changes without
    approval.
6.  Never expose `.env` values.
7.  Run tests and inspect actual output.
8.  Review Alembic migration files before applying them.
9.  Commit only after verification.
10. Keep this SDLC document synchronized with implementation.

Generated code is not complete until reviewed and tested.

## 13. Current project checkpoint

**Checkpoint date:** 2026-12-31

Reported complete:

-   PostgreSQL 17.4 installed and local `nepse_analytics` database created.
-   Python environment and dependencies installed; FastAPI health checks verified.
-   Company master, provider interface, and daily OHLCV ingestion implemented.
-   Non-EIC source reconciliation completed; valid missing rows were imported.
-   OHLCV database contains 575,813 rows, including 575,328 non-EIC rows.
-   Backend test suite: 59 passed, including PostgreSQL integration.
-   Database and repository Alembic head: `c45f4ef2239a`; `alembic check`
    reports no pending schema changes.

**Active:** Phase 3 analytics and Phase 4 screening are in progress. The Phase 2 persistence slice is implemented, migrated, and tested. The non-EIC ShareSansar reconciliation completed; valid missing rows were imported, while invalid rows, request failures, and unresolved provider symbols remain for review.

**Next actions:**

1.  Review the remaining invalid rows, request failures, and unresolved
    symbols in the per-scrip reconciliation output.
2.  Define canonical metric and fiscal-period conventions before adding a
    fundamentals provider or ratios.
3.  Continue market and sector context calculations with explicit session
    and missing-data rules.
4.  Expose stable analytics through APIs after the calculation contracts
    are reviewed.

## Technical-analysis API checkpoint

**Checkpoint date:** 2026-12-31

The `GET /analytics/securities/{symbol}/technical` endpoint is implemented.
It exposes persisted OHLCV and technical indicators, supports date and window
parameters, converts missing values to JSON null, and returns explicit 404 and
422 responses for unknown symbols and invalid requests. The API has focused
TestClient coverage and the full backend suite has 71 passing tests.

------------------------------------------------------------------------

**Document maintenance:** Update this file when a story is accepted,
sprint scope changes, an ADR is approved, or the architecture baseline
changes. Keep status evidence-based; do not mark work complete solely
because code was generated.









