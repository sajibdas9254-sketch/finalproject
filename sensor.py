from machine import ADC, Pin
from fifo import Fifo
from piotimer import Piotimer
import config

class Sensor:
    def __init__(self):
        self.adc = ADC(Pin(config.HEART_SENSOR_PIN))
        self.fifo = Fifo(500)
        self.timer = Piotimer(freq=config.SAMPLE_RATE, callback=self._sample)

    def _sample(self, timer):
        try:
            value = self.adc.read_u16()
            self.fifo.put(value)
        except RuntimeError:
            pass

    def has_data(self):
        return self.fifo.has_data()

    def get(self):
        return self.fifo.get()

    def stop(self):
        self.timer.deinit()
