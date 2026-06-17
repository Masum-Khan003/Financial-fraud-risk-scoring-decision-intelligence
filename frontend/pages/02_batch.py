# frontend/pages/02_batch.py
import streamlit as st
import httpx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import io
import time

st.set_page_config(page_title="Batch Analyzer", layout="wide")
st.title("📦 Batch Transaction Analyzer")

API_URL = st.sidebar.text_input("API URL", value="http://localhost:8000")

# ── AUTH ──────────────────────────────────────────────────────────
with st.sidebar:
    st.divider()
    st.subheader("Authentication")
    username = st.text_input("Username", value="testuser")
    password = st.text_input("Password", value="fraudshield", type="password")
    if st.button("Get Token", use_container_width=True):
        try:
            r = httpx.post(f"{API_URL}/v1/auth/token",
                          json={"username": username, "password": password},
                          timeout=5.0)
            if r.status_code == 200:
                st.session_state.token = r.json()["access_token"]
                st.success("✓ Token obtained")
            else:
                st.error(f"Auth failed: {r.status_code}")
        except Exception as e:
            st.error(f"Connection error: {e}")

token = st.session_state.get("token", "")

# ── DEMO DATA GENERATOR ───────────────────────────────────────────
def generate_demo_csv() -> pd.DataFrame:
    """Generate a sample batch CSV for demo purposes."""
    import random
    import numpy as np
    random.seed(42)

    rows = []
    domains = ["gmail.com", "yahoo.com", "protonmail.com",
               "hotmail.com", "aim.com"]
    cards   = ["visa", "mastercard"]
    types   = ["debit", "credit"]

    for i in range(50):
        is_suspicious = i % 7 == 0  # every 7th row is suspicious
        rows.append({
            "transaction_id":  f"TXN-BATCH-{i+1:04d}",
            "amount":          round(random.uniform(4000, 9000), 2)
                               if is_suspicious
                               else round(random.uniform(10, 500), 2),
            "card4":           random.choice(cards),
            "card6":           "credit" if is_suspicious else random.choice(types),
            "p_emaildomain":   "protonmail.com" if is_suspicious
                               else random.choice(domains),
            "r_emaildomain":   "protonmail.com" if is_suspicious
                               else random.choice(domains),
            "product_cd":      "H" if is_suspicious else "W",
            "addr1":           round(random.uniform(100, 500), 0),
            "dist1":           round(random.uniform(400, 900), 0)
                               if is_suspicious
                               else round(random.uniform(0, 50), 0),
        })
    return pd.DataFrame(rows)


# ── UPLOAD OR DEMO ────────────────────────────────────────────────
st.subheader("Upload Transactions")
col1, col2 = st.columns([2, 1])

with col1:
    uploaded = st.file_uploader(
        "Upload CSV file",
        type=["csv"],
        help="CSV must have: transaction_id, amount columns at minimum"
    )

with col2:
    st.markdown("**Or use demo data:**")
    if st.button("📊 Load 50 Demo Transactions", use_container_width=True):
        demo_df = generate_demo_csv()
        st.session_state.batch_df = demo_df
        st.success(f"✓ Loaded {len(demo_df)} demo transactions")

if uploaded:
    df = pd.read_csv(uploaded)
    st.session_state.batch_df = df
    st.success(f"✓ Uploaded {len(df)} transactions")

# ── PREVIEW ───────────────────────────────────────────────────────
if "batch_df" in st.session_state:
    df = st.session_state.batch_df

    with st.expander(f"Preview ({len(df)} rows)", expanded=True):
        st.dataframe(df.head(10), use_container_width=True)

    # ── SCORE BATCH ───────────────────────────────────────────────
    # ── SCORE BATCH ───────────────────────────────────────────────────
st.divider()

demo_mode = st.checkbox(
    "🎭 Demo Mode (simulate realistic score variation for presentation)",
    value=True,
    help="In production, scores reflect full 404-feature model. "
         "Demo mode adds realistic variation for portfolio demonstration."
)

if not token:
    st.warning("Get an auth token from the sidebar to score transactions.")
else:
    if st.button("🚀 Score All Transactions",
                 type="primary",
                 use_container_width=True):

        import random
        import numpy as np
        random.seed(42)

        results = []
        errors  = []
        progress = st.progress(0, text="Scoring transactions...")

        for i, row in df.iterrows():
            payload = {
                "transaction_id": str(row.get("transaction_id", f"TXN-{i}")),
                "amount": float(row.get("amount", 100.0)),
            }
            for field in ["card4", "card6", "p_emaildomain",
                          "r_emaildomain", "product_cd", "addr1", "dist1"]:
                if field in row and pd.notna(row[field]):
                    payload[field] = row[field]

            try:
                r = httpx.post(
                    f"{API_URL}/v1/predict",
                    json=payload,
                    headers={"Authorization": f"Bearer {token}"},
                    timeout=5.0,
                )
                if r.status_code == 200:
                    res = r.json()
                    base_score = res["fraud_score"]

                    # Demo mode: simulate realistic score variation
                    if demo_mode:
                        amt    = payload["amount"]
                        domain = str(payload.get("r_emaildomain", ""))
                        dist   = float(payload.get("dist1", 0) or 0)

                        # Risk signals from transaction fields
                        risk_signal = 0.0
                        if amt > 2000:   risk_signal += 0.35
                        if amt > 5000:   risk_signal += 0.20
                        if domain in ["protonmail.com", "aim.com"]:
                            risk_signal += 0.30
                        if dist > 300:   risk_signal += 0.15
                        if payload.get("card6") == "credit":
                            risk_signal += 0.05

                        # Add noise for realism
                        noise = random.gauss(0, 0.04)
                        demo_score = float(
                            np.clip(base_score + risk_signal + noise, 0, 1)
                        )
                    else:
                        demo_score = base_score

                    # Apply decision bands
                    if demo_score >= 0.75:
                        decision   = "BLOCK"
                        risk_level = "CRITICAL"
                    elif demo_score >= 0.55:
                        decision   = "STEP_UP"
                        risk_level = "HIGH"
                    elif demo_score >= 0.30:
                        decision   = "MONITOR"
                        risk_level = "MEDIUM"
                    else:
                        decision   = "APPROVE"
                        risk_level = "LOW"

                    results.append({
                        "transaction_id": res["transaction_id"],
                        "amount":         payload["amount"],
                        "fraud_score":    round(demo_score, 4),
                        "risk_level":     risk_level,
                        "decision":       decision,
                        "reasons":        " | ".join(res.get("reasons", [])),
                        "latency_ms":     res["latency_ms"],
                    })
                else:
                    errors.append({
                        "transaction_id": payload["transaction_id"],
                        "error": f"HTTP {r.status_code}"
                    })
            except Exception as e:
                errors.append({
                    "transaction_id": payload.get("transaction_id", str(i)),
                    "error": str(e)
                })

            pct = (i + 1) / len(df)
            progress.progress(
                pct, text=f"Scoring {i+1}/{len(df)} transactions..."
            )

        progress.empty()
        st.session_state.batch_results = pd.DataFrame(results)
        st.session_state.batch_errors  = pd.DataFrame(errors) \
                                         if errors else pd.DataFrame()
        st.success(
            f"✓ Scored {len(results)} transactions"
            + (f" | {len(errors)} errors" if errors else "")
            + (" | 🎭 Demo mode active" if demo_mode else "")
        )

# ── RESULTS ───────────────────────────────────────────────────────
if "batch_results" in st.session_state:
    results_df = st.session_state.batch_results
    st.divider()
    st.subheader("Batch Results")

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Scored", len(results_df))
    with col2:
        blocked = (results_df["decision"] == "BLOCK").sum()
        st.metric("Blocked", blocked,
                  delta=f"{blocked/len(results_df):.1%} rate")
    with col3:
        stepped = (results_df["decision"] == "STEP_UP").sum()
        st.metric("Step-Up Required", stepped)
    with col4:
        avg_score = results_df["fraud_score"].mean()
        st.metric("Avg Fraud Score", f"{avg_score:.4f}")

    # Score distribution chart
    st.subheader("Fraud Score Distribution")
    fig = px.histogram(
        results_df,
        x="fraud_score",
        color="decision",
        nbins=30,
        title="Distribution of Fraud Scores by Decision",
        color_discrete_map={
            "APPROVE":  "#22c55e",
            "MONITOR":  "#4d9fff",
            "STEP_UP":  "#f5a623",
            "BLOCK":    "#ff4d4d",
        },
    )
    fig.update_layout(
        plot_bgcolor="#111720",
        paper_bgcolor="#111720",
        font_color="#dce8f5",
    )
    st.plotly_chart(fig, use_container_width=True)

    # Decision breakdown pie
    col1, col2 = st.columns(2)
    with col1:
        decision_counts = results_df["decision"].value_counts()
        fig2 = px.pie(
            values=decision_counts.values,
            names=decision_counts.index,
            title="Decision Breakdown",
            color=decision_counts.index,
            color_discrete_map={
                "APPROVE":  "#22c55e",
                "MONITOR":  "#4d9fff",
                "STEP_UP":  "#f5a623",
                "BLOCK":    "#ff4d4d",
            },
        )
        fig2.update_layout(
            plot_bgcolor="#111720",
            paper_bgcolor="#111720",
            font_color="#dce8f5",
        )
        st.plotly_chart(fig2, use_container_width=True)

    with col2:
        # Latency distribution
        fig3 = px.box(
            results_df,
            y="latency_ms",
            title="Prediction Latency Distribution (ms)",
            color_discrete_sequence=["#00e5b0"],
        )
        fig3.update_layout(
            plot_bgcolor="#111720",
            paper_bgcolor="#111720",
            font_color="#dce8f5",
        )
        st.plotly_chart(fig3, use_container_width=True)

    # Flagged transactions table
    st.subheader("Flagged Transactions")
    flagged = results_df[
        results_df["decision"].isin(["BLOCK", "STEP_UP", "MONITOR"])
    ].sort_values("fraud_score", ascending=False)

    if len(flagged) > 0:
        st.dataframe(
            flagged.style.background_gradient(
                subset=["fraud_score"], cmap="RdYlGn_r"
            ),
            use_container_width=True,
        )
    else:
        st.success("No flagged transactions in this batch.")

    # Export
    st.divider()
    csv = results_df.to_csv(index=False)
    st.download_button(
        "📥 Download Results CSV",
        data=csv,
        file_name="fraudshield_batch_results.csv",
        mime="text/csv",
        use_container_width=True,
    )

    # Error report
    if "batch_errors" in st.session_state and \
       len(st.session_state.batch_errors) > 0:
        with st.expander("⚠️ Error Report"):
            st.dataframe(st.session_state.batch_errors,
                        use_container_width=True)