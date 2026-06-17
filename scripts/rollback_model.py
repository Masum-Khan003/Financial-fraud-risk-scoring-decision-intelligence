#!/usr/bin/env python3
# scripts/rollback_model.py
"""
One-command model rollback via MLflow alias swap.
Rollback SLA: < 5 minutes from detection to previous version live.
Gap #42.

Usage:
    python scripts/rollback_model.py --to-version 1
    make rollback VERSION=1
"""
import argparse
import sys
import time
import mlflow
from mlflow.tracking import MlflowClient

sys.path.insert(0, ".")
from config.settings import settings


def rollback(to_version: int, model_name: str = "FraudPipeline"):
    client = MlflowClient(tracking_uri=settings.mlflow_tracking_uri)

    print(f"\n{'='*50}")
    print(f"FraudShield Model Rollback")
    print(f"{'='*50}")
    print(f"  Model:      {model_name}")
    print(f"  Target:     version {to_version}")
    print(f"  MLflow URI: {settings.mlflow_tracking_uri}")

    # Verify target version exists
    try:
        version = client.get_model_version(model_name, str(to_version))
        print(f"\n✓ Target version found:")
        print(f"  Version:    {version.version}")
        print(f"  Status:     {version.status}")
        print(f"  Created:    {version.creation_timestamp}")
    except Exception as e:
        print(f"\n✗ Version {to_version} not found: {e}")
        print("  Run: mlflow models list to see available versions")
        sys.exit(1)

    # Show current production alias
    try:
        current = client.get_model_version_by_alias(
            model_name, "production"
        )
        print(f"\n  Current production: version {current.version}")
    except Exception:
        print("\n  Current production: no alias set")

    # Confirm
    print(f"\n  Rolling back production → version {to_version}")
    confirm = input("  Confirm? [y/N]: ").strip().lower()
    if confirm != "y":
        print("  Rollback cancelled.")
        sys.exit(0)

    # Execute rollback — alias swap, no redeploy needed
    start = time.time()
    client.set_registered_model_alias(
        model_name, "production", str(to_version)
    )
    elapsed = time.time() - start

    print(f"\n✓ Alias swapped in {elapsed:.2f}s")
    print(f"  API will reload model within "
          f"{settings.model_reload_interval_seconds}s")
    print(f"  Total rollback time: "
          f"< {settings.model_reload_interval_seconds + 10}s")
    print(f"\n  Verify: curl http://localhost:8000/health/ready")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Rollback FraudShield model to a previous version"
    )
    parser.add_argument(
        "--to-version", type=int, required=True,
        help="MLflow model version number to roll back to"
    )
    parser.add_argument(
        "--model-name", type=str, default="FraudPipeline",
        help="Registered model name (default: FraudPipeline)"
    )
    args = parser.parse_args()
    rollback(args.to_version, args.model_name)