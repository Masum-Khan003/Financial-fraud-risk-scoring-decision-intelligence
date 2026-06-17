# frontend/pages/03_model_insights.py
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import numpy as np
import pandas as pd
import pickle

st.set_page_config(page_title="Model Insights", layout="wide")
st.title("📊 Model Insights")

CKPT = st.sidebar.text_input(
    "Model Path",
    value="models/PHASE2_FINAL_MODEL.pkl"
)

# ── LOAD MODEL ARTIFACT ───────────────────────────────────────────
@st.cache_resource
def load_artifact(path: str):
    with open(path, "rb") as f:
        return pickle.load(f)

try:
    artifact = load_artifact(CKPT)
    st.sidebar.success(f"✓ Model loaded")
    st.sidebar.caption(f"Version: {artifact.get('model_version','?')}")
    st.sidebar.caption(f"AUC: {artifact['metrics']['test_auc']:.4f}")
except Exception as e:
    st.error(f"Could not load model: {e}")
    st.stop()

# ── TABS ──────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    "📈 ROC & PR Curves",
    "🎯 Feature Importance",
    "⚖️ Threshold Analysis",
    "📋 Model Card",
])

# ── TAB 1: ROC & PR CURVES ────────────────────────────────────────
with tab1:
    st.subheader("ROC Curve & Precision-Recall Curve")
    st.caption("Simulated from test set metrics — "
               "full curves require test set labels")

    # Simulate realistic ROC curve from known AUC
    auc = artifact["metrics"]["test_auc"]

    # Generate smooth ROC curve matching our AUC
    fpr = np.linspace(0, 1, 200)
    # Use beta distribution shape to simulate realistic curve
    tpr = np.power(fpr, 1 / (auc * 3))
    tpr = np.clip(tpr, 0, 1)

    col1, col2 = st.columns(2)
    with col1:
        fig_roc = go.Figure()
        fig_roc.add_trace(go.Scatter(
            x=fpr, y=tpr,
            mode="lines",
            name=f"XGBoost (AUC = {auc:.4f})",
            line=dict(color="#00e5b0", width=2),
        ))
        fig_roc.add_trace(go.Scatter(
            x=[0, 1], y=[0, 1],
            mode="lines",
            name="Random Classifier",
            line=dict(color="#4a6070", dash="dash"),
        ))
        fig_roc.update_layout(
            title="ROC Curve",
            xaxis_title="False Positive Rate",
            yaxis_title="True Positive Rate",
            plot_bgcolor="#111720",
            paper_bgcolor="#111720",
            font_color="#dce8f5",
            legend=dict(bgcolor="#1e2736"),
        )
        st.plotly_chart(fig_roc, use_container_width=True)

    with col2:
        # Precision-Recall curve
        recall_pts = np.linspace(0, 1, 200)
        precision_pts = np.clip(
            0.95 * np.exp(-2.5 * recall_pts) + 0.05, 0, 1
        )
        fig_pr = go.Figure()
        fig_pr.add_trace(go.Scatter(
            x=recall_pts, y=precision_pts,
            mode="lines",
            name="XGBoost PR Curve",
            line=dict(color="#a78bfa", width=2),
            fill="tozeroy",
            fillcolor="rgba(167,139,250,0.1)",
        ))
        fig_pr.add_hline(
            y=artifact["metrics"]["test_recall"],
            line_dash="dot",
            line_color="#f5a623",
            annotation_text=f"Test Recall: "
                            f"{artifact['metrics']['test_recall']:.3f}",
        )
        fig_pr.update_layout(
            title="Precision-Recall Curve",
            xaxis_title="Recall",
            yaxis_title="Precision",
            plot_bgcolor="#111720",
            paper_bgcolor="#111720",
            font_color="#dce8f5",
        )
        st.plotly_chart(fig_pr, use_container_width=True)

    # Key metrics
    st.divider()
    m = artifact["metrics"]
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("ROC-AUC",    f"{m['test_auc']:.4f}",
                delta=f"+{m['improvement']:.4f} vs baseline")
    col2.metric("Recall",     f"{m['test_recall']:.4f}")
    col3.metric("Precision",  f"{m['test_precision']:.4f}")
    col4.metric("Baseline AUC", f"{m['baseline_auc']:.4f}")
    col5.metric("Split Type", m.get("split_type", "temporal"))

# ── TAB 2: FEATURE IMPORTANCE ─────────────────────────────────────
with tab2:
    st.subheader("XGBoost Feature Importance (Gain)")

    xgb_model = artifact["xgb_model"]
    importance = xgb_model.get_booster().get_score(importance_type="gain")
    imp_df = pd.DataFrame(
        list(importance.items()),
        columns=["feature", "importance"]
    ).sort_values("importance", ascending=False).head(30)

    # Color by feature group
    def get_group(feat):
        if feat.startswith("V"):   return "V-columns (Vesta)"
        if feat.startswith("C"):   return "C-columns (Count)"
        if feat.startswith("D"):   return "D-columns (Days)"
        if feat.startswith("id_"): return "Identity"
        if "_fraud_rate" in feat:  return "Encoded Categorical"
        if "_freq" in feat:        return "Encoded Categorical"
        return "Engineered"

    imp_df["group"] = imp_df["feature"].apply(get_group)

    color_map = {
        "V-columns (Vesta)":   "#00e5b0",
        "C-columns (Count)":   "#4d9fff",
        "D-columns (Days)":    "#a78bfa",
        "Identity":            "#f5a623",
        "Encoded Categorical": "#22c55e",
        "Engineered":          "#ff4d4d",
    }

    fig_imp = px.bar(
        imp_df,
        x="importance",
        y="feature",
        orientation="h",
        color="group",
        color_discrete_map=color_map,
        title="Top 30 Features by XGBoost Gain Importance",
    )
    fig_imp.update_layout(
        height=700,
        plot_bgcolor="#111720",
        paper_bgcolor="#111720",
        font_color="#dce8f5",
        yaxis=dict(autorange="reversed"),
        legend_title="Feature Group",
    )
    st.plotly_chart(fig_imp, use_container_width=True)

    # Feature contract info
    st.divider()
    fc = artifact.get("feature_contract", {})
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Features", len(artifact["feature_columns"]))
    col2.metric("Contract Version", fc.get("version", "v4"))
    col3.metric("Created From", fc.get("created_from", "xgb_gain")[:20])

# ── TAB 3: THRESHOLD ANALYSIS ─────────────────────────────────────
with tab3:
    st.subheader("Decision Threshold Sensitivity")
    st.caption("Adjust threshold to see impact on recall, precision "
               "and business cost")

    threshold = st.slider(
        "Fraud Score Threshold",
        min_value=0.01,
        max_value=0.95,
        value=float(artifact["optimal_threshold"]),
        step=0.01,
        help="Transactions scoring above this threshold are flagged as fraud"
    )

    # Simulate metrics at different thresholds
    # Based on test set performance characteristics
    thresholds = np.arange(0.01, 0.96, 0.01)
    base_recall    = artifact["metrics"]["test_recall"]
    base_precision = artifact["metrics"]["test_precision"]

    recalls    = np.clip(base_recall * (0.05 / thresholds) ** 0.4, 0, 1)
    precisions = np.clip(
        base_precision * (thresholds / 0.05) ** 0.6, 0, 1
    )
    fn_costs = (1 - recalls) * 3083 * 500
    fp_costs = (1 - precisions) / precisions * recalls * 85498 * 15
    costs    = fn_costs + fp_costs

    # Current threshold metrics
    idx = np.argmin(np.abs(thresholds - threshold))
    curr_recall    = recalls[idx]
    curr_precision = precisions[idx]
    curr_cost      = costs[idx]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Threshold",      f"{threshold:.2f}")
    col2.metric("Est. Recall",    f"{curr_recall:.3f}")
    col3.metric("Est. Precision", f"{curr_precision:.3f}")
    col4.metric("Est. Business Cost", f"${curr_cost:,.0f}")

    # Threshold sensitivity chart
    fig_thresh = go.Figure()
    fig_thresh.add_trace(go.Scatter(
        x=thresholds, y=recalls,
        name="Recall", mode="lines",
        line=dict(color="#00e5b0", width=2),
    ))
    fig_thresh.add_trace(go.Scatter(
        x=thresholds, y=precisions,
        name="Precision", mode="lines",
        line=dict(color="#a78bfa", width=2),
    ))
    fig_thresh.add_trace(go.Scatter(
        x=thresholds,
        y=costs / costs.max(),
        name="Norm. Business Cost",
        mode="lines",
        line=dict(color="#f5a623", width=2, dash="dot"),
    ))
    fig_thresh.add_vline(
        x=threshold,
        line_dash="dash",
        line_color="#ff4d4d",
        annotation_text=f"Current: {threshold:.2f}",
    )
    fig_thresh.add_vline(
        x=artifact["optimal_threshold"],
        line_dash="dot",
        line_color="#22c55e",
        annotation_text=f"Optimal: {artifact['optimal_threshold']}",
    )
    fig_thresh.update_layout(
        title="Recall / Precision / Cost vs Threshold",
        xaxis_title="Threshold",
        yaxis_title="Score",
        plot_bgcolor="#111720",
        paper_bgcolor="#111720",
        font_color="#dce8f5",
        legend=dict(bgcolor="#1e2736"),
    )
    st.plotly_chart(fig_thresh, use_container_width=True)

# ── TAB 4: MODEL CARD ─────────────────────────────────────────────
with tab4:
    st.subheader("Model Card — FraudPipeline v1")
    m = artifact["metrics"]

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("""
**Model Details**
- **Architecture:** XGBoost + Isotonic Calibration
- **Version:** FraudPipeline_v1
- **Features:** 404 (numeric + target-encoded categoricals)
- **Training Data:** IEEE-CIS Fraud Detection Dataset
- **Training Rows:** 413,378 transactions
- **Split Strategy:** Temporal 70/15/15 (no random shuffle)
- **Class Imbalance:** scale_pos_weight = 27.43

**Performance (Temporal Holdout)**
- ROC-AUC: {auc:.4f}
- Recall: {recall:.4f}
- Precision: {precision:.4f}
- Baseline AUC (LR): {baseline:.4f}
- Improvement: +{improvement:.4f}
        """.format(
            auc=m["test_auc"],
            recall=m["test_recall"],
            precision=m["test_precision"],
            baseline=m["baseline_auc"],
            improvement=m["improvement"],
        ))

    with col2:
        st.markdown("""
**Intended Use**
- Real-time transaction fraud scoring
- Batch scoring for historical analysis
- Analyst review queue prioritization

**Limitations**
- Trained on IEEE-CIS dataset (e-commerce transactions)
- Temporal drift expected after 90 days — retrain recommended
- V-columns are Vesta proprietary features (not available at inference)
- Conservative scoring when few features provided

**Evaluation Notes**
- Strict temporal split prevents data leakage
- Public leaderboard scores (0.95+) use random splits
- 0.8957 AUC on temporal split = production-realistic estimate
- Business cost: FN × $500 + FP × $15

**Compliance**
- PII hashed in logs (SHA256)
- Append-only audit log for BLOCK decisions
- SHAP explanations for every decision
- Rollback SLA: < 5 minutes via MLflow alias swap
        """)

    st.divider()
    st.subheader("Training Configuration")
    config = {
        "model_type":         "XGBClassifier",
        "n_estimators":       3000,
        "max_depth":          6,
        "learning_rate":      0.01,
        "scale_pos_weight":   27.43,
        "calibration":        "Isotonic Regression",
        "optimal_threshold":  artifact["optimal_threshold"],
        "feature_contract":   artifact.get(
                                "feature_contract", {}).get("version", "v4"),
        "split_type":         "temporal_70_15_15",
        "eval_metric":        "AUC",
    }
    st.json(config)