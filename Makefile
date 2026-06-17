# Makefile — FraudShield Platform
# Usage: make <target>

.PHONY: help install dev ui worker test lint build up down logs \
        train mlflow-ui rollback load-test clean

# ── HELP ──────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "FraudShield — Available Commands"
	@echo "================================="
	@echo "  make install      Install all dependencies"
	@echo "  make dev          Start API in dev mode (reload)"
	@echo "  make ui           Start Streamlit dashboard"
	@echo "  make worker       Start Celery worker"
	@echo "  make test         Run full test suite"
	@echo "  make lint         Run flake8 + mypy + black check"
	@echo "  make build        Build Docker images"
	@echo "  make up           Start all Docker services"
	@echo "  make down         Stop all Docker services"
	@echo "  make logs         Tail API logs"
	@echo "  make mlflow-ui    Open MLflow UI"
	@echo "  make rollback     Rollback model (VERSION=v1)"
	@echo "  make load-test    Run Locust load test"
	@echo "  make clean        Remove cache files"
	@echo ""

# ── ENVIRONMENT ───────────────────────────────────────────────────
install:
	pip install --upgrade pip
	pip install -r requirements.txt
	pip install -r requirements-dev.txt
	@echo "✓ Dependencies installed"

# ── DEVELOPMENT ───────────────────────────────────────────────────
dev:
	docker compose up redis mlflow -d
	uvicorn backend.api.main:app --reload --port 8000

ui:
	streamlit run frontend/app.py --server.port 8501

worker:
	celery -A backend.tasks.celery_app worker --loglevel=info -c 2

# ── TESTING ───────────────────────────────────────────────────────
test:
	pytest tests/ -v \
		--cov=backend \
		--cov-report=term-missing \
		--cov-fail-under=70
	@echo "✓ Tests complete"

lint:
	flake8 backend/ --max-line-length=100 --exclude=__pycache__
	black backend/ --check --line-length=100
	@echo "✓ Lint complete"

# ── DOCKER ────────────────────────────────────────────────────────
build:
	docker build -f docker/Dockerfile.api -t fraud-api:latest .
	docker build -f docker/Dockerfile.ui  -t fraud-ui:latest .
	@echo "✓ Docker images built"

up:
	docker compose up -d
	@echo "✓ All services started"
	@echo "  API:     http://localhost:8000"
	@echo "  UI:      http://localhost:8501"
	@echo "  MLflow:  http://localhost:5050"

down:
	docker compose down
	@echo "✓ All services stopped"

logs:
	docker compose logs -f api

# ── MLOPS ─────────────────────────────────────────────────────────
mlflow-ui:
	@echo "MLflow UI running at http://localhost:5050"
	@open http://localhost:5050 2>/dev/null || \
		xdg-open http://localhost:5050 2>/dev/null || true

rollback:
	@if [ -z "$(VERSION)" ]; then \
		echo "Usage: make rollback VERSION=v1"; exit 1; \
	fi
	python scripts/rollback_model.py --to-version $(VERSION)
	@echo "✓ Rollback to $(VERSION) initiated"

load-test:
	locust -f tests/load/locustfile.py \
		--host http://localhost:8000 \
		--users 100 \
		--spawn-rate 10 \
		--run-time 5m \
		--headless \
		--only-summary