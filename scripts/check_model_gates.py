#!/usr/bin/env python3
# scripts/check_model_gates.py
"""
CI/CD model promotion gate checker.
Blocks deployment if model doesn't meet quality thresholds.
Gap #41.

Usage:
    python scripts/check_model_gates.py --alias staging
    python scripts/check_model_gates.py --alias production
"""
import argparse
import sys
import pickle

sys.path.insert(0, ".")
from config.settings import settings

# ── PROMOTION GATES ───────────────────────────────────────────────
GATES = {
    "staging": {
        "min_auc":       0.88,
        "min_recall":    0.60,
        "max_auc_drop":  0.05,  # max drop vs current production
    },
    "production": {
        "min_auc":       0.88,
        "min_recall":    0.60,
        "max_auc_drop":  0.02,
    },
}


def check_gates(alias: str, model_path: str) -> bool:
    gates = GATES.get(alias, GATES["staging"])

    print(f"\n{'='*55}")
    print(f"FraudShield Model Promotion Gates")
    print(f"{'='*55}")
    print(f"  Alias:      {alias}")
    print(f"  Model path: {model_path}")
    print(f"  Gates:      AUC ≥ {gates['min_auc']} | "
          f"Recall ≥ {gates['min_recall']}")

    # Load model artifact
    try:
        with open(model_path, "rb") as f:
            artifact = pickle.load(f)
        metrics = artifact["metrics"]
        print(f"\n  Model version: {artifact.get('model_version','?')}")
        print(f"  Test AUC:      {metrics['test_auc']:.4f}")
        print(f"  Test Recall:   {metrics['test_recall']:.4f}")
        print(f"  Test Precision:{metrics['test_precision']:.4f}")
        print(f"  Split type:    {metrics.get('split_type','?')}")
    except Exception as e:
        print(f"\n✗ GATE FAILED: Could not load model artifact: {e}")
        return False

    # Run checks
    results = []
    print(f"\n  Gate checks:")

    # AUC gate
    auc_pass = metrics["test_auc"] >= gates["min_auc"]
    results.append(auc_pass)
    print(f"  {'✓' if auc_pass else '✗'} "
          f"AUC ≥ {gates['min_auc']}: "
          f"{metrics['test_auc']:.4f} "
          f"{'PASS' if auc_pass else 'FAIL'}")

    # Recall gate
    recall_pass = metrics["test_recall"] >= gates["min_recall"]
    results.append(recall_pass)
    print(f"  {'✓' if recall_pass else '✗'} "
          f"Recall ≥ {gates['min_recall']}: "
          f"{metrics['test_recall']:.4f} "
          f"{'PASS' if recall_pass else 'FAIL'}")

    # Improvement over baseline
    baseline_auc = metrics.get("baseline_auc", 0.0)
    improvement_pass = metrics["test_auc"] > baseline_auc
    results.append(improvement_pass)
    print(f"  {'✓' if improvement_pass else '✗'} "
          f"AUC > baseline ({baseline_auc:.4f}): "
          f"{'PASS' if improvement_pass else 'FAIL'}")

    # Temporal split check
    split_pass = metrics.get("split_type", "") == "temporal_70_15_15"
    results.append(split_pass)
    print(f"  {'✓' if split_pass else '✗'} "
          f"Temporal split used: "
          f"{'PASS' if split_pass else 'FAIL — random split detected'}")

    # Overall result
    all_pass = all(results)
    print(f"\n{'='*55}")
    if all_pass:
        print(f"  ✓ ALL GATES PASSED — model approved for {alias}")
        print(f"{'='*55}\n")
        return True
    else:
        failed = sum(1 for r in results if not r)
        print(f"  ✗ {failed} GATE(S) FAILED — deployment blocked")
        print(f"{'='*55}\n")
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Check model promotion gates for CI/CD"
    )
    parser.add_argument(
        "--alias", type=str, default="staging",
        choices=["staging", "production"],
        help="Target alias to check gates for"
    )
    parser.add_argument(
        "--model-path", type=str,
        default="models/PHASE2_FINAL_MODEL.pkl",
        help="Path to model artifact"
    )
    args = parser.parse_args()

    passed = check_gates(args.alias, args.model_path)
    sys.exit(0 if passed else 1)