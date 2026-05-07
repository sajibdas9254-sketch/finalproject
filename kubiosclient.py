from umqtt.simple import MQTTClient
import network
import ubinascii
import config
import json
import time


class KubiosClient:
    def __init__(self):
        self.response = None
        self.mac = self._get_mac()

        self.client = MQTTClient(
            client_id=self.mac,
            server=config.MQTT_BROKER,
            port=config.MQTT_PORT
        )

    def _get_mac(self):
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        mac_bytes = wlan.config("mac")
        return ubinascii.hexlify(mac_bytes).decode().upper()

    def _message_callback(self, topic, message):
        if topic != config.KUBIOS_RESPONSE_TOPIC:
            return

        try:
            self.response = json.loads(message)
        except:
            self.response = None

    def analyse(self, ppi_values):
        self.response = None

        self.client.set_callback(self._message_callback)
        self.client.connect()
        self.client.subscribe(config.KUBIOS_RESPONSE_TOPIC)

        message = {
            "mac": self.mac,
            "type": "RRI",
            "data": ppi_values,
            "analysis": {
                "type": "readiness"
            }
        }

        print("Sending to Kubios:")
        print(json.dumps(message))

        self.client.publish(
            config.KUBIOS_REQUEST_TOPIC,
            json.dumps(message)
        )

        start_time = time.ticks_ms()

        while time.ticks_diff(time.ticks_ms(), start_time) < 20000:
            self.client.check_msg()

            if self.response is not None:
                if self.response.get("mac") == self.mac:
                    self.client.disconnect()
                    return self.response

            time.sleep_ms(200)

        self.client.disconnect()
        return None
