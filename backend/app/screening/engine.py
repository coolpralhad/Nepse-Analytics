"""Explainable, configurable screening rules over calculated observations."""

from dataclasses import dataclass
from enum import Enum
import math
from typing import Mapping, Sequence


class RuleStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class ScreeningRule:
    key: str
    operator: str
    threshold: float
    label: str | None = None
    rationale: str = ""

    def __post_init__(self):
        if not self.key or not self.key.strip():
            raise ValueError("rule key must not be empty")
        if self.operator not in {"gt", "gte", "lt", "lte", "eq"}:
            raise ValueError("operator must be one of: gt, gte, lt, lte, eq")
        try:
            threshold = float(self.threshold)
        except (TypeError, ValueError) as exc:
            raise ValueError("threshold must be numeric and finite") from exc
        if not math.isfinite(threshold):
            raise ValueError("threshold must be numeric and finite")
        object.__setattr__(self, "threshold", threshold)


@dataclass(frozen=True)
class RuleEvaluation:
    key: str
    label: str
    operator: str
    threshold: float
    observed_value: float | None
    status: RuleStatus
    rationale: str


@dataclass(frozen=True)
class ScreeningResult:
    symbol: str | None
    complete: bool
    meets_all_rules: bool
    evaluations: tuple[RuleEvaluation, ...]

    @property
    def unavailable_rules(self) -> tuple[str, ...]:
        return tuple(
            item.key for item in self.evaluations
            if item.status is RuleStatus.UNAVAILABLE
        )

    @property
    def failed_rules(self) -> tuple[str, ...]:
        return tuple(
            item.key for item in self.evaluations
            if item.status is RuleStatus.FAILED
        )


class ScreeningEngine:
    """Evaluate explicit rules and retain each result for explanation."""

    _COMPARISONS = {
        "gt": lambda value, threshold: value > threshold,
        "gte": lambda value, threshold: value >= threshold,
        "lt": lambda value, threshold: value < threshold,
        "lte": lambda value, threshold: value <= threshold,
        "eq": lambda value, threshold: value == threshold,
    }

    def evaluate(
        self,
        observations: Mapping[str, float | int | None],
        rules: Sequence[ScreeningRule],
        *,
        symbol: str | None = None,
    ) -> ScreeningResult:
        if not rules:
            raise ValueError("at least one screening rule is required")
        keys = [rule.key for rule in rules]
        if len(keys) != len(set(keys)):
            raise ValueError("screening rule keys must be unique")

        evaluations: list[RuleEvaluation] = []
        for rule in rules:
            raw_value = observations.get(rule.key)
            value = self._numeric_value(raw_value)
            if value is None:
                status = RuleStatus.UNAVAILABLE
            elif self._COMPARISONS[rule.operator](value, rule.threshold):
                status = RuleStatus.PASSED
            else:
                status = RuleStatus.FAILED
            evaluations.append(RuleEvaluation(
                key=rule.key,
                label=rule.label or rule.key,
                operator=rule.operator,
                threshold=rule.threshold,
                observed_value=value,
                status=status,
                rationale=rule.rationale,
            ))

        complete = all(item.status is not RuleStatus.UNAVAILABLE for item in evaluations)
        meets_all_rules = complete and all(
            item.status is RuleStatus.PASSED for item in evaluations
        )
        return ScreeningResult(
            symbol=symbol.strip().upper() if symbol and symbol.strip() else None,
            complete=complete,
            meets_all_rules=meets_all_rules,
            evaluations=tuple(evaluations),
        )

    @staticmethod
    def _numeric_value(value: float | int | None) -> float | None:
        if value is None:
            return None
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return None
        return numeric if math.isfinite(numeric) else None
