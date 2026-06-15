# config/settings.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Application
    app_env: str = "development"
    debug: bool = True

    # Security
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    api_key_hash: str = "change_me"

    # Database
    database_url: str = "sqlite:///./fraud_platform.db"

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    redis_max_connections: int = 20

    # MLflow
    mlflow_tracking_uri: str = "http://localhost:5050"
    model_alias: str = "production"
    model_reload_interval_seconds: int = 30

    # Observability
    log_level: str = "INFO"
    log_sample_rate: float = 0.1
    prometheus_port: int = 9090

    # Celery
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    batch_result_ttl_seconds: int = 86400

    # Feature Store
    velocity_default_fallback: bool = True
    feature_contract_version: str = "v4"

    # Drift
    drift_psi_alert_threshold: float = 0.2

    # CORS — comma-separated string in .env
    allowed_origins: str = "http://localhost:8501"

    def get_allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",")]

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
        "protected_namespaces": ("settings_",),
        "extra": "ignore",   # silently ignore any .env vars not in model
    }


settings = Settings()