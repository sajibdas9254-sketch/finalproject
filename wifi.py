import network
import time
import config

class WiFiConnection:
    def __init__(self):
        self.wlan = network.WLAN(network.STA_IF)

    def connect(self):
        self.wlan.active(True)

        if not self.wlan.isconnected():
            self.wlan.connect(config.WIFI_SSID, config.WIFI_PASSWORD)

            timeout = time.ticks_ms()

            while not self.wlan.isconnected():
                if time.ticks_diff(time.ticks_ms(), timeout) > 15000:
                    return False
                time.sleep(0.5)

        return True

    def get_ip(self):
        return self.wlan.ifconfig()[0]
