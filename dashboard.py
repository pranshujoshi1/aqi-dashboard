import requests
import pandas as pd
import streamlit as st

try:
    API = st.secrets["API_URL"]          # Streamlit Cloud pe secrets se aayega
except Exception:
    API = "http://localhost:8000"        # laptop pe local backend
GAS_LIMIT = 1500
TEMP_LIMIT = 32.0

st.set_page_config(page_title="Air Quality Monitor", page_icon="🌫️", layout="wide")

st.title("🌫️ Campus Air Quality Monitor")
st.caption("ESP32 live data → FastAPI → MongoDB → Streamlit")

# ---- sidebar ----
limit = st.sidebar.slider("History points", 50, 1000, 200, step=50)
st.sidebar.write("Gas level is a raw MQ-135 reading (relative), not CPCB AQI.")


def fetch(path, **params):
    try:
        r = requests.get(f"{API}{path}", params=params, timeout=20)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"Backend se data nahi aa raha: {e}")
        return None


# ---------------------------------------------------------------
# Live section: har 5 second mein SIRF ye hissa update hota hai
# (poora page dobara nahi chalta, isliye blur/flicker nahi aata)
# ---------------------------------------------------------------
@st.fragment(run_every=5)
def live_section():
    latest = fetch("/latest")
    if not latest:
        st.warning("Abhi koi data nahi hai. Pehle ESP32 ya fake.py se data bhejo.")
        return

    gas = latest["gas_adc"]
    temp = latest["temp"]
    hum = latest["hum"]
    gas_pct = round(gas / 4095 * 100)

    gas_high = gas >= GAS_LIMIT
    temp_high = latest.get("dht_ok", True) and temp >= TEMP_LIMIT
    if gas_high and temp_high:
        st.error("ALERT: Gas aur Temperature dono high hain!")
    elif gas_high:
        st.error("ALERT: Gas level high hai!")
    elif temp_high:
        st.error("ALERT: Temperature high hai!")
    else:
        st.success("System NORMAL")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Temperature", f"{temp} °C")
    c2.metric("Humidity", f"{hum} %")
    c3.metric("Gas (ADC)", gas)
    c4.metric("Gas level", f"{gas_pct} %")
    last_ts = pd.to_datetime(latest["ts"]).tz_localize("UTC")
    age_min = (pd.Timestamp.now(tz="UTC") - last_ts).total_seconds() / 60
    if age_min > 5:
        st.warning(f"⚠️ Device {round(age_min)} minute se data nahi bhej raha. "
                   "Power ya WiFi check karo.")
    st.caption(f"Device: {latest.get('device')} | Last update: "
               f"{last_ts.tz_convert('Asia/Kolkata').strftime('%d %b %Y, %I:%M:%S %p')} IST")

    history = fetch("/history", limit=limit)
    if history:
        df = pd.DataFrame(history)
        df["ts"] = (pd.to_datetime(df["ts"]).dt.tz_localize("UTC")
                    .dt.tz_convert("Asia/Kolkata").dt.tz_localize(None))
        df = df.set_index("ts")

        st.subheader("Gas level (MQ-135 ADC)")
        st.line_chart(df["gas_adc"])

        left, right = st.columns(2)
        with left:
            st.subheader("Temperature")
            st.line_chart(df["temp"])
        with right:
            st.subheader("Humidity")
            st.line_chart(df["hum"])

        with st.expander("Raw data"):
            st.dataframe(df.sort_index(ascending=False))


# ---------------------------------------------------------------
# ML section: dheere badalta hai, isliye har 30 second mein
# ---------------------------------------------------------------
@st.fragment(run_every=30)
def ml_section():
    st.divider()
    st.subheader("🤖 ML Prediction")
    pred = fetch("/predict")

    if not pred or not pred.get("ready"):
        st.info(pred.get("reason") if pred else "Prediction abhi available nahi hai.")
        return

    m1, m2, m3 = st.columns(3)
    m1.metric(
        "Gas level after 1 hour (forecast)",
        round(pred["forecast_gas"]),
        delta=round(pred["forecast_gas"] - pred["current_gas"]),
        delta_color="inverse",   # gas badhna = bura = laal
    )
    m2.metric("Anomaly check", "⚠️ ANOMALY" if pred["anomaly"] else "✅ Normal")
    m3.metric("Anomaly score", round(pred["anomaly_score"], 3))

    if pred["stale_minutes"] > 15:
        st.warning(f"Prediction {pred['stale_minutes']} minute purane data pe based hai "
                   f"(device: {pred['device']}).")
    st.caption(f"Based on data till {pred['as_of']} | forecast for {pred['forecast_for']} "
               f"| model: RandomForest + Isolation Forest")


live_section()
ml_section()