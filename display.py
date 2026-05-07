from machine import Pin, I2C
import ssd1306
import config

class Display:
    def __init__(self):
        self.i2c = I2C(1, scl=Pin(config.SCL_PIN), sda=Pin(config.SDA_PIN), freq=400000)
        self.oled = ssd1306.SSD1306_I2C(128, 64, self.i2c)

    def clear(self):
        self.oled.fill(0)

    def text(self, msg, x, y):
        self.oled.text(msg, x, y)

    def show(self):
        self.oled.show()
