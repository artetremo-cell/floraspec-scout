"""Die Fensteroberfläche von FloraSpec Scout (Qt / PySide6)."""

import json
import os
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QSplitter, QStackedWidget, QTableWidget, QTableWidgetItem,
    QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from . import VERSION, anleitung, boards, demo, geraet, speicher
from .auswertung import Ergebnis, bericht, board_vorschlag, pins_bewerten, vorschlagen
from .chips import CHIPS
from .i2c_geraete import ART_TEXT, deuten

GRUEN_DUNKEL = "#173f26"
GRUEN = "#2f9e4a"
GRUEN_HELL = "#8ee06a"
REPO = "https://github.com/artetremo-cell/floraspec-scout"

KLASSEN_FARBE = {
    "tabu": ("#d9d9d9", "#666666"), "belegt": ("#cfe3ff", "#173f6f"), "bus": ("#e2d6fb", "#3d2a75"),
    "sensor": ("#c6f36b", "#173f26"), "vorsicht": ("#ffe0a8", "#6b4200"), "frei": ("#e3f7d4", "#173f26"),
    "nicht_da": ("#f2f2f2", "#999999"), "unklar": ("#fff3b8", "#5c4a00"),
}
KLASSEN_TEXT = {
    "tabu": "nicht benutzen", "belegt": "belegt", "bus": "I²C-Bus (teilbar)", "sensor": "Sensor gefunden",
    "vorsicht": "mit Vorsicht nutzbar", "frei": "frei", "nicht_da": "nicht herausgeführt", "unklar": "prüfen",
}

STIL = f"""
QMainWindow, QWidget {{ font-size: 10.5pt; }}
#navi {{ background: {GRUEN_DUNKEL}; color: white; border: none; font-size: 11.5pt; padding-top: 8px; }}
#navi::item {{ padding: 12px 16px; }}
#navi::item:selected {{ background: {GRUEN}; color: white; }}
#titel {{ font-size: 17pt; font-weight: bold; color: {GRUEN_DUNKEL}; }}
#untertitel {{ color: #555; }}
QPushButton#haupt {{ background: {GRUEN}; color: white; font-weight: bold; padding: 9px 22px; border-radius: 6px; }}
QPushButton#haupt:disabled {{ background: #9bbfa5; }}
QPushButton {{ padding: 6px 14px; }}
#hinweis {{ background: #eef8e6; border: 1px solid {GRUEN_HELL}; border-radius: 6px; padding: 8px; }}
#warnung {{ background: #fff1e0; border: 1px solid #e0a040; border-radius: 6px; padding: 8px; }}
#beispiel {{ background: #fff3b8; border: 1px solid #d0b000; border-radius: 6px; padding: 6px; font-weight: bold; }}
QProgressBar {{ border: 1px solid #bbb; border-radius: 5px; text-align: center; height: 20px; }}
QProgressBar::chunk {{ background: {GRUEN}; border-radius: 4px; }}
"""


def kasten(text, art="hinweis"):
    l = QLabel(text)
    l.setObjectName(art)
    l.setWordWrap(True)
    l.setTextFormat(Qt.RichText)
    l.setOpenExternalLinks(True)
    return l


def titel(text, unter=None):
    w = QWidget()
    l = QVBoxLayout(w)
    l.setContentsMargins(0, 0, 0, 4)
    t = QLabel(text)
    t.setObjectName("titel")
    l.addWidget(t)
    if unter:
        u = QLabel(unter)
        u.setObjectName("untertitel")
        u.setWordWrap(True)
        l.addWidget(u)
    return w


# ---------------------------------------------------------------- Hintergrund-Arbeit

class Arbeiter(QObject):
    zeile = Signal(str)
    fortschritt = Signal(float)
    schritt = Signal(str)
    fertig = Signal(object)
    fehler = Signal(str)

    def __init__(self, port, usb, sichern, zurueck):
        super().__init__()
        self.port, self.usb, self.sichern_an, self.zurueck_an = port, usb, sichern, zurueck
        self.lauf = geraet.Lauf(self.zeile.emit, self.fortschritt.emit, self.schritt.emit)

    def abbrechen(self):
        self.lauf.abgebrochen = True
        if self.lauf.proz:
            try:
                self.lauf.proz.kill()
            except OSError:
                pass

    def los(self):
        lauf = self.lauf
        sicherung = None
        geflasht = False
        try:
            info = geraet.erkennen(lauf, self.port, self.usb)
            lauf.zeile(f"Erkannt: {info['chip_text'] or info['chip']} · MAC {info['mac']} · "
                       f"Flash {(info['flash'] or 0) // 1048576} MB · {info['merkmale']}")
            lauf.fortschritt(5)
            if self.sichern_an:
                sicherung = speicher.neue_sicherung(info["mac"], info["chip"])
                geraet.sichern(lauf, info, sicherung, (5, 40))
                speicher.sicherung_info_schreiben(sicherung, info)
                lauf.zeile(f"Sicherung gespeichert: {sicherung}")
            a = (40, 52) if self.sichern_an else (5, 25)
            lauf.pruefen()
            geflasht = True
            geraet.schreiben(lauf, info, geraet.firmware_datei(info["chip"]), a, "Scan-Firmware wird aufgespielt …")
            s = (52, 80) if self.zurueck_an and sicherung else (a[1], 99)
            erg = geraet.scan_lesen(lauf, info, s)
            erg.chipinfo.setdefault("usb", info["usb"])
            if self.zurueck_an and sicherung:
                self._zurueck(info, sicherung)
                geflasht = False
            lauf.fortschritt(100)
            lauf.schritt("Fertig.")
            self.fertig.emit({"ergebnis": erg, "info": info, "sicherung": str(sicherung) if sicherung else None,
                              "zurueckgespielt": bool(self.zurueck_an and sicherung)})
        except geraet.Abbruch as e:
            self._aufraeumen(geflasht, sicherung)
            self.fehler.emit(str(e))
        except Exception as e:  # noqa: BLE001 – alles anzeigen statt abstürzen
            self.zeile.emit(traceback.format_exc())
            self._aufraeumen(geflasht, sicherung)
            self.fehler.emit(f"Unerwarteter Fehler: {e}")

    def _zurueck(self, info, sicherung):
        self.lauf.abgebrochen = False
        geraet.schreiben(self.lauf, info, sicherung, (80, 100), "Deine alte Firmware wird zurückgespielt …")
        speicher.sicherung_markieren(sicherung)

    def _aufraeumen(self, geflasht, sicherung):
        """Nach einem Fehler: Wenn die Scan-Firmware schon drauf ist, alte Firmware trotzdem zurückspielen."""
        if geflasht and sicherung and self.zurueck_an:
            self.zeile.emit("Fehler – die alte Firmware wird trotzdem zurückgespielt …")
            try:
                info = {"port": geraet._port_wiederfinden(self.port, self.usb, 5), "usb": self.usb}
                self._zurueck(info, sicherung)
                self.zeile.emit("Alte Firmware ist wieder drauf.")
            except Exception as e:  # noqa: BLE001
                self.zeile.emit(f"Zurückspielen hat nicht geklappt ({e}). Die Sicherung liegt hier: {sicherung} – "
                                "sie lässt sich mit Firmware+ oder esptool (Adresse 0x0) aufspielen.")


# ---------------------------------------------------------------- Seite: Scannen

class SeiteScan(QWidget):
    scan_fertig = Signal(object)
    beispiel_zeigen = Signal()

    def __init__(self):
        super().__init__()
        self.faden = None
        self.arbeiter = None
        l = QVBoxLayout(self)
        l.setContentsMargins(24, 20, 24, 20)
        l.addWidget(titel("ESP scannen", "Scout spielt kurz eine Prüf-Firmware auf, sucht Kamera, SD-Karte, Display "
                                         "und Sensoren und sagt dir, was du wo anschließen kannst."))
        l.addWidget(kasten("<b>Vor dem Scan:</b> Relais, Pumpen und Lampen bitte abklemmen – beim Prüfen werden "
                           "Pins kurz geschaltet. Sensoren dürfen dranbleiben, dann findet Scout sie gleich mit.",
                           "warnung"))
        zeile = QHBoxLayout()
        zeile.addWidget(QLabel("Anschluss:"))
        self.ports = QComboBox()
        self.ports.setMinimumWidth(380)
        zeile.addWidget(self.ports, 1)
        neu = QPushButton("Aktualisieren")
        neu.clicked.connect(self.ports_laden)
        zeile.addWidget(neu)
        l.addLayout(zeile)
        self.port_hinweis = QLabel()
        self.port_hinweis.setWordWrap(True)
        self.port_hinweis.setObjectName("untertitel")
        l.addWidget(self.port_hinweis)
        self.sichern = QCheckBox("Vorher die aktuelle Firmware sichern (empfohlen)")
        self.sichern.setChecked(True)
        self.zurueck = QCheckBox("Nach dem Scan die alte Firmware wieder aufspielen")
        self.zurueck.setChecked(True)
        self.sichern.toggled.connect(lambda an: (self.zurueck.setEnabled(an), an or self.zurueck.setChecked(False)))
        l.addWidget(self.sichern)
        l.addWidget(self.zurueck)
        l.addWidget(QLabel("Sichern und Zurückspielen dauern je nach Board 1–4 Minuten. Ohne Sicherung bleibt die "
                           "Scan-Firmware auf dem ESP, bis du eine andere aufspielst."))
        knoepfe = QHBoxLayout()
        self.start = QPushButton("Scan starten")
        self.start.setObjectName("haupt")
        self.start.clicked.connect(self.starten)
        self.stopp = QPushButton("Abbrechen")
        self.stopp.setEnabled(False)
        self.stopp.clicked.connect(self.abbrechen)
        bsp = QPushButton("Beispiel ansehen (ohne ESP)")
        bsp.clicked.connect(self.beispiel_zeigen.emit)
        knoepfe.addWidget(self.start)
        knoepfe.addWidget(self.stopp)
        knoepfe.addStretch(1)
        knoepfe.addWidget(bsp)
        l.addLayout(knoepfe)
        self.balken = QProgressBar()
        self.balken.setRange(0, 1000)
        self.balken.setTextVisible(False)
        l.addWidget(self.balken)
        self.status = QLabel("Bereit.")
        f = QFont()
        f.setBold(True)
        self.status.setFont(f)
        l.addWidget(self.status)
        self.protokoll_knopf = QPushButton("Protokoll anzeigen")
        self.protokoll_knopf.setCheckable(True)
        self.protokoll_knopf.toggled.connect(lambda an: (self.protokoll.setVisible(an),
                                                         self.protokoll_knopf.setText(
                                                             "Protokoll ausblenden" if an else "Protokoll anzeigen")))
        l.addWidget(self.protokoll_knopf, 0, Qt.AlignLeft)
        self.protokoll = QPlainTextEdit()
        self.protokoll.setReadOnly(True)
        self.protokoll.setVisible(False)
        self.protokoll.setFont(QFont("monospace", 9))
        l.addWidget(self.protokoll, 1)
        l.addStretch(0)
        self.ports_laden()

    def ports_laden(self):
        self.ports.clear()
        liste = geraet.ports()
        for p in liste:
            self.ports.addItem(f"{p['port']} – {p['art']}" + (f" ({p['usb']})" if p["usb"] else ""), p)
        if not liste:
            self.ports.addItem("Kein ESP gefunden – USB-Kabel einstecken und „Aktualisieren“ drücken", None)
            hinweis = "Tipp: Manche USB-Kabel können nur laden. Wird nichts gefunden, ein anderes Kabel probieren."
            if os.name == "nt":
                hinweis += " Unter Windows braucht ein CH340-Board evtl. einen Treiber (CH341SER vom Hersteller WCH)."
            self.port_hinweis.setText(hinweis)
        else:
            self.port_hinweis.setText("")
        self.start.setEnabled(bool(liste) and self.faden is None)

    def log(self, text):
        self.protokoll.appendPlainText(text)

    def starten(self):
        p = self.ports.currentData()
        if not p:
            return
        self.protokoll.clear()
        self.start.setEnabled(False)
        self.stopp.setEnabled(True)
        self.balken.setValue(0)
        self.faden = QThread()
        self.arbeiter = Arbeiter(p["port"], p["usb"], self.sichern.isChecked(), self.zurueck.isChecked())
        self.arbeiter.moveToThread(self.faden)
        self.faden.started.connect(self.arbeiter.los)
        self.arbeiter.zeile.connect(self.log)
        self.arbeiter.fortschritt.connect(lambda v: self.balken.setValue(int(v * 10)))
        self.arbeiter.schritt.connect(self.status.setText)
        self.arbeiter.fertig.connect(self._fertig)
        self.arbeiter.fehler.connect(self._fehler)
        self.faden.start()

    def abbrechen(self):
        if self.arbeiter:
            self.status.setText("Wird abgebrochen …")
            self.arbeiter.abbrechen()

    def _ende(self):
        self.stopp.setEnabled(False)
        if self.faden:
            self.faden.quit()
            self.faden.wait(3000)
        self.faden = None
        self.arbeiter = None
        self.start.setEnabled(self.ports.currentData() is not None)

    def _fertig(self, daten):
        self._ende()
        self.status.setText("Scan fertig." + (" Deine alte Firmware ist wieder drauf." if daten["zurueckgespielt"]
                                              else ""))
        self.scan_fertig.emit(daten)

    def _fehler(self, text):
        self._ende()
        self.status.setText("Hat nicht geklappt.")
        self.protokoll_knopf.setChecked(True)
        QMessageBox.warning(self, "FloraSpec Scout", text)


# ---------------------------------------------------------------- Seite: Ergebnis

class SeiteErgebnis(QWidget):
    gespeichert = Signal()
    kapitel_oeffnen = Signal(str)

    def __init__(self):
        super().__init__()
        self.erg = None
        self.sitzung = {}
        self.pins = []
        self.vorschlag = None
        self._lade = False
        l = QVBoxLayout(self)
        l.setContentsMargins(24, 20, 24, 16)
        self.kopf = titel("Noch kein Ergebnis", "Starte unter „ESP scannen“ einen Scan oder öffne eine gespeicherte "
                                                "Belegung.")
        l.addWidget(self.kopf)
        self.beispiel = kasten("BEISPIEL – das ist ein erfundener Scan zum Ausprobieren, kein echtes Gerät.",
                               "beispiel")
        self.beispiel.setVisible(False)
        l.addWidget(self.beispiel)
        zeile = QHBoxLayout()
        zeile.addWidget(QLabel("Board:"))
        self.board = QComboBox()
        self.board.setMinimumWidth(420)
        self.board.currentIndexChanged.connect(self._board_gewechselt)
        zeile.addWidget(self.board, 1)
        self.board_info = QLabel()
        zeile.addWidget(self.board_info)
        self.verkabeln_knopf = QPushButton("🔌 Verkabelungsanleitung")
        self.verkabeln_knopf.setObjectName("haupt")
        self.verkabeln_knopf.setToolTip("Sensoren auswählen und Schritt für Schritt sehen, was an welchen Pin kommt")
        self.verkabeln_knopf.clicked.connect(self.verkabeln)
        zeile.addWidget(self.verkabeln_knopf)
        l.addLayout(zeile)
        self.pin_hinweis = kasten(
            "<b>Welche Pins dein Board herausführt, kann kein Programm messen.</b> Sieh auf dem Board selbst nach "
            "(Aufdruck neben den Pins) oder such beim Verkäufer bzw. Hersteller nach dem <i>Pinout</i>. "
            "In der Spalte „Am Board“ kannst du es korrigieren – das wird mit gespeichert.")
        l.addWidget(self.pin_hinweis)
        self.tabs = QTabWidget()
        l.addWidget(self.tabs, 1)
        # Übersicht
        self.uebersicht = QTextBrowser()
        self.uebersicht.setOpenLinks(False)
        self.uebersicht.anchorClicked.connect(self._link)
        self.tabs.addTab(self.uebersicht, "Übersicht")
        # Pins
        self.tabelle = QTableWidget(0, 5)
        self.tabelle.setHorizontalHeaderLabels(["GPIO", "Am Board", "Status", "Kann", "Hinweise"])
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QAbstractItemView.SelectRows)
        h = self.tabelle.horizontalHeader()
        for i, m in enumerate([QHeaderView.ResizeToContents, QHeaderView.ResizeToContents, QHeaderView.Interactive,
                               QHeaderView.ResizeToContents, QHeaderView.Stretch]):
            h.setSectionResizeMode(i, m)
        self.tabelle.setColumnWidth(2, 250)
        self.tabelle.setWordWrap(False)
        self.tabelle.verticalHeader().setDefaultSectionSize(26)
        self.tabelle.itemChanged.connect(self._haken)
        self.tabelle.currentCellChanged.connect(lambda r, *_: self._pin_detail(r))
        pins_seite = QWidget()
        pl = QVBoxLayout(pins_seite)
        pl.setContentsMargins(0, 6, 0, 0)
        self.legende = QLabel()
        self.legende.setWordWrap(True)
        pl.addWidget(self.legende)
        pl.addWidget(self.tabelle, 1)
        self.pin_detail = QLabel("Zeile anklicken, um alle Hinweise zu einem Pin zu sehen.")
        self.pin_detail.setWordWrap(True)
        self.pin_detail.setObjectName("hinweis")
        self.pin_detail.setMinimumHeight(54)
        pl.addWidget(self.pin_detail)
        self.tabs.addTab(pins_seite, "Pins")
        # Vorschlag
        vs = QSplitter()
        links = QWidget()
        ll = QVBoxLayout(links)
        ll.setContentsMargins(0, 6, 0, 0)
        self.kapazitaet = QLabel()
        self.kapazitaet.setWordWrap(True)
        self.kapazitaet.setTextFormat(Qt.RichText)
        ll.addWidget(self.kapazitaet)
        self.vtabelle = QTableWidget(0, 2)
        self.vtabelle.setHorizontalHeaderLabels(["GPIO", "Hier anschließen"])
        self.vtabelle.verticalHeader().setVisible(False)
        self.vtabelle.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.vtabelle.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.vtabelle.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.vtabelle.currentCellChanged.connect(lambda r, *_: self._skizze(r))
        ll.addWidget(self.vtabelle, 1)
        vs.addWidget(links)
        rechts = QWidget()
        rl = QVBoxLayout(rechts)
        rl.addWidget(QLabel("<b>So wird's angeschlossen</b> (Zeile links anklicken):"))
        self.svg = QSvgWidget()
        self.svg.setMinimumSize(360, 220)
        rl.addWidget(self.svg, 1)
        self.skizzen_text = QLabel()
        self.skizzen_text.setWordWrap(True)
        rl.addWidget(self.skizzen_text)
        mehr = QPushButton("Mehr dazu in „Basteln lernen“")
        mehr.clicked.connect(lambda: self.kapitel_oeffnen.emit("sensoren"))
        rl.addWidget(mehr, 0, Qt.AlignLeft)
        vs.addWidget(rechts)
        vs.setSizes([520, 420])
        self.tabs.addTab(vs, "Vorschlag")
        # Knöpfe
        k = QHBoxLayout()
        self.speichern_knopf = QPushButton("Belegung speichern …")
        self.speichern_knopf.setObjectName("haupt")
        self.speichern_knopf.clicked.connect(self.speichern)
        self.text_knopf = QPushButton("Als Text exportieren …")
        self.text_knopf.clicked.connect(self.text_export)
        self.json_knopf = QPushButton("Als Datei exportieren …")
        self.json_knopf.clicked.connect(self.json_export)
        k.addWidget(self.speichern_knopf)
        k.addStretch(1)
        k.addWidget(self.text_knopf)
        k.addWidget(self.json_knopf)
        l.addLayout(k)
        self._knoepfe(False)

    def _knoepfe(self, an):
        for b in (self.speichern_knopf, self.text_knopf, self.json_knopf, self.board, self.verkabeln_knopf):
            b.setEnabled(an)

    # ----- laden
    def zeigen(self, erg, sitzung):
        """sitzung: name, notiz, board, herausgefuehrt (Liste oder None), kennung, beispiel, info …"""
        self.erg = erg
        self.sitzung = dict(sitzung)
        self.beispiel.setVisible(bool(sitzung.get("beispiel")))
        self._lade = True
        self.board.clear()
        chip = CHIPS.get(erg.chip)
        vermutung, sicher = board_vorschlag(erg)
        for b in boards.fuer_chip(erg.chip):
            self.board.addItem(b.name, b.kennung)
        self.board.addItem("Anderes / unbekanntes Board", boards.UNBEKANNT)
        kennung = sitzung.get("board") or (vermutung.kennung if vermutung else boards.UNBEKANNT)
        i = self.board.findData(kennung)
        self.board.setCurrentIndex(i if i >= 0 else self.board.count() - 1)
        if sitzung.get("board"):
            self.board_info.setText("")
        elif vermutung and sicher:
            self.board_info.setText("← erkannt an Kamera/Display/Touch – bitte prüfen")
        else:
            self.board_info.setText("← nicht eindeutig erkennbar – bitte dein Board wählen")
        if "herausgefuehrt" not in self.sitzung:
            self.sitzung["herausgefuehrt"] = None
        self._lade = False
        name = sitzung.get("name") or "Neuer Scan"
        ci = erg.chipinfo
        unter = (f"{ci.get('modell', chip.name if chip else erg.chip)} · Flash {ci.get('flash', 0) // 1048576} MB · "
                 f"PSRAM {ci.get('psram', 0) // 1048576} MB · MAC {ci.get('mac', '–')}")
        self.kopf.findChild(QLabel, "titel").setText(name)
        self.kopf.findChild(QLabel, "untertitel").setText(unter)
        self._knoepfe(True)
        self.speichern_knopf.setEnabled(not sitzung.get("beispiel"))
        self.neu_berechnen()
        self.tabs.setCurrentIndex(0)

    def _board(self):
        return boards.BOARD_NACH_KENNUNG.get(self.board.currentData())

    def _board_gewechselt(self):
        if self._lade or not self.erg:
            return
        self.sitzung["board"] = self.board.currentData()
        self.sitzung["herausgefuehrt"] = None   # wieder vom Board übernehmen
        self.board_info.setText("")
        self.neu_berechnen()

    def _herausgefuehrt(self):
        if self.sitzung.get("herausgefuehrt") is not None:
            return set(self.sitzung["herausgefuehrt"])
        b = self._board()
        if b and b.header is not None:
            return set(b.header)
        return None

    def neu_berechnen(self):
        if not self.erg:
            return
        b = self._board()
        hf = self._herausgefuehrt()
        self.pins = pins_bewerten(self.erg, hf, b)
        self.vorschlag = vorschlagen(self.erg, self.pins)
        self._uebersicht(b, hf)
        self._tabelle(hf)
        self._vorschlag()

    # ----- Übersicht
    def _uebersicht(self, b, hf):
        e = self.erg
        h = [anleitung.STIL]
        def karte(titel_, inhalt, farbe="#eef8e6"):
            h.append(f'<table width="100%" cellspacing="0" style="margin-bottom:8px; background:{farbe}; '
                     f'border:1px solid #cfe5c0"><tr><td><b>{titel_}</b><br>{inhalt}</td></tr></table>')
        if e.kamera.get("gefunden"):
            bild = "Testbild aufgenommen ✓" if e.kamera.get("bild") else "kein Testbild (Kamera antwortet aber)"
            karte("📷 Kamera: " + e.kamera.get("sensor", "?"),
                  f"Belegung „{e.kamera.get('belegung')}“ · {bild}. Die Kamera-Pins sind belegt, sobald die Kamera "
                  "läuft – in der Pin-Tabelle blau markiert.")
        elif e.kamera.get("moeglich") is False or (CHIPS.get(e.chip) and not CHIPS[e.chip].kamera_moeglich):
            karte("📷 Kamera", "Dieser Chip hat keinen Kamera-Anschluss.", "#f4f4f4")
        elif b and b.kamera:
            karte("📷 Kamera", "Gerade steckt keine Kamera (oder sie antwortet nicht). Das Board hat aber einen "
                  "Kamera-Anschluss – dessen Pins sind in der Pin-Tabelle als „Kamera-Anschluss“ reserviert, weil "
                  "eine Kamera sie braucht, sobald sie dransteckt. Flachbandkabel richtig herum und ganz "
                  "einstecken.", "#f4f4f4")
        else:
            karte("📷 Kamera", "Keine gefunden. (Geprüft wurden die bekannten Kamera-Boards. Ein Flachband-Kabel muss "
                  "richtig herum und ganz eingesteckt sein.)", "#f4f4f4")
        if e.sd.get("gefunden"):
            karte("💾 SD-Karte", f"{e.sd.get('karte')} mit {e.sd.get('mb', 0) / 1024:.1f} GB über {e.sd.get('art')}.")
        else:
            erwartet = b and b.sd
            leser = b and b.sd_pins and boards.sd_leser_vermutet(e, b.sd_pins)
            karte("💾 SD-Karte", "Keine Karte gefunden." + (
                f" Der Kartenleser ist aber da (die Leitungen an GPIO {', '.join(map(str, b.sd_pins))} haben "
                "Pull-up-Widerstände) – es steckt nur keine Karte drin. Diese Pins bitte frei lassen."
                if leser else
                " Das Board hat einen Kartenleser – steckt eine Karte drin? Ohne Karte ist er nicht erkennbar."
                if erwartet else " Ein leerer Kartenleser ist nicht erkennbar – zum Prüfen eine Karte einstecken "
                                 "und nochmal scannen."), "#f4f4f4")
        disp = []
        if e.display.get("gefunden"):
            disp.append(f"SPI-Display am {e.display.get('belegung')}-Anschluss erkannt")
        elif b and b.display:
            disp.append(f"Laut Board: {b.display}")
        for bus in e.i2c:
            for a in bus["adressen"]:
                name, art, _ = deuten(a)
                if art in ("display", "touch"):
                    disp.append(f"{name} (I²C 0x{a:02X})")
        karte("🖥 Display / Touch", "<br>".join(disp) if disp else
              "Nichts erkannt. Hinweis: Viele SPI- und RGB-Displays melden sich nicht – dann über die Board-Auswahl.",
              "#eef8e6" if disp else "#f4f4f4")
        sensoren = []
        for bus in e.i2c:
            for a in bus["adressen"]:
                name, art, alle = deuten(a)
                if art not in ("display", "touch"):
                    sensoren.append(f"I²C 0x{a:02X} an SDA {bus['sda']}/SCL {bus['scl']}: <b>{name}</b> "
                                    f"<span style='color:#666'>({ART_TEXT.get(art, art)}"
                                    f"{'; evtl. auch ' + alle if alle.count('·') else ''})</span>")
        for o in e.onewire:
            for s in o["geraete"]:
                t = f" – {s['temp']:.1f} °C" if "temp" in s else ""
                sensoren.append(f"1-Wire an GPIO {o['pin']}: <b>{'DS18B20' if s.get('familie') == 0x28 else 'Gerät'}"
                                f"</b>{t}")
        for d in e.dht:
            sensoren.append(f"<b>{d['typ']}</b> an GPIO {d['pin']}: {d['temp']:.1f} °C, {d['feuchte']:.1f} %")
        for p in self.pins:
            if "analog" in p.funde:
                sensoren.append(f"Analoges Signal an GPIO {p.gpio} ({p.status.split()[-2]} V) – vermutlich "
                                "Bodenfeuchte")
        karte("🌱 Gefundene Sensoren", "<br>".join(sensoren) if sensoren else
              "Keine. Schließ Sensoren an und scanne nochmal – Scout findet DHT11/22, DS18B20, I²C-Sensoren und "
              "analoge Sensoren.", "#e9f9d2" if sensoren else "#f4f4f4")
        frei = [p for p in self.pins if p.nutzbar and p.klasse == "frei"]
        vors = [p for p in self.pins if p.nutzbar and p.klasse == "vorsicht"]
        v = self.vorschlag
        txt = (f"<b>{len(frei)}</b> Pins frei, <b>{len(vors)}</b> weitere mit Vorsicht.<br>"
               + "<br>".join("• " + t for t in v.texte))
        if hf is None:
            txt += ("<br><br><span style='color:#a05000'>Achtung: Für dieses Board weiß Scout nicht, welche Pins "
                    "herausgeführt sind – die Zahlen gelten nur, wenn alle Pins erreichbar sind. Bitte in der "
                    "Pin-Tabelle abhaken.</span>")
        txt += ("<br><br><a href='verkabeln:'><b>→ Verkabelungsanleitung öffnen</b></a> – Sensoren auswählen und "
                "sehen, was genau an welchen Pin kommt.")
        karte("🔌 Was du noch anschließen kannst", txt, "#ffffff")
        if b and (b.hinweis or b.strom):
            karte("ℹ Zum Board", (b.hinweis + "<br>" if b.hinweis else "") +
                  (f"<b>Strom:</b> {b.strom}" if b.strom else ""), "#f7f7f7")
        chip = CHIPS.get(e.chip)
        if chip:
            karte("ℹ Zum Chip", "<br>".join(chip.hinweise) +
                  "<br><a href='kapitel:strom'>Was ist 3,3 V, 5 V und GND?</a> · "
                  "<a href='kapitel:sensoren'>Welcher Sensor wie?</a>", "#f7f7f7")
        self.uebersicht.setHtml("".join(h))

    def _link(self, url):
        s = url.toString()
        if s.startswith("verkabeln:"):
            self.verkabeln()
        elif s.startswith("kapitel:"):
            self.kapitel_oeffnen.emit(s.split(":", 1)[1])
        else:
            QDesktopServices.openUrl(url)

    # ----- Pin-Tabelle
    def _tabelle(self, hf):
        self._lade = True
        t = self.tabelle
        t.setRowCount(len(self.pins))
        for r, p in enumerate(self.pins):
            hg, vg = KLASSEN_FARBE[p.klasse]
            g = QTableWidgetItem(f"{p.gpio}")
            g.setTextAlignment(Qt.AlignCenter)
            g.setData(Qt.UserRole, p.gpio)
            haken = QTableWidgetItem()
            if p.klasse == "tabu" and (hf is None or p.gpio not in hf):
                haken.setFlags(Qt.ItemIsEnabled)
                haken.setText("–")
            else:
                haken.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                ist = p.herausgefuehrt if p.herausgefuehrt is not None else True
                haken.setCheckState(Qt.Checked if ist else Qt.Unchecked)
                if p.herausgefuehrt is None:
                    haken.setText("?")
            st = QTableWidgetItem(p.status)
            st.setBackground(QColor(hg))
            st.setForeground(QColor(vg))
            kann = QTableWidgetItem(p.faehigkeiten())
            hinw = QTableWidgetItem(" · ".join(p.details))
            hinw.setToolTip("\n".join(p.details))
            for c, it in enumerate([g, haken, st, kann, hinw]):
                t.setItem(r, c, it)
        self.legende.setText("Farben: " + " · ".join(
            f"<span style='background:{KLASSEN_FARBE[k][0]}; color:{KLASSEN_FARBE[k][1]}'>&nbsp;{v}&nbsp;</span>"
            for k, v in KLASSEN_TEXT.items()) +
            "<br>Häkchen in „Am Board“ = dieser Pin ist an deinem Board herausgeführt (bitte am Board prüfen).")
        self._lade = False

    def _pin_detail(self, reihe):
        if 0 <= reihe < len(self.pins):
            p = self.pins[reihe]
            self.pin_detail.setText(f"<b>GPIO {p.gpio} – {_esc(p.status)}</b> ({_esc(p.faehigkeiten())})<br>"
                                    + "<br>".join(_esc(d) for d in p.details or ["Keine Besonderheiten."]))

    def _haken(self, item):
        if self._lade or item.column() != 1:
            return
        hf = set()
        for r in range(self.tabelle.rowCount()):
            it = self.tabelle.item(r, 1)
            if it and it.flags() & Qt.ItemIsUserCheckable and it.checkState() == Qt.Checked:
                hf.add(self.tabelle.item(r, 0).data(Qt.UserRole))
        self.sitzung["herausgefuehrt"] = sorted(hf)
        zeile = item.row()
        self.neu_berechnen()
        self.tabs.setCurrentIndex(1)
        self.tabelle.scrollToItem(self.tabelle.item(zeile, 0))

    # ----- Vorschlag
    def _vorschlag(self):
        v = self.vorschlag
        self.kapazitaet.setText("<br>".join("• " + t for t in v.texte))
        t = self.vtabelle
        reihen = sorted(v.zuweisung.items(), key=lambda kv: (["i2c", "onewire", "analog", "dht", "reserve"]
                                                             .index(kv[1][0]), kv[0]))
        t.setRowCount(len(reihen))
        farben = {"i2c": "#e2d6fb", "onewire": "#d6ecff", "analog": "#fff3b8", "dht": "#e3f7d4", "reserve": "#f2f2f2"}
        for r, (g, (rolle, text)) in enumerate(reihen):
            a = QTableWidgetItem(f"GPIO {g}")
            a.setData(Qt.UserRole, (g, rolle))
            b = QTableWidgetItem(text)
            b.setBackground(QColor(farben[rolle]))
            t.setItem(r, 0, a)
            t.setItem(r, 1, b)
        t.resizeColumnToContents(0)
        if reihen:
            t.selectRow(0)
            self._skizze(0)
        else:
            self.svg.load(b"")
            self.skizzen_text.setText("Keine freien Pins gefunden.")

    def _skizze(self, reihe):
        it = self.vtabelle.item(reihe, 0) if reihe >= 0 else None
        if not it:
            return
        g, rolle = it.data(Qt.UserRole)
        v = self.vorschlag
        if rolle == "i2c" and v.i2c_pins:
            svg = anleitung.skizze_svg("i2c", sda=v.i2c_pins[0], scl=v.i2c_pins[1])
            text = ("Alle I²C-Sensoren hängen parallel an denselben vier Leitungen. "
                    + ("Der Bus ist schon in Benutzung – einfach dazustecken." if v.i2c_vorhanden else ""))
        elif rolle in ("analog", "dht", "onewire"):
            svg = anleitung.skizze_svg(rolle, g=g)
            text = {"analog": "Ein Bodenfeuchtesensor pro analogem Pin. Versorgung 3,3 V.",
                    "dht": "Ein DHT22 pro Pin. Versorgung 3,3 V (Module mit Platine haben den Widerstand schon).",
                    "onewire": "Alle DS18B20 an denselben Pin – rot an 3V3, schwarz an GND, gelb an den Pin."}[rolle]
        else:
            p = next((p for p in self.pins if p.gpio == g), None)
            svg = None
            text = "Reserve-Pin: " + (" · ".join(p.details) if p else "")
        if svg:
            self.svg.load(svg.encode("utf-8"))
        else:
            self.svg.load(b"")
        self.skizzen_text.setText(text)

    # ----- Speichern / Export
    def _daten(self):
        b = self._board()
        return {"name": self.sitzung.get("name", ""), "notiz": self.sitzung.get("notiz", ""),
                "board": self.board.currentData(), "board_name": b.name if b else "Anderes / unbekanntes Board",
                "herausgefuehrt": self.sitzung.get("herausgefuehrt"), "ergebnis": self.erg.als_dict(),
                "vorschlag": {str(g): r for g, (r, _t) in self.vorschlag.zuweisung.items()},
                "wuensche": self.sitzung.get("wuensche") or {},
                "programm": f"FloraSpec Scout {VERSION}"}

    def verkabeln(self):
        if not self.erg:
            return
        from .verkabelung import VerkabelungDialog
        dlg = VerkabelungDialog(self, self.erg, self.pins, self._board(), self.sitzung.get("wuensche"))
        if dlg.exec() == QDialog.Accepted:
            self.sitzung["wuensche"] = dlg.wuensche()
            if self.sitzung.get("kennung") and not self.sitzung.get("beispiel"):
                self.sitzung["kennung"] = speicher.belegung_speichern(self._daten(), self.sitzung["kennung"])
                self.gespeichert.emit()

    def speichern(self):
        if not self.erg or self.sitzung.get("beispiel"):
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Belegung speichern")
        l = QVBoxLayout(dlg)
        l.addWidget(QLabel("Name (z. B. „Kamera Zelt links“):"))
        name = QLineEdit(self.sitzung.get("name") or "")
        l.addWidget(name)
        l.addWidget(QLabel("Notiz (was hängt wo, Besonderheiten …):"))
        notiz = QPlainTextEdit(self.sitzung.get("notiz") or "")
        notiz.setMinimumHeight(120)
        l.addWidget(notiz)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        l.addWidget(bb)
        if dlg.exec() != QDialog.Accepted:
            return
        self.sitzung["name"] = name.text().strip()[:80] or f"ESP {self.erg.chipinfo.get('mac', '')[-5:]}"
        self.sitzung["notiz"] = notiz.toPlainText().strip()[:2000]
        self.sitzung["kennung"] = speicher.belegung_speichern(self._daten(), self.sitzung.get("kennung"))
        self.kopf.findChild(QLabel, "titel").setText(self.sitzung["name"])
        self.gespeichert.emit()
        QMessageBox.information(self, "FloraSpec Scout", "Gespeichert – du findest die Belegung unter „Gespeichert“.")

    def text_export(self):
        if not self.erg:
            return
        name = self.sitzung.get("name") or "scout-belegung"
        pfad, _ = QFileDialog.getSaveFileName(self, "Als Text exportieren", str(Path.home() / f"{name}.txt"),
                                              "Text (*.txt)")
        if pfad:
            b = self._board()
            Path(pfad).write_text(bericht(self.erg, self.pins, self.vorschlag, b.name if b else "unbekannt",
                                          self.sitzung.get("name", "")), encoding="utf-8")

    def json_export(self):
        if not self.erg:
            return
        name = self.sitzung.get("name") or "scout-belegung"
        pfad, _ = QFileDialog.getSaveFileName(self, "Als Datei exportieren", str(Path.home() / f"{name}.scout.json"),
                                              "FloraSpec-Scout-Belegung (*.json)")
        if pfad:
            Path(pfad).write_text(json.dumps(self._daten(), ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- Seite: Gespeichert

class SeiteGespeichert(QWidget):
    oeffnen = Signal(dict)

    def __init__(self):
        super().__init__()
        l = QVBoxLayout(self)
        l.setContentsMargins(24, 20, 24, 20)
        l.addWidget(titel("Gespeicherte Belegungen", "Hier liegen deine gespeicherten Scans – mit Board, "
                                                     "herausgeführten Pins und Notizen. Öffnen zeigt alles wieder an."))
        teil = QSplitter()
        self.liste = QListWidget()
        self.liste.currentItemChanged.connect(self._auswahl)
        self.liste.itemDoubleClicked.connect(lambda *_: self._oeffnen())
        teil.addWidget(self.liste)
        self.details = QTextBrowser()
        teil.addWidget(self.details)
        teil.setSizes([340, 500])
        l.addWidget(teil, 1)
        k = QHBoxLayout()
        auf = QPushButton("Öffnen")
        auf.setObjectName("haupt")
        auf.clicked.connect(self._oeffnen)
        imp = QPushButton("Importieren …")
        imp.clicked.connect(self._importieren)
        weg = QPushButton("Löschen")
        weg.clicked.connect(self._loeschen)
        k.addWidget(auf)
        k.addStretch(1)
        k.addWidget(imp)
        k.addWidget(weg)
        l.addLayout(k)
        self.laden()

    def laden(self):
        self.liste.clear()
        for d in speicher.belegungen():
            e = d.get("ergebnis", {})
            it = QListWidgetItem(f"{d.get('name') or 'Ohne Namen'}\n{d.get('board_name', '')} · "
                                 f"{d.get('geaendert', '')[:16].replace('T', ' ')}")
            it.setData(Qt.UserRole, d.get("kennung"))
            it.setToolTip(f"MAC {e.get('chipinfo', {}).get('mac', '')}")
            self.liste.addItem(it)
        if not self.liste.count():
            self.details.setHtml("<p style='color:#666'>Noch nichts gespeichert. Nach einem Scan auf "
                                 "„Belegung speichern“ klicken.</p>")

    def _auswahl(self, it, *_):
        if not it:
            return
        d = speicher.belegung_laden(it.data(Qt.UserRole)) or {}
        e = Ergebnis.aus_dict(d.get("ergebnis", {}))
        teile = [f"<h2>{_esc(d.get('name', ''))}</h2>", f"<b>Board:</b> {_esc(d.get('board_name', ''))}<br>",
                 f"<b>Chip:</b> {_esc(e.chipinfo.get('modell', e.chip))} · MAC {_esc(e.chipinfo.get('mac', ''))}<br>",
                 f"<b>Gespeichert:</b> {_esc(d.get('geaendert', '')[:16].replace('T', ' '))}<br>"]
        if e.kamera.get("gefunden"):
            teile.append(f"<b>Kamera:</b> {_esc(e.kamera.get('sensor'))}<br>")
        if d.get("notiz"):
            teile.append("<p><b>Notiz:</b><br>" + _esc(d["notiz"]).replace("\n", "<br>") + "</p>")
        vs = d.get("vorschlag") or {}
        if vs:
            namen = {"i2c": "I²C", "onewire": "1-Wire", "analog": "analog", "dht": "DHT", "reserve": "Reserve"}
            teile.append("<p><b>Vorschlag:</b> " + ", ".join(
                f"GPIO {g} {namen.get(r, r)}" for g, r in sorted(vs.items(), key=lambda kv: int(kv[0]))
                if r != "reserve") + "</p>")
        self.details.setHtml("".join(teile))

    def _oeffnen(self):
        it = self.liste.currentItem()
        if it:
            d = speicher.belegung_laden(it.data(Qt.UserRole))
            if d:
                self.oeffnen.emit(d)

    def _importieren(self):
        pfad, _ = QFileDialog.getOpenFileName(self, "Belegung importieren", str(Path.home()),
                                              "FloraSpec-Scout-Belegung (*.json)")
        if pfad:
            try:
                speicher.belegung_importieren(pfad)
                self.laden()
            except ValueError as e:
                QMessageBox.warning(self, "FloraSpec Scout", str(e))

    def _loeschen(self):
        it = self.liste.currentItem()
        if not it:
            return
        if QMessageBox.question(self, "FloraSpec Scout", "Diese Belegung löschen?") == QMessageBox.Yes:
            speicher.belegung_loeschen(it.data(Qt.UserRole))
            self.laden()


def _esc(t):
    return str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------- Seite: Basteln lernen

class SeiteLernen(QWidget):
    def __init__(self):
        super().__init__()
        l = QHBoxLayout(self)
        l.setContentsMargins(16, 16, 16, 16)
        self.kapitel = QListWidget()
        self.kapitel.setMaximumWidth(220)
        for k, t, _ in anleitung.KAPITEL:
            it = QListWidgetItem(t)
            it.setData(Qt.UserRole, k)
            self.kapitel.addItem(it)
        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        self.kapitel.currentItemChanged.connect(lambda it, *_: it and self.text.setHtml(
            anleitung.html(it.data(Qt.UserRole))))
        l.addWidget(self.kapitel)
        l.addWidget(self.text, 1)
        self.kapitel.setCurrentRow(0)

    def zeige(self, kennung):
        for i in range(self.kapitel.count()):
            if self.kapitel.item(i).data(Qt.UserRole) == kennung:
                self.kapitel.setCurrentRow(i)


# ---------------------------------------------------------------- Seite: Über

class SeiteUeber(QWidget):
    def __init__(self):
        super().__init__()
        l = QVBoxLayout(self)
        l.setContentsMargins(24, 20, 24, 20)
        l.addWidget(titel(f"FloraSpec Scout {VERSION}", "Der Pin-Scanner für ESP32-Boards – ein Werkzeug aus der "
                                                         "FloraSpec-Familie."))
        t = QLabel(
            f"<p>Scout prüft ESP32, ESP32-S2, ESP32-S3, ESP32-C3 und ESP32-C6: welche Pins frei sind, ob Kamera, "
            f"SD-Karte, Display oder Touch dran sind und welche Sensoren schon hängen.</p>"
            f"<p>Projekt, Anleitung und Fragen: <a href='{REPO}'>{REPO}</a><br>"
            f"Austausch und Hilfe: <a href='https://discord.gg/wp8vjTJ9bn'>Discord-Server von FloraSpec</a></p>"
            f"<p>Lizenz: PolyForm Noncommercial 1.0.0 – frei für private und nicht-kommerzielle Nutzung.</p>"
            f"<p>Enthält das eigenständige esptool von Espressif (GPL-2.0, eigenes Programm, Quellcode github.com/espressif/esptool), Qt for Python (LGPL-3.0) und pyserial (BSD).</p>")
        t.setOpenExternalLinks(True)
        t.setWordWrap(True)
        l.addWidget(t)
        l.addWidget(QLabel(f"Datenordner: {speicher.datenordner()}"))
        k = QHBoxLayout()
        a = QPushButton("Datenordner öffnen")
        a.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(speicher.datenordner()))))
        s = QPushButton("Firmware-Sicherungen öffnen")
        s.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(speicher.sicherungen_ordner()))))
        k.addWidget(a)
        k.addWidget(s)
        k.addStretch(1)
        l.addLayout(k)
        l.addWidget(kasten("Die Firmware-Sicherungen enthalten den kompletten Flash deines ESP – auch gespeicherte "
                           "WLAN-Passwörter. Nicht weitergeben."))
        l.addStretch(1)


# ---------------------------------------------------------------- Hauptfenster

class Hauptfenster(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"FloraSpec Scout {VERSION}")
        icon = Path(__file__).resolve().parent / "symbol.svg"
        if icon.is_file():
            self.setWindowIcon(QIcon(str(icon)))
        self.resize(1180, 800)
        mitte = QWidget()
        l = QHBoxLayout(mitte)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(0)
        self.navi = QListWidget()
        self.navi.setObjectName("navi")
        self.navi.setFixedWidth(200)
        self.navi.setFrameShape(QFrame.NoFrame)
        self.seiten = QStackedWidget()
        self.scan = SeiteScan()
        self.ergebnis = SeiteErgebnis()
        self.gespeichert = SeiteGespeichert()
        self.lernen = SeiteLernen()
        self.ueber = SeiteUeber()
        for text, seite in [("🔍  ESP scannen", self.scan), ("📋  Ergebnis", self.ergebnis),
                            ("💾  Gespeichert", self.gespeichert), ("🛠  Basteln lernen", self.lernen),
                            ("ℹ  Über Scout", self.ueber)]:
            self.navi.addItem(text)
            self.seiten.addWidget(seite)
        self.navi.currentRowChanged.connect(self.seiten.setCurrentIndex)
        l.addWidget(self.navi)
        l.addWidget(self.seiten, 1)
        self.setCentralWidget(mitte)
        self.navi.setCurrentRow(0)
        self.scan.scan_fertig.connect(self._scan_fertig)
        self.scan.beispiel_zeigen.connect(self._beispiel)
        self.ergebnis.gespeichert.connect(self.gespeichert.laden)
        self.ergebnis.kapitel_oeffnen.connect(self._kapitel)
        self.gespeichert.oeffnen.connect(self._oeffnen)

    def _scan_fertig(self, daten):
        erg = daten["ergebnis"]
        # Schon einmal gespeichert (gleiche MAC)? Dann Board und Pin-Häkchen übernehmen.
        sitzung = {"info": daten["info"]}
        mac = erg.chipinfo.get("mac")
        for d in speicher.belegungen():
            if mac and d.get("ergebnis", {}).get("chipinfo", {}).get("mac") == mac:
                sitzung.update({"board": d.get("board"), "herausgefuehrt": d.get("herausgefuehrt"),
                                "name": d.get("name"), "notiz": d.get("notiz"), "wuensche": d.get("wuensche")})
                break
        self.ergebnis.zeigen(erg, sitzung)
        self.navi.setCurrentRow(1)

    def _beispiel(self):
        self.ergebnis.zeigen(demo.beispiel(), {"name": "Beispiel: FloraSpec-Kamera (ESP32-S3)", "beispiel": True})
        self.navi.setCurrentRow(1)

    def _oeffnen(self, d):
        erg = Ergebnis.aus_dict(d.get("ergebnis", {}))
        self.ergebnis.zeigen(erg, {"name": d.get("name"), "notiz": d.get("notiz"), "board": d.get("board"),
                                   "herausgefuehrt": d.get("herausgefuehrt"), "kennung": d.get("kennung"),
                                   "wuensche": d.get("wuensche")})
        self.navi.setCurrentRow(1)

    def _kapitel(self, k):
        self.lernen.zeige(k)
        self.navi.setCurrentRow(3)

    def closeEvent(self, ev):
        if self.scan.faden is not None:
            if QMessageBox.question(self, "FloraSpec Scout", "Ein Scan läuft noch. Wirklich beenden? Falls die "
                                    "Scan-Firmware schon drauf ist, bleibt sie auf dem ESP (die Sicherung liegt im "
                                    "Datenordner).") != QMessageBox.Yes:
                ev.ignore()
                return
            self.scan.abbrechen()
        ev.accept()


def starten():
    app = QApplication(sys.argv)
    app.setApplicationName("FloraSpec Scout")
    app.setStyle("Fusion")
    app.setStyleSheet(STIL)
    f = Hauptfenster()
    f.show()
    if "--beispiel" in sys.argv:
        f._beispiel()
    return app.exec()
