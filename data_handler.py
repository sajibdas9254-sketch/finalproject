import sys

# Add the custom folder to the search path
sys.path.append('/pico-lib')

import struct
import time
import os
import json
import network
import gc
from machine import ADC, Pin
from fifo import Fifo
from piotimer import Piotimer
from umqtt.simple import MQTTClient
import ntptime
from loading import LoadingAnimation
from heart import HeartAnimation

class HeartRateMonitor:
    # Käsittelee raakadatan hankinnan ja reaaliaikaisen tallennuksen
    
    # Vakiot asetuksille
    SAMPLE_RATE_HZ = 250
    MIN_BPM_INTERVAL_MS = 350
    RECORDING_DURATION_MS = 30000
    DATA_DIR = "measurements"

    def __init__(self, adc_pin, led_pin):
        # Alustetaan ADC-sensori, LED ja datapuskuri (FIFO)
        self._sensor = ADC(Pin(adc_pin))
        self._led = Pin(led_pin, Pin.OUT)
        self._samples = Fifo(500)
        self._timer = None
        self._frame = 2
        
        # Luodaan tallennushakemisto, jos sitä ei ole olemassa
        if self.DATA_DIR not in os.listdir():
            try:
                os.mkdir(self.DATA_DIR)
            except:
                pass

    def record(self, oled, rot_push):
        # Aloittaa 30 sekunnin tallennuksen dynaamisella kynnysarvolla
        
        # Vakioarvot tunnistuslogiikalle
        THRESHOLD_SENSITIVITY = 0.70
        UI_UPDATE_INTERVAL_MS = 500
        REFRACTORY_PERIOD_MS = 500
        
        # Luodaan tiedostonimi ja käynnistetään keskeytyspohjainen näytteenotto
        filename = self._generate_filename(oled)

        # Käynnistetään 3-2-1 lähtölaskenta näytöllä
        self._prepare_user(oled)
        
        # Ajastin sykemittauksen nauhoitusnopeudelle
        self._timer = Piotimer(freq=self.SAMPLE_RATE_HZ, callback=self._timer_callback)
        start_ms = time.ticks_ms()
        
        # Muuttujat huipun tunnistukseen
        last_ui_update = 0
        bpm, last_peak_time = 0, 0
        current_min, current_max = 65535, 0
        active_threshold = 40000 # Alkuarvo, joka päivittyy mittauksen aikana
        is_above_threshold = False

        # Avataan tiedosto binääritilassa tallennusta varten
        with open(filename, "wb") as f:
            while True:
                now_ms = time.ticks_ms()
                elapsed = time.ticks_diff(now_ms, start_ms)
                
                # Lopetetaan, jos 30s tulee täyteen tai nappia painetaan
                if elapsed >= self.RECORDING_DURATION_MS or rot_push.value() == 0:
                    break
                
                # Käsitellään puskuriin tulleet näytteet
                if not self._samples.empty():
                    val = self._samples.get()
                    f.write(struct.pack('H', val)) # Tallennetaan 16-bittisenä
                    
                    # Päivitetään minimi ja maksimi dynaamista kynnysarvoa varten
                    if val < current_min: current_min = val
                    if val > current_max: current_max = val
                    
                    # Sykehuipun tunnistus (Peak Detection)
                    if val > active_threshold and not is_above_threshold:
                        ppi = time.ticks_diff(now_ms, last_peak_time)
                        if ppi > REFRACTORY_PERIOD_MS: # Estetään kaksoistunnistus
                            bpm = 60000 // ppi
                            #print(ppi)
                            last_peak_time = now_ms
                            self._led.on() # Väläytetään LEDiä sykkeen tahdissa
                            is_above_threshold = True
                    elif val < (active_threshold * 0.90): 
                        is_above_threshold = False

                    # Sammutetaan LED lyhyen viiveen jälkeen
                    if self._led.value() == 1 and time.ticks_diff(now_ms, last_peak_time) > 100:
                        self._led.off()

                    # Päivitetään näyttö ja lasketaan uusi kynnysarvo säännöllisesti
                    if elapsed - last_ui_update > UI_UPDATE_INTERVAL_MS:
                        amplitude = current_max - current_min
                        if amplitude > 800: # Varmistetaan, että signaali on riittävä
                            active_threshold = current_min + (amplitude * THRESHOLD_SENSITIVITY)
                        
                        current_min, current_max = val, val
                        self._update_record_ui(oled, bpm, elapsed)
                        last_ui_update = elapsed

        # --- Tallennus päättyy ---
        self._timer.deinit() # Pysäytetään ajastin ja sammutetaan led
        self._led.off()
        
        # Odotetaan napin vapautusta, jos tallennus lopetettiin napista
        while rot_push.value() == 0:
            time.sleep_ms(10)
        
        # Näytetään vahvistusruutu
        oled.fill(0)
        oled.text("RECORDING SAVED!", 0, 10)
        oled.text("File:", 0, 25)
        # Näytetään vain tiedostonimen aikaleima-osa
        oled.text(filename.split('/')[-1], 0, 35) 
        oled.text("Push to continue", 0, 55)
        oled.show()
        
        # Odotetaan uutta painallusta ennen valikkoon paluuta
        time.sleep_ms(200) # De-bounce viive
        while rot_push.value() == 1:
            time.sleep_ms(10)
        while rot_push.value() == 0: # Odotetaan vapautusta
            time.sleep_ms(10)
            
        return filename

    # --- HeartRateMonitorin yksityiset apumetodit ---

    def _update_record_ui(self, oled, bpm, elapsed):
        # Päivittää tallennusnäkymän, sykeluvun ja edistymispalkin
        oled.fill(0)
        oled.text("RECORDING...", 0, 0)
        oled.text(f"BPM: {bpm}", 0, 25)
        progress = int((elapsed / self.RECORDING_DURATION_MS) * 64)
        oled.fill_rect(0, 50, progress, 10, 1)
        
        oled.text(f"{(self.RECORDING_DURATION_MS - elapsed)//1000}s", 0, 40)
        
        # Sydän -animaatio
        heart = HeartAnimation(oled)
        if self._frame <= 2:
            heart.draw_frame(self._frame)
            self._frame -= 1
            if self._frame < 0:
                self._frame = 2
        
        oled.show()
        
    def _timer_callback(self, tid):
        # Keskeytyspalvelu: lukee ADC-arvon ja siirtää sen FIFO-puskuriin
        try:
            self._samples.put(self._sensor.read_u16())
        except:
            pass

    def _prepare_user(self, oled):
        # Näyttää lähtölaskennan ennen mittauksen alkua
        for i in range(3, 0, -1):
            oled.fill(0)
            oled.text("GET READY!", 25, 10)
            oled.text(str(i), 60, 35)
            oled.show()
            time.sleep(1)
    
    def _sync_time(self, oled):
        # Yrittää yhdistää WiFiin ja synkronoida sisäisen kellon NTP:llä
        wlan = network.WLAN(network.STA_IF)
        if not wlan.isconnected():
            wlan.active(True)
            wlan.connect(DataAnalyzer.WIFI_SSID, DataAnalyzer.WIFI_PASS)
            
            # Odotetaan yhteystä enintään 5 sekuntia
            for i in range(0, 5, 1):
                # Piirretään latausanimaatio näytölle
                loading = LoadingAnimation(oled)
                loading.draw_frame(i)
                oled.show()
                
                if wlan.isconnected(): break
                time.sleep(1)
        
        if wlan.isconnected():
            try:
                ntptime.settime() # Asettaa Picon kellon internet-aikaan
                return True
            except:
                return False
        return False

    def _generate_filename(self, oled):
        oled.fill(0)
        oled.text("Generating", 28, 10)
        oled.text("filename", 32, 18)
        
        # Luo tiedostonimen aikaleimalla tai juoksevalla numerolla
        if self._sync_time(oled):
            # Muoto: VVVV_KK_PP_TTMM.bin
            t = time.localtime()
            return f"{self.DATA_DIR}/{t[0]}_{t[1]:02d}_{t[2]:02d}_{t[3]:02d}{t[4]:02d}.bin"
        
        # VARALASKU: Jos kelloa ei saatu synkronoitua, käytetään numerointia
        existing_files = [f for f in os.listdir(self.DATA_DIR) if f.startswith("data_")]
        if not existing_files:
            return f"{self.DATA_DIR}/data_001.bin"
        
        # Etsitään suurin numero olemassa olevista tiedostoista
        try:
            numbers = [int(f.split('_')[1].split('.')[0]) for f in existing_files]
            next_num = max(numbers) + 1
        except:
            next_num = len(existing_files) + 1
            
        return f"{self.DATA_DIR}/data_{next_num:03d}.bin"

class DataAnalyzer:
    # Käsittelee datan paikallisen analysoinnin ja Kubios Cloud -yhteyden
    WIFI_SSID = "KME661_Group_3"
    WIFI_PASS = "Labyrintti2026"
    MQTT_HOST = "192.168.3.253"
    MQTT_PORT = 21883
    DATA_DIR = "measurements"

    def __init__(self, rot_a, rot_b):
        # Alustetaan rotary valikoita varten
        self._rot_a = rot_a
        self._rot_b = rot_b

    def browse_and_analyze_local(self, oled, rot_push):
        # Näyttää paikallisen historian ja laskee perusarvot laitteella
        files = self._get_files()
        if not files:
            self._flash_msg(oled, "NO DATA FOUND")
            return

        # Valitaan tiedosto listasta
        idx = self._file_selector_ui(oled, rot_push, files)
        path = f"{self.DATA_DIR}/{files[idx]}"
        
        oled.fill(0)
        oled.text("Analyzing...", 0, 0)
        oled.show()
        
        # Lasketaan SDNN ja muut arvot paikallisesti
        metrics = self._process_binary_file(path)
        if metrics:
            self._display_metrics(oled, metrics)
            self._wait_for_push(rot_push)

    def cloud_analyze(self, oled, hr_monitor, rot_push):
        # Valikko HRV-analyysille: Mittaa uusi tai valitse vanha
        options = ["Record new", "Select file"]
        selection = self._run_submenu(oled, rot_push, options, "HRV ANALYSIS")
        
        filename = None
        
        if selection == 0:  # "Record new" -vaihtoehto
            filename = hr_monitor.record(oled, rot_push)
        else:  # "Select file" -vaihtoehto
            files = self._get_files()
            if not files:
                self._flash_msg(oled, "NO HISTORY")
                return
            
            idx = self._file_selector_ui(oled, rot_push, files)
            filename = f"{self.DATA_DIR}/{files[idx]}"

        # Lähetetään valittu tiedosto pilvianalyysiin
        if filename:
            self._execute_cloud_upload(oled, rot_push, filename)

    # --- DataAnalyzerin yksityiset apumetodit ---

    def _run_submenu(self, oled, rot_push, options, title):
        # Yleiskäyttöinen apumetodi pystysuuntaisen alivalikon pyörittämiseen
        idx = 0
        last_a = self._rot_a.value()
        
        # Varmistetaan että nappi ei ole pohjassa aloittaessa
        while rot_push.value() == 0:
            time.sleep_ms(10)
        
        while True:
            # Piirtäminen
            oled.fill(0)
            oled.text(title, 15, 0)
            oled.hline(0, 12, 128, 1)
            for i, opt in enumerate(options):
                prefix = "> " if i == idx else "  "
                oled.text(f"{prefix}{opt}", 10, 25 + (i * 15))
            oled.show()

            # Pyörityksen käsittely
            curr_a = self._rot_a.value()
            if curr_a != last_a and curr_a == 0:
                idx = (idx + 1) % len(options) if self._rot_b.value() != curr_a else (idx - 1) % len(options)
            last_a = curr_a

            # Valinnan vahvistus
            if rot_push.value() == 0:
                while rot_push.value() == 0:
                    time.sleep_ms(10)
                return idx
            
            time.sleep_ms(5)

    def _execute_cloud_upload(self, oled, rot_push, filename):
        # Kommunikointi MQTT-välittäjän (Kubios) kanssa
        try:
            oled.fill(0); oled.text("Processing...", 0, 8); oled.show()
            rr_intervals = self._extract_rr_list(filename)
            
            if not rr_intervals or len(rr_intervals) < 5:
                raise ValueError("Weak Signal")

            if not self._connect_wifi(oled):
                raise ValueError("WiFi Timeout")

            self._send_to_kubios(oled, rot_push, rr_intervals)

        except Exception as e:
            self._handle_error(oled, e)
        
        oled.text("Push to Exit", 0, 56)
        oled.show()
        self._wait_for_push(rot_push)

    def _get_files(self):
        # Palauttaa listan kaikista tallennetuista .bin tiedostoista
        try:
            return [f for f in os.listdir(self.DATA_DIR) if f.endswith(".bin")]
        except:
            return []

    def _extract_rr_list(self, path):
        # Muuntaa binääritiedoston tiedot RR-väleiksi (millisekunteina) MQTT:tä varten
        peaks = self._find_peaks(path)
        # Lasketaan näyteindeksien ero ja muutetaan se ajaksi (250Hz -> 4ms per näyte)
        return [(peaks[i] - peaks[i-1]) * 4 for i in range(1, len(peaks))] if peaks else None

    def _find_peaks(self, path):
        # Huipun tunnistus dynaamisella kynnysarvolla tallennetusta tiedostosta
        THRESHOLD_SENSITIVITY = 0.90
        min_v, max_v = 65535, 0
        
        # Luetaan 16-bittinen binääritiedosto tiedosto
        with open(path, "rb") as f:
            while chunk := f.read(2):
                v = struct.unpack('H', chunk)[0]
                min_v, max_v = min(min_v, v), max(max_v, v)
        
        if (max_v - min_v) < 500:
            return [] # Liian heikko signaali
        
        # Määritetään dynaaminen kynnysarvo
        thresh = min_v + ((max_v - min_v) * THRESHOLD_SENSITIVITY)
        
        peaks, idx = [], 0
        with open(path, "rb") as f:
            while chunk := f.read(2):
                v = struct.unpack('H', chunk)[0]
                if v > thresh:
                    # Varmistetaan vähintään 350ms väli (87 näytettä @ 250Hz)
                    if not peaks or (idx - peaks[-1]) > 87:
                        peaks.append(idx)
                idx += 1
        return peaks

    def _process_binary_file(self, path):
        # Laskee SDNN:n (sykevaihtelu) ja keskimääräisen BPM:n ja PPI:n paikallisesti
        rrs = self._extract_rr_list(path)
        if not rrs: return None
        avg_rr = sum(rrs) / len(rrs)
        # SDNN laskenta (keskihajonta RR-väleistä)
        sdnn = (sum((x - avg_rr)**2 for x in rrs) / len(rrs))**0.5
        return {"bpm": int(60000/avg_rr),
                "ppi": int(avg_rr),
                "sdnn": int(sdnn),
                "beats": len(rrs)+1}

    def _connect_wifi(self, oled):
        # Muodostaa WiFi-yhteyden
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        wlan.connect(self.WIFI_SSID, self.WIFI_PASS)
        
        oled.fill(0)
        oled.text("Connecting...", 0, 8)
        oled.show()
        
        # Odotetaan yhteyttä 10s ajan
        for i in range(0, 10, 1):
            loading = LoadingAnimation(oled)
            loading.draw_frame(i)
            oled.show()
            if wlan.isconnected():
                return True
            time.sleep(1)
        return False

    def _send_to_kubios(self, oled, rot_push, rr_intervals):
        # MQTT-lähetys ja vastauksen käsittely
        def _cb(topic, msg):
            # Puretaan JSON-vastaus ja näytetään analyysin tulokset
            data = json.loads(msg.decode()).get("data", {}).get("analysis", {})
            oled.fill(0)
            oled.text(f"Kubios", 0, 0)
            oled.text(f"HRV Analysis:", 0, 8)
            oled.text(f"HR:{int(data.get('mean_hr_bpm', 0))}", 0, 16)
            oled.text(f"SDNN:{int(data.get('sdnn_ms', 0))}ms", 0, 24)
            oled.text(f"RMSSD: {int(data.get('rmssd_ms', 9))}ms", 0, 32)
            oled.text(f"SNS:{round(data.get('sns_index', 0), 1)}", 0, 40)
            oled.text(f"PNS:{round(data.get('pns_index', 0), 1)}", 0, 48)
            oled.show()

        client = MQTTClient("PicoW", self.MQTT_HOST, port=self.MQTT_PORT)
        client.set_callback(_cb)
        client.connect()
        client.subscribe(b"kubios/response")
        
        # Lähetetään RR-välit analysoitavaksi
        client.publish(b"kubios/request", json.dumps({
            "mac": "AABBCCDDEEFF", "type": "RRI", 
            "data": rr_intervals, "analysis": {"type": "readiness"}
        }))
        
        oled.fill(0)
        oled.text("Waiting...", 30, 25)
        oled.show()
        
        start = time.time()
        # Odotetaan vastausta enintään 15 sekuntia
        while time.time() - start < 15:
            client.check_msg()
            if rot_push.value() == 0: break
            time.sleep(0.1)
        client.disconnect()

    def _file_selector_ui(self, oled, rot_push, files):
        # Järjestetään tiedostot: uusin ensin (aikaleiman mukaan)
        files.sort(reverse=True)
        
        idx = 0
        last_a = self._rot_a.value()
        
        # Piirretään alkuperäinen tila
        oled.fill(0)
        oled.text("SELECT FILE:", 0, 0)
        oled.text(f"> {files[idx][5:-4]}", 0, 30) # Poistetaan 'data_' ja '.bin' näytöltä
        oled.text(f"{idx+1}/{len(files)}", 100, 55)
        oled.show()

        # Valintasilmukka kiertokytkimellä
        while rot_push.value() == 1:
            curr_a = self._rot_a.value()
            if curr_a != last_a and curr_a == 0:
                if self._rot_b.value() != curr_a:
                    idx = (idx + 1) % len(files)
                else:
                    idx = (idx - 1) % len(files)
                
                oled.fill(0)
                oled.text("SELECT FILE:", 0, 0)
                oled.text(f"> {files[idx][5:-4]}", 0, 30)
                oled.text(f"{idx+1}/{len(files)}", 100, 55)
                oled.show()
                
            last_a = curr_a
            time.sleep_ms(5)

        # Odotetaan napin vapautusta virhepainallusten estämiseksi
        while rot_push.value() == 0:
            time.sleep_ms(10)
            
        return idx

    def _display_metrics(self, oled, m):
        # Näyttää paikallisen analyysin tulokset
        oled.fill(0)
        oled.text("Basic HRV:", 0, 0)
        oled.text(f"BPM: {m['bpm']}", 0, 8)
        oled.text(f"PPI: {m['ppi']}ms", 0, 16)
        oled.text(f"SDNN: {m['sdnn']}ms", 0, 24)
        #oled.text(f"Beats: {m['beats']}", 0, 32)
        oled.text("Push to Exit", 0, 56); oled.show()

    def _flash_msg(self, oled, msg):
        # Vilauttaa viestiä näytöllä hetken
        oled.fill(0)
        oled.text(msg, 20, 30)
        oled.show()
        time.sleep(1.5)

    def _handle_error(self, oled, e):
        # Näyttää virheilmoituksen
        print(e)
        oled.fill(0)
        oled.text("ERROR", 0, 0)
        oled.text(str(e)[:15], 0, 25)
        oled.show()

    def _wait_for_push(self, btn):
        # Odottaa napin painallusta ja vapautusta
        while btn.value() == 1: time.sleep_ms(10)
        while btn.value() == 0: time.sleep_ms(10)