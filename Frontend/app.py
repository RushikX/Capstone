import json
import os
import queue
import time
import uuid

import paho.mqtt.client as mqtt
import streamlit as st
from code.DiseaseModel import DiseaseModel
from code.helper import prepare_symptoms_array

FOG_MQTT_HOST = os.getenv("FOG_MQTT_HOST", "localhost")
FOG_MQTT_PORT = int(os.getenv("FOG_MQTT_PORT", "1885"))
REQUEST_TOPIC = "edge/requests"
RESPONSE_TOPIC_PREFIX = "edge/responses/"
REQUEST_TIMEOUT_SEC = 60


def request_prediction(symptoms):
    request_id = str(uuid.uuid4())
    response_topic = f"{RESPONSE_TOPIC_PREFIX}{request_id}"
    response_queue = queue.Queue()

    def on_message(client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            return
        if payload.get("id") == request_id:
            response_queue.put(payload)

    client = mqtt.Client()
    client.on_message = on_message
    client.connect(FOG_MQTT_HOST, FOG_MQTT_PORT, 60)
    client.subscribe(response_topic)
    client.loop_start()

    client.publish(REQUEST_TOPIC, json.dumps({"id": request_id, "symptoms": symptoms}))

    start = time.perf_counter()
    response = None
    while time.perf_counter() - start < REQUEST_TIMEOUT_SEC:
        try:
            response = response_queue.get(timeout=0.2)
            break
        except queue.Empty:
            continue

    client.loop_stop()
    client.disconnect()

    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return response, elapsed_ms


def parse_cloud_report(text):
    if not text:
        return {}

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    data = {
        "urgency": "",
        "red_flags": [],
        "categories": [],
        "next_steps": [],
        "doctor_info": [],
        "disclaimer": "",
    }
    current = None

    for line in lines:
        if line.startswith("**Urgency Level:**"):
            data["urgency"] = line.split("**Urgency Level:**", 1)[1].strip()
            current = None
        elif line.startswith("**Red Flags Detected:**"):
            current = "red_flags"
            remaining = line.split("**Red Flags Detected:**", 1)[1].strip()
            if remaining:
                data["red_flags"].append(remaining)
        elif line.startswith("**Possible Categories"):
            current = "categories"
        elif line.startswith("**Recommended Next Steps"):
            current = "next_steps"
        elif line.startswith("**Information Your Doctor May Ask:**"):
            current = "doctor_info"
        elif line.startswith("**Disclaimer:**"):
            current = "disclaimer"
            remaining = line.split("**Disclaimer:**", 1)[1].strip()
            if remaining:
                data["disclaimer"] = remaining
        elif line.startswith("-"):
            item = line.lstrip("- ").strip()
            if current in ("red_flags", "categories", "next_steps", "doctor_info"):
                data[current].append(item)
        else:
            if current == "disclaimer":
                data["disclaimer"] = (data["disclaimer"] + " " + line).strip()
            elif current in ("red_flags", "categories", "next_steps", "doctor_info"):
                data[current].append(line)

    return data


def render_cloud_report(report_text):
    parsed = parse_cloud_report(report_text)
    urgency = parsed.get("urgency") or "UNKNOWN"

    urgency_class = "pill-info"
    if urgency.upper().startswith("EMERGENCY"):
        urgency_class = "pill-danger"
    elif urgency.upper().startswith("HIGH"):
        urgency_class = "pill-warn"
    elif urgency.upper().startswith("MODERATE"):
        urgency_class = "pill-accent"
    elif urgency.upper().startswith("LOW"):
        urgency_class = "pill-success"

    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.markdown("<div class='card-title'>Cloud Triage Report</div>", unsafe_allow_html=True)
    st.markdown(
        f"<div class='pill {urgency_class}'>Urgency: {urgency}</div>",
        unsafe_allow_html=True,
    )

    def _list_block(title, items):
        st.markdown(f"<div class='section-title'>{title}</div>", unsafe_allow_html=True)
        if not items:
            st.markdown("<div class='muted'>None provided</div>", unsafe_allow_html=True)
        else:
            for item in items:
                st.markdown(f"<div class='list-item'>• {item}</div>", unsafe_allow_html=True)

    _list_block("Red Flags", parsed.get("red_flags", []))
    _list_block("Possible Categories (Not a Diagnosis)", parsed.get("categories", []))
    _list_block("Recommended Next Steps", parsed.get("next_steps", []))
    _list_block("Information Your Doctor May Ask", parsed.get("doctor_info", []))

    disclaimer = parsed.get("disclaimer")
    if disclaimer:
        st.markdown(f"<div class='disclaimer'>{disclaimer}</div>", unsafe_allow_html=True)

    st.markdown("</div>", unsafe_allow_html=True)


st.set_page_config(page_title="Chronic Disease Prediction", layout="centered")

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700&family=Spline+Sans:wght@400;600;700&display=swap');

:root {
  --bg: #f7f1e8;
  --panel: #ffffff;
  --panel-alt: #f3eadc;
  --text: #0b0b0b;
  --muted: #2f2f2f;
  --accent: #4f8df7;
  --accent-2: #f28c6a;
  --success: #2f9e6f;
  --warning: #f0b429;
  --danger: #e0565b;
}

html, body, [class*="css"] {
  font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
  color: var(--text);
}

.stApp {
  background: radial-gradient(1000px 600px at 0% 0%, rgba(79,141,247,0.12), transparent 55%),
              radial-gradient(900px 600px at 100% 0%, rgba(242,140,106,0.12), transparent 60%),
              var(--bg);
  color: var(--text);
}

.block-container {
  max-width: 980px;
  padding-top: 2.5rem;
  padding-bottom: 3rem;
}

h1, h2, h3 {
  font-family: 'Spline Sans', sans-serif;
  letter-spacing: -0.02em;
  color: var(--text);
}

.stMarkdown h1, .stMarkdown h2, .stMarkdown h3, .stMarkdown h4, .stMarkdown h5 {
  color: var(--text) !important;
}

.stMarkdown p, .stMarkdown li, .stMarkdown span {
  color: var(--text) !important;
}

label, .stTextInput label, .stSelectbox label, .stMultiSelect label,
.stNumberInput label, .stTextArea label, .stFileUploader label {
  color: var(--text) !important;
}

div[data-baseweb="select"] * {
  color: var(--text) !important;
}

.hero {
  margin-bottom: 1.8rem;
}

.badge {
  display: inline-block;
  padding: 5px 12px;
  border-radius: 999px;
  background: #e8f0ff;
  border: 1px solid rgba(79,141,247,0.25);
  color: #1f3f73;
  font-size: 0.72rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  font-weight: 700;
}

.card {
  background: var(--panel);
  border: 1px solid rgba(31, 41, 51, 0.08);
  border-radius: 18px;
  padding: 22px 24px;
  box-shadow: 0 12px 30px rgba(31, 41, 51, 0.08);
  margin-bottom: 1.2rem;
}

.card.soft {
  background: var(--panel-alt);
}

.card-title {
  font-weight: 700;
  font-size: 1.1rem;
  margin-bottom: 0.6rem;
}

.card-row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 0;
  border-bottom: 1px solid rgba(31, 41, 51, 0.08);
}

.card-row:last-child {
  border-bottom: none;
}

.card-row span {
  color: var(--muted);
  font-size: 0.92rem;
}

.section-title {
  font-weight: 700;
  margin-top: 1rem;
  margin-bottom: 0.4rem;
  color: var(--text);
}

.list-item {
  color: var(--text);
  margin-bottom: 0.3rem;
}

.disclaimer {
  margin-top: 1rem;
  padding: 12px 14px;
  border-radius: 12px;
  background: #fff1e8;
  border: 1px solid rgba(242,140,106,0.35);
  color: #7a3d2c;
  font-size: 0.9rem;
}

.muted {
  color: var(--muted);
}

.stButton>button {
  background: linear-gradient(135deg, var(--accent), #60a5fa);
  color: #ffffff;
  border: none;
  border-radius: 12px;
  padding: 0.7rem 1.4rem;
  font-weight: 700;
  width: 100%;
}

.stButton>button:hover {
  filter: brightness(1.03);
  transform: translateY(-1px);
  transition: 120ms ease;
}

[data-baseweb="tag"] {
  background: #e9f0ff !important;
  border: 1px solid rgba(79,141,247,0.25) !important;
  color: #1f3f73 !important;
  font-weight: 600;
}

div[data-baseweb="select"] > div {
  background: white !important;
  border: 1px solid rgba(15,23,42,0.12) !important;
  border-radius: 12px !important;
}

.pill {
  display: inline-block;
  padding: 6px 12px;
  border-radius: 999px;
  font-weight: 700;
  font-size: 0.8rem;
  margin-bottom: 0.6rem;
}

.pill-danger {
  background: #ffe4e4;
  color: #b4232e;
}

.pill-warn {
  background: #fff3cd;
  color: #8a5a0a;
}

.pill-accent {
  background: #e6efff;
  color: #2b5fb8;
}

.pill-success {
  background: #e6f7ee;
  color: #1f6f4a;
}

.pill-info {
  background: #eef2f6;
  color: #3a4756;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 14px;
  margin-top: 0.6rem;
}

.metric-card {
  border: 1px solid rgba(31, 41, 51, 0.1);
  border-radius: 14px;
  padding: 12px 14px;
  background: #fff9f0;
}

.metric-label {
  text-transform: uppercase;
  letter-spacing: 0.08em;
  font-size: 0.7rem;
  color: var(--muted);
  font-weight: 700;
}

.metric-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: var(--text);
  margin-top: 0.2rem;
}

.caption {
  color: var(--muted);
  font-size: 0.85rem;
}
</style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
<div class="hero">
  <span class="badge">Fog–Cloud Triage</span>
  <h1>Chronic Disease Prediction</h1>
  <p class="caption">Clean, minimal triage with fast fog inference and cloud safety fallback.</p>
</div>
    """,
    unsafe_allow_html=True,
)

# Create disease class for local metadata
model = DiseaseModel()
model.load_xgboost("model/xgboost_model.json")

disease_options = list(model.diseases)

st.markdown("<div class='card'>", unsafe_allow_html=True)
st.markdown("<div class='card-title'>Symptoms</div>", unsafe_allow_html=True)

symptoms = st.multiselect("What are your symptoms?", options=model.all_symptoms)
prepare_symptoms_array(symptoms)

predict_clicked = st.button("Predict")

st.markdown("</div>", unsafe_allow_html=True)

if predict_clicked:
    if not symptoms:
        st.warning("Please select at least one symptom.")
        st.stop()

    with st.spinner("Sending request to Fog layer..."):
        response, total_elapsed_ms = request_prediction(symptoms)

    if not response:
        st.error("No response from Fog/Cloud within timeout.")
        st.stop()

    route = response.get("route")
    fog_prediction = response.get("fog_prediction")
    fog_confidence = response.get("fog_confidence")
    fog_latency_ms = response.get("fog_latency_ms")

    if route == "fog":
        st.markdown(
            f"""
<div class="card">
  <div class="card-title">Fog Result</div>
  <div class="card-row"><span>Disease</span><strong>{fog_prediction}</strong></div>
  <div class="card-row"><span>Confidence</span><strong>{fog_confidence*100:.2f}%</strong></div>
  <div class="card-row"><span>Route</span><strong>Fog</strong></div>
</div>
            """,
            unsafe_allow_html=True,
        )
    else:
        cloud_report = response.get("cloud_report")
        cloud_latency_ms = response.get("cloud_latency_ms")
        st.warning("Fog confidence is low. Response provided by Cloud model.")
        if cloud_report:
            render_cloud_report(cloud_report)
        else:
            st.write("Cloud report unavailable.")
            cloud_error = response.get("error")
            if cloud_error:
                st.error(f"Cloud error: {cloud_error}")

    st.markdown("<div class='card soft'>", unsafe_allow_html=True)
    st.subheader("Latency Summary")
    fog_latency_text = f"{fog_latency_ms:.1f}" if fog_latency_ms else "N/A"
    cloud_latency_text = (
        f"{cloud_latency_ms:.1f}" if route == "cloud" and cloud_latency_ms else "N/A"
    )
    total_elapsed_text = f"{total_elapsed_ms:.1f}"

    st.markdown(
        f"""
<div class="metric-grid">
  <div class="metric-card">
    <div class="metric-label">Fog Latency (ms)</div>
    <div class="metric-value">{fog_latency_text}</div>
  </div>
  <div class="metric-card">
    <div class="metric-label">Cloud Latency (ms)</div>
    <div class="metric-value">{cloud_latency_text}</div>
  </div>
  <div class="metric-card">
    <div class="metric-label">Total Elapsed (ms)</div>
    <div class="metric-value">{total_elapsed_text}</div>
  </div>
</div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"<div class='caption'>Fog broker: {FOG_MQTT_HOST}:{FOG_MQTT_PORT} | Route: {route}</div>",
        unsafe_allow_html=True,
    )
    st.markdown("</div>", unsafe_allow_html=True)
