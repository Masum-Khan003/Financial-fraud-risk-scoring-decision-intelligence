# tests/test_predict.py
import pytest


def test_predict_valid_transaction(client, auth_token, sample_transaction):
    r = client.post(
        "/v1/predict",
        json=sample_transaction,
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert r.status_code == 200
    data = r.json()
    assert "fraud_score" in data
    assert "decision" in data
    assert "request_id" in data
    assert "latency_ms" in data
    assert data["decision"] in ["APPROVE", "MONITOR", "STEP_UP", "BLOCK"]
    assert 0.0 <= data["fraud_score"] <= 1.0
    assert data["degraded_mode"] is False


def test_predict_no_auth(client, sample_transaction):
    r = client.post("/v1/predict", json=sample_transaction)
    assert r.status_code == 401


def test_predict_invalid_token(client, sample_transaction):
    r = client.post(
        "/v1/predict",
        json=sample_transaction,
        headers={"Authorization": "Bearer invalid-token"},
    )
    assert r.status_code == 401


def test_predict_invalid_amount(client, auth_token):
    r = client.post(
        "/v1/predict",
        json={"transaction_id": "TXN-001", "amount": -50.0},
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert r.status_code == 422


def test_predict_missing_transaction_id(client, auth_token):
    r = client.post(
        "/v1/predict",
        json={"amount": 100.0},
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert r.status_code == 422


def test_predict_response_schema(client, auth_token, sample_transaction):
    """Contract test — response must match PredictResponse schema."""
    r = client.post(
        "/v1/predict",
        json=sample_transaction,
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert r.status_code == 200
    data = r.json()
    required_fields = [
        "transaction_id", "request_id", "fraud_score",
        "risk_level", "decision", "reasons", "rules_triggered",
        "model_version", "threshold_used", "latency_ms",
        "degraded_mode", "timestamp",
    ]
    for field in required_fields:
        assert field in data, f"Missing field: {field}"


def test_predict_high_risk_signals(client, auth_token):
    """High-risk transaction should score higher than low-risk."""
    low_risk = {
        "transaction_id": "TXN-LOW-001",
        "amount":         25.00,
        "card4":          "visa",
        "card6":          "debit",
        "p_emaildomain":  "gmail.com",
    }
    high_risk = {
        "transaction_id": "TXN-HIGH-001",
        "amount":         9999.00,
        "card4":          "visa",
        "card6":          "credit",
        "p_emaildomain":  "protonmail.com",
        "r_emaildomain":  "protonmail.com",
        "dist1":          800.0,
    }
    r_low  = client.post("/v1/predict", json=low_risk,
                         headers={"Authorization": f"Bearer {auth_token}"})
    r_high = client.post("/v1/predict", json=high_risk,
                         headers={"Authorization": f"Bearer {auth_token}"})

    assert r_low.status_code == 200
    assert r_high.status_code == 200
    assert r_high.json()["fraud_score"] >= r_low.json()["fraud_score"]