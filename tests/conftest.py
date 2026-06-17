# tests/conftest.py
import pytest
import pickle
import numpy as np
from fastapi.testclient import TestClient


# ── MODEL FIXTURE ─────────────────────────────────────────────────
@pytest.fixture(scope="session")
def model_artifact():
    """Load the real model artifact for tests."""
    path = "models/PHASE2_FINAL_MODEL.pkl"
    with open(path, "rb") as f:
        return pickle.load(f)


# ── API CLIENT FIXTURE ────────────────────────────────────────────
@pytest.fixture(scope="session")
def client(model_artifact):
    """FastAPI test client with model pre-loaded."""
    from backend.api.main import app
    with TestClient(app) as c:
        yield c


# ── AUTH TOKEN FIXTURE ────────────────────────────────────────────
@pytest.fixture(scope="session")
def auth_token(client):
    """Get a valid JWT token for authenticated requests."""
    r = client.post("/v1/auth/token", json={
        "username": "testuser",
        "password": "fraudshield"
    })
    assert r.status_code == 200
    return r.json()["access_token"]


# ── SAMPLE TRANSACTION ────────────────────────────────────────────
@pytest.fixture
def sample_transaction():
    return {
        "transaction_id": "TXN-TEST-001",
        "amount":         150.00,
        "card4":          "visa",
        "card6":          "debit",
        "p_emaildomain":  "gmail.com",
    }