class HRVAnalysis:
    def __init__(self):
        self.sample_rate = 250

    def calculate(self, peaks):
        if len(peaks) < 2:
            return {
                "mean_ppi": 0,
                "mean_hr": 0,
                "rmssd": 0,
                "sdnn": 0
            }

        ppi_values = []

        for i in range(len(peaks) - 1):
            samples = peaks[i + 1] - peaks[i]
            ppi_ms = (samples / self.sample_rate) * 1000

            bpm = 60000 / ppi_ms

            if 55 <= bpm <= 120 and 600 <= ppi_ms <= 1200:
                ppi_values.append(ppi_ms)

        if len(ppi_values) < 2:
            return {
                "mean_ppi": 0,
                "mean_hr": 0,
                "rmssd": 0,
                "sdnn": 0
            }

        mean_ppi = sum(ppi_values) / len(ppi_values)
        mean_hr = 60000 / mean_ppi

        differences = []

        for i in range(len(ppi_values) - 1):
            diff = ppi_values[i + 1] - ppi_values[i]
            differences.append(diff)

        squared_differences = []

        for diff in differences:
            squared_differences.append(diff * diff)

        rmssd = (sum(squared_differences) / len(squared_differences)) ** 0.5

        variance_sum = 0

        for ppi in ppi_values:
            variance_sum += (ppi - mean_ppi) ** 2

        sdnn = (variance_sum / len(ppi_values)) ** 0.5

        return {
            "mean_ppi": int(mean_ppi),
            "mean_hr": int(mean_hr),
            "rmssd": int(rmssd),
            "sdnn": int(sdnn)
        }
