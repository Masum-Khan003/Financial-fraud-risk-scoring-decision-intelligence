# backend/api/schemas/transaction.py
from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import datetime


class TransactionRequest(BaseModel):
    transaction_id:   str
    amount:           float
    card1:            Optional[float] = None
    card2:            Optional[float] = None
    card3:            Optional[float] = None
    card4:            Optional[str]   = None  # visa/mastercard etc
    card5:            Optional[float] = None
    card6:            Optional[str]   = None  # debit/credit
    product_cd:       Optional[str]   = None
    addr1:            Optional[float] = None
    addr2:            Optional[float] = None
    dist1:            Optional[float] = None
    p_emaildomain:    Optional[str]   = None
    r_emaildomain:    Optional[str]   = None
    device_type:      Optional[str]   = None
    transaction_dt:   Optional[int]   = None  # seconds offset

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, v):
        if v <= 0:
            raise ValueError("amount must be positive")
        return v

    @field_validator("transaction_id")
    @classmethod
    def transaction_id_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("transaction_id cannot be empty")
        return v.strip()


class PredictResponse(BaseModel):
    transaction_id:   str
    request_id:       str
    fraud_score:      float
    risk_level:       str   # LOW / MEDIUM / HIGH / CRITICAL
    decision:         str   # APPROVE / MONITOR / STEP_UP / BLOCK
    reasons:          list[str]
    rules_triggered:  list[str]
    model_version:    str
    threshold_used:   float
    latency_ms:       float
    degraded_mode:    bool
    timestamp:        str