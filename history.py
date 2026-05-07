import json
import time
import ntptime

class History:
    def __init__(self, filename="history.txt"):
        self.filename = filename

    def get_timestamp(self):
        try:
            ntptime.settime()
            t = time.localtime()
            return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}".format(
                t[0], t[1], t[2], t[3], t[4]
            )
        except:
            return "No time"

    def load(self):
        try:
            file = open(self.filename, "r")
            data = json.loads(file.read())
            file.close()
            return data
        except:
            return []

    def save_measurement(self, results):
        history = self.load()

        measurement = {
            "time": self.get_timestamp(),
            "mean_hr": results["mean_hr"],
            "mean_ppi": results["mean_ppi"],
            "rmssd": results["rmssd"],
            "sdnn": results["sdnn"]
        }

        history.append(measurement)

        if len(history) > 3:
            history = history[-3:]

        file = open(self.filename, "w")
        file.write(json.dumps(history))
        file.close()

    def get_latest(self):
        return self.load()
