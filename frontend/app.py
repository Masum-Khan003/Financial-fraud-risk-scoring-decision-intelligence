# frontend/app.py
import streamlit as st

st.set_page_config(
    page_title="FraudShield",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── SIDEBAR ───────────────────────────────────────────────────────
with st.sidebar:
    st.title("🛡️ FraudShield")
    st.caption("Real-Time Fraud Risk Intelligence")
    st.divider()

    api_url = st.text_input(
        "API URL",
        value="http://localhost:8000",
        help="FraudShield API endpoint"
    )

    st.divider()
    st.caption("Navigation")
    st.page_link("pages/01_simulator.py",    label="🔍 Transaction Simulator")
    st.page_link("pages/02_batch.py",        label="📦 Batch Analyzer")
    st.page_link("pages/03_model_insights.py", label="📊 Model Insights")
    st.page_link("pages/04_drift_monitor.py", label="📡 Drift Monitor")

    st.divider()
    st.caption("System Status")

    import httpx
    try:
        r = httpx.get(f"{api_url}/health/ready", timeout=2.0)
        if r.status_code == 200:
            data = r.json()
            st.success("API Ready")
            st.caption(f"Model: {data.get('model_version','?')}")
            st.caption(f"AUC: {data.get('test_auc', 0):.4f}")
        else:
            st.error("API Not Ready")
    except Exception:
        st.error("API Unreachable")

st.title("FraudShield — Fraud Risk Intelligence Platform")
st.markdown("""
A production-grade real-time fraud risk scoring system.
Select a panel from the sidebar to get started.

| Panel | Purpose |
|-------|---------|
| 🔍 Transaction Simulator | Score individual transactions in real-time |
| 📦 Batch Analyzer | Upload CSV files for bulk scoring |
| 📊 Model Insights | ROC curves, feature importance, threshold analysis |
| 📡 Drift Monitor | Feature drift detection and MLOps status |
""")