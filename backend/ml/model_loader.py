# backend/ml/model_loader.py
import pickle
import numpy as np
import pandas as pd
from pathlib import Path
import structlog

logger = structlog.get_logger()


def load_model(model_path: str = "models/PHASE2_FINAL_MODEL.pkl") -> dict:
    """
    Load the Phase 2 final model artifact (plain dict — no custom class).
    Raises RuntimeError if model cannot be loaded.
    """
    path = Path(model_path)
    if not path.exists():
        raise RuntimeError(f"Model file not found: {path.absolute()}")

    logger.info("loading_model", path=str(path))
    with open(path, "rb") as f:
        artifact = pickle.load(f)

    required_keys = ["xgb_model", "isotonic", "feature_columns",
                     "optimal_threshold", "metrics"]
    for key in required_keys:
        if key not in artifact:
            raise RuntimeError(f"Model artifact missing key: {key}")

    logger.info("model_loaded",
                version=artifact.get("model_version", "unknown"),
                features=len(artifact["feature_columns"]),
                threshold=artifact["optimal_threshold"],
                test_auc=artifact["metrics"]["test_auc"])
    return artifact


def predict_proba(artifact: dict, X: pd.DataFrame) -> np.ndarray:
    """Run calibrated prediction. Returns array of fraud probabilities."""
    raw = artifact["xgb_model"].predict_proba(X)[:, 1]
    cal = artifact["isotonic"].transform(raw)
    return cal


def warmup(artifact: dict) -> None:
    """
    Run one dummy prediction to JIT-compile XGBoost trees.
    Gap #11 — model warm-up on startup.
    """
    feats = artifact["feature_columns"]
    dummy = pd.DataFrame([{col: 0.0 for col in feats}])
    score = predict_proba(artifact, dummy)
    assert len(score) == 1, "Warm-up prediction failed"
    logger.info("model_warmup_complete", dummy_score=float(score[0]))