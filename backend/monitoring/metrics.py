# backend/monitoring/metrics.py
from prometheus_client import Counter, Histogram, Gauge, Info

# ── PREDICTION METRICS ────────────────────────────────────────────
predict_duration = Histogram(
    "fraud_predict_duration_seconds",
    "Time spent processing a prediction request",
    ["decision", "degraded_mode"],
    buckets=[.01, .025, .05, .075, .1, .125, .15, .2, .3, .5, 1.0],
)

predict_total = Counter(
    "fraud_predict_total",
    "Total number of predictions by outcome",
    ["decision", "risk_level"],
)

score_distribution = Histogram(
    "fraud_score_distribution",
    "Distribution of fraud scores",
    buckets=[.0, .05, .1, .15, .2, .3, .4, .5, .6, .7, .75, .8, .9, 1.0],
)

# ── MODEL METRICS ─────────────────────────────────────────────────
model_info = Info(
    "fraud_model",
    "Currently loaded model information",
)

model_recall_live = Gauge(
    "fraud_model_recall_live",
    "Rolling recall estimate from analyst feedback",
)

# ── REDIS METRICS ─────────────────────────────────────────────────
redis_ops_total = Counter(
    "fraud_redis_ops_total",
    "Redis operations by type and status",
    ["operation", "status"],
)

# ── RULES METRICS ────────────────────────────────────────────────
rule_triggered_total = Counter(
    "fraud_rule_triggered_total",
    "Business rules triggered",
    ["rule_name"],
)

# ── API METRICS ───────────────────────────────────────────────────
api_errors_total = Counter(
    "fraud_api_errors_total",
    "API errors by endpoint and type",
    ["endpoint", "error_type"],
)

drift_psi_score = Gauge(
    "fraud_drift_psi_score",
    "PSI drift score per feature",
    ["feature_name"],
)

batch_jobs_total = Counter(
    "fraud_batch_jobs_total",
    "Batch job completions by status",
    ["status"],
)