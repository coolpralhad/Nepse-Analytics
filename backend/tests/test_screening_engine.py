import pytest

from app.screening.engine import RuleStatus, ScreeningEngine, ScreeningRule


def test_screening_engine_returns_each_passed_rule_and_normalizes_symbol():
    rules = [
        ScreeningRule("rsi_14", "lt", 70, label="RSI below ceiling", rationale="Avoid overheated readings."),
        ScreeningRule("sma_20", "gte", 100),
    ]
    result = ScreeningEngine().evaluate(
        {"rsi_14": 55, "sma_20": 100}, rules, symbol=" nabil "
    )

    assert result.symbol == "NABIL"
    assert result.complete is True
    assert result.meets_all_rules is True
    assert [item.status for item in result.evaluations] == [
        RuleStatus.PASSED, RuleStatus.PASSED
    ]
    assert result.evaluations[0].rationale == "Avoid overheated readings."


def test_screening_engine_reports_failed_and_unavailable_rules_separately():
    rules = [
        ScreeningRule("rsi_14", "lt", 40),
        ScreeningRule("atr_14", "gt", 0),
        ScreeningRule("sma_20", "gte", 100),
    ]
    result = ScreeningEngine().evaluate(
        {"rsi_14": 55, "atr_14": float("nan")}, rules
    )

    assert result.complete is False
    assert result.meets_all_rules is False
    assert result.failed_rules == ("rsi_14",)
    assert result.unavailable_rules == ("atr_14", "sma_20")
    assert result.evaluations[1].observed_value is None


def test_screening_engine_rejects_empty_or_duplicate_rules():
    engine = ScreeningEngine()
    rule = ScreeningRule("close", "gt", 0)
    with pytest.raises(ValueError, match="at least one"):
        engine.evaluate({"close": 10}, [])
    with pytest.raises(ValueError, match="unique"):
        engine.evaluate({"close": 10}, [rule, rule])


def test_screening_rule_rejects_unknown_operator_or_nonfinite_threshold():
    with pytest.raises(ValueError, match="operator must be"):
        ScreeningRule("close", "ne", 0)
    with pytest.raises(ValueError, match="numeric and finite"):
        ScreeningRule("close", "gt", float("inf"))
