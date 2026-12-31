# Analytics Engine

The first analytics layer is implemented as pure Pandas calculations plus
SQLAlchemy query services inside the existing modular monolith. Calculations
use stored OHLCV rows and do not create synthetic trading sessions.

## Technical indicators

`TechnicalAnalysisService.analyze_security()` reads one security's bars in
trading-date order and returns OHLCV with selected indicator columns. Windows
are explicit function arguments. The returned frame includes only rows stored
in `daily_ohlcv`.

- **SMA:** waits for a full window of consecutive non-missing prices.
- **EMA:** uses `alpha=2/(window+1)` and waits until `window` observations;
  missing rows remain missing and are not filled.
- **RSI:** uses Wilder smoothing with `alpha=1/window`; warmup requires
  `window` price changes. Flat sequences return 50, gains without losses 100,
  and losses without gains 0.
- **OBV:** adds volume on an up close, subtracts it on a down close, and holds
  on an unchanged close. Missing rows return missing and add no volume.
- **ATR:** true range uses high/low and the immediately previous stored close.
  The initial ATR is the arithmetic mean of the first `window` valid true
  ranges; later values use Wilder recursion. Incomplete bars return missing
  without changing the smoothing state.
- **Daily return:** compares adjacent stored closes. A missing close leaves its
  own return and the next adjacent return missing.
- **Annualized volatility:** uses sample standard deviation of a complete
  rolling return window, multiplied by `sqrt(252)` by default.

Prices must be finite and positive where present, and indicator windows must
be positive integers (volatility needs at least two returns).

## Market and sector context

`MarketContextService.summarize(start_date, end_date)` returns one market row
and sector rows for dates in the requested interval. It reports observation
count, advances, declines, unchanged securities, equal-weighted return, and
median return.

A security contributes only if it has a close on both that date and the
immediately preceding date represented in the database. A security missing
that prior session is omitted instead of forward-filled. Equal-weighted
returns are a descriptive breadth measure, not an official NEPSE index. Sector
rows use the current security-master classification, so they do not represent
historical sector membership changes.

## Current limits and next decisions

No fundamental provider is integrated yet. Fundamental metric and fiscal
period labels are retained as provider supplied; a shared metric taxonomy is
needed before combining providers or calculating ratios. Market breadth does
not substitute for an official index series or market-cap weighting.

The backend test suite currently has 71 passing tests, including API coverage,
isolated PostgreSQL integration checks, and Alembic revision coverage.

## Technical-analysis API

`GET /analytics/securities/{symbol}/technical` exposes the technical-analysis
service through FastAPI. It supports optional `start_date` and `end_date`
filters plus configurable SMA, EMA, RSI, ATR, volatility, and periods-per-year
parameters. Missing indicator values are returned as JSON `null` rather than
floating-point NaN values.

The endpoint returns `404` for an unknown or ambiguous NEPSE symbol, `422` for
invalid date ranges or indicator parameters, and `200` with an empty `rows`
list for a known security with no stored OHLCV in the requested range.

## Screening primitives

`ScreeningEngine` evaluates caller-supplied `ScreeningRule` values against a
calculated row. It returns a pass/fail/unavailable status for each rule and
only reports that all rules pass when every required observation is available.
It has no embedded thresholds or buy/sell output. See `SCREENING.md` for the
rule contract.

