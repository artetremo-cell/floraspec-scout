"""Wertet die Rohdaten der Scan-Firmware aus: Pin-Status, gefundene Hardware, wie viele Sensoren
passen und ein Vorschlag für die Belegung."""

import json
from dataclasses import dataclass, field

from . import boards as boards_mod
from .chips import CHIPS, GRUND_TEXT
from .i2c_geraete import I2C_SENSOREN, deuten

PRAEFIX = "@@S "


@dataclass
class Ergebnis:
    chip: str = ""
    chipinfo: dict = field(default_factory=dict)
    pins: dict = field(default_factory=dict)        # gpio → Rohdaten
    kamera: dict = field(default_factory=dict)
    sd: dict = field(default_factory=dict)
    display: dict = field(default_factory=dict)
    i2c: list = field(default_factory=list)
    onewire: list = field(default_factory=list)
    dht: list = field(default_factory=list)
    fertig: bool = False
    dauer_ms: int = 0

    def aufnehmen(self, d):
        t = d.get("t")
        if t == "chip":
            self.chipinfo = d
            self.chip = d.get("ziel", "")
        elif t == "pin":
            self.pins[int(d["pin"])] = d
        elif t == "kamera":
            self.kamera = d
        elif t == "sd":
            if d.get("gefunden") or not self.sd.get("gefunden"):
                self.sd = d
        elif t == "display":
            self.display = d
        elif t == "i2c":
            self.i2c.append(d)
        elif t == "onewire":
            self.onewire.append(d)
        elif t == "dht":
            self.dht.append(d)
        elif t == "fertig":
            self.fertig = True
            self.dauer_ms = d.get("dauer_ms", 0)

    def zeile(self, text):
        """Eine Zeile der seriellen Ausgabe; gibt das JSON-Objekt zurück, wenn es eine Scout-Zeile war."""
        i = text.find(PRAEFIX)
        if i < 0:
            return None
        try:
            d = json.loads(text[i + len(PRAEFIX):])
        except ValueError:
            return None
        if isinstance(d, dict):
            self.aufnehmen(d)
            return d
        return None

    def als_dict(self):
        return {"chip": self.chip, "chipinfo": self.chipinfo, "pins": {str(k): v for k, v in self.pins.items()},
                "kamera": self.kamera, "sd": self.sd, "display": self.display, "i2c": self.i2c,
                "onewire": self.onewire, "dht": self.dht, "fertig": self.fertig, "dauer_ms": self.dauer_ms}

    @classmethod
    def aus_dict(cls, d):
        e = cls()
        e.chip = d.get("chip", "")
        e.chipinfo = d.get("chipinfo", {})
        e.pins = {int(k): v for k, v in d.get("pins", {}).items()}
        e.kamera = d.get("kamera", {})
        e.sd = d.get("sd", {})
        e.display = d.get("display", {})
        e.i2c = d.get("i2c", [])
        e.onewire = d.get("onewire", [])
        e.dht = d.get("dht", [])
        e.fertig = d.get("fertig", False)
        e.dauer_ms = d.get("dauer_ms", 0)
        return e


# ---------------------------------------------------------------- Pin-Bewertung

# Statusklassen (für Farben in der Oberfläche)
TABU, BELEGT, BUS, SENSOR, VORSICHT, FREI, NICHT_DA, UNKLAR = (
    "tabu", "belegt", "bus", "sensor", "vorsicht", "frei", "nicht_da", "unklar")


@dataclass
class PinInfo:
    gpio: int
    klasse: str
    status: str                 # kurzer Text
    details: list = field(default_factory=list)
    analog: bool = False        # ADC1 (mit WLAN nutzbar)
    analog2: bool = False       # ADC2 (nur ohne WLAN)
    nur_eingang: bool = False
    strapping: str = ""
    herausgefuehrt: bool | None = None
    nutzbar: bool = False       # für neue Sensoren frei
    funde: list = field(default_factory=list)

    def faehigkeiten(self):
        if self.klasse == TABU:
            return "–"
        f = []
        if self.analog:
            f.append("analog")
        elif self.analog2:
            f.append("analog (nur ohne WLAN)")
        f.append("nur Eingang" if self.nur_eingang else "digital")
        return ", ".join(f)


def _pins_von(d):
    return {v for v in (d or {}).values() if isinstance(v, int) and v >= 0}


def pins_bewerten(erg: Ergebnis, herausgefuehrt=None, board=None):
    """herausgefuehrt: Menge der GPIOs an den Stiftleisten (None = unbekannt)."""
    chip = CHIPS.get(erg.chip)
    if not chip:
        return []
    onboard = board.onboard if board else {}
    kam = _pins_von(erg.kamera.get("pins")) if erg.kamera.get("gefunden") else set()
    kam_leer = {}
    if not kam and board and board.kamera in boards_mod.KAMERA_PINS:
        kam_leer = {v: k for k, v in boards_mod.KAMERA_PINS[board.kamera].items()}
    sd = _pins_von(erg.sd.get("pins")) if erg.sd.get("gefunden") else set()
    if not sd and board and board.sd_pins and boards_mod.sd_leser_vermutet(erg, board.sd_pins):
        sd = set(board.sd_pins)
    disp = _pins_von(erg.display.get("pins")) if erg.display.get("gefunden") else set()
    i2c = {}
    for bus in erg.i2c:
        namen = ", ".join(f"0x{a:02X} {deuten(a)[0]}" for a in bus["adressen"])
        i2c[bus["sda"]] = ("SDA", namen)
        i2c[bus["scl"]] = ("SCL", namen)
    ow = {o["pin"]: o for o in erg.onewire}
    dht = {d["pin"]: d for d in erg.dht}
    liste = []
    for g in chip.gpios:
        roh = erg.pins.get(g, {})
        p = PinInfo(gpio=g, klasse=FREI, status="frei")
        p.analog = g in chip.adc1
        p.analog2 = g in chip.adc2
        p.nur_eingang = g in chip.nur_eingang
        p.strapping = chip.strapping.get(g, "")
        if herausgefuehrt is not None:
            p.herausgefuehrt = g in herausgefuehrt
        grund = roh.get("ausgelassen", "")
        if g in chip.flash or grund in ("flash", "psram", "octal", "vdd_spi") or \
                (g in chip.octal and erg.chipinfo.get("psram", 0) > 0 and erg.chip == "esp32s3"):
            p.klasse, p.status = TABU, "intern belegt"
            p.details.append(GRUND_TEXT.get(grund or "flash", "intern belegt"))
        elif g in kam:
            rolle = next((k for k, v in erg.kamera["pins"].items() if v == g), "")
            p.klasse, p.status = BELEGT, f"Kamera ({rolle.upper()})"
            p.details.append("Wird von der Kamera benutzt, sobald sie eingeschaltet ist.")
        elif g in kam_leer:
            p.klasse, p.status = BELEGT, f"Kamera-Anschluss ({kam_leer[g].upper()})"
            p.details.append("Gerade steckt keine Kamera – sobald eine dran ist, braucht sie diesen Pin. "
                             "Nur benutzen, wenn an diesem Board nie eine Kamera hängen soll.")
        elif g in sd:
            rolle = next((k for k, v in (erg.sd.get("pins") or {}).items() if v == g), "")
            p.klasse, p.status = BELEGT, f"SD-Karte ({rolle.upper()})" if rolle else "SD-Kartenleser (leer)"
        elif g in disp:
            rolle = next((k for k, v in erg.display["pins"].items() if v == g), "")
            p.klasse, p.status = BELEGT, f"Display ({rolle.upper()})"
        elif g in i2c:
            p.klasse, p.status = BUS, f"I²C-Bus {i2c[g][0]}"
            p.details.append(f"Gefunden: {i2c[g][1]}")
            p.details.append("Hier können weitere I²C-Sensoren mit dran – sie teilen sich die zwei Leitungen.")
        elif g in ow:
            n = len(ow[g]["geraete"])
            p.klasse, p.status = SENSOR, f"1-Wire: {n} Sensor{'en' if n != 1 else ''}"
            for s in ow[g]["geraete"]:
                t = f" – {s['temp']:.1f} °C" if "temp" in s else ""
                p.details.append(f"{'DS18B20' if s.get('familie') == 0x28 else '1-Wire-Gerät'} {s['id']}{t}")
            p.details.append("An diesen Pin passen noch weitere DS18B20 (parallel anschließen).")
            p.funde.append("ds18b20")
        elif g in dht:
            d = dht[g]
            p.klasse, p.status = SENSOR, f"{d['typ']} gefunden"
            p.details.append(f"Misst gerade {d['temp']:.1f} °C und {d['feuchte']:.1f} % Luftfeuchte.")
            p.funde.append("dht")
        elif grund in ("usb", "uart"):
            p.klasse, p.status = VORSICHT if grund == "uart" else TABU, "USB" if grund == "usb" else "TX/RX"
            p.details.append(GRUND_TEXT[grund])
        elif g in onboard and not any(w in onboard[g] for w in ("LED", "Taste")):
            p.klasse, p.status = BELEGT, f"Board: {onboard[g]}"
        else:
            _passiv(p, roh, chip)
        if g in onboard and p.klasse not in (BELEGT, TABU):
            p.details.append(f"Auf dem Board hängt hier: {onboard[g]}")
        if g in chip.uart and not grund and p.klasse in (FREI, UNKLAR):
            p.klasse = VORSICHT
            p.details.append("Das ist TX/RX der Programmier-Schnittstelle – frei, solange das Board über "
                             "das eingebaute USB läuft.")
        if g in chip.usb and not grund and p.klasse in (FREI, UNKLAR):
            p.klasse = VORSICHT
            p.details.append("Das sind die USB-Leitungen D−/D+ – nur nutzbar, wenn das Board einen eigenen "
                             "USB-Seriell-Chip (CH340, CP2102) hat.")
        if g in onboard and any(w in onboard[g] for w in ("LED", "Taste")) and p.klasse == FREI:
            p.klasse = VORSICHT
            p.status = f"frei · {onboard[g]}"
        if p.strapping and p.klasse in (FREI, UNKLAR, SENSOR, BUS):
            if p.klasse == FREI and g not in chip.strapping_mild:
                p.klasse = VORSICHT
            p.details.append("Startpin: " + p.strapping)
        if p.herausgefuehrt is False and p.klasse in (FREI, VORSICHT, UNKLAR):
            p.klasse, p.status = NICHT_DA, "nicht herausgeführt"
        p.nutzbar = p.klasse in (FREI, VORSICHT) and p.herausgefuehrt is not False
        liste.append(p)
    return liste


def _passiv(p, roh, chip):
    pu, pd, wechsel = roh.get("pu", -1), roh.get("pd", -1), roh.get("wechsel", 0)
    mv_pu, mv_pd, mv = roh.get("mv_pu", -1), roh.get("mv_pd", -1), roh.get("mv", -1)
    if not roh:
        p.klasse, p.status = UNKLAR, "nicht gemessen"
        return
    if pu == -1:   # nur-Eingang-Pin ohne interne Pulls
        p.klasse, p.status = FREI, "frei (nur Eingang)"
        p.details.append("Nur-Eingang-Pin ohne interne Pull-Widerstände: Ob etwas angeschlossen ist, lässt sich "
                         "hier nicht sicher messen. Gut geeignet für analoge Sensoren.")
        if p.analog and 400 < mv < 3000:
            p.details.append(f"Gemessen: {mv / 1000:.2f} V – vielleicht hängt hier schon ein analoger Sensor.")
        return
    if wechsel > 2:
        p.klasse, p.status = UNKLAR, "Signal wechselt"
        p.details.append("Am Pin ändert sich ständig etwas – hier sendet vermutlich ein Gerät.")
        return
    if p.analog:   # ADC2-Messungen sind beim Scan unzuverlässig (und mit WLAN ohnehin nicht nutzbar)
        if 150 < mv_pu < 3100 and 150 < mv_pd < 3100 and abs(mv_pu - mv_pd) < 500:
            p.klasse, p.status = SENSOR, f"analoges Signal {mv / 1000:.2f} V"
            p.details.append("Hier liefert etwas eine feste Spannung – vermutlich ein analoger Sensor "
                             "(z. B. kapazitive Bodenfeuchte).")
            p.funde.append("analog")
            return
    if pu == 1 and pd == 0:
        p.klasse, p.status = FREI, "frei"
    elif pu == 1 and pd == 1:
        p.klasse, p.status = UNKLAR, "zieht nach 3,3 V"
        p.details.append("Etwas hält den Pin oben (Pull-up-Widerstand, Taster, Modul ohne Antwort). "
                         "Vor dem Benutzen am Board nachsehen.")
    elif pu == 0 and pd == 0:
        p.klasse, p.status = UNKLAR, "zieht nach GND"
        p.details.append("Etwas hält den Pin unten (LED, Pull-down-Widerstand, Brücke nach GND). "
                         "Vor dem Benutzen am Board nachsehen.")
    else:
        p.klasse, p.status = UNKLAR, "uneindeutig"


# ---------------------------------------------------------------- Kapazität & Vorschlag

@dataclass
class Vorschlag:
    zuweisung: dict              # gpio → (Rolle, Text)
    i2c_pins: tuple | None
    i2c_vorhanden: bool
    onewire_pin: int | None
    analog: list
    digital: list
    reserve: list
    max_analog: int
    max_dht: int
    texte: list


def vorschlagen(erg: Ergebnis, pins: list):
    chip = CHIPS.get(erg.chip)
    zuweisung = {}
    nutzbar = [p for p in pins if p.nutzbar]
    sicher = [p for p in nutzbar if p.klasse == FREI]
    vorsicht = [p for p in nutzbar if p.klasse == VORSICHT]
    analog_funde = [p for p in pins if "analog" in p.funde]

    # 1. I²C-Bus: vorhandenen nutzen, sonst Standardpaar, sonst zwei freie Nicht-Analog-Pins
    i2c_pins, vorhanden = None, False
    if erg.i2c:
        b = erg.i2c[0]
        i2c_pins, vorhanden = (b["sda"], b["scl"]), True
    else:
        frei = {p.gpio for p in sicher if not p.nur_eingang}
        sda, scl = chip.i2c_standard if chip else (None, None)
        if sda in frei and scl in frei:
            i2c_pins = (sda, scl)
        else:
            kand = [p.gpio for p in sicher if not p.nur_eingang and not p.analog]
            kand += [p.gpio for p in sicher if not p.nur_eingang and p.analog and p.gpio not in kand]
            if len(kand) >= 2:
                i2c_pins = (kand[0], kand[1])
    belegt = set(i2c_pins or ())
    if i2c_pins:
        zuweisung[i2c_pins[0]] = ("i2c", "I²C SDA")
        zuweisung[i2c_pins[1]] = ("i2c", "I²C SCL")

    # 2. 1-Wire: vorhandenen nutzen, sonst ein freier digitaler Nicht-Analog-Pin
    ow = erg.onewire[0]["pin"] if erg.onewire else None
    if ow is None:
        kand = [p.gpio for p in sicher if not p.nur_eingang and not p.analog and p.gpio not in belegt]
        kand = kand or [p.gpio for p in sicher if not p.nur_eingang and p.gpio not in belegt]
        ow = kand[-1] if kand else None
    if ow is not None:
        belegt.add(ow)
        zuweisung[ow] = ("onewire", "1-Wire (DS18B20, beliebig viele)")

    # 3. Analog: alle freien ADC1-Pins (gefundene analoge Sensoren bleiben, wo sie sind)
    analog = [p.gpio for p in analog_funde] + [p.gpio for p in sicher if p.analog and p.gpio not in belegt]
    for g in analog:
        belegt.add(g)
        zuweisung[g] = ("analog", "analoger Sensor (Bodenfeuchte)")

    # 4. Digital (DHT): gefundene DHT + restliche freie bidirektionale Pins
    digital = [d["pin"] for d in erg.dht] + [p.gpio for p in sicher if not p.nur_eingang and p.gpio not in belegt]
    for g in digital:
        belegt.add(g)
        zuweisung[g] = ("dht", "DHT22 (1 Sensor pro Pin)")

    reserve = [p.gpio for p in vorsicht if p.gpio not in belegt] + \
              [p.gpio for p in sicher if p.gpio not in belegt]
    for g in reserve:
        zuweisung[g] = ("reserve", "Reserve (Vorsicht, siehe Hinweis)")

    # Maximalwerte „nur dieser Typ“
    max_analog = len([p for p in sicher if p.analog]) + len(analog_funde)
    max_dht = len([p for p in sicher if not p.nur_eingang]) + len(erg.dht)
    texte = []
    texte.append(f"Bodenfeuchte analog: bis zu {max_analog} direkt am ESP"
                 + (" – mehr mit ADS1115 am I²C-Bus (je 4 Eingänge, bis 4 Stück = 16)." if i2c_pins else "."))
    texte.append(f"DHT22/DHT11: bis zu {max_dht} (jeder braucht einen eigenen Pin).")
    if ow is not None:
        texte.append("DS18B20: an einem Pin beliebig viele (in der Praxis 10–20) – ideal für Boden- "
                     "oder Wassertemperatur.")
    if i2c_pins:
        teile = []
        for name, adr in I2C_SENSOREN:
            teile.append(f"{name}: {len(adr)}")
        texte.append("I²C-Bus (2 Pins für alle): " + "; ".join(teile)
                     + ". Mit einem TCA9548A-Multiplexer achtmal so viele.")
    if vorsicht:
        texte.append(f"{len(vorsicht)} weitere Pin(s) gehen mit Vorsicht (Startpins, TX/RX, USB) – "
                     "Hinweise in der Pin-Tabelle beachten.")
    return Vorschlag(zuweisung, i2c_pins, vorhanden, ow, analog, digital, reserve, max_analog, max_dht, texte)


# ---------------------------------------------------------------- Text-Bericht

def bericht(erg: Ergebnis, pins, vorschlag, board_name, name=""):
    from .i2c_geraete import deuten as _d
    z = [f"FloraSpec Scout – {name or 'Scan'}", ""]
    ci = erg.chipinfo
    z.append(f"Chip: {ci.get('modell', erg.chip)} · Flash {ci.get('flash', 0) // 1048576} MB · "
             f"PSRAM {ci.get('psram', 0) // 1048576} MB · MAC {ci.get('mac', '')}")
    z.append(f"Board: {board_name}")
    z.append("")
    if erg.kamera.get("gefunden"):
        z.append(f"Kamera: {erg.kamera.get('sensor')} (Belegung {erg.kamera.get('belegung')})")
    else:
        z.append("Kamera: keine gefunden")
    if erg.sd.get("gefunden"):
        z.append(f"SD-Karte: {erg.sd.get('art')} – {erg.sd.get('karte')} {erg.sd.get('mb')} MB")
    else:
        z.append("SD-Karte: keine gefunden (Kartenleser ohne Karte ist nicht erkennbar)")
    if erg.display.get("gefunden"):
        z.append(f"Display: {erg.display.get('belegung')}")
    for b in erg.i2c:
        z.append(f"I²C SDA {b['sda']} / SCL {b['scl']}: " + ", ".join(f"0x{a:02X} {_d(a)[0]}" for a in b["adressen"]))
    for o in erg.onewire:
        z.append(f"1-Wire GPIO {o['pin']}: {len(o['geraete'])} Gerät(e)")
    for d in erg.dht:
        z.append(f"{d['typ']} an GPIO {d['pin']}: {d['temp']} °C, {d['feuchte']} %")
    z.append("")
    z.append("Pins:")
    for p in pins:
        hf = "" if p.herausgefuehrt is None else (" [am Board]" if p.herausgefuehrt else " [nicht am Board]")
        z.append(f"  GPIO {p.gpio:>2}: {p.status}{hf} – {p.faehigkeiten()}")
    z.append("")
    z.append("Vorschlag:")
    for g in sorted(vorschlag.zuweisung):
        z.append(f"  GPIO {g:>2}: {vorschlag.zuweisung[g][1]}")
    z.append("")
    z.extend(vorschlag.texte)
    z.append("")
    z.append("Hinweis: Welche Pins herausgeführt sind, bitte am Board selbst prüfen (Aufdruck) oder beim "
             "Verkäufer/Hersteller im Pinout nachsehen.")
    return "\n".join(z)


def board_vorschlag(erg):
    """→ (board oder None, sicher?)"""
    kand = boards_mod.vermuten(erg)
    if kand and kand[0][0] >= 10:
        return kand[0][1], True
    return None, False
