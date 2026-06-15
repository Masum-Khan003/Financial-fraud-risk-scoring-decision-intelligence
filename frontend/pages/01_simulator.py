# frontend/pages/01_simulator.py
import streamlit as st
import httpx
import json
from datetime import datetime

st.set_page_config(page_title="Transaction Simulator", layout="wide")
st.title("🔍 Live Transaction Simulator")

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
if not token:
    st.warning("Get an auth token from the sidebar to begin.")
    st.stop()

# ── TRANSACTION FORM ─────────────────────────────────────────────
st.subheader("Transaction Details")

col1, col2, col3 = st.columns(3)

with col1:
    transaction_id = st.text_input(
        "Transaction ID",
        value=f"TXN-{datetime.now().strftime('%H%M%S')}"
    )
    amount = st.number_input(
        "Amount ($)", min_value=0.01, value=150.00, step=10.0
    )
    card4 = st.selectbox(
        "Card Brand", ["visa", "mastercard", "american express", "discover"]
    )
    card6 = st.selectbox("Card Type", ["debit", "credit"])

with col2:
    p_emaildomain = st.selectbox(
        "Payer Email Domain",
        ["gmail.com", "yahoo.com", "hotmail.com",
         "protonmail.com", "aim.com", "other"]
    )
    r_emaildomain = st.selectbox(
        "Recipient Email Domain",
        ["gmail.com", "yahoo.com", "hotmail.com",
         "protonmail.com", "aim.com", "other"]
    )
    product_cd = st.selectbox(
        "Product Code", ["W", "H", "C", "S", "R"]
    )

with col3:
    addr1 = st.number_input("Billing Address Code", value=299.0)
    dist1 = st.number_input("Distance (km)", value=0.0)
    transaction_dt = st.number_input(
        "Transaction Time (seconds offset)", value=86400
    )

# ── SCORE BUTTON ─────────────────────────────────────────────────
st.divider()
if st.button("🔍 Score Transaction", type="primary", use_container_width=True):
    payload = {
        "transaction_id":  transaction_id,
        "amount":          amount,
        "card4":           card4,
        "card6":           card6,
        "p_emaildomain":   p_emaildomain,
        "r_emaildomain":   r_emaildomain,
        "product_cd":      product_cd,
        "addr1":           addr1,
        "dist1":           dist1,
        "transaction_dt":  int(transaction_dt),
    }

    with st.spinner("Scoring transaction..."):
        try:
            r = httpx.post(
                f"{API_URL}/v1/predict",
                json=payload,
                headers={"Authorization": f"Bearer {token}"},
                timeout=5.0,
            )
            if r.status_code == 200:
                result = r.json()
                st.session_state.last_result = result
            else:
                st.error(f"API error {r.status_code}: {r.text}")
                st.stop()
        except Exception as e:
            st.error(f"Connection error: {e}")
            st.stop()

# ── RESULTS ───────────────────────────────────────────────────────
if "last_result" in st.session_state:
    result = st.session_state.last_result

    # Decision badge
    decision = result["decision"]
    score    = result["fraud_score"]
    risk     = result["risk_level"]

    COLORS = {
        "APPROVE":  ("🟢", "green",  "APPROVE"),
        "MONITOR":  ("🔵", "blue",   "MONITOR"),
        "STEP_UP":  ("🟡", "orange", "STEP-UP"),
        "BLOCK":    ("🔴", "red",    "BLOCK"),
    }
    icon, color, label = COLORS.get(decision, ("⚪", "gray", decision))

    st.divider()
    st.subheader("Risk Assessment Result")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Fraud Score", f"{score:.4f}")
    with col2:
        st.metric("Risk Level", risk)
    with col3:
        st.metric("Decision", f"{icon} {label}")
    with col4:
        st.metric("Latency", f"{result['latency_ms']:.1f}ms")

    # Fraud score gauge
    st.progress(score, text=f"Fraud Probability: {score:.1%}")

    if result.get("degraded_mode"):
        st.warning("⚠️ Running in degraded mode — Redis unavailable")

    # Reason codes
    if result.get("reasons"):
        st.subheader("Risk Factors")
        for reason in result["reasons"]:
            st.markdown(f"• {reason}")

    # Rules triggered
    if result.get("rules_triggered"):
        st.subheader("Business Rules Triggered")
        for rule in result["rules_triggered"]:
            st.error(f"🚨 {rule}")

    # Raw response
    with st.expander("Raw API Response"):
        st.json(result)