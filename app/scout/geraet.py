"""Alles, was mit dem angeschlossenen ESP spricht: Anschlüsse finden, Chip erkennen, Flash sichern,
Scan-Firmware aufspielen, Ergebnis lesen, Sicherung zurückspielen.

esptool läuft als eigener Prozess (im fertigen Programm: dieselbe Programmdatei mit --esptool),
damit Fortschritt und Fehlermeldungen sauber mitgelesen werden können.
"""

import os
import re
import subprocess
import sys
import time
from pathlib import Path

import serial
from serial.tools import list_ports

from .auswertung import Ergebnis
from .chips import chip_aus_text

PROZENT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s?%")
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")

# USB-Kennungen, die typischerweise an ESP-Boards hängen
USB_BEKANNT = {
    ("1a86", "7523"): "CH340", ("1a86", "55d4"): "CH9102", ("1a86", "55d3"): "CH343",
    ("10c4", "ea60"): "CP210x", ("0403", "6001"): "FTDI", ("0403", "6015"): "FTDI",
    ("303a", "1001"): "ESP eingebautes USB", ("303a", "0002"): "ESP32-S2 USB", ("303a", "4001"): "ESP USB (Firmware)",
}
SERIELL_WANDLER = {"1a86", "10c4", "0403"}


class Abbruch(Exception):
    pass


def programm_ordner():
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


def firmware_datei(chip):
    p = programm_ordner() / "firmware" / f"scout-{chip}.bin"
    if not p.is_file():
        p = Path(__file__).resolve().parent / "firmware" / f"scout-{chip}.bin"
    return p


# ---------------------------------------------------------------- Anschlüsse

def ports():
    liste = []
    for p in list_ports.comports():
        vid = f"{p.vid:04x}" if p.vid is not None else ""
        pid = f"{p.pid:04x}" if p.pid is not None else ""
        if not vid and not p.device.startswith(("/dev/ttyUSB", "/dev/ttyACM", "COM")):
            continue
        art = USB_BEKANNT.get((vid, pid)) or p.description or "Seriell"
        liste.append({"port": p.device, "art": art, "usb": f"{vid}:{pid}" if vid else "",
                      "esp_wahrscheinlich": (vid, pid) in USB_BEKANNT})
    liste.sort(key=lambda e: (not e["esp_wahrscheinlich"], e["port"]))
    return liste


def ist_wandler(usb):
    return usb.split(":")[0] in SERIELL_WANDLER


def ist_eingebautes_usb(usb):
    return usb.startswith("303a:")


# ---------------------------------------------------------------- esptool

def esptool_befehl():
    """Im fertigen Paket liegt das eigenständige esptool von Espressif im Ordner „werkzeug“
    (eigenes Programm, GPL-2.0); aus dem Quellcode läuft das esptool-Paket der Python-Umgebung."""
    if getattr(sys, "frozen", False):
        name = "esptool.exe" if os.name == "nt" else "esptool"
        return [str(Path(sys.executable).parent / "werkzeug" / name)]
    return [sys.executable, "-m", "esptool"]


class Lauf:
    """Rückmeldungen an die Oberfläche: zeile(text), fortschritt(prozent 0–100), schritt(text)."""

    def __init__(self, zeile=None, fortschritt=None, schritt=None):
        self._zeile = zeile or (lambda t: None)
        self._fortschritt = fortschritt or (lambda p: None)
        self._schritt = schritt or (lambda t: None)
        self.abgebrochen = False
        self.proz = None

    def zeile(self, t):
        self._zeile(t)

    def fortschritt(self, p):
        self._fortschritt(max(0.0, min(100.0, p)))

    def schritt(self, t):
        self._schritt(t)

    def pruefen(self):
        if self.abgebrochen:
            raise Abbruch("Abgebrochen.")


def esptool_lauf(lauf, argumente, anteil=(0.0, 100.0)):
    befehl = esptool_befehl() + argumente
    lauf.zeile("$ esptool " + " ".join(argumente))
    umgebung = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", COLUMNS="100")
    extra = {}
    if os.name == "nt":
        extra["creationflags"] = 0x08000000   # CREATE_NO_WINDOW
    proz = subprocess.Popen(befehl, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env=umgebung, **extra)
    lauf.proz = proz
    text, puffer = [], ""
    try:
        while True:
            stueck = proz.stdout.read1(4096) if hasattr(proz.stdout, "read1") else proz.stdout.read(1)
            if not stueck:
                break
            puffer += ANSI.sub("", stueck.decode("utf-8", "replace"))
            *fertig, puffer = re.split(r"[\r\n]", puffer)
            for z in fertig:
                z = z.strip()
                if not z:
                    continue
                m = PROZENT.findall(z)
                if m and not z.startswith("Wrote"):
                    p = min(100.0, float(m[-1]))
                    lauf.fortschritt(anteil[0] + (anteil[1] - anteil[0]) * p / 100)
                else:
                    lauf.zeile(z)
                text.append(z)
            if lauf.abgebrochen:
                proz.kill()
                break
    finally:
        rc = proz.wait()
        lauf.proz = None
    if puffer.strip():
        lauf.zeile(puffer.strip())
        text.append(puffer.strip())
    lauf.pruefen()
    return rc, "\n".join(text)


def fehler_erklaeren(text):
    t = text.lower()
    if "permission denied" in t or "errno 13" in t or "access is denied" in t:
        if os.name == "nt":
            return "Kein Zugriff auf den Anschluss – ist ein anderes Programm (Arduino, Firmware-Tool) offen?"
        return ("Kein Zugriff auf den USB-Anschluss. Einmalig im Terminal: sudo usermod -aG dialout $USER "
                "– danach ab- und wieder anmelden.")
    if "port is busy" in t or "resource busy" in t or "could not exclusively lock" in t:
        return "Der Anschluss ist belegt – läuft noch ein anderes Programm (Arduino, serieller Monitor)?"
    if "could not open port" in t or "no such file" in t or "filenotfounderror" in t:
        return "Das Gerät ist nicht mehr da – Kabel ab? Bitte neu einstecken und die Liste aktualisieren."
    if ("failed to connect" in t or "no serial data received" in t or "wrong boot mode" in t
            or "timed out waiting for packet" in t):
        return ("Der ESP antwortet nicht im Flash-Modus. So geht es von Hand: BOOT-Taste gedrückt halten, "
                "kurz RST (oder EN) drücken, BOOT loslassen – dann gleich nochmal versuchen. Hilft das nicht: "
                "anderes USB-Kabel (viele sind reine Ladekabel).")
    return None


def _basis(port, usb, schnell=True):
    a = ["--port", port]
    if ist_wandler(usb) and schnell:
        a += ["--baud", "921600"]
    elif ist_wandler(usb):
        a += ["--baud", "460800"]
    return a


def groesse_bytes(text):
    m = re.match(r"(\d+)\s*([KMG]?)B", text or "")
    if not m:
        return None
    return int(m.group(1)) * {"": 1, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}[m.group(2)]


def erkennen(lauf, port, usb):
    lauf.schritt("ESP wird erkannt …")
    rc, text = esptool_lauf(lauf, _basis(port, usb) + ["flash-id"])
    if rc != 0 or "A fatal error" in text:
        raise Abbruch(fehler_erklaeren(text) or "Erkennen hat nicht geklappt (Details im Protokoll).")
    info = {"port": port, "usb": usb}
    m2 = re.search(r"Connected to (ESP[\w-]+)", text)
    m3 = re.search(r"Detecting chip type\.*\s*(ESP[\w-]+)", text)
    m = re.search(r"Chip type:\s*(.+)", text) or re.search(r"Chip is (.+)", text)
    info["chip_text"] = m.group(1).strip() if m else ""
    info["chip"] = chip_aus_text(m2.group(1) if m2 else "") or chip_aus_text(m3.group(1) if m3 else "") \
        or chip_aus_text(info["chip_text"])
    m = re.search(r"MAC:\s*([0-9a-fA-F:]{17})", text)
    info["mac"] = m.group(1).lower() if m else ""
    m = re.search(r"Features:\s*(.+)", text)
    info["merkmale"] = m.group(1).strip() if m else ""
    m = re.search(r"Detected flash size:\s*(\S+)", text)
    info["flash"] = groesse_bytes(m.group(1)) if m else None
    m = re.search(r"Flash type set in eFuse:\s*(\w+)", text)
    info["flash_typ"] = m.group(1).lower() if m else ""
    merk = info["merkmale"].lower()
    info["opi"] = info["flash_typ"] == "octal" or (info["chip"] == "esp32s3" and
                                                    re.search(r"embedded psram (8|16|32)mb", merk) is not None)
    if not info["chip"]:
        raise Abbruch("Der Chip wurde nicht erkannt (Details im Protokoll).")
    if not firmware_datei(info["chip"]).is_file():
        raise Abbruch(f"Für den Chip {info['chip_text'] or info['chip']} gibt es (noch) keine Scan-Firmware. "
                      "Unterstützt: ESP32, ESP32-S2, ESP32-S3, ESP32-C3, ESP32-C6.")
    return info


# ---------------------------------------------------------------- Sichern / Schreiben

def _lesen_bloecke(lauf, port, usb, groesse, datei, anteil):
    """Ohne Stub in 1-MB-Blöcken lesen – robust beim eingebauten USB der S3/C3 (Erfahrung aus Firmware+)."""
    BLOCK = 0x100000
    teil = datei.with_name(datei.name + ".block")
    anzahl = (groesse + BLOCK - 1) // BLOCK
    rc, text = 1, ""
    with open(datei, "wb") as ziel:
        for nr in range(anzahl):
            start, laenge = nr * BLOCK, min(BLOCK, groesse - nr * BLOCK)
            vorher = "default-reset" if nr == 0 else "no-reset"
            nachher = "no-reset"
            arg = ["--port", port, "--no-stub", "--before", vorher, "--after", nachher]
            if ist_wandler(usb):
                arg += ["--baud", "460800"]
            lauf.schritt(f"Firmware wird gesichert – Block {nr + 1} von {anzahl} …")
            spanne = (anteil[1] - anteil[0]) / anzahl
            for versuch in range(3):
                rc, text = esptool_lauf(lauf, arg + ["read-flash", hex(start), hex(laenge), str(teil)],
                                        (anteil[0] + spanne * nr, anteil[0] + spanne * (nr + 1)))
                if rc == 0 and "A fatal error" not in text and teil.is_file() and teil.stat().st_size == laenge:
                    break
                if fehler_erklaeren(text) and versuch:
                    break
                lauf.zeile(f"Block {nr + 1} fehlgeschlagen – nochmal …")
                arg[arg.index("--before") + 1] = "default-reset"
            else:
                teil.unlink(missing_ok=True)
                return rc, text
            ziel.write(teil.read_bytes())
            teil.unlink()
    return 0, text


def sichern(lauf, info, datei, anteil=(0, 100)):
    groesse = info.get("flash")
    if not groesse:
        raise Abbruch("Die Flash-Größe war nicht lesbar – ohne sie kann nicht vollständig gesichert werden.")
    datei = Path(datei)
    port, usb = info["port"], info["usb"]
    lauf.schritt(f"Firmware wird gesichert ({groesse // 1048576} MB) …")
    if ist_eingebautes_usb(usb):
        rc, text = _lesen_bloecke(lauf, port, usb, groesse, datei, anteil)
    else:
        rc, text = 1, ""
        for schnell in (True, False):
            rc, text = esptool_lauf(lauf, _basis(port, usb, schnell) + ["--after", "no-reset", "read-flash", "0",
                                                                        str(groesse), str(datei)], anteil)
            if rc == 0 and "A fatal error" not in text and datei.is_file():
                break
            lauf.zeile("Lesen fehlgeschlagen – nochmal langsamer …")
        if rc != 0 or not datei.is_file():
            datei.unlink(missing_ok=True)
            lauf.zeile("Letzter Versuch: ohne Stub in Blöcken …")
            rc, text = _lesen_bloecke(lauf, port, usb, groesse, datei, anteil)
    if rc != 0 or "A fatal error" in text or not datei.is_file() or datei.stat().st_size != groesse:
        datei.unlink(missing_ok=True)
        raise Abbruch(fehler_erklaeren(text) or "Sichern fehlgeschlagen (Details im Protokoll).")


def schreiben(lauf, info, datei, anteil=(0, 100), schritt="Wird aufgespielt …"):
    lauf.schritt(schritt)
    port, usb = info["port"], info["usb"]
    rc, text = 1, ""
    for schnell in (True, False):
        rc, text = esptool_lauf(lauf, _basis(port, usb, schnell) + ["--after", "hard-reset", "write-flash",
                                                                    "0x0", str(datei)], anteil)
        if rc == 0 and "A fatal error" not in text:
            return
        if fehler_erklaeren(text) or not ist_wandler(usb):
            break
        lauf.zeile("Schreiben fehlgeschlagen – nochmal langsamer …")
    raise Abbruch(fehler_erklaeren(text) or "Aufspielen fehlgeschlagen (Details im Protokoll).")


# ---------------------------------------------------------------- Scan lesen

def _port_wiederfinden(port, usb, sekunden=12):
    """Nach dem Neustart kann sich der Anschluss ändern (S2 mit eigenem USB). → Portname"""
    ende = time.time() + sekunden
    while time.time() < ende:
        namen = {p["port"]: p for p in ports()}
        if port in namen:
            return port
        for p in namen.values():
            if p["usb"].startswith("303a:"):
                return p["port"]
        time.sleep(0.5)
    return port


def neustart(port):
    """Normaler Neustart über RTS (EN) – wie esptool hard-reset."""
    try:
        s = serial.Serial()
        s.port, s.baudrate = port, 115200
        s.dtr, s.rts = False, False
        s.open()
        s.rts = True
        time.sleep(0.15)
        s.rts = False
        s.close()
    except (serial.SerialException, OSError):
        pass


def scan_lesen(lauf, info, anteil=(0, 100), zeitlimit=150):
    lauf.schritt("Scan läuft – der ESP prüft seine Pins …")
    port = _port_wiederfinden(info["port"], info["usb"])
    erg = Ergebnis()
    start = time.time()
    befehl = b"SCAN opi=1\n" if info.get("opi") else b"SCAN\n"
    gesendet = 0.0
    s = None
    letzter_kontakt = time.time()
    schritte = {"Pins werden": 15, "Kamera": 35, "I2C": 55, "SD-Karte": 70, "Display": 78, "1-Wire": 85, "DHT": 92}
    try:
        while time.time() - start < zeitlimit:
            lauf.pruefen()
            if s is None:
                try:
                    s = serial.Serial()
                    s.port, s.baudrate, s.timeout = port, 115200, 0.3
                    s.dtr, s.rts = False, False
                    s.open()
                except (serial.SerialException, OSError) as e:
                    s = None
                    if time.time() - start > 15:
                        raise Abbruch(f"Der Anschluss {port} lässt sich nicht öffnen: {e}")
                    time.sleep(0.5)
                    port = _port_wiederfinden(port, info["usb"], 2)
                    continue
            try:
                roh = s.readline()
            except (serial.SerialException, OSError):
                s.close()
                s = None
                continue
            if roh:
                letzter_kontakt = time.time()
                text = roh.decode("utf-8", "replace").strip()
                d = erg.zeile(text)
                if d is None:
                    continue
                t = d.get("t")
                if t == "hallo" and not erg.chipinfo and time.time() - gesendet > 2:
                    s.write(befehl)
                    gesendet = time.time()
                elif t == "log":
                    lauf.zeile(d.get("text", ""))
                    for k, p in schritte.items():
                        if d.get("text", "").startswith(k):
                            lauf.fortschritt(anteil[0] + (anteil[1] - anteil[0]) * p / 100)
                            lauf.schritt(d["text"])
                elif t == "fertig":
                    lauf.fortschritt(anteil[1])
                    return erg
                elif t != "pin":
                    lauf.zeile(text[text.find("{"):][:160])
            elif not erg.chipinfo and time.time() - gesendet > 4:
                # Kein „hallo“ gehört (Firmware schon in loop()) – Befehl trotzdem schicken
                try:
                    s.write(befehl)
                except (serial.SerialException, OSError):
                    pass
                gesendet = time.time()
                if time.time() - letzter_kontakt > 10:
                    lauf.zeile("Keine Antwort – ESP wird neu gestartet …")
                    s.close()
                    s = None
                    neustart(port)
                    letzter_kontakt = time.time()
    finally:
        if s is not None:
            s.close()
    if erg.chipinfo:
        raise Abbruch("Der Scan wurde nicht fertig (Zeitlimit). Ist der ESP abgestürzt? Details im Protokoll.")
    raise Abbruch("Die Scan-Firmware hat sich nicht gemeldet. Bei Boards mit eingebautem USB: einmal ab- und "
                  "wieder anstecken und erneut versuchen.")
