from umqtt.simple import MQTTClient
import config
import json


class MQTTHandler:
    def __init__(self):
        self.client = MQTTClient(
            config.CLIENT_ID,
            config.MQTT_BROKER,
            port=config.MQTT_PORT
        )

    def connect(self):
        self.client.connect()

    def publish_hrv(self, results, patient_name):
        message = {
            "patient": patient_name,
            "mean_hr": results["mean_hr"],
            "mean_ppi": results["mean_ppi"],
            "rmssd": results["rmssd"],
            "sdnn": results["sdnn"]
        }

        self.client.publish(config.MQTT_TOPIC, json.dumps(message))

    def disconnect(self):
        self.client.disconnect()
