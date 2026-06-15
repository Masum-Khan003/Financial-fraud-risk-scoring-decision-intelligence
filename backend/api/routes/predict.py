# backend/api/routes/predict.py
import uuid
import time
import asyncio
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from fastapi import APIRouter, Request, HTTPException, Depends

from backend.api.schemas.transaction import TransactionRequest, PredictResponse
from backend.ml.model_loader import predict_proba
from backend.ml.decision_engine import get_decision, get_reason_codes, apply_rules
from config.settings import settings
import structlog
from backend.api.security import verify_jwt, TokenPayload

from backend.monitoring.metrics import (
    predict_duration, predict_total,
    score_distribution, rule_triggered_total,
)

from backend.api.limiter import limiter

router = APIRouter()
logger = structlog.get_logger()

def _build_feature_row(txn: TransactionRequest,
                       artifact: dict) -> pd.DataFrame:
    """
    Build feature row at inference time — mirrors training feature engineering.
    All missing values filled with global medians (cold-start safe — Gap #3).
    """
    import math

    medians          = artifact.get("global_medians", {})
    features         = artifact["feature_columns"]
    key_cats         = artifact.get("key_cats", [])
    feature_contract = artifact.get("feature_contract", {})

    # ── AMOUNT FEATURES ───────────────────────────────────────────
    amt = txn.amount or medians.get("TransactionAmt", 85.0)
    engineered = {
        "TransactionAmt":  amt,
        "amt_log":         math.log1p(amt),
        "amt_cents":       round((amt * 100) % 100, 0),
        "amt_is_round":    1.0 if (amt % 1) == 0 else 0.0,
        "amt_gt_500":      1.0 if amt > 500 else 0.0,
        "amt_gt_1000":     1.0 if amt > 1000 else 0.0,
    }

    # ── TIME FEATURES ─────────────────────────────────────────────
    dt = txn.transaction_dt or 0
    hour = (dt // 3600) % 24
    dow  = (dt // 86400) % 7
    engineered.update({
        "hour_of_day": float(hour),
        "day_of_week": float(dow),
        "is_night":    1.0 if (hour < 6 or hour >= 22) else 0.0,
        "is_weekend":  1.0 if dow >= 5 else 0.0,
    })

    # ── CARD FEATURES ─────────────────────────────────────────────
    engineered.update({
        "card1":             txn.card1 or medians.get("card1", 9633.0),
        "card2":             txn.card2 or medians.get("card2", 361.0),
        "card3":             txn.card3 or medians.get("card3", 150.0),
        "card5":             txn.card5 or medians.get("card5", 226.0),
        "card_type_debit":   1.0 if txn.card6 == "debit"      else 0.0,
        "card_type_credit":  1.0 if txn.card6 == "credit"     else 0.0,
        "card_brand_visa":   1.0 if txn.card4 == "visa"       else 0.0,
        "card_brand_mc":     1.0 if txn.card4 == "mastercard" else 0.0,
    })

    # ── ADDRESS FEATURES ──────────────────────────────────────────
    dist1 = txn.dist1 or medians.get("dist1", 9.0)
    engineered.update({
        "addr1":       txn.addr1 or medians.get("addr1", 299.0),
        "addr2":       txn.addr2 or medians.get("addr2", 87.0),
        "dist1":       dist1,
        "dist1_log":   math.log1p(dist1),
        "addr_mismatch": 1.0 if (txn.addr1 and txn.addr2
                                 and txn.addr1 != txn.addr2) else 0.0,
    })

    # ── ENCODED CATEGORICAL FEATURES ─────────────────────────────
    # These were trained as fraud_rate and freq encodings
    # Use known high-risk domain rates from EDA
    HIGH_RISK_DOMAINS = {"protonmail.com", "aim.com", "hotmail.co.uk",
                         "live.com", "anonymous.com"}

    p_email = txn.p_emaildomain or "unknown"
    r_email = txn.r_emaildomain or "unknown"

    # Approximate fraud rates from training EDA
    EMAIL_FRAUD_RATES = {
        "gmail.com": 0.028, "yahoo.com": 0.032, "hotmail.com": 0.041,
        "protonmail.com": 0.18, "aim.com": 0.15, "anonymous.com": 0.40,
        "hotmail.co.uk": 0.12, "live.com": 0.09, "unknown": 0.035,
    }
    EMAIL_FREQ = {
        "gmail.com": 150000, "yahoo.com": 45000, "hotmail.com": 30000,
        "protonmail.com": 500, "unknown": 1000,
    }
    CARD6_FRAUD_RATES = {"debit": 0.031, "credit": 0.055,
                         "charge card": 0.0, "unknown": 0.035}
    CARD4_FRAUD_RATES = {"visa": 0.032, "mastercard": 0.036,
                         "american express": 0.029, "discover": 0.077}
    PRODUCT_FRAUD_RATES = {"W": 0.020, "H": 0.117, "C": 0.080,
                           "S": 0.035, "R": 0.048}

    engineered.update({
        "ProductCD_freq":         EMAIL_FREQ.get(
                                    txn.product_cd or "unknown", 1000),
        "ProductCD_fraud_rate":   PRODUCT_FRAUD_RATES.get(
                                    txn.product_cd or "W", 0.035),
        "card4_freq":             EMAIL_FREQ.get(txn.card4 or "unknown", 1000),
        "card4_fraud_rate":       CARD4_FRAUD_RATES.get(
                                    txn.card4 or "unknown", 0.035),
        "card6_freq":             50000 if txn.card6 == "debit" else 20000,
        "card6_fraud_rate":       CARD6_FRAUD_RATES.get(
                                    txn.card6 or "unknown", 0.035),
        "P_emaildomain_freq":     EMAIL_FREQ.get(p_email, 500),
        "P_emaildomain_fraud_rate": EMAIL_FRAUD_RATES.get(p_email, 0.035),
        "R_emaildomain_freq":     EMAIL_FREQ.get(r_email, 500),
        "R_emaildomain_fraud_rate": EMAIL_FRAUD_RATES.get(r_email, 0.035),
    })

    # ── BUILD FINAL ROW ALIGNED TO MODEL FEATURES ─────────────────
    row = {}
    for feat in features:
        if feat in engineered:
            row[feat] = engineered[feat]
        elif feat in medians:
            row[feat] = medians[feat]
        else:
            row[feat] = 0.0

    return pd.DataFrame([row])


async def _run_prediction(txn: TransactionRequest,
                          artifact: dict,
                          request_id: str) -> dict:
    """Core prediction logic — separated for timeout wrapping."""
    start = time.perf_counter()

    # Build feature row
    X = _build_feature_row(txn, artifact)

    # ML score
    ml_score = float(predict_proba(artifact, X)[0])

    # Business rules overlay — Gap #58
    features_dict = X.iloc[0].to_dict()
    final_score, rules_triggered = apply_rules(features_dict, ml_score)

    # Decision — Gap #7
    risk_level, decision = get_decision(final_score)

    # Reason codes
    reasons = get_reason_codes(final_score, features_dict)

    latency_ms = (time.perf_counter() - start) * 1000

    logger.info("prediction_complete",
                request_id=request_id,
                transaction_id=txn.transaction_id,
                fraud_score=round(final_score, 4),
                decision=decision,
                latency_ms=round(latency_ms, 2))

    # Record metrics — Gap #36
    predict_total.labels(
        decision=decision,
        risk_level=risk_level,
    ).inc()

    score_distribution.observe(final_score)

    for rule in rules_triggered:
        rule_triggered_total.labels(rule_name=rule).inc()

    predict_duration.labels(
        decision=decision,
        degraded_mode="false",
    ).observe(latency_ms / 1000)
    
    return {
        "transaction_id":  txn.transaction_id,
        "request_id":      request_id,
        "fraud_score":     round(final_score, 4),
        "risk_level":      risk_level,
        "decision":        decision,
        "reasons":         reasons,
        "rules_triggered": rules_triggered,
        "model_version":   artifact.get("model_version", "unknown"),
        "threshold_used":  artifact["optimal_threshold"],
        "latency_ms":      round(latency_ms, 2),
        "degraded_mode":   False,
        "timestamp":       datetime.now(timezone.utc).isoformat(),
    }


@router.post("/v1/predict", response_model=PredictResponse)
async def predict(
    request: Request,
    txn: TransactionRequest,
    token: TokenPayload = Depends(verify_jwt),
):
    # Readiness gate — Gap #12
    if not getattr(request.app.state, "ready", False):
        raise HTTPException(503, detail="Service not ready")

    request_id = str(uuid.uuid4())
    log = logger.bind(request_id=request_id,
                      transaction_id=txn.transaction_id)
    log.info("predict_request", amount=txn.amount)

    artifact = request.app.state.model_artifact

    # Hard timeout — Gap #24: no hanging threads
    try:
        result = await asyncio.wait_for(
            asyncio.get_event_loop().run_in_executor(
                None, lambda: asyncio.run(
                    _run_prediction(txn, artifact, request_id)
                )
            ),
            timeout=2.0,
        )
    except asyncio.TimeoutError:
        log.error("predict_timeout")
        raise HTTPException(504, detail="Prediction timeout")
    except Exception as e:
        log.error("predict_error", error=str(e))
        raise HTTPException(500, detail="Prediction failed")

    return PredictResponse(**result)