<div align="center">

# 🛡️ FraudShield

### Real-Time Fraud Risk Scoring & Decision Intelligence Platform

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![XGBoost](https://img.shields.io/badge/XGBoost-2.0-FF6600?style=flat&logo=xgboost&logoColor=white)](https://xgboost.readthedocs.io)
[![MLflow](https://img.shields.io/badge/MLflow-2.13-0194E2?style=flat&logo=mlflow&logoColor=white)](https://mlflow.org)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?style=flat&logo=redis&logoColor=white)](https://redis.io)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat&logo=docker&logoColor=white)](https://docker.com)
[![Tests](https://img.shields.io/badge/Tests-18%20passing-22c55e?style=flat&logo=pytest&logoColor=white)](tests/)
[![License](https://img.shields.io/badge/License-MIT-a78bfa?style=flat)](LICENSE)

**A production-grade ML platform that scores financial transactions for fraud in real-time at <150ms p99 — with full explainability, drift monitoring, and a 4-panel Streamlit dashboard.**

[Quick Start](#quick-start) · [Architecture](#architecture) · [API Reference](#api-reference) · [Dashboard](#dashboard) · [MLOps](#mlops)

</div>

---

## What This Is

FraudShield is a complete, end-to-end fraud detection platform built from scratch — from raw data ingestion through to a production-hardened API serving ML predictions in real-time. Every component reflects a production engineering decision, not a tutorial shortcut.

**Built to address real problems:**

| Problem | Solution |
|---------|----------|
| Rule-based systems miss 40% of fraud | XGBoost ML model with SHAP explainability |
| Opaque decisions violate PSD2/GDPR | Human-readable reason codes on every decision |
| Models degrade silently in production | Evidently AI drift monitoring + 5 alerting rules |
| Bad model deploys are catastrophic | MLflow alias-based rollback in <5 minutes |
| Batch processing contaminates real-time data | Isolated batch path with `batch_mode=True` flag |
| New users have no history | Global median fallbacks + `is_new_user` signal |

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                         Client Layer                             │
│         Streamlit Dashboard  ·  API Consumer  ·  Batch CSV       │
└───────────────────────────┬──────────────────────────────────────┘
                            │
              JWT Auth · Rate Limit · CORS · 10MB Limit
                            │
┌───────────────────────────▼──────────────────────────────────────┐
│                      FastAPI  /v1/                               │
│                                                                  │
│  POST /v1/predict        POST /v1/batch_predict                  │
│  POST /v1/explain        POST /v1/feedback                       │
│  PATCH /v1/threshold     GET  /v1/model/info                     │
│  GET  /health/live       GET  /health/ready                      │
│  GET  /metrics/                                                  │
└──────┬───────────────────────────────────┬────────────────────────┘
       │                                   │
┌──────▼──────────────────┐    ┌───────────▼──────────────────────┐
│    ML Fraud Engine      │    │         Redis 7                  │
│                         │    │                                  │
│  ① Input validation     │    │  Velocity counters (TTL)         │
│  ② Feature engineering  │    │  Idempotency keys (60s)          │
│  ③ XGBoost inference    │    │  SHAP result cache               │
│  ④ Isotonic calibration │    │  Batch job results (24h TTL)     │
│  ⑤ Business rules       │    │  allkeys-lru · 512MB max         │
│  ⑥ Decision engine      │    └──────────────────────────────────┘
│  ⑦ SHAP fire-and-forget │
└──────┬──────────────────┘
       │
┌──────▼──────────────────────────────────────────────────────────┐
│                    Observability Stack                           │
│  Prometheus (10 metrics)  ·  structlog  ·  Evidently AI drift   │
│  5 alerting rules  ·  Grafana dashboards  ·  request_id tracing │
└─────────────────────────────────────────────────────────────────┘
       │
┌──────▼──────────────────────────────────────────────────────────┐
│                    MLflow Model Registry                        │
│  Versioned artifacts  ·  staging/production aliases             │
│  dataset_hash lineage  ·  <5min rollback via alias swap         │
└─────────────────────────────────────────────────────────────────┘
```

---

## Performance

| Metric | Value | Note |
|--------|-------|------|
| p99 Latency | **~70ms** | In Docker container |
| ROC-AUC | **0.8957** | Temporal holdout test set |
| Baseline AUC | 0.8241 | Logistic Regression |
| AUC Improvement | **+0.0716** | vs baseline |
| Training Rows | 413,378 | IEEE-CIS dataset |
| Features | 404 | Numeric + target-encoded |
| Test Suite | **18/18 passing** | Unit + integration + contract |
| Model Rollback | **< 5 minutes** | Via MLflow alias swap |

> **On the AUC:** Public IEEE-CIS leaderboard scores of 0.95+ use random splits — which leak future transaction data into training. This project uses a strict **temporal 70/15/15 split** (sorted by timestamp, no shuffle) that simulates real production conditions. 0.8957 on a temporal split is a production-realistic estimate. A model that scores 0.95 with a random split will fail in deployment.

---

## Decision Engine

Every transaction is scored and mapped to one of four bands:

| Score | Risk | Decision | Action |
|-------|------|----------|--------|
| 0.00 – 0.30 | 🟢 LOW | **APPROVE** | Process immediately |
| 0.30 – 0.55 | 🔵 MEDIUM | **MONITOR** | Approve + analyst queue |
| 0.55 – 0.75 | 🟡 HIGH | **STEP-UP** | Require OTP / biometric |
| 0.75 – 1.00 | 🔴 CRITICAL | **BLOCK** | Decline + investigate |

Thresholds are runtime-editable via `PATCH /v1/threshold` (admin JWT only) — no redeploy needed.

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **ML Model** | XGBoost 2.0 + Isotonic Calibration | Primary fraud scorer |
| **Explainability** | SHAP 0.45 | Feature-level reason codes |
| **API** | FastAPI 0.111 + Uvicorn | REST endpoints, async |
| **Auth** | python-jose JWT + slowapi | Authentication + rate limiting |
| **Cache** | Redis 7 (allkeys-lru) | Velocity, idempotency, SHAP cache |
| **Task Queue** | Celery 5.3 + Redis | Async batch, SHAP compute |
| **Model Registry** | MLflow 2.13 | Versioning, aliases, rollback |
| **Drift Detection** | Evidently AI | PSI scores, distribution shift |
| **Metrics** | Prometheus + Grafana | 10 low-cardinality metrics |
| **Logging** | structlog | Sampled: 100% BLOCK, 10% APPROVE |
| **Dashboard** | Streamlit 1.35 + Plotly | 4-panel analyst UI |
| **Validation** | Pydantic v2 + Pandera | Schema enforcement |
| **Testing** | pytest + httpx + Locust | Full testing pyramid |
| **Infrastructure** | Docker Compose | 5 services, memory-limited |
| **CI/CD** | GitHub Actions | test → lint → build pipeline |

---

## Quick Start

### Prerequisites
- Python 3.12
- Docker Desktop (running)
- 6GB+ RAM

### 1. Clone and configure

```bash
git clone https://github.com/yourusername/fraud-risk-platform
cd fraud-risk-platform

cp .env.example .env

# Generate a secure JWT secret
python3 -c "import secrets; print(secrets.token_hex(32))"
# Paste output into .env as JWT_SECRET
```

### 2. Set up Python environment

```bash
python3.12 -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate

make install
```

### 3. Download the dataset (optional — for retraining)

```bash
# Requires Kaggle account + API token configured
kaggle competitions download -c ieee-fraud-detection -p data/raw/
```

### 4. Start all services

```bash
make up
# Starts: Redis · MLflow · API · Celery Worker
```

Wait ~30 seconds for the API to load the model, then:

```bash
# Verify everything is healthy
curl http://localhost:8000/health/ready
```

### 5. Open the dashboard

```
http://localhost:8501
```

### 6. Score your first transaction

```bash
# Get a token
TOKEN=$(curl -s -X POST http://localhost:8000/v1/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username": "testuser", "password": "fraudshield"}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# Score a transaction
curl -s -X POST http://localhost:8000/v1/predict \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "transaction_id": "TXN-001",
    "amount": 150.00,
    "card4": "visa",
    "card6": "debit",
    "p_emaildomain": "gmail.com"
  }' | python3 -m json.tool
```

---

## Service URLs

| Service | URL | Description |
|---------|-----|-------------|
| FastAPI | http://localhost:8000 | Main API |
| API Docs | http://localhost:8000/docs | Interactive Swagger UI |
| Streamlit | http://localhost:8501 | 4-panel dashboard |
| MLflow | http://localhost:5050 | Model registry & experiments |
| Metrics | http://localhost:8000/metrics/ | Prometheus metrics |

---

## API Reference

### POST /v1/predict

Score a single transaction in real-time. Returns within 150ms p99.

**Request:**
```json
{
  "transaction_id": "TXN-20260616-001",
  "amount": 4500.00,
  "card4": "visa",
  "card6": "credit",
  "p_emaildomain": "gmail.com",
  "r_emaildomain": "protonmail.com",
  "addr1": 299,
  "dist1": 500
}
```

**Response:**
```json
{
  "transaction_id": "TXN-20260616-001",
  "request_id": "6a9bf758-0ac3-4cb1-8a0f-69acd69247da",
  "fraud_score": 0.847,
  "risk_level": "CRITICAL",
  "decision": "BLOCK",
  "reasons": [
    "High transaction amount: $4500.00",
    "Recipient email domain has elevated fraud rate (18.0%)",
    "Card type associated with higher fraud rate"
  ],
  "rules_triggered": [],
  "model_version": "FraudPipeline_v1",
  "threshold_used": 0.05,
  "latency_ms": 70.61,
  "degraded_mode": false,
  "timestamp": "2026-06-16T18:51:01Z"
}
```

### All Endpoints

| Method | Endpoint | Auth | Purpose |
|--------|----------|------|---------|
| `POST` | `/v1/auth/token` | None | Get JWT token |
| `POST` | `/v1/predict` | JWT | Real-time fraud scoring |
| `POST` | `/v1/batch_predict` | JWT | Async CSV batch scoring |
| `POST` | `/v1/explain` | JWT | Synchronous SHAP explanation |
| `POST` | `/v1/feedback` | JWT | Analyst label correction |
| `PATCH` | `/v1/threshold` | Admin JWT | Update risk thresholds |
| `GET` | `/v1/model/info` | JWT | Current model metadata |
| `GET` | `/health/live` | None | Liveness probe |
| `GET` | `/health/ready` | None | Readiness probe |
| `GET` | `/metrics/` | None | Prometheus metrics |

---

## Dashboard

The Streamlit dashboard has four panels:

**Panel A — Transaction Simulator**
Score individual transactions in real-time. See fraud score gauge, decision badge, SHAP reason codes, and business rules triggered.

**Panel B — Batch Analyzer**
Upload CSV files for bulk scoring. View score distribution histogram, decision breakdown pie chart, flagged transaction table, and latency distribution. Export enriched CSV.

**Panel C — Model Insights**
ROC curve, Precision-Recall curve, feature importance bar chart (colored by feature group), interactive threshold sensitivity slider, and full model card.

**Panel D — Drift Monitor & MLOps**
PSI scores per feature (red/yellow/green), score and fraud rate trends over 30 days, model registry status, retraining schedule, and live SLO tracking.

---

## Development

```bash
make dev          # Start API with hot reload + Redis + MLflow
make ui           # Start Streamlit dashboard
make test         # Run 18 tests with coverage
make lint         # flake8 + black check
make build        # Build Docker images
make up           # Start all 5 Docker services
make down         # Stop all services
make logs         # Tail API container logs
make load-test    # Locust: 100 users, 5 min, p99 <150ms gate
```

---

## MLOps

### Model Promotion

```bash
# Run promotion gate checks (AUC ≥ 0.88, recall ≥ 0.60)
python scripts/check_model_gates.py --alias staging

# Promote to production (requires manual approval)
mlflow models set-alias FraudPipeline production <version>
```

### Rollback in < 5 Minutes

```bash
# Repoint alias to previous version — no code change, no redeploy
make rollback VERSION=v0

# API reloads the aliased model within 30 seconds
# Total rollback time: < 5 minutes
```

### Retraining Triggers

| Trigger | Condition | Action |
|---------|-----------|--------|
| Schedule | Weekly, Sunday 2AM UTC | Retrain on 90-day sliding window |
| Drift alert | PSI > 0.2 on ≥3 features | Immediate retrain + Slack alert |
| Performance drop | Live recall < 0.85 | Emergency retrain + manual review |
| Feedback volume | ≥10K analyst labels | Incremental retrain |

### Prometheus Alerting Rules

| Alert | Condition |
|-------|-----------|
| `HighPredictLatency` | p99 > 150ms for 5 minutes |
| `FraudRateSpike` | Block rate > 30% |
| `FeatureDriftDetected` | PSI > 0.2 on any feature |
| `ModelUnavailable` | Model load failure |
| `LiveRecallDrop` | Recall < 0.85 for 30 minutes |

---

## Production Engineering Decisions

This project addresses 63 production gaps identified before a single line of code was written. Key decisions:

**Temporal split — not random shuffle**
Sorted by `TransactionDT` before splitting. Random shuffle leaks future fraud patterns into training, producing models that look good in evaluation but fail in deployment.

**Single pipeline artifact**
`preprocessor + XGBoost + calibrator` saved as one object. Separate artifacts create version mismatch bugs that produce silent wrong predictions.

**Fail-loud degradation**
Redis down → global median fallbacks + `degraded_mode: true` in response. Model unavailable → 503 with `Retry-After`. Never silently return wrong scores.

**Batch isolation**
Batch scoring sets `batch_mode=True` to suppress all Redis velocity counter writes. Without this, batch jobs poison real-time velocity features.

**Idempotency keys**
Same `transaction_id` within 60 seconds returns the cached response. Prevents duplicate charges from retry storms.

**Append-only audit log**
Every BLOCK and STEP-UP decision written to `fraud_audit_log`. No UPDATE or DELETE ever allowed. Required for PSD2/GDPR compliance and dispute resolution.

---

## Project Structure

```
fraud-risk-platform/
├── backend/
│   ├── api/
│   │   ├── main.py              # FastAPI app, lifespan, middleware
│   │   ├── limiter.py           # Rate limiter (extracted to avoid circular import)
│   │   ├── security.py          # JWT verify, admin guard
│   │   ├── routes/
│   │   │   ├── auth.py          # Token issuance
│   │   │   ├── health.py        # /health/live, /health/ready
│   │   │   └── predict.py       # /v1/predict with full feature builder
│   │   └── schemas/
│   │       └── transaction.py   # Pydantic request + response models
│   ├── ml/
│   │   ├── model_loader.py      # Load artifact, warmup, predict_proba
│   │   └── decision_engine.py   # 4-band decisions, rules, reason codes
│   └── monitoring/
│       └── metrics.py           # 10 Prometheus metrics
├── frontend/
│   ├── app.py                   # Streamlit entry + sidebar nav
│   └── pages/
│       ├── 01_simulator.py      # Live transaction simulator
│       ├── 02_batch.py          # Batch CSV analyzer
│       ├── 03_model_insights.py # ROC, feature importance, threshold
│       └── 04_drift_monitor.py  # PSI, trends, MLOps status
├── config/
│   └── settings.py              # Pydantic settings (all 23 env vars)
├── models/
│   └── PHASE2_FINAL_MODEL.pkl   # XGBoost + isotonic calibrator
├── docker/
│   ├── Dockerfile.api           # API + Celery worker image
│   └── Dockerfile.ui            # Streamlit image
├── tests/
│   ├── conftest.py              # Fixtures: client, auth token, sample txn
│   ├── test_health.py           # Liveness + readiness probes
│   ├── test_predict.py          # 6 prediction tests incl. contract test
│   └── test_decision_engine.py  # 9 decision + rules engine tests
├── notebooks/
│   └── (Phase 1+2 EDA and training notebooks)
├── .github/workflows/ci.yml     # test → lint → build pipeline
├── docker-compose.yml           # 5 services with memory limits
├── Makefile                     # 14 development targets
├── requirements.txt             # Pinned production dependencies
├── requirements-dev.txt         # pytest, locust, flake8, black
└── .env.example                 # All 23 required variables documented
```

---

## Dataset

[IEEE-CIS Fraud Detection](https://www.kaggle.com/c/ieee-fraud-detection) — 590,540 e-commerce transactions, 435 features, 3.5% fraud rate.

The dataset has two CSV files that most engineers miss:
- `train_transaction.csv` — 590K rows, 394 columns
- `train_identity.csv` — 144K rows, 41 columns

These are joined via `LEFT JOIN` on `TransactionID`. 446K transactions have no identity record — this is normal, not missing data, and `has_identity` becomes a fraud signal in its own right.

---

## License

MIT — see [LICENSE](LICENSE)

---

<div align="center">

Built with Python 3.12 · FastAPI · XGBoost · SHAP · MLflow · Redis · Celery · Evidently · Docker · GitHub Actions

</div>