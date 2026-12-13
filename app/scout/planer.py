"""Plant aus einer Wunschliste („3× Bodenfeuchte, 2× DHT22, 1× SHT31 …“) eine konkrete Pinbelegung.

Reihenfolge: Bodenfeuchte bekommt zuerst die knappen ADC1-Pins, dann I²C-Bus, 1-Wire, und zuletzt
die Sensoren, die einen eigenen digitalen Pin brauchen. Gefundene Sensoren behalten ihren Pin.
Pins „mit Vorsicht“ (Startpins, TX/RX, LEDs) werden nur genommen, wenn nichts anderes mehr frei ist.
"""

import math
from dataclasses import dataclass, field

from .auswertung import FREI, VORSICHT
from .chips import CHIPS
from .sensoren import ADS1115, NACH_KENNUNG

I2C_CONTROLLER = {"esp32": 2, "esp32s2": 2, "esp32s3": 2, "esp32c3": 1, "esp32c6": 1}
BUDGET_3V3_MA = 250   # was der 3V3-Regler neben dem ESP selbst sicher für Sensoren übrig hat


@dataclass
class Einheit:
    sensor: object
    nr: int
    gpios: dict                  # Rolle (SIGNAL/SDA/SCL) → GPIO
    adresse: int | None = None
    bus: int | None = None
    kanal: str = ""              # z. B. „ADS1115 #1, A2“
    hinweise: list = field(default_factory=list)


@dataclass
class Plan:
    einheiten: list = field(default_factory=list)
    busse: list = field(default_factory=list)          # [(sda, scl)]
    onewire_pin: int | None = None
    belegung: dict = field(default_factory=dict)       # gpio → Text
    warnungen: list = field(default_factory=list)
    zubehoer: list = field(default_factory=list)
    fehlend: dict = field(default_factory=dict)        # kennung → Anzahl, die nicht passt
    strom_3v3: float = 0.0
    strom_5v: float = 0.0
    vorsicht_pins: dict = field(default_factory=dict)  # gpio → Grund


class _Pool:
    def __init__(self, pins, selten=frozenset()):
        # Pins, die kaum ein Board herausführt, kommen zuletzt dran
        self.frei = sorted((p for p in pins if p.nutzbar and p.klasse == FREI), key=lambda p: p.gpio in selten)
        self.vorsicht = sorted((p for p in pins if p.nutzbar and p.klasse == VORSICHT), key=lambda p: p.gpio in selten)
        self.vergeben = set()

    def nimm(self, ok, bevorzugt=lambda p: True, vorsicht_erlaubt=True):
        for liste in ([self.frei, self.vorsicht] if vorsicht_erlaubt else [self.frei]):
            for filt in (lambda p: ok(p) and bevorzugt(p), ok):
                for p in liste:
                    if p.gpio not in self.vergeben and filt(p):
                        self.vergeben.add(p.gpio)
                        return p
        return None

    def anzahl(self, ok):
        return sum(1 for p in self.frei + self.vorsicht if p.gpio not in self.vergeben and ok(p))


def planen(erg, pins, wuensche):
    """wuensche: {kennung: anzahl}"""
    plan = Plan()
    chip = CHIPS.get(erg.chip)
    pool = _Pool(pins, chip.selten if chip else frozenset())
    info = {p.gpio: p for p in pins}
    wuensche = {k: int(v) for k, v in (wuensche or {}).items() if k in NACH_KENNUNG and int(v) > 0}

    def merken(p):
        if p and p.klasse == VORSICHT:
            plan.vorsicht_pins[p.gpio] = " · ".join(p.details) or p.status

    # Gefundene Sensoren
    gef_analog = [p.gpio for p in pins if "analog" in p.funde]
    gef_dht = {d["pin"]: d["typ"].lower() for d in erg.dht}
    gef_ow = erg.onewire[0]["pin"] if erg.onewire else None
    gef_bus = (erg.i2c[0]["sda"], erg.i2c[0]["scl"]) if erg.i2c else None

    # ---- 1. Bodenfeuchte: zuerst ADC1
    n_boden = wuensche.get("boden", 0)
    boden_pins = []
    for g in gef_analog[:n_boden]:
        boden_pins.append(g)
    while len(boden_pins) < n_boden:
        # Pins mit LED auf dem Board verfälschen analoge Messwerte
        p = pool.nimm(lambda p: p.analog and "LED" not in p.status, bevorzugt=lambda p: p.nur_eingang or not p.strapping)
        if not p:
            break
        merken(p)
        boden_pins.append(p.gpio)
    ueberlauf_boden = n_boden - len(boden_pins)
    n_ads = math.ceil(ueberlauf_boden / 4) if ueberlauf_boden else 0

    # ---- 2. I²C
    i2c_wuensche = {k: n for k, n in wuensche.items() if NACH_KENNUNG[k].art == "i2c"}
    if n_ads:
        i2c_wuensche["ads1115"] = n_ads
    sensor_von = dict(NACH_KENNUNG, ads1115=ADS1115)
    busse_noetig = max((math.ceil(n / len(sensor_von[k].adressen)) for k, n in i2c_wuensche.items()), default=0)
    busse_max = I2C_CONTROLLER.get(erg.chip, 1)
    if busse_noetig:
        nicht_analog = lambda p: not p.nur_eingang
        if gef_bus:
            plan.busse.append(gef_bus)
        while len(plan.busse) < min(busse_noetig, busse_max):
            std = chip.i2c_standard if chip and not plan.busse else ()
            sda = scl = None
            if std and all(g in info and info[g].nutzbar and g not in pool.vergeben for g in std):
                sda, scl = std
                pool.vergeben.update(std)
                merken(info[sda]); merken(info[scl])
            else:
                a = pool.nimm(nicht_analog, bevorzugt=lambda p: not p.analog and not p.strapping)
                b = pool.nimm(nicht_analog, bevorzugt=lambda p: not p.analog and not p.strapping) if a else None
                if not (a and b):
                    break
                merken(a); merken(b)
                sda, scl = a.gpio, b.gpio
            plan.busse.append((sda, scl))
        if not plan.busse:
            plan.warnungen.append("Für den I²C-Bus sind keine zwei Pins mehr frei – die I²C-Sensoren passen nicht.")
        # Sensoren auf Busse und Adressen verteilen
        frei_adr = [dict() for _ in plan.busse]
        for k, n in i2c_wuensche.items():
            s = sensor_von[k]
            for nr in range(1, n + 1):
                platz = None
                for bi in range(len(plan.busse)):
                    benutzt = frei_adr[bi]
                    for a in s.adressen:
                        if a not in benutzt:
                            platz = (bi, a)
                            break
                    if platz:
                        break
                if not platz:
                    plan.fehlend[k] = plan.fehlend.get(k, 0) + 1
                    continue
                bi, a = platz
                frei_adr[bi][a] = k
                sda, scl = plan.busse[bi]
                e = Einheit(s, nr, {"SDA": sda, "SCL": scl}, adresse=a, bus=bi + 1)
                if len(s.adressen) > 1 and a != s.adressen[0]:
                    e.hinweise.append(f"Adresse 0x{a:02X} einstellen: {s.adress_hinweis}")
                plan.einheiten.append(e)
        # Adresskonflikte zwischen verschiedenen Sensortypen (z. B. SHT31 und SHT40 auf 0x44) sind oben
        # schon berücksichtigt, weil frei_adr pro Bus alle Adressen sammelt.
        for k, n in list(plan.fehlend.items()):
            if NACH_KENNUNG.get(k, ADS1115).art == "i2c" or k == "ads1115":
                s = sensor_von[k]
                plan.warnungen.append(
                    f"{n}× {s.name} passt nicht mehr – zu wenig freie I²C-Adressen. Ausweg: ein I²C-Multiplexer "
                    "TCA9548A (macht aus einem Bus acht) oder eine Sensor-Variante mit anderer Adresse.")
                if "TCA9548A I²C-Multiplexer" not in plan.zubehoer:
                    plan.zubehoer.append("TCA9548A I²C-Multiplexer")

    # ADS1115-Kanäle für die übrigen Bodenfeuchtesensoren
    ads = [e for e in plan.einheiten if e.sensor is ADS1115]
    boden_nr = 0
    for g in boden_pins:
        boden_nr += 1
        plan.einheiten.append(Einheit(NACH_KENNUNG["boden"], boden_nr, {"SIGNAL": g}))
    rest = ueberlauf_boden
    for e in ads:
        for kanal in range(4):
            if rest <= 0:
                break
            boden_nr += 1
            rest -= 1
            plan.einheiten.append(Einheit(NACH_KENNUNG["boden"], boden_nr, {}, kanal=f"ADS1115 #{e.nr}, A{kanal}"))
    if ueberlauf_boden:
        rest_text = "der übrige Bodenfeuchtesensor läuft" if ueberlauf_boden == 1 else \
            f"die übrigen {ueberlauf_boden} Bodenfeuchtesensoren laufen"
        plan.warnungen.append(
            f"Nur {len(boden_pins)} analoge Pin{'s' if len(boden_pins) != 1 else ''} frei – {rest_text} über "
            f"{n_ads}× ADS1115 am I²C-Bus (je 4 Sensoren). FloraSpec liest den ADS1115 noch nicht aus.")
        plan.zubehoer.append(f"{n_ads}× ADS1115 (16-Bit-Analog-Wandler, 4 Eingänge)")
    if rest > 0:
        plan.fehlend["boden"] = plan.fehlend.get("boden", 0) + rest

    # ---- 3. 1-Wire
    n_ds = wuensche.get("ds18b20", 0)
    if n_ds:
        g = gef_ow
        if g is None:
            p = pool.nimm(lambda p: not p.nur_eingang, bevorzugt=lambda p: not p.analog and not p.strapping)
            merken(p)
            g = p.gpio if p else None
        if g is None:
            plan.fehlend["ds18b20"] = n_ds
            plan.warnungen.append("Für die DS18B20 ist kein Pin mehr frei.")
        else:
            plan.onewire_pin = g
            for nr in range(1, n_ds + 1):
                plan.einheiten.append(Einheit(NACH_KENNUNG["ds18b20"], nr, {"SIGNAL": g}))
            plan.zubehoer.append("1× Widerstand 4,7 kΩ (für die DS18B20-Leitung)")
            if n_ds > 15:
                plan.warnungen.append("Mehr als 15 DS18B20 an einer Leitung werden unzuverlässig – lieber auf zwei "
                                      "Pins aufteilen.")

    # ---- 4. Ein Pin pro Sensor (DHT, Schwimmer, Relais)
    for k in ("dht22", "dht11", "schwimmer", "relais"):
        n = wuensche.get(k, 0)
        s = NACH_KENNUNG[k]
        nr = 0
        for g, typ in gef_dht.items():
            if typ == k and nr < n and g not in pool.vergeben:
                nr += 1
                pool.vergeben.add(g)
                plan.einheiten.append(Einheit(s, nr, {"SIGNAL": g}, hinweise=["Hier wurde beim Scan schon ein "
                                                                               f"{s.name.split()[0]} gefunden."]))
        while nr < n:
            if k == "relais":
                p = pool.nimm(lambda p: not p.nur_eingang and not p.strapping, bevorzugt=lambda p: not p.analog)
            else:
                p = pool.nimm(lambda p: not p.nur_eingang, bevorzugt=lambda p: not p.analog and not p.strapping)
            if not p:
                break
            merken(p)
            nr += 1
            plan.einheiten.append(Einheit(s, nr, {"SIGNAL": p.gpio}))
        if nr < n:
            plan.fehlend[k] = n - nr
            ausweg = {"dht22": " Ausweg: SHT31/SHT40/BME280 über I²C – die brauchen keine eigenen Pins.",
                      "dht11": " Ausweg: SHT31/SHT40/BME280 über I²C – die brauchen keine eigenen Pins.",
                      "relais": " Ausweg: WLAN-Steckdosen statt Relais."}.get(k, "")
            plan.warnungen.append(f"Für {n - nr}× {s.name} sind keine passenden Pins mehr frei.{ausweg}")

    # ---- Belegung, Strom, Zubehör
    for e in plan.einheiten:
        for rolle, g in e.gpios.items():
            if rolle in ("SDA", "SCL"):
                plan.belegung[g] = f"I²C {rolle} (Bus {e.bus})"
            elif e.sensor.art == "onewire":
                plan.belegung[g] = "1-Wire: alle DS18B20"
            else:
                plan.belegung[g] = f"{e.sensor.name.split(' (')[0]} #{e.nr}"
        plan.strom_3v3 += e.sensor.strom_ma
        plan.strom_5v += e.sensor.strom_5v_ma
    if plan.strom_3v3 > BUDGET_3V3_MA:
        plan.warnungen.append(f"Alle Sensoren zusammen brauchen ca. {plan.strom_3v3:.0f} mA aus 3V3 – das ist mehr, "
                              f"als der Spannungsregler neben dem ESP sicher schafft (~{BUDGET_3V3_MA} mA). Ein Teil der "
                              "Sensoren braucht dann eine eigene 3,3-V-Versorgung (GND verbinden!).")
    nackt_dht = sum(1 for e in plan.einheiten if e.sensor.art == "dht")
    if nackt_dht:
        plan.zubehoer.append(f"bis zu {nackt_dht}× Widerstand 10 kΩ – nur für DHT ohne Platine (4 Beinchen)")
    if plan.vorsicht_pins:
        plan.warnungen.append("Einige Pins sind nur „mit Vorsicht“ nutzbar, weil sonst nichts mehr frei war: "
                              + ", ".join(f"GPIO {g}" for g in sorted(plan.vorsicht_pins))
                              + ". Die Hinweise dazu stehen in der Tabelle.")
    return plan
