import html

import pandas as pd
import requests
import streamlit as st

# =====================================================================
# Configuration
# =====================================================================
try:
    # set in Streamlit Cloud -> Settings -> Secrets
    API = st.secrets["API_URL"]
except Exception:
    API = "http://localhost:8000"          # local backend when running on a laptop

INSTITUTE = "Prestige Institute of Engineering Management and Research"
CITY = "Indore"
TITLE = "AQI Monitoring System"
TEAM = ""   # optional, e.g. "Developed by: Name 1, Name 2 | Guide: Prof. Name"

GAS_GOOD = 1000         # below this ADC value the air is shown as "Good"
# at or above this value an alert is raised (same as firmware)
GAS_LIMIT = 1500
TEMP_LIMIT = 32.0       # temperature alert threshold in degrees C
OFFLINE_MIN = 5         # device is "offline" if no data for this many minutes

# Time range -> (hours, rows to fetch, chart resample rule).
# Row counts assume the device posts one reading every 30 seconds.
RANGES = {
    "1 Hour": (1, 150, None),
    "6 Hours": (6, 800, "1min"),
    "24 Hours": (24, 3000, "3min"),
}

ACK = ("We acknowledge the financial support provided by the Madhya Pradesh Council of Science and "
       "Technology (MPCST) for carrying out this project module under the research project entitled "
       "“Design and Development of an AI-IoT Integrated Air Quality Smart Surveillance System for "
       "Indoor Environments with Actionable Feedback.”")

st.set_page_config(
    page_title=f"PIEMR {CITY} | {TITLE}",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# =====================================================================
# Styling
# =====================================================================
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap');

#MainMenu, footer {visibility: hidden;}
header[data-testid="stHeader"] {background: transparent;}
[data-testid="stToolbar"], [data-testid="stDecoration"] {display: none !important;}
.block-container {
    padding: 1rem clamp(0.75rem, 3vw, 2.5rem) 2rem !important;
    max-width: 100% !important;
}

.hero, .statusbar, .kpi, .banner, .pill, .section, .footer {
    font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif;
}

/* ---------- Hero ---------- */
.hero {
    background: linear-gradient(135deg, #0b1f4d 0%, #1d4ed8 55%, #0891b2 100%);
    color: #fff;
    border-radius: 20px;
    padding: clamp(1.2rem, 3vw, 2.4rem);
    margin: 0.25rem 0 1.1rem;
    box-shadow: 0 12px 32px rgba(29, 78, 216, 0.25);
    position: relative;
    overflow: hidden;
}
.hero:after {
    content: ""; position: absolute; right: -70px; top: -70px;
    width: 240px; height: 240px; border-radius: 50%;
    background: rgba(255, 255, 255, 0.08);
}
.hero:before {
    content: ""; position: absolute; right: 90px; bottom: -90px;
    width: 180px; height: 180px; border-radius: 50%;
    background: rgba(255, 255, 255, 0.06);
}
.hero .inst {
    font-size: clamp(1.2rem, 3.6vw, 2.5rem);
    font-weight: 800; line-height: 1.15; letter-spacing: 0.4px;
    text-transform: uppercase; position: relative; z-index: 1;
}
.hero .city {
    font-size: clamp(0.95rem, 2vw, 1.35rem); font-weight: 600;
    letter-spacing: 4px; text-transform: uppercase; opacity: 0.9;
    margin-top: 0.35rem; position: relative; z-index: 1;
}
.hero .divider {
    width: 70px; height: 4px; border-radius: 4px; background: #38bdf8;
    margin: 0.9rem 0 0.8rem; position: relative; z-index: 1;
}
.hero .sub {
    font-size: clamp(1.05rem, 2.6vw, 1.7rem); font-weight: 700;
    position: relative; z-index: 1;
}
.hero .tag {
    font-size: clamp(0.78rem, 1.4vw, 0.95rem); opacity: 0.82;
    margin-top: 0.3rem; position: relative; z-index: 1;
}

/* ---------- Status bar ---------- */
.statusbar {
    display: flex; flex-wrap: wrap; gap: 0.6rem 1rem;
    align-items: center; justify-content: space-between;
    margin: 0.2rem 0 0.9rem;
}
.statusbar .meta {font-size: 0.85rem; opacity: 0.75;}
.pill {
    display: inline-flex; align-items: center; gap: 0.45rem;
    padding: 0.35rem 0.85rem; border-radius: 999px;
    font-weight: 700; font-size: 0.78rem; letter-spacing: 0.8px;
}
.pill.live {background: rgba(22,163,74,.14); color: #16a34a; border: 1px solid rgba(22,163,74,.4);}
.pill.off  {background: rgba(220,38,38,.14); color: #dc2626; border: 1px solid rgba(220,38,38,.4);}
.dot {width: 9px; height: 9px; border-radius: 50%; background: currentColor; animation: blink 1.4s infinite;}
@keyframes blink {0%, 100% {opacity: 1;} 50% {opacity: 0.3;}}

/* ---------- Banners ---------- */
.banner {
    border-radius: 14px; padding: 0.85rem 1.1rem; font-weight: 600;
    margin-bottom: 0.9rem; display: flex; gap: 0.65rem; align-items: center;
    font-size: 0.95rem;
}
.banner.ok   {background: rgba(22,163,74,.12);  border: 1px solid rgba(22,163,74,.35);  color: #16a34a;}
.banner.bad  {background: rgba(220,38,38,.12);  border: 1px solid rgba(220,38,38,.4);   color: #dc2626;}
.banner.info {background: rgba(37,99,235,.10);  border: 1px solid rgba(37,99,235,.3);   color: #2563eb;}

/* ---------- KPI cards ---------- */
.kpi-grid {display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 1rem;}
.kpi-grid.three {grid-template-columns: repeat(3, 1fr);}
@media (max-width: 900px) {.kpi-grid {grid-template-columns: repeat(2, 1fr);}}
@media (max-width: 700px) {.kpi-grid.three {grid-template-columns: 1fr;}}
.kpi {
    background: rgba(128,128,128,.08); border: 1px solid rgba(128,128,128,.22);
    border-radius: 16px; padding: 1rem 1.1rem;
    transition: transform .15s ease, box-shadow .15s ease;
}
.kpi:hover {transform: translateY(-2px); box-shadow: 0 8px 22px rgba(0,0,0,.14);}
.kpi-top {display: flex; align-items: center; justify-content: space-between;}
.kpi-label {font-size: .76rem; text-transform: uppercase; letter-spacing: .9px; opacity: .7; font-weight: 600;}
.kpi-icon {font-size: 1.25rem;}
.kpi-value {font-size: clamp(1.7rem, 4vw, 2.5rem); font-weight: 800; line-height: 1.1; margin: .4rem 0 .15rem;}
.kpi.sm .kpi-value {font-size: clamp(1.3rem, 3vw, 1.8rem);}
.kpi-unit {font-size: .45em; font-weight: 600; opacity: .7; margin-left: .3rem;}
.kpi-sub {font-size: .8rem; opacity: .68;}
.bar {height: 8px; border-radius: 999px; background: rgba(128,128,128,.25); margin-top: .6rem; overflow: hidden;}
.fill {height: 100%; border-radius: 999px;}

/* ---------- Section titles ---------- */
.section {
    font-size: 1.08rem; font-weight: 700; margin: 1.3rem 0 0.5rem;
    display: flex; align-items: center; gap: 0.55rem;
}
.section:before {content: ""; width: 5px; height: 1.15em; border-radius: 3px; background: #2563eb;}

/* ---------- Footer ---------- */
.footer {
    text-align: center; opacity: .65; font-size: .78rem; line-height: 1.7;
    margin-top: 2rem; padding-top: 1rem; border-top: 1px solid rgba(128,128,128,.25);
}
.footer .ack {
    max-width: 900px; margin: 0 auto .9rem; font-size: .8rem; line-height: 1.6;
    text-align: justify; text-align-last: center;
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# =====================================================================
# Helpers
# =====================================================================
@st.cache_data(ttl=4, show_spinner=False)
def _get(path, params):
    """Cached GET so several viewers and fragments share one backend call."""
    r = requests.get(f"{API}{path}", params=dict(params), timeout=25)
    r.raise_for_status()
    return r.json()


def fetch(path, **params):
    """Return JSON, or None if the backend cannot be reached."""
    try:
        return _get(path, tuple(sorted(params.items())))
    except Exception:
        return None


def parse_ts(series):
    """Backend timestamps (microseconds ke saath ya bina) ko IST mein badalta hai."""
    return (pd.to_datetime(series, format="ISO8601", utc=True, errors="coerce")
            .dt.tz_convert("Asia/Kolkata")
            .dt.tz_localize(None))


def to_ist(ts):
    return pd.to_datetime(ts, format="ISO8601", utc=True).tz_convert("Asia/Kolkata")


def aq_level(gas):
    if gas < GAS_GOOD:
        return "Good", "#16a34a"
    if gas < GAS_LIMIT:
        return "Moderate", "#f59e0b"
    return "Poor", "#dc2626"


def fmt(value, decimals=0):
    return "—" if pd.isna(value) else f"{value:.{decimals}f}"


def banner(kind, icon, text):
    return f"<div class='banner {kind}'><span>{icon}</span><span>{text}</span></div>"


def kpi(label, icon, value, unit, sub, accent, small=False, extra=""):
    size = " sm" if small else ""
    unit_html = f"<span class='kpi-unit'>{unit}</span>" if unit else ""
    return (
        f"<div class='kpi{size}' style='border-left:5px solid {accent}'>"
        f"<div class='kpi-top'><span class='kpi-label'>{label}</span>"
        f"<span class='kpi-icon'>{icon}</span></div>"
        f"<div class='kpi-value'>{value}{unit_html}</div>"
        f"<div class='kpi-sub'>{sub}</div>{extra}</div>"
    )


# =====================================================================
# Hero header
# =====================================================================
st.markdown(
    "<div class='hero'>"
    f"<div class='inst'>{html.escape(INSTITUTE)}</div>"
    f"<div class='city'>{html.escape(CITY)}</div>"
    "<div class='divider'></div>"
    f"<div class='sub'>{html.escape(TITLE)}</div>"
    "<div class='tag'>Real-time IoT and machine learning based air quality monitoring</div>"
    "</div>",
    unsafe_allow_html=True,
)


# =====================================================================
# Live cards (refresh every 5 s)
# =====================================================================
@st.fragment(run_every=5)
def live_cards():
    latest = fetch("/latest")
    if latest is None:
        st.markdown(
            banner("info", "🔄", "Connecting to the server. It can take up to a minute to wake up. "
                   "Retrying automatically..."),
            unsafe_allow_html=True,
        )
        return
    if not latest:
        st.markdown(
            banner("info", "⏳", "No data yet. Waiting for the sensor device to send its first reading."),
            unsafe_allow_html=True,
        )
        return

    gas = int(latest["gas_adc"])
    temp = float(latest["temp"])
    hum = float(latest["hum"])
    dht_ok = bool(latest.get("dht_ok", True))
    gas_pct = round(gas / 4095 * 100)
    level, level_color = aq_level(gas)

    last_ts = to_ist(latest["ts"])
    age_min = (pd.Timestamp.now(tz="Asia/Kolkata") - last_ts).total_seconds() / 60
    offline = age_min > OFFLINE_MIN

    pill = ("<span class='pill off'><span class='dot'></span>OFFLINE</span>" if offline
            else "<span class='pill live'><span class='dot'></span>LIVE</span>")
    device = html.escape(str(latest.get("device", "")))
    meta = (f"Device <b>{device}</b> &nbsp;•&nbsp; Last update "
            f"{last_ts.strftime('%d %b %Y, %I:%M:%S %p')} IST")
    out = f"<div class='statusbar'>{pill}<span class='meta'>{meta}</span></div>"

    gas_high = gas >= GAS_LIMIT
    temp_high = dht_ok and temp >= TEMP_LIMIT
    if offline:
        out += banner("bad", "⚠️", f"The device has not sent data for {round(age_min)} minutes. "
                      "Please check its power and WiFi connection.")
    elif gas_high and temp_high:
        out += banner("bad", "🚨", "Alert: gas level and temperature are both above the safe limits.")
    elif gas_high:
        out += banner("bad", "🚨", "Alert: gas level is above the safe limit.")
    elif temp_high:
        out += banner("bad", "🚨", "Alert: temperature is above the safe limit.")
    else:
        out += banner("ok", "✅", "All parameters are within normal limits.")

    bar = f"<div class='bar'><div class='fill' style='width:{gas_pct}%;background:{level_color}'></div></div>"
    cards = (
        kpi("Temperature", "🌡️", f"{temp:.1f}" if dht_ok else "—", "°C",
            f"Alert above {TEMP_LIMIT:.0f} °C" if dht_ok else "Sensor error", "#f97316")
        + kpi("Humidity", "💧", f"{hum:.0f}" if dht_ok else "—", "%",
              "Relative humidity" if dht_ok else "Sensor error", "#06b6d4")
        + kpi("Gas Level", "🌫️", str(gas_pct), "%", f"Raw ADC value {gas} / 4095",
              level_color, extra=bar)
        + kpi("Air Quality", "🍃", f"<span style='color:{level_color}'>{level}</span>", "",
              "Relative indicator (MQ-135)", level_color)
    )
    out += f"<div class='kpi-grid'>{cards}</div>"
    st.markdown(out, unsafe_allow_html=True)


live_cards()

# =====================================================================
# Trends
# =====================================================================
st.markdown("<div class='section'>Trends</div>", unsafe_allow_html=True)
st.radio("Time range", list(RANGES), index=1, horizontal=True,
         key="range", label_visibility="collapsed")


@st.fragment(run_every=15)
def charts():
    hours, limit, rule = RANGES[st.session_state.get("range", "6 Hours")]
    rows = fetch("/history", limit=limit)
    if rows is None:
        st.markdown(banner("info", "🔄", "Loading history..."), unsafe_allow_html=True)
        return
    if not rows:
        st.markdown(banner("info", "📈", "No history available yet."), unsafe_allow_html=True)
        return

    df = pd.DataFrame(rows)
    df["ts"] = parse_ts(df["ts"])
    df = df.dropna(subset=["ts"]).set_index("ts").sort_index()

    cutoff = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None) - pd.Timedelta(hours=hours)
    df = df[df.index >= cutoff]
    if df.empty:
        st.markdown(banner("info", "📈", "No readings in the selected time range."), unsafe_allow_html=True)
        return

    # Ignore temperature and humidity whenever the DHT11 reported an error
    if "dht_ok" in df:
        df.loc[~df["dht_ok"].astype(bool), ["temp", "hum"]] = float("nan")

    raw = df[["gas_adc", "temp", "hum"]].astype(float)
    num = raw.resample(rule).mean() if rule else raw

    tiles = (
        kpi("Average Gas Level", "📊", fmt(num["gas_adc"].mean()), "ADC", "Selected time range",
            "#2563eb", small=True)
        + kpi("Peak Gas Level", "📈", fmt(num["gas_adc"].max()), "ADC", "Highest reading",
              "#dc2626", small=True)
        + kpi("Average Temperature", "🌡️", fmt(num["temp"].mean(), 1), "°C", "Selected time range",
              "#f97316", small=True)
        + kpi("Average Humidity", "💧", fmt(num["hum"].mean()), "%", "Selected time range",
              "#06b6d4", small=True)
    )
    st.markdown(f"<div class='kpi-grid'>{tiles}</div>", unsafe_allow_html=True)

    gas_df = num[["gas_adc"]].rename(columns={"gas_adc": "Gas level (ADC)"})
    gas_df["Alert limit"] = GAS_LIMIT
    st.markdown("<div class='section'>Gas Level (MQ-135)</div>", unsafe_allow_html=True)
    st.line_chart(gas_df, color=["#2563eb", "#ef4444"], height=300)

    left, right = st.columns(2)
    with left:
        st.markdown("<div class='section'>Temperature (°C)</div>", unsafe_allow_html=True)
        st.area_chart(num[["temp"]].rename(columns={"temp": "Temperature (°C)"}),
                      color="#f97316", height=260)
    with right:
        st.markdown("<div class='section'>Humidity (%)</div>", unsafe_allow_html=True)
        st.area_chart(num[["hum"]].rename(columns={"hum": "Humidity (%)"}),
                      color="#06b6d4", height=260)

    with st.expander("Raw data and export"):
        table = raw.rename(columns={"gas_adc": "Gas (ADC)", "temp": "Temperature (°C)",
                                    "hum": "Humidity (%)"}).sort_index(ascending=False)
        st.dataframe(table)
        st.download_button("⬇️ Download CSV", table.to_csv().encode("utf-8"),
                           file_name="piemr_aqi_data.csv", mime="text/csv")


charts()


# =====================================================================
# ML insights (refresh every 30 s)
# =====================================================================
def model_panel():
    """Active model aur dono algorithms ka comparison, jo pipeline.py se aata hai."""
    info = fetch("/models") or {}
    if not info:
        return

    fc_name = info.get("forecast", {}).get("algo", "-")
    an_name = info.get("anomaly", {}).get("algo", "-")
    trained = (to_ist(info["trained_at"]).strftime("%d %b %Y, %I:%M %p")
               if info.get("trained_at") else "-")
    st.markdown(
        banner("info", "🧠",
               f"Active forecast model: <b>{html.escape(fc_name)}</b> &nbsp;|&nbsp; "
               f"Active anomaly model: <b>{html.escape(an_name)}</b>"),
        unsafe_allow_html=True,
    )
    st.caption(f"Trained on {info.get('steps', '-')} steps of 5 minutes, {trained} IST. "
               "Retrained automatically every day.")

    ft = info.get("forecast_table") or {}
    if ft:
        t = (pd.DataFrame(ft).T.reset_index()
             .rename(columns={"index": "Model", "mae": "Avg error (ADC)",
                              "mae_std": "Variation across tests"})
             .sort_values("Avg error (ADC)").reset_index(drop=True))
        st.markdown("<div class='section'>Forecast model comparison (lower error is better)</div>",
                    unsafe_allow_html=True)
        st.dataframe(t, hide_index=True, use_container_width=True)

    at = info.get("anomaly_table") or {}
    if at:
        t = (pd.DataFrame(at).T.reset_index()
             .rename(columns={"index": "Model", "precision": "Precision",
                              "recall": "Recall", "f1": "F1 score"})
             .sort_values("F1 score", ascending=False).reset_index(drop=True))
        st.markdown("<div class='section'>Anomaly model comparison (higher F1 is better)</div>",
                    unsafe_allow_html=True)
        st.dataframe(t, hide_index=True, use_container_width=True)
        st.caption("Anomaly models are checked on spikes injected into held-out data, "
                   "so treat this as a sanity check.")


@st.fragment(run_every=30)
def ml_insights():
    st.markdown("<div class='section'>AI / ML Insights</div>", unsafe_allow_html=True)
    model_panel()

    pred = fetch("/predict")
    if not pred or not pred.get("ready"):
        st.markdown(
            banner("info", "🤖", "Forecasting and anomaly detection will activate automatically "
                   "once the ML model has been trained on enough real sensor data."),
            unsafe_allow_html=True,
        )
        return

    current = pred["current_gas"]
    forecast = pred["forecast_gas"]
    diff = round(forecast - current)
    arrow = "▲" if diff > 0 else ("▼" if diff < 0 else "■")
    trend_color = "#dc2626" if diff > 0 else "#16a34a"
    fc_level, fc_color = aq_level(forecast)
    anomaly = bool(pred["anomaly"])
    an_color = "#dc2626" if anomaly else "#16a34a"

    cards = (
        kpi("Forecast: next 1 hour", "🔮", str(round(forecast)), "ADC",
            f"<span style='color:{trend_color};font-weight:700'>{arrow} {abs(diff)}</span> "
            "compared to the current value", "#7c3aed")
        + kpi("Predicted Air Quality", "🍃", f"<span style='color:{fc_color}'>{fc_level}</span>", "",
              "Expected one hour from now", fc_color)
        + kpi("Anomaly Check", "🛡️",
              f"<span style='color:{an_color}'>{'Detected' if anomaly else 'Normal'}</span>", "",
              f"Anomaly score {pred['anomaly_score']:.3f}", an_color)
    )
    st.markdown(f"<div class='kpi-grid three'>{cards}</div>", unsafe_allow_html=True)

    if pred.get("stale_minutes", 0) > 15:
        st.markdown(
            banner("info", "ℹ️", f"This prediction is based on data that is {pred['stale_minutes']} "
                   "minutes old."),
            unsafe_allow_html=True,
        )
    as_of = to_ist(pred["as_of"]).strftime("%d %b %Y, %I:%M %p")
    st.caption(f"Based on data up to {as_of} IST.")


ml_insights()

# =====================================================================
# Footer with the MPCST acknowledgement
# =====================================================================
team_line = f"<br>{html.escape(TEAM)}" if TEAM else ""
st.markdown(
    "<div class='footer'>"
    f"<p class='ack'>{html.escape(ACK)}</p>"
    f"<b>{html.escape(INSTITUTE)}, {html.escape(CITY)}</b><br>"
    "IoT based air quality monitoring • ESP32 • MQ-135 • DHT11 • FastAPI • MongoDB • scikit-learn"
    f"{team_line}<br>"
    "The gas level is a relative reading from the MQ-135 sensor. It is indicative and is not a "
    "CPCB-certified AQI."
    "</div>",
    unsafe_allow_html=True,
)