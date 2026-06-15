# backend/api/routes/health.py
from fastapi import APIRouter, Request, HTTPException

router = APIRouter()


@router.get("/health/live")
async def liveness():
    """
    Liveness probe — is the process alive?
    Always returns 200 if the process is running.
    Gap #25.
    """
    return {"status": "alive"}


@router.get("/health/ready")
async def readiness(request: Request):
    """
    Readiness probe — is the model loaded and ready?
    Returns 503 until model is loaded and warmed up.
    Gap #25.
    """
    ready = getattr(request.app.state, "ready", False)
    if not ready:
        raise HTTPException(
            status_code=503,
            detail={"status": "not_ready", "reason": "model_not_loaded"}
        )
    artifact = request.app.state.model_artifact
    return {
        "status":        "ready",
        "model_version": artifact.get("model_version", "unknown"),
        "threshold":     artifact["optimal_threshold"],
        "test_auc":      artifact["metrics"]["test_auc"],
    }