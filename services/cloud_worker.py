import json
import os
import sys
import time
from pathlib import Path

import paho.mqtt.client as mqtt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Frontend"))

from code.cloud_model import generate_triage_report


CLOUD_MQTT_HOST = os.getenv("CLOUD_MQTT_HOST", "localhost")
CLOUD_MQTT_PORT = int(os.getenv("CLOUD_MQTT_PORT", "1886"))

CLOUD_REQUEST_TOPIC = "fog/forward"
CLOUD_RESPONSE_TOPIC = "cloud/responses"


def _now_ms(start):
    return (time.perf_counter() - start) * 1000.0


def main():
    client = mqtt.Client()

    def on_message(client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            return

        request_id = payload.get("id")
        symptoms = payload.get("symptoms", [])
        disease_options = payload.get("disease_options", [])

        if not request_id or not isinstance(symptoms, list):
            return

        start = time.perf_counter()
        try:
            cloud_report = generate_triage_report(symptoms)
        except Exception as exc:
            cloud_report = None
            error = str(exc)
        else:
            error = None

        response = {
            "id": request_id,
            "route": "cloud",
            "cloud_report": cloud_report,
            "cloud_model": "groq/llama-3.3-70b-versatile",
            "cloud_latency_ms": _now_ms(start),
            "fog_prediction": payload.get("fog_prediction"),
            "fog_confidence": payload.get("fog_confidence"),
            "fog_latency_ms": payload.get("fog_latency_ms"),
            "error": error,
        }

        client.publish(CLOUD_RESPONSE_TOPIC, json.dumps(response))

    client.on_message = on_message
    client.connect(CLOUD_MQTT_HOST, CLOUD_MQTT_PORT, 60)
    client.subscribe(CLOUD_REQUEST_TOPIC)
    client.loop_start()

    print("Cloud worker running.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
