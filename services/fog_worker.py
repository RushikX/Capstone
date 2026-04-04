import json
import os
import sys
import time
from pathlib import Path

import paho.mqtt.client as mqtt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Frontend"))

from code.DiseaseModel import DiseaseModel
from code.helper import prepare_symptoms_array


FOG_MQTT_HOST = os.getenv("FOG_MQTT_HOST", "localhost")
FOG_MQTT_PORT = int(os.getenv("FOG_MQTT_PORT", "1885"))
CLOUD_MQTT_HOST = os.getenv("CLOUD_MQTT_HOST", "localhost")
CLOUD_MQTT_PORT = int(os.getenv("CLOUD_MQTT_PORT", "1886"))

REQUEST_TOPIC = "edge/requests"
RESPONSE_TOPIC_PREFIX = "edge/responses/"
CLOUD_REQUEST_TOPIC = "fog/forward"
CLOUD_RESPONSE_TOPIC = "cloud/responses"

FOG_CONFIDENCE_THRESHOLD = float(os.getenv("FOG_CONFIDENCE_THRESHOLD", "0.90"))


def _load_model():
    model = DiseaseModel()
    model_path = Path("Frontend") / "model" / "xgboost_model.json"
    model.load_xgboost(str(model_path))
    return model


def _now_ms(start):
    return (time.perf_counter() - start) * 1000.0


def main():
    model = _load_model()
    disease_options = list(model.diseases)

    fog_client = mqtt.Client()
    cloud_client = mqtt.Client()

    def on_cloud_message(client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            return

        request_id = payload.get("id")
        if not request_id:
            return

        response_topic = f"{RESPONSE_TOPIC_PREFIX}{request_id}"
        fog_client.publish(response_topic, json.dumps(payload))

    def on_fog_message(client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            return

        request_id = payload.get("id")
        symptoms = payload.get("symptoms", [])
        if not request_id or not isinstance(symptoms, list):
            return

        start = time.perf_counter()
        X = prepare_symptoms_array(symptoms)
        fog_prediction, fog_confidence = model.predict(X)
        fog_latency_ms = _now_ms(start)

        fog_confidence = float(fog_confidence)

        if fog_confidence >= FOG_CONFIDENCE_THRESHOLD:
            response = {
                "id": request_id,
                "route": "fog",
                "fog_prediction": fog_prediction,
                "fog_confidence": fog_confidence,
                "fog_latency_ms": fog_latency_ms,
                "model": "xgboost",
            }
            response_topic = f"{RESPONSE_TOPIC_PREFIX}{request_id}"
            fog_client.publish(response_topic, json.dumps(response))
            return

        forward = {
            "id": request_id,
            "symptoms": symptoms,
            "fog_prediction": fog_prediction,
            "fog_confidence": fog_confidence,
            "fog_latency_ms": fog_latency_ms,
            "disease_options": disease_options,
        }
        cloud_client.publish(CLOUD_REQUEST_TOPIC, json.dumps(forward))

    fog_client.on_message = on_fog_message
    cloud_client.on_message = on_cloud_message

    fog_client.connect(FOG_MQTT_HOST, FOG_MQTT_PORT, 60)
    cloud_client.connect(CLOUD_MQTT_HOST, CLOUD_MQTT_PORT, 60)

    fog_client.subscribe(REQUEST_TOPIC)
    cloud_client.subscribe(CLOUD_RESPONSE_TOPIC)

    fog_client.loop_start()
    cloud_client.loop_start()

    print("Fog worker running.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        fog_client.loop_stop()
        cloud_client.loop_stop()
        fog_client.disconnect()
        cloud_client.disconnect()


if __name__ == "__main__":
    main()
