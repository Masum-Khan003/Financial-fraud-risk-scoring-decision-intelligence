# backend/api/main.py
import structlog
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from prometheus_client import make_asgi_app
from backend.monitoring.metrics import model_info

from config.settings import settings
from backend.ml.model_loader import load_model, warmup

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup: load model + warm up before accepting traffic.
    Shutdown: clean up state.
    Gap #11: model warm-up. Gap #12: readiness flag gates all traffic.
    """
    logger.info("api_starting", env=settings.app_env)

    try:
        artifact = load_model("models/PHASE2_FINAL_MODEL.pkl")
        warmup(artifact)
        app.state.model_artifact = artifact
        app.state.ready = True
        logger.info("api_ready",
                    model_version=artifact.get("model_version"),
                    threshold=artifact["optimal_threshold"])
    except Exception as e:
        logger.error("model_load_failed", error=str(e))
        app.state.ready = False
        raise

    yield

    app.state.ready = False
    logger.info("api_shutdown")
    
    model_info.info({
        "version":    artifact.get("model_version", "unknown"),
        "threshold":  str(artifact["optimal_threshold"]),
        "test_auc":   str(round(artifact["metrics"]["test_auc"], 4)),
        "n_features": str(len(artifact["feature_columns"])),
    })

app = FastAPI(
    title="FraudShield API",
    description="Real-time fraud risk scoring and decision intelligence",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — Gap #32
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Idempotency-Key", "Content-Type"],
)

# Prometheus metrics endpoint — Gap #36
metrics_app = make_asgi_app()
app.mount("/metrics/", metrics_app)

# Health routes — imported here so lifespan runs first
from backend.api.routes import health  # noqa: E402
app.include_router(health.router)
from backend.api.routes import predict  # noqa: E402
app.include_router(predict.router)

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from backend.api.limiter import limiter

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

from backend.api.routes import auth  # noqa: E402
app.include_router(auth.router)


@app.get("/")
async def root():
    return {
        "service": "FraudShield API",
        "version": "1.0.0",
        "docs": "/docs",
    }