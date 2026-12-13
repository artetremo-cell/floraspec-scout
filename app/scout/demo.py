"""Ein Beispiel-Scan zum Ausprobieren ohne Hardware (ESP32-S3-Kamera-Board mit DHT22 und
Bodenfeuchtesensor). Wird in der Oberfläche immer deutlich als Beispiel gekennzeichnet."""

from .auswertung import Ergebnis
from .chips import CHIPS


def beispiel():
    e = Ergebnis()
    chip = CHIPS["esp32s3"]
    e.aufnehmen({"t": "chip", "fw": "0.1.0", "ziel": "esp32s3", "modell": "ESP32-S3", "rev": 2, "kerne": 2,
                 "flash": 16 * 1048576, "psram": 8 * 1048576, "mac": "00:00:00:00:00:00", "kanal": "usb",
                 "octal": True, "kamera_moeglich": True})
    kamera = {"pwdn": -1, "reset": -1, "xclk": 15, "sda": 4, "scl": 5, "d7": 16, "d6": 17, "d5": 18, "d4": 12,
              "d3": 10, "d2": 8, "d1": 9, "d0": 11, "vsync": 6, "href": 7, "pclk": 13, "led": -1}
    sd = {"clk": 39, "cmd": 38, "d0": 40}
    for g in chip.gpios:
        if g in chip.flash:
            e.aufnehmen({"t": "pin", "pin": g, "ausgelassen": "flash"})
        elif g in chip.octal:
            e.aufnehmen({"t": "pin", "pin": g, "ausgelassen": "octal"})
        elif g in (19, 20):
            e.aufnehmen({"t": "pin", "pin": g, "ausgelassen": "usb"})
        else:
            d = {"t": "pin", "pin": g, "ausgang": True, "pu": 1, "pd": 0, "frei": 0, "wechsel": 0}
            if g in (0, 4, 5, 38, 39, 40, 21):
                d["pd"] = 1
            if g in chip.adc1 or g in chip.adc2:
                d.update({"adc": 1 if g in chip.adc1 else 2, "adc_kanal": 0, "mv_pu": 3150, "mv_pd": 0, "mv": 90})
            if g == 1:   # analoger Bodenfeuchtesensor
                d.update({"pu": 1, "pd": 1, "mv_pu": 1720, "mv_pd": 1650, "mv": 1690})
            e.aufnehmen(d)
    e.aufnehmen({"t": "kamera", "gefunden": True, "belegung": "ESP32S3_EYE", "sensor": "OV5640", "pid": "0x5640",
                 "bild": True, "bild_bytes": 9214, "pins": kamera})
    e.aufnehmen({"t": "sd", "gefunden": True, "art": "SD_MMC 1-Bit", "pins": sd, "karte": "SDHC/SDXC", "mb": 30436})
    e.aufnehmen({"t": "display", "gefunden": False})
    e.aufnehmen({"t": "dht", "pin": 21, "typ": "DHT22", "feuchte": 58.4, "temp": 23.1, "extern_pullup": True})
    e.aufnehmen({"t": "fertig", "dauer_ms": 14210})
    return e
