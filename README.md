# Chronic Disease Prediction (Fog–Cloud Architecture)

**Overview**
This project provides a Streamlit web app for symptom‑based disease prediction, implemented with a fog–cloud architecture. The fog layer runs a local ML model (XGBoost) for fast predictions. When the fog confidence is low, the request is forwarded to a cloud layer that uses a Groq LLM to generate a structured triage report (non‑diagnostic, safety‑focused).

This is a **local cloud emulation** using Docker and MQTT to demonstrate real distributed behavior without paid cloud providers.

**Architecture**

- **Edge (UI):** Streamlit app (`Frontend/app.py`)
- **Fog:** Local Python worker (`services/fog_worker.py`) + MQTT broker
- **Cloud:** Dockerized worker (`services/cloud_worker.py`) + MQTT broker
- **Messaging:** MQTT (Mosquitto)

**How It Works**

1. The app publishes symptoms to the fog broker.
2. Fog worker predicts with XGBoost and checks confidence.
3. If confidence is high, fog responds directly.
4. If confidence is low, fog forwards to cloud.
5. Cloud worker calls Groq LLM and returns a triage report.

**Key Behavior**

- Fog returns **disease + probability**.
- Cloud returns a **triage report** (not a diagnosis).
- Latency is measured end‑to‑end by the app.

**Required Files**

- Model: `Frontend/model/xgboost_model.json`
- Data: `Frontend/data/clean_dataset.tsv`
- API key: `.env` containing `AI_clinical_triage_system`

**Prerequisites**

- Python 3.10+
- Docker Desktop
- Groq API key

**Setup**

1. Create `.env` in repo root:

```bash
AI_clinical_triage_system=YOUR_GROQ_API_KEY
```

2. Install Python dependencies:

```bash
C:\Users\rushi\miniconda3\envs\torch_gpu\python -m pip install -r Frontend/requirements.txt
```

**Run (Recommended)**
This runs MQTT brokers and the cloud worker in Docker, with the fog worker running locally.

1. Start brokers + cloud worker:

```bash
docker compose up -d --build
```

2. Start fog worker (local):

```bash
C:\Users\rushi\miniconda3\envs\torch_gpu\python services/fog_worker.py
```

3. Start the app:

```bash
cd Frontend
streamlit run app.py
```

**Optional: Run Cloud Worker Locally**
If you do not want Docker for the cloud worker, keep the brokers running and run:

```bash
C:\Users\rushi\miniconda3\envs\torch_gpu\python services/cloud_worker.py
```

**Ports**

- Fog MQTT broker: `1885`
- Cloud MQTT broker: `1886`

**Environment Variables**

- `AI_clinical_triage_system` – Groq API key (required)
- `FOG_CONFIDENCE_THRESHOLD` – default 0.90 (set on fog worker)
- `FOG_MQTT_HOST`, `FOG_MQTT_PORT` – defaults `localhost:1885`
- `CLOUD_MQTT_HOST`, `CLOUD_MQTT_PORT` – defaults `localhost:1886`

**Sample Cloud Routing Test Cases**
These typically route to cloud with the current threshold (0.90):

- `breathlessness, cough, family_history, fatigue, high_fever`
- `headache, loss_of_balance, nausea, spinning_movements, vomiting`

**Security**

- `.env` is ignored by git.
- Do not commit API keys.

**Project Structure**

- `Frontend/app.py` – Streamlit UI (edge)
- `Frontend/code/DiseaseModel.py` – XGBoost wrapper (fog)
- `Frontend/code/cloud_model.py` – Groq triage client (cloud)
- `services/fog_worker.py` – fog worker
- `services/cloud_worker.py` – cloud worker
- `docker-compose.yml` – brokers + cloud worker

**Disclaimer**
This project is for educational demonstration only. The cloud layer returns non‑diagnostic triage guidance and must not be used for medical diagnosis.
