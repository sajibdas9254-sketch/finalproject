import sys

# Add the custom folder to the search path
sys.path.append('/pico-lib')

import time
import gc
from machine import Pin, I2C
from ssd1306 import SSD1306_I2C
from data_handler import HeartRateMonitor, DataAnalyzer

class MenuSystem:
    
    
    
    I2C_FREQ = 400000
    SCREEN_WIDTH = 128
    SCREEN_HEIGHT = 64
    DEBOUNCE_MS = 200

    def __init__(self):
        # 1. hardwear initialize (I2C, OLED,roatry switch)
        self._i2c = I2C(1, scl=Pin(15), sda=Pin(14), freq=self.I2C_FREQ)
        self._oled = SSD1306_I2C(self.SCREEN_WIDTH, self.SCREEN_HEIGHT, self._i2c)
        
        self._rot_a = Pin(10, Pin.IN, Pin.PULL_UP)
        self._rot_b = Pin(11, Pin.IN, Pin.PULL_UP)
        self._rot_push = Pin(12, Pin.IN, Pin.PULL_UP)
        
        # 2. logic classes
        # Pinn 26 (ADC) heartrate sensor 22 is for LED
        self._hr_monitor = HeartRateMonitor(adc_pin=26, led_pin=22)
        self._analyzer = DataAnalyzer(self._rot_a, self._rot_b)
        
        # 3. menu initilize 
        self._options = ["RECORD DATA", "VIEW HISTORY", "HRV ANALYSIS", "ERASE DATA"]
        self._current_idx = 0
        self._last_state_a = self._rot_a.value()

    def _display_menu(self):
        # this will dawr current selection on ledscreen
        self._oled.fill(0)
        self._oled.text("MAIN MENU", 28, 0)
        self._oled.hline(0, 12, 128, 1)
        
        # center text horizontal ke liyea 
        item_text = f"{self._current_idx + 1}. {self._options[self._current_idx]}"
        x_pos = (self.SCREEN_WIDTH - (len(item_text) * 8)) // 2
        self._oled.text(item_text, x_pos, 30)
        
        # page number indicator
        indicator = f"{self._current_idx + 1}/{len(self._options)}"
        self._oled.text(indicator, 100, 55)
        self._oled.show()

    def _intro_screen(self):
        
        self._oled.fill(0)
        self._oled.text("ridz", 41, 10)
        self._oled.text("Heart Rate", 24, 30)
        self._oled.text("Monitor", 38, 38)
        self._oled.show()
        time.sleep(2)

    def _erase_data_logic(self):
        
        self._oled.fill(0)
        self._oled.text("ERASE ALL?", 25, 10)
        self._oled.text("Push: CONFIRM", 10, 30)
        self._oled.show()
        
        
        start = time.time()
        while time.time() - start < 3:
            if self._rot_push.value() == 0:
                import os
                files = [f for f in os.listdir("measurements") if f.endswith(".bin")]
                for f in files:
                    os.remove(f"measurements/{f}")
                self._oled.fill(0)
                self._oled.text("DELETED!", 35, 30)
                self._oled.show()
                time.sleep(1.5)
                return
            time.sleep(0.1)

    def _handle_selection(self):

        while self._rot_push.value() == 0:
            time.sleep_ms(10)
            
        if self._current_idx == 0: # heartrate_measurement
            self._hr_monitor.record(self._oled, self._rot_push)
        elif self._current_idx == 1: # History
            self._analyzer.browse_and_analyze_local(self._oled, self._rot_push)
        elif self._current_idx == 2: # KUBIOS
            self._analyzer.cloud_analyze(self._oled, self._hr_monitor, self._rot_push)
        elif self._current_idx == 3: # DATA delet 
            self._erase_data_logic()

    def run(self):
        
        self._intro_screen()
        self._display_menu()
        
        while True:
            
            current_state_a = self._rot_a.value()
            if current_state_a != self._last_state_a and current_state_a == 0:
                if self._rot_b.value() != current_state_a:
                    self._current_idx = (self._current_idx + 1) % len(self._options)
                else:
                    self._current_idx = (self._current_idx - 1) % len(self._options)
                self._display_menu()
            self._last_state_a = current_state_a

            
            if self._rot_push.value() == 0:
                time.sleep_ms(self.DEBOUNCE_MS)
                self._handle_selection()
                
                
                gc.collect()
                self._display_menu()
                time.sleep_ms(self.DEBOUNCE_MS)
                
            time.sleep_ms(5)


if __name__ == "__main__":
    app = MenuSystem()
    app.run()