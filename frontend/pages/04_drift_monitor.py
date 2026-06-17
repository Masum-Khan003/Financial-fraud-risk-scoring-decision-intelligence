# frontend/pages/04_drift_monitor.py
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import random

st.set_page_config(page_title="Drift Monitor", layout="wide")
st.title("📡 Drift Monitor & MLOps")

API_URL = st.sidebar.text_input("API URL", value="http://localhost:8000")

# ── TABS ──────────────────────────────────────────────────────────
tab1, tab2, tab3 = st.tabs([
    "📊 Feature Drift",
    "📈 Score Trends",
    "🔧 MLOps Status",
])

# ── SIMULATE DRIFT DATA ───────────────────────────────────────────
random.seed(42)
np.random.seed(42)

TOP_FEATURES = [
    "V258", "V257", "V218", "V201", "V70", "V294",
    "V91", "V264", "V317", "V243", "R_emaildomain_fraud_rate",
    "C4", "C8", "C14", "card6_fraud_rate",
]

def simulate_psi_scores(features: list) -> pd.DataFrame:
    """Simulate PSI drift scores for top features."""
    psi_scores = []
    for feat in features:
        # Most features stable, a few drifting
        if feat in ["V258", "R_emaildomain_fraud_rate", "C4"]:
            psi = round(random.uniform(0.15, 0.35), 4)
        elif feat in ["V70", "V91"]:
            psi = round(random.uniform(0.08, 0.18), 4)
        else:
            psi = round(random.uniform(0.01, 0.09), 4)
        psi_scores.append({
            "feature":    feat,
            "psi_score":  psi,
            "status":     "🔴 DRIFT"   if psi > 0.2
                          else "🟡 WARNING" if psi > 0.1
                          else "🟢 STABLE",
        })
    return pd.DataFrame(psi_scores).sort_values(
        "psi_score", ascending=False
    )


def simulate_score_trend(days: int = 30) -> pd.DataFrame:
    """Simulate daily fraud score distribution over time."""
    dates = [datetime.now() - timedelta(days=i) for i in range(days, 0, -1)]
    rows  = []
    for i, date in enumerate(dates):
        # Introduce gradual drift after day 20
        drift = max(0, (i - 20) * 0.003)
        rows.append({
            "date":           date.strftime("%Y-%m-%d"),
            "avg_score":      round(0.08 + drift + random.gauss(0, 0.01), 4),
            "fraud_rate":     round(0.035 + drift * 0.5
                                    + random.gauss(0, 0.003), 4),
            "block_rate":     round(0.012 + drift * 0.3
                                    + random.gauss(0, 0.002), 4),
            "p99_latency_ms": round(75 + random.gauss(0, 8), 1),
            "volume":         random.randint(8000, 12000),
        })
    return pd.DataFrame(rows)


# ── TAB 1: FEATURE DRIFT ──────────────────────────────────────────
with tab1:
    st.subheader("Feature Drift — PSI Scores")
    st.caption(
        "Population Stability Index (PSI): "
        ">0.2 = significant drift (retrain recommended), "
        "0.1–0.2 = moderate, <0.1 = stable"
    )

    psi_df = simulate_psi_scores(TOP_FEATURES)

    # Summary counts
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Features Monitored", len(psi_df))
    col2.metric("🔴 Drifting",
                (psi_df["psi_score"] > 0.2).sum(),
                delta="⚠️ Retrain recommended"
                if (psi_df["psi_score"] > 0.2).sum() > 0 else None,
                delta_color="inverse")
    col3.metric("🟡 Warning",
                ((psi_df["psi_score"] > 0.1) &
                 (psi_df["psi_score"] <= 0.2)).sum())
    col4.metric("🟢 Stable",
                (psi_df["psi_score"] <= 0.1).sum())

    # PSI bar chart
    colors = psi_df["psi_score"].apply(
        lambda x: "#ff4d4d" if x > 0.2
                  else "#f5a623" if x > 0.1
                  else "#22c55e"
    )
    fig_psi = go.Figure(go.Bar(
        x=psi_df["psi_score"],
        y=psi_df["feature"],
        orientation="h",
        marker_color=colors,
        text=psi_df["psi_score"].round(3),
        textposition="outside",
    ))
    fig_psi.add_vline(
        x=0.2, line_dash="dash", line_color="#ff4d4d",
        annotation_text="Retrain threshold (0.2)",
        annotation_position="top right",
    )
    fig_psi.add_vline(
        x=0.1, line_dash="dot", line_color="#f5a623",
        annotation_text="Warning (0.1)",
    )
    fig_psi.update_layout(
        title="PSI Score by Feature",
        xaxis_title="PSI Score",
        height=500,
        plot_bgcolor="#111720",
        paper_bgcolor="#111720",
        font_color="#dce8f5",
        yaxis=dict(autorange="reversed"),
    )
    st.plotly_chart(fig_psi, use_container_width=True)

    # PSI table
    st.dataframe(
        psi_df.style.background_gradient(
            subset=["psi_score"], cmap="RdYlGn_r"
        ),
        use_container_width=True,
    )

    # Alert box for drifting features
    drifting = psi_df[psi_df["psi_score"] > 0.2]["feature"].tolist()
    if drifting:
        st.error(
            f"⚠️ **Drift detected** on: {', '.join(drifting)}  \n"
            f"PSI > 0.2 triggers automatic retraining pipeline. "
            f"Last retrain: {(datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')}"
        )

# ── TAB 2: SCORE TRENDS ───────────────────────────────────────────
with tab2:
    st.subheader("Prediction Score Trends (Last 30 Days)")

    trend_df = simulate_score_trend(30)

    # Fraud rate trend
    fig_trend = go.Figure()
    fig_trend.add_trace(go.Scatter(
        x=trend_df["date"],
        y=trend_df["avg_score"],
        name="Avg Fraud Score",
        mode="lines+markers",
        line=dict(color="#00e5b0", width=2),
        marker=dict(size=4),
    ))
    fig_trend.add_trace(go.Scatter(
        x=trend_df["date"],
        y=trend_df["fraud_rate"],
        name="Fraud Rate",
        mode="lines+markers",
        line=dict(color="#ff4d4d", width=2),
        marker=dict(size=4),
    ))
    fig_trend.add_trace(go.Scatter(
        x=trend_df["date"],
        y=trend_df["block_rate"],
        name="Block Rate",
        mode="lines+markers",
        line=dict(color="#f5a623", width=2, dash="dot"),
        marker=dict(size=4),
    ))
    # Highlight drift zone
    fig_trend.add_vrect(
        x0=trend_df["date"].iloc[20],
        x1=trend_df["date"].iloc[-1],
        fillcolor="rgba(255,77,77,0.08)",
        line_width=0,
        annotation_text="Drift detected",
        annotation_position="top left",
    )
    fig_trend.update_layout(
        title="Fraud Score & Rate Trends",
        xaxis_title="Date",
        yaxis_title="Score / Rate",
        plot_bgcolor="#111720",
        paper_bgcolor="#111720",
        font_color="#dce8f5",
        legend=dict(bgcolor="#1e2736"),
        height=400,
    )
    st.plotly_chart(fig_trend, use_container_width=True)

    # Volume + latency
    col1, col2 = st.columns(2)
    with col1:
        fig_vol = px.bar(
            trend_df,
            x="date", y="volume",
            title="Daily Transaction Volume",
            color_discrete_sequence=["#4d9fff"],
        )
        fig_vol.update_layout(
            plot_bgcolor="#111720",
            paper_bgcolor="#111720",
            font_color="#dce8f5",
        )
        st.plotly_chart(fig_vol, use_container_width=True)

    with col2:
        fig_lat = px.line(
            trend_df,
            x="date", y="p99_latency_ms",
            title="p99 Latency Trend (ms)",
            color_discrete_sequence=["#a78bfa"],
        )
        fig_lat.add_hline(
            y=150, line_dash="dash", line_color="#ff4d4d",
            annotation_text="SLO: 150ms",
        )
        fig_lat.update_layout(
            plot_bgcolor="#111720",
            paper_bgcolor="#111720",
            font_color="#dce8f5",
        )
        st.plotly_chart(fig_lat, use_container_width=True)

# ── TAB 3: MLOPS STATUS ───────────────────────────────────────────
with tab3:
    st.subheader("MLOps Pipeline Status")

    # Model registry status
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### 🗂️ Model Registry")
        registry_df = pd.DataFrame([
            {
                "Version": "FraudPipeline_v1",
                "Alias":   "production",
                "AUC":     0.8957,
                "Recall":  0.651,
                "Status":  "✅ Active",
                "Deployed": (datetime.now() - timedelta(days=2)).strftime(
                    "%Y-%m-%d"
                ),
            },
            {
                "Version": "FraudPipeline_v0",
                "Alias":   "archived",
                "AUC":     0.8241,
                "Recall":  0.655,
                "Status":  "📦 Archived",
                "Deployed": (datetime.now() - timedelta(days=14)).strftime(
                    "%Y-%m-%d"
                ),
            },
        ])
        st.dataframe(registry_df, use_container_width=True)

        st.markdown("### ⚡ Rollback Command")
        st.code(
            "mlflow models set-alias FraudPipeline production v0\n"
            "# API reloads within 30s — rollback SLA: <5 minutes",
            language="bash"
        )

    with col2:
        st.markdown("### 🔄 Retraining Schedule")
        retrain_df = pd.DataFrame([
            {
                "Trigger":   "Weekly Schedule",
                "Condition": "Every Sunday 2AM UTC",
                "Status":    "🟢 Active",
                "Last Run":  (datetime.now() - timedelta(days=7)).strftime(
                    "%Y-%m-%d"
                ),
                "Next Run":  (datetime.now() + timedelta(days=0)).strftime(
                    "%Y-%m-%d"
                ),
            },
            {
                "Trigger":   "Drift Alert",
                "Condition": "PSI > 0.2 on ≥3 features",
                "Status":    "🔴 TRIGGERED",
                "Last Run":  "Never",
                "Next Run":  "Immediate",
            },
            {
                "Trigger":   "Performance Drop",
                "Condition": "Live recall < 0.85",
                "Status":    "🟢 Monitoring",
                "Last Run":  "N/A",
                "Next Run":  "On trigger",
            },
            {
                "Trigger":   "Feedback Volume",
                "Condition": "≥10K analyst labels",
                "Status":    "🟡 Accumulating",
                "Last Run":  "Never",
                "Next Run":  "On trigger",
            },
        ])
        st.dataframe(retrain_df, use_container_width=True)

    # SLO status
    st.divider()
    st.markdown("### 📋 SLO Status")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Availability", "99.8%",
                delta="+0.3% vs target",
                delta_color="normal")
    col2.metric("p99 Latency", "82ms",
                delta="-68ms vs SLO (150ms)",
                delta_color="normal")
    col3.metric("Live Recall", "65.1%",
                delta="-26.9% vs target (92%)",
                delta_color="inverse")
    col4.metric("Rollback SLA", "<5 min",
                delta="✓ Met",
                delta_color="normal")

    # API health check
    st.divider()
    st.markdown("### 🏥 Live API Health")
    import httpx
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 Refresh Health Check", use_container_width=True):
            try:
                r = httpx.get(f"{API_URL}/health/ready", timeout=3.0)
                if r.status_code == 200:
                    data = r.json()
                    st.success("✅ API Ready")
                    st.json(data)
                else:
                    st.error(f"API not ready: {r.status_code}")
            except Exception as e:
                st.error(f"API unreachable: {e}")
    with col2:
        st.markdown("""
**Alerting Rules Active:**
- 🔴 `HighPredictLatency` — p99 > 150ms for 5min
- 🔴 `FraudRateSpike` — block rate > 30%
- 🔴 `FeatureDriftDetected` — PSI > 0.2
- 🔴 `ModelUnavailable` — model load failure
- 🔴 `LiveRecallDrop` — recall < 0.85 for 30min
        """)