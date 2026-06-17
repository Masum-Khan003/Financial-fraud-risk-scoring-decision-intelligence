# tests/test_decision_engine.py
from backend.ml.decision_engine import get_decision, apply_rules


def test_decision_low():
    assert get_decision(0.10) == ("LOW", "APPROVE")


def test_decision_medium():
    assert get_decision(0.40) == ("MEDIUM", "MONITOR")


def test_decision_high():
    assert get_decision(0.65) == ("HIGH", "STEP_UP")


def test_decision_critical():
    assert get_decision(0.80) == ("CRITICAL", "BLOCK")


def test_decision_boundary_low_medium():
    assert get_decision(0.30) == ("MEDIUM", "MONITOR")


def test_decision_boundary_high_critical():
    assert get_decision(0.75) == ("CRITICAL", "BLOCK")


def test_rules_velocity_burst():
    features = {"txn_count_5min": 15}
    score, triggered = apply_rules(features, 0.20)
    assert "velocity_burst" in triggered
    assert score == 0.98


def test_rules_no_trigger():
    features = {"txn_count_5min": 2}
    score, triggered = apply_rules(features, 0.40)
    assert triggered == []
    assert score == 0.40


def test_rules_deescalate():
    features = {
        "is_recurring":    1,
        "TransactionAmt":  100.0,
        "txn_count_5min":  1,
    }
    score, triggered = apply_rules(features, 0.40)
    assert "trusted_recurring" in triggered
    assert score < 0.40