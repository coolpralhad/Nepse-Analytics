# Explainable Screening

The first screening slice provides a configurable rule evaluator. It consumes
calculated observations and returns one evaluation per rule; it does not
assign a buy/sell label or choose default thresholds.

## Rule contract

Each `ScreeningRule` names an observation key, a comparison operator, and a
finite numeric threshold. Supported operators are `gt`, `gte`, `lt`, `lte`,
and `eq`. A rule may include a user-facing label and a rationale string.

`ScreeningEngine.evaluate()` returns:

- `passed` when the observation satisfies the rule;
- `failed` when a present value does not satisfy it;
- `unavailable` when the observation is absent, NaN, infinite, or not numeric.

A result meets all rules only when every rule has data and passes. Missing data
never counts as a pass. Results expose the individual rule, threshold,
observed value, and rationale so a caller can explain the outcome.

## Current scope

The engine supports caller-supplied rules and does not define RSI, moving
average, return, or volatility cutoffs. It also does not claim a result is a
trade recommendation. Screening APIs, saved rule sets, and user-specific
thresholds remain future work after the calculations and data conventions are
reviewed.

`SecurityScreeningService.evaluate_security()` loads one security's latest
stored OHLCV row up to an optional `as_of` date, calculates the technical
observations, and evaluates the configured rules. An unknown symbol raises an
error; a known security with no bars produces unavailable rule evaluations.
