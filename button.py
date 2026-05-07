from machine import Pin
from fifo import Fifo
import time
import config

class Buttons:
    UP = -1
    DOWN = 1
    SELECT = 0
    BACK = 2

    def __init__(self):
        self.clk = Pin(config.ENCODER_CLK, Pin.IN, Pin.PULL_UP)
        self.dt = Pin(config.ENCODER_DT, Pin.IN, Pin.PULL_UP)
        self.sw = Pin(config.ENCODER_SW, Pin.IN, Pin.PULL_UP)
        self.back = Pin(config.SW_BACK, Pin.IN, Pin.PULL_UP)

        self.events = Fifo(100)
        self._last_button_time = 0

        self.clk.irq(
            trigger=Pin.IRQ_RISING | Pin.IRQ_FALLING,
            handler=self._encoder_handler
        )

        self.sw.irq(
            trigger=Pin.IRQ_FALLING,
            handler=self._select_handler
        )

        self.back.irq(
            trigger=Pin.IRQ_FALLING,
            handler=self._back_handler
        )

    def _encoder_handler(self, pin):
        try:
            if self.clk.value() == self.dt.value():
                self.events.put(Buttons.UP)
            else:
                self.events.put(Buttons.DOWN)
        except RuntimeError:
            pass

    def _select_handler(self, pin):
        self._safe_put(Buttons.SELECT)

    def _back_handler(self, pin):
        self._safe_put(Buttons.BACK)

    def _safe_put(self, value):
        now = time.ticks_ms()
        if time.ticks_diff(now, self._last_button_time) > 200:
            self._last_button_time = now
            try:
                self.events.put(value)
            except RuntimeError:
               pass

    def has_event(self):
        return self.events.has_data()

    def get_event(self):
        return self.events.get()