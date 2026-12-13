"""„Basteln lernen“: Grundlagen für Einsteiger und Anschluss-Skizzen."""

STIL = """
<style>
 body { font-size: 11pt; line-height: 140%; }
 h1 { color: #173f26; font-size: 18pt; margin-bottom: 4px; }
 h2 { color: #2f9e4a; font-size: 13pt; margin-top: 16px; }
 .box { background: #eef8e6; border: 1px solid #8ee06a; padding: 8px; }
 .warn { background: #fff1e0; border: 1px solid #e0a040; padding: 8px; }
 .stop { background: #fde8e8; border: 1px solid #d05050; padding: 8px; }
 td, th { padding: 4px 8px; border-bottom: 1px solid #ddd; vertical-align: top; }
 th { background: #173f26; color: white; text-align: left; }
 code { background: #f0f0f0; }
</style>
"""

KAPITEL = [
    ("start", "Los geht's", """
<h1>Basteln lernen – keine Angst vor Kabeln</h1>
<p>Ein ESP32 ist ein kleiner Computer mit WLAN. An seine <b>GPIO-Pins</b> (die Beinchen an der Seite)
kannst du Sensoren anschließen: Bodenfeuchte, Temperatur, Luftfeuchte, Licht … FloraSpec liest sie dann aus.</p>
<p class="box"><b>So gehst du vor:</b><br>
1. ESP mit FloraSpec Scout scannen – Scout sagt dir, welche Pins frei sind.<br>
2. In den Kapiteln hier nachlesen, wie dein Sensor angeschlossen wird.<br>
3. USB abziehen, verkabeln, zweimal prüfen, USB wieder dran.<br>
4. Nochmal scannen – Scout findet den Sensor und zeigt seine Messwerte.<br>
5. Belegung speichern, damit du später weißt, was wo hängt.</p>
<p>Alles hier läuft mit <b>Kleinspannung</b> (5 V vom USB). Das ist ungefährlich für dich –
falsch angeschlossen kann aber ein Sensor oder der ESP kaputtgehen. Deshalb: in Ruhe arbeiten,
immer erst den Strom weg, dann stecken.</p>
<p class="stop"><b>Nie an 230 V basteln.</b> Lampen, Pumpen und Lüfter mit Netzstecker schaltest du mit
fertigen WLAN-Steckdosen – FloraSpec kann die direkt steuern.</p>
"""),
    ("strom", "3,3 V, 5 V und GND", """
<h1>3,3 V, 5 V und GND – was ist was?</h1>
<h2>GND – die Masse</h2>
<p><b>GND</b> (Ground, Masse) ist der Minuspol, der gemeinsame Bezugspunkt. <b>Jeder Sensor braucht eine
Verbindung zu GND des ESP</b> – ohne gemeinsames GND kann der ESP das Signal nicht verstehen. Alle GND-Pins
auf dem Board sind miteinander verbunden, du kannst jeden nehmen.</p>
<h2>3V3 – die Arbeitsspannung des ESP</h2>
<p>Der ESP32 arbeitet mit <b>3,3 Volt</b>. Der Pin <code>3V3</code> (oder <code>3.3V</code>) liefert diese
Spannung für Sensoren. Für fast alle Sensoren in FloraSpec ist das die richtige Wahl.</p>
<p class="stop"><b>Wichtig:</b> Die GPIO-Pins vertragen <b>höchstens 3,3 V</b>. Kommen 5 V auf einen GPIO,
kann der ESP sofort kaputtgehen. Ein Sensor, der mit 5 V versorgt wird, darf sein Signal also nur dann an den
ESP geben, wenn es sicher unter 3,3 V bleibt (sonst: Pegelwandler oder Spannungsteiler).</p>
<h2>5V / VIN / VBUS – die USB-Spannung</h2>
<p>Dieser Pin gibt die 5 V vom USB-Kabel weiter. Nur für Module, die wirklich 5 V brauchen (z. B. manche
Relais-Module). Den Pin nie mit 3V3 verbinden!</p>
<h2>Wie viel Strom geht?</h2>
<table>
<tr><th>Was</th><th>Grenze</th><th>Bedeutet</th></tr>
<tr><td>ein GPIO-Pin</td><td>max. 20 mA (absolut 40 mA)</td><td>reicht für Signale und eine kleine LED – nie
direkt Motoren, Pumpen, LED-Streifen</td></tr>
<tr><td>3V3-Pin gesamt</td><td>meist 500–700 mA, davon braucht der ESP selbst bis ~350 mA beim Funken</td>
<td>locker genug für 10–20 Sensoren</td></tr>
<tr><td>5V-Pin</td><td>so viel wie das USB-Netzteil liefert (meist 0,5–2 A)</td><td>für 5-V-Module</td></tr>
</table>
<p class="box"><b>Faustregel:</b> Sensoren an 3V3 + GND + einen GPIO. Alles, was sich bewegt, leuchtet
oder pumpt, braucht eine eigene Stromversorgung und wird nur geschaltet.</p>
"""),
    ("sensoren", "Sensoren anschließen", """
<h1>Welcher Sensor wie?</h1>
<table>
<tr><th>Sensor</th><th>Versorgung</th><th>Pins am ESP</th><th>Das musst du wissen</th></tr>
<tr><td><b>Kapazitive Bodenfeuchte</b><br>(v1.2 / v2.0)</td><td>3,3 V (geht oft auch 5 V)</td>
<td>AOUT → ein <b>analoger</b> Pin (ADC1)</td><td>Ein Sensor pro analogem Pin. An 3,3 V betreiben, dann bleibt
das Signal sicher unter 3,3 V. Elektronik oben nicht nass werden lassen (Nagellack/Schrumpfschlauch hilft).</td></tr>
<tr><td>Bodenfeuchte mit Metallgabel (resistiv)</td><td>–</td><td>–</td><td>Nicht empfohlen: rostet in
wenigen Wochen und gibt Metall in die Erde ab.</td></tr>
<tr><td><b>DHT22</b> (AM2302)</td><td>3,3–5 V</td><td>DATA → ein digitaler Pin</td><td>Ein Sensor pro Pin.
Braucht 10 kΩ von DATA nach 3,3 V – bei Modulen auf einer kleinen Platine ist der schon drauf. Höchstens alle
2 Sekunden messen. Kabel bis ca. 5 m.</td></tr>
<tr><td>DHT11</td><td>3,3–5 V</td><td>wie DHT22</td><td>Ungenau (±2 °C, nur 20–80 % Feuchte) – lieber DHT22
oder SHT nehmen.</td></tr>
<tr><td><b>DS18B20</b> (wasserdicht)</td><td>3,3 V</td><td>DATA → ein digitaler Pin, <b>alle</b> an
denselben</td><td>Ideal für Boden-, Wasser- oder Wurzeltemperatur. Einmal 4,7 kΩ von DATA nach 3,3 V pro
Leitung. Viele Sensoren parallel an einen Pin.</td></tr>
<tr><td><b>SHT31 / SHT40 / AHT20 / BME280</b></td><td>3,3 V</td><td>SDA + SCL (I²C)</td><td>Genaue Klima-Sensoren.
Teilen sich mit allen anderen I²C-Geräten zwei Leitungen. Kabel kurz halten (unter 1 m). Gleiche Sensoren
brauchen verschiedene Adressen (z. B. SHT31: 0x44 und 0x45 → zwei Stück pro Bus).</td></tr>
<tr><td>BH1750 (Licht)</td><td>3,3 V</td><td>SDA + SCL</td><td>Misst Helligkeit in Lux.</td></tr>
<tr><td>ADS1115</td><td>3,3 V</td><td>SDA + SCL</td><td>Macht aus zwei Pins vier analoge Eingänge – damit
gehen viel mehr Bodenfeuchte-Sensoren (bis zu vier ADS1115 = 16).</td></tr>
<tr><td>Relais-Modul</td><td>meist 5 V</td><td>IN → digitaler Pin</td><td>Nur Module mit Optokoppler nehmen.
Für 230 V lieber fertige WLAN-Steckdosen.</td></tr>
</table>
<h2>Kabelfarben (Empfehlung)</h2>
<p><b style="color:#c00">Rot</b> = Plus (3,3 V oder 5 V) · <b>Schwarz</b> = GND ·
<b style="color:#b80">Gelb</b>/<b style="color:#080">Grün</b>/<b style="color:#06c">Blau</b> = Signal.
Wenn du dich daran hältst, findest du Fehler viel schneller.</p>
"""),
    ("verkabeln", "Schritt für Schritt", """
<h1>Verkabeln – Schritt für Schritt</h1>
<ol>
<li><b>USB abziehen.</b> Nie unter Strom umstecken.</li>
<li>Pins am Board suchen: Der Aufdruck neben den Pins heißt z. B. <code>GPIO4</code>, <code>IO4</code>,
<code>G4</code> oder nur <code>4</code>. Bei manchen Boards (XIAO, D1 mini) stehen andere Namen wie
<code>D2</code> – dann hilft das Pinout-Bild vom Verkäufer/Hersteller.</li>
<li><b>Zuerst GND</b> verbinden (schwarz), dann Plus (rot, meist <code>3V3</code>), dann das Signal.</li>
<li>Alles noch einmal mit dem Sensor-Aufdruck vergleichen: Steht <code>VCC</code>, <code>+</code> oder
<code>VIN</code> wirklich an 3V3? <code>GND</code> oder <code>−</code> an GND?</li>
<li>USB anstecken. Wird etwas heiß oder riecht es: <b>sofort abziehen</b> – meist sind Plus und GND vertauscht.</li>
<li>Mit Scout nochmal scannen. Der Sensor taucht mit Messwerten auf.</li>
</ol>
<h2>Steckbrett, Dupont-Kabel, Löten</h2>
<p>Zum Ausprobieren ist ein <b>Steckbrett</b> (Breadboard) mit <b>Dupont-Kabeln</b> ideal – kein Löten nötig.
Es gibt sie als Stecker–Stecker, Stecker–Buchse und Buchse–Buchse; ein gemischtes Set ist praktisch.
Wenn alles läuft, kannst du es später fest löten oder mit Schraubklemmen-Adaptern verbinden.</p>
<h2>Kleine Einkaufsliste</h2>
<ul>
<li>Steckbrett + gemischte Dupont-Kabel</li>
<li>Widerstände 4,7 kΩ und 10 kΩ (für DS18B20 und nackte DHT22)</li>
<li>ein einfaches Multimeter (zum Nachmessen von Spannungen – hilft enorm)</li>
<li>optional: Lötkolben, Schrumpfschlauch, Schraubklemmen-Adapter für dein Board</li>
</ul>
"""),
    ("pins", "Pins verstehen", """
<h1>Pins verstehen</h1>
<h2>Digital und analog</h2>
<p><b>Digital</b> heißt: an oder aus (3,3 V oder 0 V) – oder ein Datenprotokoll wie beim DHT22.
<b>Analog</b> heißt: der ESP misst die Spannung zwischen 0 und 3,3 V – so arbeitet der kapazitive
Bodenfeuchtesensor. Nicht jeder Pin kann analog messen.</p>
<p class="warn"><b>ADC1 und ADC2:</b> Die analogen Pins sind in zwei Gruppen geteilt. <b>ADC2 funktioniert nicht
zuverlässig, solange WLAN an ist</b> – und FloraSpec braucht WLAN. Scout schlägt deshalb nur ADC1-Pins für
analoge Sensoren vor.</p>
<h2>Startpins (Strapping-Pins)</h2>
<p>Ein paar Pins liest der ESP beim Einschalten, um zu entscheiden, <i>wie</i> er startet. Hängt dort ein
Sensor, der den Pin in die falsche Richtung zieht, startet der ESP nicht oder bleibt im Flash-Modus.
Scout markiert diese Pins orange – nutzbar, aber erst nehmen, wenn nichts anderes mehr frei ist.</p>
<h2>Pull-up und Pull-down</h2>
<p>Ein <b>Pull-up</b> ist ein Widerstand (meist 4,7–10 kΩ), der eine Leitung sanft nach 3,3 V zieht, solange
niemand sie aktiv auf GND zieht. I²C, 1-Wire und DHT brauchen das. Scout nutzt das beim Scannen: Ein Pin, der
„nach 3,3 V zieht“, hat vermutlich etwas angeschlossen.</p>
<h2>Intern belegt</h2>
<p>Manche Pins sind innen mit dem Flash-Speicher oder dem PSRAM verbunden. Die sind manchmal trotzdem auf
der Stiftleiste herausgeführt – <b>nie benutzen</b>, sonst stürzt der ESP ab.</p>
<h2>Welche Pins sind überhaupt herausgeführt?</h2>
<p class="box">Das kann kein Programm messen – das steht nur auf dem Board selbst (Aufdruck neben den Pins)
oder im <b>Pinout</b> beim Verkäufer bzw. Hersteller. Scout kennt einige Boards; bei anderen hakst du in der
Pin-Tabelle an, welche Pins dein Board hat. Das wird mit der Belegung gespeichert.</p>
"""),
    ("fehler", "Typische Fehler", """
<h1>Fehler, die (fast) jeder einmal macht</h1>
<table>
<tr><th>Fehler</th><th>Folge</th><th>So vermeidest du ihn</th></tr>
<tr><td>5 V an einen GPIO</td><td>ESP kaputt</td><td>Sensor-Signale nur mit 3,3 V; bei 5-V-Modulen das Signal
vorher messen.</td></tr>
<tr><td>Plus und GND vertauscht</td><td>Sensor wird heiß, oft kaputt</td><td>Farben einhalten, vor dem
Einstecken nachsehen.</td></tr>
<tr><td>USB-Kabel ohne Datenleitungen</td><td>ESP wird nicht erkannt</td><td>Ein Kabel nehmen, mit dem schon
einmal Daten übertragen wurden. Viele billige Kabel laden nur.</td></tr>
<tr><td>Analoger Sensor an ADC2</td><td>Werte springen oder fehlen, sobald WLAN läuft</td><td>Nur ADC1-Pins
nehmen (Scout zeigt sie an).</td></tr>
<tr><td>Lange I²C-Kabel</td><td>Sensor verschwindet sporadisch</td><td>I²C unter 1 m halten; für lange Wege
DS18B20 oder DHT22 nehmen.</td></tr>
<tr><td>ESP32: GPIO 12 beim Start HIGH</td><td>ESP startet nicht</td><td>An GPIO 12 nichts mit Pull-up
anschließen.</td></tr>
<tr><td>Pumpe/Motor direkt am Pin</td><td>Pin oder ESP kaputt</td><td>Immer über Relais, MOSFET-Modul oder
WLAN-Steckdose.</td></tr>
</table>
"""),
    ("floraspec", "Mit FloraSpec nutzen", """
<h1>Mit FloraSpec nutzen</h1>
<p>Die FloraSpec-Kamera-Firmware sucht auf bestimmten Pins von selbst nach Sensoren (DHT22/DHT11, DS18B20,
SHT3x/SHT4x, AHT, BME280/BMP280 und analoger Bodenfeuchte). Steck den Sensor dort an, wo Scout ihn vorschlägt,
und FloraSpec findet ihn – keine Einstellungen nötig.</p>
<p>Wenn du dir unsicher bist: Belegung in Scout speichern und als Text exportieren. Damit kannst du jederzeit
nachsehen, was wo hängt – oder jemanden um Hilfe bitten.</p>
<p class="box">Selbst etwas bauen, Fragen stellen, Boards ergänzen: Das FloraSpec-Scout-Projekt liegt auf
GitHub unter <b>artetremo-cell/floraspec-scout</b>.</p>
"""),
]


def html(kennung):
    for k, _titel, inhalt in KAPITEL:
        if k == kennung:
            return STIL + inhalt
    return STIL + KAPITEL[0][2]


# ---------------------------------------------------------------- Anschluss-Skizzen

SKIZZEN = {
    "analog": ("Bodenfeuchte", [("VCC", "3V3", "#d03030"), ("GND", "GND", "#222222"),
                                            ("AOUT", "GPIO {g}", "#e0a000")], ""),
    "dht": ("DHT22", [("+ / VCC", "3V3", "#d03030"), ("OUT / DATA", "GPIO {g}", "#2f9e4a"),
                      ("− / GND", "GND", "#222222")], "nackter Sensor: 10 kΩ zwischen DATA und 3V3"),
    "onewire": ("DS18B20", [("rot", "3V3", "#d03030"), ("gelb (DATA)", "GPIO {g}", "#e0a000"),
                                              ("schwarz", "GND", "#222222")],
                "beliebig viele parallel · einmal 4,7 kΩ zwischen DATA und 3V3"),
    "i2c": ("I²C-Sensor", [("VIN / VCC", "3V3", "#d03030"), ("GND", "GND", "#222222"),
                                                    ("SDA", "GPIO {sda}", "#2060d0"), ("SCL", "GPIO {scl}", "#9040c0")],
            "z. B. SHT31, SHT40, BME280, BH1750 – weitere parallel an dieselben Leitungen"),
}


def skizze_svg(art, g=None, sda=None, scl=None):
    if art not in SKIZZEN:
        return None
    titel, leitungen, fuss = SKIZZEN[art]
    h = 70 + 46 * len(leitungen) + (30 if fuss else 0)
    z = [f'<svg xmlns="http://www.w3.org/2000/svg" width="520" height="{h}" viewBox="0 0 520 {h}" '
         'font-family="sans-serif" font-size="14">',
         '<rect width="520" height="100%" fill="#ffffff"/>',
         f'<rect x="20" y="40" width="130" height="{46 * len(leitungen) + 10}" rx="8" fill="#173f26"/>',
         '<text x="85" y="30" text-anchor="middle" font-weight="bold" fill="#173f26">ESP32</text>',
         f'<rect x="370" y="40" width="130" height="{46 * len(leitungen) + 10}" rx="8" fill="#2f9e4a"/>',
         f'<text x="435" y="30" text-anchor="middle" font-weight="bold" fill="#173f26">{titel[:28]}</text>']
    for i, (sensor_pin, esp_pin, farbe) in enumerate(leitungen):
        y = 70 + 46 * i
        esp_pin = esp_pin.format(g=g, sda=sda, scl=scl)
        z.append(f'<text x="140" y="{y + 5}" text-anchor="end" fill="white">{esp_pin}</text>')
        z.append(f'<text x="380" y="{y + 5}" fill="white">{sensor_pin}</text>')
        z.append(f'<line x1="150" y1="{y}" x2="370" y2="{y}" stroke="{farbe}" stroke-width="5" '
                 'stroke-linecap="round"/>')
    if fuss:
        z.append(f'<text x="260" y="{h - 12}" text-anchor="middle" fill="#555">{fuss}</text>')
    z.append("</svg>")
    return "\n".join(z)


ROLLEN_FARBE = {"3V3": "#d03030", "5V": "#e06010", "GND": "#222222", "SIGNAL": "#e0a000", "SDA": "#2060d0",
                "SCL": "#9040c0"}


def _x(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def verkabelung_svg(titel, leitungen, widerstand=None, fuss=""):
    """leitungen: [(Beschriftung am Sensor, Rolle, Text am ESP)]; widerstand: (Rolle oben, Rolle unten, Text)"""
    n = len(leitungen)
    h = 80 + 52 * n + (34 if fuss else 0)
    z = [f'<svg xmlns="http://www.w3.org/2000/svg" width="560" height="{h}" viewBox="0 0 560 {h}" '
         'font-family="sans-serif" font-size="14">',
         f'<rect width="560" height="{h}" fill="#ffffff"/>',
         f'<rect x="16" y="44" width="150" height="{52 * n + 12}" rx="8" fill="#173f26"/>',
         '<text x="91" y="32" text-anchor="middle" font-weight="bold" fill="#173f26">ESP32</text>',
         f'<rect x="394" y="44" width="150" height="{52 * n + 12}" rx="8" fill="#2f9e4a"/>',
         f'<text x="469" y="32" text-anchor="middle" font-weight="bold" fill="#173f26">{_x(titel[:30])}</text>']
    ys = {}
    for i, (sensor_pin, rolle, esp_text) in enumerate(leitungen):
        y = 76 + 52 * i
        ys[rolle] = y
        farbe = ROLLEN_FARBE.get(rolle, "#e0a000")
        z.append(f'<text x="156" y="{y + 5}" text-anchor="end" fill="white" font-weight="bold">{_x(esp_text)}</text>')
        z.append(f'<text x="404" y="{y + 5}" fill="white">{_x(sensor_pin)}</text>')
        z.append(f'<line x1="166" y1="{y}" x2="394" y2="{y}" stroke="{farbe}" stroke-width="6" stroke-linecap="round"/>')
    if widerstand and widerstand[0] in ys and widerstand[1] in ys:
        y1, y2 = sorted((ys[widerstand[0]], ys[widerstand[1]]))
        x = 330
        z.append(f'<circle cx="{x}" cy="{y1}" r="5" fill="#333"/><circle cx="{x}" cy="{y2}" r="5" fill="#333"/>')
        mitte = (y1 + y2) / 2
        z.append(f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{mitte - 18}" stroke="#333" stroke-width="3"/>')
        z.append(f'<line x1="{x}" y1="{mitte + 18}" x2="{x}" y2="{y2}" stroke="#333" stroke-width="3"/>')
        z.append(f'<rect x="{x - 9}" y="{mitte - 18}" width="18" height="36" fill="#f3e0b5" stroke="#333" stroke-width="2"/>')
        z.append(f'<text x="{x - 14}" y="{mitte + 5}" text-anchor="end" fill="#333" font-size="13">{_x(widerstand[2])}</text>')
    if fuss:
        z.append(f'<text x="280" y="{h - 14}" text-anchor="middle" fill="#555" font-size="13">{_x(fuss)}</text>')
    z.append("</svg>")
    return "\n".join(z)
