"""Kleine Board-Datenbank.

Welche GPIOs ein Board wirklich an Stiftleisten herausführt, kann kein Programm messen. Für die
bekannten Boards steht es hier – trotzdem immer am eigenen Board nachsehen (Aufdruck neben den
Pins) oder beim Verkäufer/Hersteller nach dem „Pinout“ fragen. Nachbauten weichen gern ab.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Board:
    kennung: str
    name: str
    chip: str
    header: tuple | None                  # herausgeführte GPIOs, None = unbekannt
    onboard: dict = field(default_factory=dict)   # GPIO → was auf dem Board daran hängt
    kamera: str = ""                      # Name der Kamera-Belegung aus der Firmware
    sd: str = ""                          # erwartete SD-Anbindung („mmc“ / „spi“)
    display: str = ""
    i2c_merkmal: tuple = ()               # ((sda, scl, {adressen}), …) – typische Geräte auf dem Board
    sd_pins: tuple = ()                   # Pins des Kartenlesers (haben Pull-ups, auch ohne Karte)
    beschriftung: dict = field(default_factory=dict)   # GPIO → Aufdruck am Board, wenn er anders heißt
    strom: str = ""
    hinweis: str = ""


BOARDS = [
    Board("esp32-devkitc", "ESP32 DevKitC (38 Pins)", "esp32",
          (36, 39, 34, 35, 32, 33, 25, 26, 27, 14, 12, 13, 15, 2, 0, 4, 16, 17, 5, 18, 19, 21, 3, 1, 22, 23),
          {0: "BOOT-Taste"},
          strom="3V3-Pin: max. ca. 500 mA für alles zusammen · 5V-Pin: direkt vom USB",
          hinweis="An den 38-Pin-Boards sind auch GPIO 6–11 herausgeführt – die gehören zum Flash-Speicher "
                  "und dürfen nie benutzt werden."),
    Board("esp32-devkit-v1", "ESP32 DevKit V1 (30 Pins, DOIT)", "esp32",
          (36, 39, 34, 35, 32, 33, 25, 26, 27, 14, 12, 13, 15, 2, 4, 16, 17, 5, 18, 19, 21, 3, 1, 22, 23),
          {2: "blaue LED", 0: "BOOT-Taste (nicht herausgeführt)"},
          strom="3V3-Pin: max. ca. 500 mA · VIN: 5 V vom USB"),
    Board("esp32-cam", "ESP32-CAM (AI-Thinker)", "esp32",
          (0, 1, 3, 2, 4, 12, 13, 14, 15, 16),
          {4: "helle Blitz-LED", 33: "rote LED (Rückseite)", 0: "IO0 – zum Flashen mit GND verbinden"},
          kamera="AI_THINKER", sd="mmc", sd_pins=(2, 14, 15),
          strom="Mit 5 V versorgen (5V-Pin) – über 3,3 V läuft die Kamera oft instabil.",
          hinweis="Sehr wenige freie Pins: SD-Karte (2, 14, 15) und Kamera belegen fast alles. GPIO 16 ist "
                  "beim PSRAM belegt. Mit SD im 1-Bit-Modus bleiben 12 und 13 frei (12 beim Start nicht HIGH!)."),
    Board("esp32-cyd", "ESP32-2432S028 „Cheap Yellow Display“ (CYD)", "esp32",
          (35, 22, 27, 21, 1, 3),
          {4: "RGB-LED rot", 16: "RGB-LED grün", 17: "RGB-LED blau", 34: "Lichtsensor (LDR)",
           26: "Lautsprecher-Anschluss", 21: "Hintergrundlicht (an P3 mit herausgeführt!)",
           25: "Touch CLK", 32: "Touch MOSI", 33: "Touch CS", 36: "Touch IRQ", 39: "Touch MISO", 0: "BOOT-Taste"},
          sd="spi", display="CYD",
          strom="Stecker P1/CN1: 3,3 V und GND sind dort mit herausgeführt.",
          hinweis="Frei sind praktisch nur GPIO 22 und 27 (Stecker CN1/P3) und 35 (nur Eingang, gut für "
                  "analoge Sensoren). GPIO 21 ist das Displaylicht."),
    Board("esp32s3-devkitc", "ESP32-S3 DevKitC-1", "esp32s3",
          (4, 5, 6, 7, 15, 16, 17, 18, 8, 3, 46, 9, 10, 11, 12, 13, 14, 43, 44, 1, 2, 42, 41, 40, 39, 38,
           37, 36, 35, 0, 45, 48, 47, 21, 20, 19),
          {48: "RGB-LED (Board v1.0; bei v1.1 GPIO 38)", 0: "BOOT-Taste"},
          strom="3V3-Pin max. ca. 500 mA · 5V-Pin vom USB",
          hinweis="Bei N8R8/N16R8-Modulen (Octal-PSRAM) sind GPIO 35–37 belegt, obwohl sie herausgeführt sind."),
    Board("esp32s3-cam", "ESP32-S3 WROOM CAM (Freenove & Nachbauten, FloraSpec-Kamera)", "esp32s3",
          (4, 5, 6, 7, 15, 16, 17, 18, 8, 3, 46, 9, 10, 11, 12, 13, 14, 43, 44, 1, 2, 42, 41, 40, 39, 38,
           37, 36, 35, 0, 45, 48, 47, 21, 20, 19),
          {2: "LED (bei vielen Nachbauten)", 48: "RGB-LED (bei manchen Nachbauten)", 0: "BOOT-Taste"},
          kamera="ESP32S3_EYE", sd="mmc", sd_pins=(38, 39, 40),
          strom="Über USB-C 5 V · 3V3-Pin für Sensoren",
          hinweis="Kamera und SD-Karte (38, 39, 40) belegen viele Pins. Gut frei für Sensoren: 1, 3 (analog), "
                  "14, 21, 41, 42, 47 – genau dort sucht die FloraSpec-Kamera-Firmware automatisch nach Sensoren."),
    Board("xiao-esp32s3", "Seeed XIAO ESP32S3 / Sense", "esp32s3",
          (1, 2, 3, 4, 5, 6, 7, 8, 9, 43, 44),
          {21: "Benutzer-LED / SD-CS (Sense)", 41: "Mikrofon (Sense)", 42: "Mikrofon (Sense)"},
          kamera="XIAO_ESP32S3", sd="spi",
          beschriftung={1: "D0", 2: "D1", 3: "D2", 4: "D3", 5: "D4", 6: "D5", 43: "D6", 44: "D7", 7: "D8", 8: "D9",
                        9: "D10"},
          strom="3V3-Pin max. ca. 700 mA laut Seeed",
          hinweis="Beim Sense-Aufsatz teilt sich die SD-Karte GPIO 7, 8, 9 mit den Pins D8–D10."),
    Board("xiao-esp32c3", "Seeed XIAO ESP32C3", "esp32c3",
          (2, 3, 4, 5, 6, 7, 21, 20, 8, 9, 10), {9: "BOOT-Taste"},
          beschriftung={2: "D0", 3: "D1", 4: "D2", 5: "D3", 6: "D4", 7: "D5", 21: "D6", 20: "D7", 8: "D8", 9: "D9",
                        10: "D10"}),
    Board("esp32c3-supermini", "ESP32-C3 SuperMini", "esp32c3",
          (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20, 21), {8: "blaue LED (Strapping-Pin!)", 9: "BOOT-Taste"},
          hinweis="Sehr kleines Board ohne USB-Seriell-Chip – zum Flashen ggf. BOOT halten und einstecken."),
    Board("esp32c3-devkitm", "ESP32-C3 DevKitM-1 / DevKitC-02", "esp32c3",
          (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 18, 19, 20, 21), {8: "RGB-LED", 9: "BOOT-Taste"}),
    Board("esp32c6-devkitc", "ESP32-C6 DevKitC-1", "esp32c6",
          (4, 5, 6, 7, 0, 1, 8, 10, 11, 2, 3, 16, 17, 15, 23, 22, 21, 20, 19, 18, 9, 13, 12),
          {8: "RGB-LED", 9: "BOOT-Taste"}),
    Board("xiao-esp32c6", "Seeed XIAO ESP32C6", "esp32c6",
          (0, 1, 2, 21, 22, 23, 16, 17, 19, 20, 18), {15: "Benutzer-LED", 9: "BOOT-Taste"},
          beschriftung={0: "D0", 1: "D1", 2: "D2", 21: "D3", 22: "D4", 23: "D5", 16: "D6", 17: "D7", 19: "D8", 20: "D9",
                        18: "D10"}),
    Board("lolin-s2-mini", "LOLIN / WEMOS S2 mini", "esp32s2",
          (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 21, 33, 34, 35, 36, 37, 38, 39, 40),
          {15: "blaue LED", 0: "BOOT-Taste"}),
    Board("waveshare-s3-lcd7", "ESP32-S3 7\" Touch-Display (Waveshare-Bauart, FloraSpec-Display)", "esp32s3",
          (8, 9, 43, 44),
          {4: "Touch-Interrupt", 8: "I²C SDA (Touch, Expander)", 9: "I²C SCL (Touch, Expander)"},
          sd="spi", display="RGB 1024×600",
          i2c_merkmal=((8, 9, {0x24}),),
          strom="Über USB-C 5 V",
          hinweis="Das RGB-Display belegt fast alle GPIOs. Weitere Sensoren gehen über den I²C-Stecker "
                  "(GPIO 8/9) – dort passen viele I²C-Sensoren gleichzeitig dran."),
    Board("sunton-8048s070", "Sunton ESP32-8048S070 (7\" RGB-Display)", "esp32s3",
          None, {19: "Touch SDA (GT911)", 20: "Touch SCL (GT911)", 2: "Hintergrundlicht"},
          sd="spi", display="RGB 800×480",
          i2c_merkmal=((19, 20, {0x5D, 0x14}),),
          hinweis="Welche Pins an den kleinen Steckern herausgeführt sind, unterscheidet sich je nach Version – "
                  "bitte am Board/im Datenblatt des Verkäufers nachsehen."),
]

# Pins der Kamera-Anschlüsse (wie firmware/ScoutFirmware/kameras.h), für Boards ohne gesteckte Kamera
KAMERA_PINS = {
    "AI_THINKER": {"pwdn": 32, "xclk": 0, "sda": 26, "scl": 27, "d7": 35, "d6": 34, "d5": 39, "d4": 36, "d3": 21,
                   "d2": 19, "d1": 18, "d0": 5, "vsync": 25, "href": 23, "pclk": 22},
    "ESP32S3_EYE": {"xclk": 15, "sda": 4, "scl": 5, "d7": 16, "d6": 17, "d5": 18, "d4": 12, "d3": 10, "d2": 8,
                    "d1": 9, "d0": 11, "vsync": 6, "href": 7, "pclk": 13},
    "XIAO_ESP32S3": {"xclk": 10, "sda": 40, "scl": 39, "d7": 48, "d6": 11, "d5": 12, "d4": 14, "d3": 16, "d2": 18,
                     "d1": 17, "d0": 15, "vsync": 38, "href": 47, "pclk": 13},
}

BOARD_NACH_KENNUNG = {b.kennung: b for b in BOARDS}

UNBEKANNT = "unbekannt"


def fuer_chip(chip):
    return [b for b in BOARDS if b.chip == chip]


def vermuten(ergebnis):
    """Bewertet die Boards anhand der Scan-Funde. → [(punkte, board)] absteigend; 0 Punkte = nur Chip passt."""
    chip = ergebnis.chip
    kandidaten = []
    for b in fuer_chip(chip):
        p = 0
        kam = ergebnis.kamera.get("belegung") if ergebnis.kamera.get("gefunden") else ""
        if b.kamera:
            p += 10 if kam == b.kamera else (-5 if kam else 0)
        elif kam:
            p -= 5
        if b.display == "CYD":
            p += 10 if ergebnis.display.get("belegung") == "CYD" else -3
        for sda, scl, adr in b.i2c_merkmal:
            for bus in ergebnis.i2c:
                if {bus["sda"], bus["scl"]} == {sda, scl} and adr & set(bus["adressen"]):
                    p += 10
        if b.sd and ergebnis.sd.get("gefunden"):
            art = ergebnis.sd.get("art", "")
            if (b.sd == "mmc") == art.startswith("SD_MMC"):
                p += 2
            if b.sd_pins and set(b.sd_pins) == {v for v in ergebnis.sd.get("pins", {}).values() if isinstance(v, int)}:
                p += 8
        elif b.sd_pins and sd_leser_vermutet(ergebnis, b.sd_pins):
            p += 5
        kandidaten.append((p, b))
    kandidaten.sort(key=lambda x: -x[0])
    return kandidaten


def sd_leser_vermutet(ergebnis, pins):
    """Kartenleser-Leitungen haben eigene Pull-up-Widerstände – auch ohne Karte messbar."""
    return all(ergebnis.pins.get(g, {}).get("pu") == 1 and ergebnis.pins.get(g, {}).get("pd") == 1 for g in pins)
