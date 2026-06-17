# tests/load/locustfile.py
from locust import HttpUser, task, between
import json
import random

# Pre-fetch token once per user — not part of the timed request
TOKEN_CACHE = {}


class FraudShieldUser(HttpUser):
    """
    Simulates a real API consumer scoring transactions.
    100 concurrent users, 5-minute ramp.
    Pass gate: p99 < 150ms on /v1/predict.
    """
    wait_time = between(0.5, 2.0)

    def on_start(self):
        """Get auth token on user spawn — not measured in latency."""
        r = self.client.post(
            "/v1/auth/token",
            json={"username": "testuser", "password": "fraudshield"},
            name="auth (setup only)",
        )
        if r.status_code == 200:
            self.token = r.json()["access_token"]
        else:
            self.token = ""

    @task(10)
    def predict_low_risk(self):
        """Typical legitimate transaction — most common case."""
        payload = {
            "transaction_id": f"TXN-LOAD-{random.randint(1, 999999):06d}",
            "amount":         round(random.uniform(10, 500), 2),
            "card4":          random.choice(["visa", "mastercard"]),
            "card6":          "debit",
            "p_emaildomain":  random.choice(["gmail.com", "yahoo.com",
                                              "hotmail.com"]),
            "r_emaildomain":  "gmail.com",
        }
        with self.client.post(
            "/v1/predict",
            json=payload,
            headers={"Authorization": f"Bearer {self.token}"},
            name="/v1/predict (low risk)",
            catch_response=True,
        ) as r:
            if r.status_code == 200:
                data = r.json()
                if "fraud_score" not in data:
                    r.failure("Missing fraud_score in response")
                else:
                    r.success()
            elif r.status_code == 401:
                r.failure("Auth token expired")
            else:
                r.failure(f"HTTP {r.status_code}")

    @task(3)
    def predict_high_risk(self):
        """Suspicious transaction — less common but important to test."""
        payload = {
            "transaction_id": f"TXN-HIGH-{random.randint(1, 999999):06d}",
            "amount":         round(random.uniform(2000, 9999), 2),
            "card4":          "visa",
            "card6":          "credit",
            "p_emaildomain":  "protonmail.com", 
            "r_emaildomain":  "protonmail.com",
            "dist1":          round(random.uniform(400, 900), 0),
        }
        with self.client.post(
            "/v1/predict",
            json=payload,
            headers={"Authorization": f"Bearer {self.token}"},
            name="/v1/predict (low risk)",
            catch_response=True,
        ) as r:
            if r.status_code == 200:
                data = r.json()
                if "fraud_score" not in data:
                    r.failure("Missing fraud_score in response")
                else:
                    r.success()
            elif r.status_code == 401:
                r.failure("Auth token expired")
            else:
                r.failure(f"HTTP {r.status_code}")

    @task(1)
    def health_check(self):
        """Liveness probe — simulates load balancer health checks."""
        with self.client.get(
            "/health/live",
            name="/health/live",
            catch_response=True,
        ) as r:
            if r.status_code == 200:
                r.success()
            else:
                r.failure(f"Health check failed: {r.status_code}")