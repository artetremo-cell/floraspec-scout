"""Verkabelungsanleitung: Sensoren auswählen → Pinbelegung mit Schritt-für-Schritt-Anleitung und Skizzen."""

from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt, QUrl
from PySide6.QtGui import QImage, QPainter, QTextDocument
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSpinBox,
    QSplitter, QTextBrowser, QVBoxLayout, QWidget,
)

from . import anleitung
from .planer import BUDGET_3V3_MA, planen
from .sensoren import ADS1115, GRUPPEN, KATALOG

STIL_HTML = anleitung.STIL + """
<style>
 .karte { border: 1px solid #cfe5c0; background: #fbfef8; padding: 8px; margin-bottom: 10px; }
 .gpio { font-weight: bold; color: #173f26; }
 .klein { color: #666; font-size: 9.5pt; }
</style>
"""


def _x(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Bericht:
    """Baut den HTML-Bericht; Skizzen entweder als Bild-Ressourcen (Fenster) oder inline (Export)."""

    def __init__(self, erg, board, plan, inline=False):
        self.erg, self.board, self.plan, self.inline = erg, board, plan, inline
        self.skizzen = []   # (url, svg)

    def gpio(self, g):
        aufdruck = self.board.beschriftung.get(g) if self.board else None
        return f"GPIO {g}" + (f" ({aufdruck})" if aufdruck else "")

    def skizze(self, svg):
        if self.inline:
            return f'<div style="margin:6px 0">{svg}</div>'
        url = f"skizze:{len(self.skizzen)}"
        self.skizzen.append((url, svg))
        return f'<p><img src="{url}" width="560"></p>'

    def html(self, wuensche):
        p, b = self.plan, self.board
        h = [STIL_HTML, "<h1>Verkabelungsanleitung</h1>"]
        hinweis = ("<b>Die Nummern hier sind GPIO-Nummern des Chips.</b> Welcher Pin an deinem Board welche Nummer hat, "
                   "steht als Aufdruck neben den Pins (z. B. <code>GPIO21</code>, <code>IO21</code>, <code>G21</code> "
                   "oder nur <code>21</code>). Steht dort nichts Eindeutiges: beim Verkäufer oder Hersteller nach dem "
                   "<i>Pinout</i> (Pin-Belegungsbild) fragen – <b>vor dem Anschließen nachsehen!</b>")
        if b and b.header is not None:
            hinweis += (f"<br>Scout hat nur Pins genommen, die laut seinen Daten zum Board „{_x(b.name)}“ "
                        "herausgeführt sind – Nachbauten weichen manchmal ab.")
        if b and b.beschriftung:
            hinweis += "<br>Bei diesem Board stehen andere Namen auf den Pins (D0, D1 …) – Scout zeigt sie in Klammern."
        h.append(f'<p class="box">{hinweis}</p>')
        if not b:
            h.append('<p class="warn"><b>Scout kennt dein Board nicht.</b> Er nimmt deshalb an, dass alle freien Pins '
                     'herausgeführt sind. Bitte in der Pin-Tabelle abhaken, welche Pins dein Board wirklich hat – '
                     'dann passt auch dieser Vorschlag.</p>')
        if not any(wuensche.values()):
            h.append("<p>Wähle links aus, welche Sensoren du anschließen möchtest und wie viele. Scout verteilt sie dann "
                     "auf passende Pins und zeigt dir Schritt für Schritt, wie sie verkabelt werden.</p>")
            return "".join(h)
        if p.warnungen:
            h.append('<p class="warn"><b>Bitte beachten:</b><br>' + "<br>".join("• " + _x(w) for w in p.warnungen) + "</p>")

        # Übersichtstabelle
        h.append("<h2>Deine Pinbelegung</h2><table width='100%'><tr><th>Pin am ESP</th><th>Was kommt dran</th>"
                 "<th>Hinweis</th></tr>")
        for g in sorted(p.belegung):
            hinw = _x(p.vorsicht_pins.get(g, ""))
            h.append(f"<tr><td class='gpio'>{_x(self.gpio(g))}</td><td>{_x(p.belegung[g])}</td>"
                     f"<td class='klein'>{hinw}</td></tr>")
        h.append("<tr><td class='gpio'>3V3</td><td>Plus (VCC/VIN) aller Sensoren</td><td class='klein'>Pin mit Aufdruck "
                 "3V3 oder 3.3V</td></tr>")
        if p.strom_5v:
            h.append("<tr><td class='gpio'>5V</td><td>Plus der Relais-Module</td><td class='klein'>Pin 5V/VIN/VBUS – "
                     "nie mit 3V3 verbinden</td></tr>")
        h.append("<tr><td class='gpio'>GND</td><td>Minus (GND) aller Sensoren</td><td class='klein'>jeder GND-Pin, "
                 "sie sind alle verbunden</td></tr></table>")
        ok = p.strom_3v3 <= BUDGET_3V3_MA
        h.append(f"<p><b>Strom:</b> zusammen ca. {p.strom_3v3:.0f} mA aus 3V3"
                 + (f" und {p.strom_5v:.0f} mA aus 5V" if p.strom_5v else "")
                 + (" – passt locker." if ok else " – zu viel für den Regler auf dem Board, siehe oben.") + "</p>")
        if p.zubehoer:
            h.append("<p><b>Zubehör:</b><br>" + "<br>".join("• " + _x(z) for z in p.zubehoer) + "</p>")

        h.append("<h2>Schritt für Schritt</h2>")
        h.append("<ol><li><b>USB abziehen</b> – nie unter Strom stecken.</li>"
                 "<li>Für jeden Sensor zuerst <b>GND</b> (schwarz), dann <b>Plus</b> (rot), dann das <b>Signal</b>.</li>"
                 "<li>Mehrere Sensoren an 3V3/GND: auf dem Steckbrett über die Plus- und Minus-Schiene verteilen.</li>"
                 "<li>Alles noch einmal mit dem Aufdruck am Sensor und am Board vergleichen.</li>"
                 "<li>USB anstecken. Wird etwas warm: sofort abziehen (meist Plus und GND vertauscht).</li>"
                 "<li>Mit Scout nochmal scannen – die Sensoren tauchen mit Messwerten auf.</li></ol>")
        self._karten(h)
        h.append("<h2>Danach</h2><p>Belegung in Scout speichern – dann weißt du später noch, was wo hängt. ")
        nicht = sorted({e.sensor.name for e in p.einheiten if not e.sensor.floraspec})
        if nicht:
            h.append("Noch nicht von FloraSpec ausgelesen werden: " + _x(", ".join(nicht)) + ". ")
        h.append("</p>")
        return "".join(h)

    def _karten(self, h):
        p = self.plan
        # I²C-Busse
        for bi, (sda, scl) in enumerate(p.busse, start=1):
            auf_bus = [e for e in p.einheiten if e.bus == bi]
            if not auf_bus:
                continue
            h.append(f'<div class="karte"><h3>I²C-Bus {bi}: SDA = {_x(self.gpio(sda))}, SCL = {_x(self.gpio(scl))}</h3>')
            h.append(self.skizze(anleitung.verkabelung_svg(
                "I²C-Sensor", [("VIN / VCC", "3V3", "3V3"), ("GND", "GND", "GND"), ("SDA", "SDA", f"GPIO {sda}"),
                               ("SCL", "SCL", f"GPIO {scl}")],
                fuss="jeder weitere I²C-Sensor kommt parallel an dieselben vier Leitungen")))
            h.append("<p>An diesen Bus kommen:</p><ul>")
            for e in auf_bus:
                extra = "".join(f"<br><span class='klein'>{_x(x)}</span>" for x in e.hinweise)
                h.append(f"<li><b>{_x(e.sensor.name)} #{e.nr}</b> – Adresse 0x{e.adresse:02X}{extra}</li>")
            h.append("</ul><p class='klein'>Kabel kurz halten (unter 1 m). Die meisten Sensor-Platinen haben die nötigen "
                     "Pull-up-Widerstände schon drauf.</p>")
            for s in {e.sensor.kennung: e.sensor for e in auf_bus}.values():
                for x in s.hinweise:
                    h.append(f"<p class='klein'>{_x(s.name.split(' (')[0])}: {_x(x)}</p>")
            h.append("</div>")
        # Gruppen mit eigenem Pin
        gruppen = {}
        for e in p.einheiten:
            if e.bus is None:
                gruppen.setdefault(e.sensor.kennung, []).append(e)
        for k, liste in gruppen.items():
            s = liste[0].sensor
            h.append(f'<div class="karte"><h3>{_x(s.name)} – {len(liste)} Stück</h3>')
            direkt = [e for e in liste if e.gpios]
            ads = [e for e in liste if e.kanal]
            if s.art == "onewire":
                g = p.onewire_pin
                leit = [(a, r, f"GPIO {g}" if r == "SIGNAL" else r) for a, r in s.leitungen]
                h.append(self.skizze(anleitung.verkabelung_svg(s.name.split(" (")[0], leit, ("3V3", "SIGNAL", "4,7 kΩ"),
                                                               fuss=f"alle {len(liste)} Sensoren parallel an dieselben drei Leitungen")))
                h.append(f"<p>Alle {len(liste)} DS18B20 an <b>{_x(self.gpio(g))}</b>.</p>")
            elif direkt:
                g0 = direkt[0].gpios["SIGNAL"]
                signal = f"GPIO {g0}" if len(direkt) == 1 else "GPIO (Liste)"
                leit = [(a, r, signal if r == "SIGNAL" else r) for a, r in s.leitungen]
                wid = ("3V3", "SIGNAL", "10 kΩ*") if s.art == "dht" else None
                fuss = "* nur nötig beim nackten Sensor ohne Platine" if wid else ""
                h.append(self.skizze(anleitung.verkabelung_svg(s.name.split(" (")[0].split(" / ")[0], leit, wid, fuss)))
                h.append("<p>" + "<br>".join(f"#{e.nr} → <b>{_x(self.gpio(e.gpios['SIGNAL']))}</b>"
                                             + "".join(f" <span class='klein'>({_x(x)})</span>" for x in e.hinweise)
                                             for e in direkt) + "</p>")
            if ads:
                h.append("<p><b>Über ADS1115:</b><br>" + "<br>".join(f"#{e.nr} → AOUT an {_x(e.kanal)}" for e in ads)
                         + "<br><span class='klein'>VCC und GND der Sensoren wie gewohnt an 3V3/GND. "
                         + _x(" ".join(ADS1115.hinweise)) + "</span></p>")
            if s.widerstand:
                h.append(f"<p class='klein'><b>Widerstand:</b> {_x(s.widerstand)}</p>")
            for x in s.hinweise:
                h.append(f"<p class='klein'>• {_x(x)}</p>")
            h.append("</div>")


def svg_bild(svg, skala=2.0):
    r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    groesse = r.defaultSize()
    bild = QImage(QSize(int(groesse.width() * skala), int(groesse.height() * skala)), QImage.Format_ARGB32)
    bild.fill(Qt.white)
    maler = QPainter(bild)
    r.render(maler)
    maler.end()
    bild.setDevicePixelRatio(skala)
    return bild


class VerkabelungDialog(QDialog):
    def __init__(self, parent, erg, pins, board, wuensche):
        super().__init__(parent)
        self.erg, self.pins, self.board = erg, pins, board
        self.setWindowTitle("Verkabelungsanleitung – FloraSpec Scout")
        self.resize(1250, 860)
        l = QVBoxLayout(self)
        teil = QSplitter()
        l.addWidget(teil, 1)
        # links: Auswahl
        links = QWidget()
        ll = QVBoxLayout(links)
        kopf = QLabel("<b style='font-size:13pt; color:#173f26'>Was möchtest du anschließen?</b><br>"
                      "<span style='color:#666'>Anzahl einstellen – der Vorschlag rechts passt sich sofort an. "
                      "✓ = FloraSpec liest den Sensor schon aus.</span>")
        kopf.setWordWrap(True)
        ll.addWidget(kopf)
        flaeche = QScrollArea()
        flaeche.setWidgetResizable(True)
        flaeche.setFrameShape(QFrame.NoFrame)
        innen = QWidget()
        gitter = QGridLayout(innen)
        self.felder = {}
        zeile = 0
        for gruppe in GRUPPEN:
            t = QLabel(f"<b style='color:#2f9e4a'>{gruppe}</b>")
            gitter.addWidget(t, zeile, 0, 1, 2)
            zeile += 1
            for s in KATALOG:
                if s.gruppe != gruppe:
                    continue
                name = QLabel(("✓ " if s.floraspec else "   ") + s.name)
                name.setWordWrap(True)
                name.setToolTip("\n".join(s.hinweise) + ("" if s.floraspec else "\n(Wird von FloraSpec noch nicht "
                                                                                    "ausgelesen.)"))
                feld = QSpinBox()
                feld.setRange(0, 40)
                feld.setValue(int((wuensche or {}).get(s.kennung, 0)))
                feld.valueChanged.connect(self.aktualisieren)
                self.felder[s.kennung] = feld
                gitter.addWidget(name, zeile, 0)
                gitter.addWidget(feld, zeile, 1)
                zeile += 1
        gitter.setRowStretch(zeile, 1)
        gitter.setColumnStretch(0, 1)
        flaeche.setWidget(innen)
        ll.addWidget(flaeche, 1)
        null = QPushButton("Alles auf 0")
        null.clicked.connect(lambda: [f.setValue(0) for f in self.felder.values()])
        ll.addWidget(null, 0, Qt.AlignLeft)
        teil.addWidget(links)
        # rechts: Anleitung
        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        teil.addWidget(self.text)
        teil.setSizes([400, 850])
        k = QHBoxLayout()
        export = QPushButton("Als HTML speichern (zum Ausdrucken) …")
        export.clicked.connect(self.exportieren)
        ueber = QPushButton("Auswahl übernehmen")
        ueber.setObjectName("haupt")
        ueber.clicked.connect(self.accept)
        zu = QPushButton("Schließen")
        zu.clicked.connect(self.reject)
        k.addWidget(export)
        k.addStretch(1)
        k.addWidget(zu)
        k.addWidget(ueber)
        l.addLayout(k)
        self.aktualisieren()

    def wuensche(self):
        return {k: f.value() for k, f in self.felder.items() if f.value()}

    def aktualisieren(self):
        w = self.wuensche()
        plan = planen(self.erg, self.pins, w)
        bericht = Bericht(self.erg, self.board, plan)
        html = bericht.html(w)
        doc = self.text.document()
        for url, svg in bericht.skizzen:
            doc.addResource(QTextDocument.ImageResource, QUrl(url), svg_bild(svg))
        pos = self.text.verticalScrollBar().value()
        self.text.setHtml(html)
        self.text.verticalScrollBar().setValue(pos)

    def exportieren(self):
        pfad, _ = QFileDialog.getSaveFileName(self, "Verkabelungsanleitung speichern",
                                              str(Path.home() / "verkabelung.html"), "HTML (*.html)")
        if not pfad:
            return
        w = self.wuensche()
        plan = planen(self.erg, self.pins, w)
        inhalt = Bericht(self.erg, self.board, plan, inline=True).html(w)
        Path(pfad).write_text("<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'><title>Verkabelung – "
                              "FloraSpec Scout</title></head><body style='font-family:sans-serif;max-width:900px;"
                              f"margin:auto'>{inhalt}</body></html>", encoding="utf-8")
