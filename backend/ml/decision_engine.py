# backend/ml/decision_engine.py
import yaml
from pathlib import Path


# Default thresholds — overridable at runtime via PATCH /v1/threshold
DEFAULT_THRESHOLDS = {
    "low_to_medium":    0.30,
    "medium_to_high":   0.55,
    "high_to_critical": 0.75,
}

BAND_MAP = [
    (DEFAULT_THRESHOLDS["high_to_critical"], "CRITICAL", "BLOCK"),
    (DEFAULT_THRESHOLDS["medium_to_high"],   "HIGH",     "STEP_UP"),
    (DEFAULT_THRESHOLDS["low_to_medium"],    "MEDIUM",   "MONITOR"),
    (0.0,                                    "LOW",      "APPROVE"),
]


def get_decision(fraud_score: float,
                 thresholds: dict = None) -> tuple[str, str]:
    """
    Map fraud score to (risk_level, decision).
    Uses runtime thresholds if provided, else defaults.
    """
    t = thresholds or DEFAULT_THRESHOLDS
    if fraud_score >= t["high_to_critical"]:
        return "CRITICAL", "BLOCK"
    elif fraud_score >= t["medium_to_high"]:
        return "HIGH", "STEP_UP"
    elif fraud_score >= t["low_to_medium"]:
        return "MEDIUM", "MONITOR"
    else:
        return "LOW", "APPROVE"


def get_reason_codes(fraud_score: float,
                     features: dict) -> list[str]:
    """
    Generate human-readable reason codes from feature values.
    These are returned to the caller for every BLOCK/STEP_UP decision.
    """
    reasons = []

    amt = features.get("TransactionAmt", 0)
    if amt > 1000:
        reasons.append(f"High transaction amount: ${amt:.2f}")

    if features.get("is_night", 0) == 1:
        reasons.append("Transaction at unusual hour (night-time)")

    if features.get("D1_short", 0) == 1:
        reasons.append("Account created less than 30 days ago")

    r_email = features.get("R_emaildomain_fraud_rate", 0)
    if r_email > 0.10:
        reasons.append(
            f"Recipient email domain has elevated fraud rate "
            f"({r_email:.1%})"
        )

    card6 = features.get("card6_fraud_rate", 0)
    if card6 > 0.05:
        reasons.append("Card type associated with higher fraud rate")

    if fraud_score >= 0.75:
        reasons.append("ML model score indicates critical fraud risk")
    elif fraud_score >= 0.55:
        reasons.append("ML model score indicates elevated fraud risk")
    elif fraud_score >= 0.30:
        reasons.append("ML model score indicates moderate fraud risk")

    return reasons if reasons else ["Automated risk assessment"]


# Business rules engine — Gap #58
HARD_BLOCKS = [
    {
        "name":  "velocity_burst",
        "check": lambda f: f.get("txn_count_5min", 0) > 10,
        "override": 0.98,
        "reason": "More than 10 transactions in 5 minutes",
    },
]

SOFT_DEESCALATES = [
    {
        "name":      "trusted_recurring",
        "check":     lambda f: (f.get("is_recurring", 0) == 1
                                and f.get("TransactionAmt", 9999) < 500),
        "multiplier": 0.5,
    },
]


def apply_rules(features: dict,
                ml_score: float) -> tuple[float, list[str]]:
    """
    Apply business rules overlay on top of ML score.
    Hard blocks override score entirely.
    Soft de-escalations multiply score down.
    Returns (final_score, rules_triggered).
    """
    score = ml_score
    triggered = []

    for rule in HARD_BLOCKS:
        if rule["check"](features):
            triggered.append(rule["name"])
            score = rule["override"]
            return min(score, 1.0), triggered

    for rule in SOFT_DEESCALATES:
        if rule["check"](features):
            triggered.append(rule["name"])
            score *= rule["multiplier"]

    return min(score, 1.0), triggered