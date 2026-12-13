"""Gespeicherte Belegungen und Firmware-Sicherungen.

Datenordner: Linux ~/.local/share/FloraSpec Scout, Windows %APPDATA%\\FloraSpec Scout.
Liegt neben dem Programm ein Ordner „daten“, wird der benutzt (z. B. vom USB-Stick).
"""

import json
import os
import re
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path


def datenordner():
    if getattr(sys, "frozen", False):
        neben = Path(sys.executable).parent / "daten"
        if neben.is_dir():
            return neben
    if os.name == "nt":
        basis = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        basis = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    ordner = basis / "FloraSpec Scout"
    ordner.mkdir(parents=True, exist_ok=True)
    return ordner


def _json_lesen(pfad, vorgabe):
    try:
        return json.loads(Path(pfad).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return vorgabe


def _json_schreiben(pfad, daten):
    pfad = Path(pfad)
    tmp = pfad.with_name(pfad.name + ".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, pfad)


# ---------------------------------------------------------------- Belegungen

def belegungen_ordner():
    o = datenordner() / "belegungen"
    o.mkdir(exist_ok=True)
    return o


def belegung_speichern(daten, kennung=None):
    """daten: name, notiz, board, herausgefuehrt, ergebnis, zuweisung … → kennung"""
    kennung = kennung or (datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6])
    if not re.fullmatch(r"[A-Za-z0-9-]+", kennung):
        raise ValueError("ungültige Kennung")
    daten = dict(daten)
    daten["kennung"] = kennung
    daten.setdefault("erstellt", datetime.now().isoformat(timespec="seconds"))
    daten["geaendert"] = datetime.now().isoformat(timespec="seconds")
    daten["format"] = 1
    _json_schreiben(belegungen_ordner() / f"{kennung}.json", daten)
    return kennung


def belegungen():
    liste = []
    for p in belegungen_ordner().glob("*.json"):
        d = _json_lesen(p, None)
        if isinstance(d, dict) and d.get("kennung") == p.stem:
            liste.append(d)
    liste.sort(key=lambda d: d.get("geaendert", ""), reverse=True)
    return liste


def belegung_laden(kennung):
    if not re.fullmatch(r"[A-Za-z0-9-]+", kennung or ""):
        return None
    return _json_lesen(belegungen_ordner() / f"{kennung}.json", None)


def belegung_loeschen(kennung):
    """Verschiebt in den Papierkorb-Ordner statt endgültig zu löschen."""
    if not re.fullmatch(r"[A-Za-z0-9-]+", kennung or ""):
        return
    quelle = belegungen_ordner() / f"{kennung}.json"
    if quelle.is_file():
        korb = datenordner() / "papierkorb"
        korb.mkdir(exist_ok=True)
        os.replace(quelle, korb / f"{kennung}-{int(time.time())}.json")


def belegung_importieren(pfad):
    d = _json_lesen(pfad, None)
    if not isinstance(d, dict) or "ergebnis" not in d:
        raise ValueError("Das ist keine FloraSpec-Scout-Belegung.")
    d.pop("kennung", None)
    return belegung_speichern(d)


# ---------------------------------------------------------------- Firmware-Sicherungen

def sicherungen_ordner():
    o = datenordner() / "sicherungen"
    o.mkdir(exist_ok=True)
    return o


def neue_sicherung(mac, chip):
    name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + "_" + (mac or "unbekannt").replace(":", "")[-6:]
    o = sicherungen_ordner() / name
    o.mkdir()
    return o / "voll.bin"


def sicherung_info_schreiben(datei, info):
    _json_schreiben(Path(datei).with_name("sicherung.json"), {
        "datum": datetime.now().isoformat(timespec="seconds"), "mac": info.get("mac"), "chip": info.get("chip"),
        "chip_text": info.get("chip_text"), "flash": info.get("flash"), "zurueckgespielt": False})


def sicherung_markieren(datei, zurueckgespielt=True):
    p = Path(datei).with_name("sicherung.json")
    d = _json_lesen(p, {})
    d["zurueckgespielt"] = zurueckgespielt
    _json_schreiben(p, d)


def sicherungen():
    liste = []
    for o in sicherungen_ordner().iterdir():
        d = _json_lesen(o / "sicherung.json", None)
        if isinstance(d, dict) and (o / "voll.bin").is_file():
            d["ordner"] = str(o)
            d["datei"] = str(o / "voll.bin")
            liste.append(d)
    liste.sort(key=lambda d: d.get("datum", ""), reverse=True)
    return liste


# ---------------------------------------------------------------- Einstellungen

def einstellungen():
    return _json_lesen(datenordner() / "einstellungen.json", {})


def einstellung_setzen(schluessel, wert):
    d = einstellungen()
    d[schluessel] = wert
    _json_schreiben(datenordner() / "einstellungen.json", d)
