"""Sensor-Katalog für die Verkabelungsanleitung.

Rollen der ESP-Seite in `leitungen`: 3V3, 5V, GND, SIGNAL (der zugewiesene GPIO), SDA, SCL.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Sensor:
    kennung: str
    name: str
    gruppe: str
    art: str                    # analog, dht, onewire, i2c, eingang, ausgang
    leitungen: tuple            # ((Beschriftung am Sensor, Rolle am ESP), …)
    strom_ma: float = 1.0       # typischer Strombedarf aus 3V3 (5V-Verbraucher: strom_5v_ma)
    strom_5v_ma: float = 0.0
    adressen: tuple = ()        # I²C-Adressen, die der Sensor annehmen kann
    widerstand: str = ""
    floraspec: bool = False     # wird von FloraSpec schon unterstützt
    hinweise: tuple = ()
    adress_hinweis: str = ""


KATALOG = [
    Sensor("boden", "Bodenfeuchte kapazitiv (v1.2 / v2.0)", "Boden", "analog",
           (("VCC", "3V3"), ("GND", "GND"), ("AOUT", "SIGNAL")), strom_ma=5, floraspec=True,
           hinweise=("An 3,3 V betreiben – dann bleibt das Signal sicher unter 3,3 V.",
                     "Nur bis zur Markierung in die Erde stecken, die Elektronik oben muss trocken bleiben.",
                     "Braucht einen analogen Pin (ADC1) – davon gibt es nur wenige.")),
    Sensor("ds18b20", "DS18B20 Temperatur (wasserdicht, Boden/Wasser)", "Boden", "onewire",
           (("rot / VDD", "3V3"), ("gelb / DATA", "SIGNAL"), ("schwarz / GND", "GND")), strom_ma=1.5,
           widerstand="4,7 kΩ zwischen DATA und 3V3 – einmal pro Leitung, nicht pro Sensor", floraspec=True,
           hinweise=("Alle DS18B20 kommen an denselben Pin – einfach parallel verbinden.",
                     "Bei manchen Kabeln ist DATA weiß oder blau statt gelb – Aufdruck/Beschreibung prüfen.")),
    Sensor("dht22", "DHT22 / AM2302 Temperatur & Luftfeuchte", "Klima", "dht",
           (("+ / VCC", "3V3"), ("OUT / DATA", "SIGNAL"), ("− / GND", "GND")), strom_ma=1.5,
           widerstand="10 kΩ zwischen DATA und 3V3 – bei DHT22 auf kleiner Platine (3 Pins) schon eingebaut",
           floraspec=True,
           hinweise=("Jeder DHT22 braucht einen eigenen Pin.",
                     "Der nackte Sensor hat 4 Beinchen: 1 = VCC, 2 = DATA, 3 = frei, 4 = GND (von vorne gesehen).")),
    Sensor("dht11", "DHT11 Temperatur & Luftfeuchte (ungenau)", "Klima", "dht",
           (("+ / VCC", "3V3"), ("OUT / DATA", "SIGNAL"), ("− / GND", "GND")), strom_ma=1.0,
           widerstand="10 kΩ zwischen DATA und 3V3 – bei Modulen schon eingebaut", floraspec=True,
           hinweise=("Nur 20–80 % Feuchte und ±2 °C – für Pflanzen lieber DHT22 oder SHT nehmen.",)),
    Sensor("sht3x", "SHT31 / SHT30 Temperatur & Luftfeuchte (genau)", "Klima", "i2c",
           (("VIN", "3V3"), ("GND", "GND"), ("SDA", "SDA"), ("SCL", "SCL")), strom_ma=1.0,
           adressen=(0x44, 0x45), floraspec=True,
           adress_hinweis="Zweiter SHT31: Pin ADDR (AD) an 3V3 → Adresse 0x45. Der erste bleibt offen/GND = 0x44.",
           hinweise=("Teilt sich SDA/SCL mit allen anderen I²C-Sensoren.",)),
    Sensor("sht4x", "SHT40 / SHT45 Temperatur & Luftfeuchte (sehr genau)", "Klima", "i2c",
           (("VIN", "3V3"), ("GND", "GND"), ("SDA", "SDA"), ("SCL", "SCL")), strom_ma=0.5,
           adressen=(0x44,), floraspec=True,
           adress_hinweis="SHT40 hat fest 0x44 – für einen zweiten am selben Bus gibt es Varianten mit 0x45 "
                          "(SHT40-BD1B) oder einen I²C-Multiplexer.",
           hinweise=("Teilt sich SDA/SCL mit allen anderen I²C-Sensoren.",)),
    Sensor("aht20", "AHT20 Temperatur & Luftfeuchte", "Klima", "i2c",
           (("VIN", "3V3"), ("GND", "GND"), ("SDA", "SDA"), ("SCL", "SCL")), strom_ma=1.0,
           adressen=(0x38,), floraspec=True,
           adress_hinweis="AHT20 hat fest 0x38 – nur einer pro Bus.",
           hinweise=("Gibt es oft als Kombi-Platine „AHT20 + BMP280“ – die belegt dann zwei Adressen.",)),
    Sensor("bme280", "BME280 / BMP280 Klima & Luftdruck", "Klima", "i2c",
           (("VIN", "3V3"), ("GND", "GND"), ("SDA", "SDA"), ("SCL", "SCL")), strom_ma=1.0,
           adressen=(0x76, 0x77), floraspec=True,
           adress_hinweis="SDO an GND = 0x76, SDO an 3V3 = 0x77 – so passen zwei an einen Bus.",
           hinweise=("Achtung: BMP280 misst keine Luftfeuchte, nur der BME280.",)),
    Sensor("bh1750", "BH1750 Helligkeit (Lux)", "Licht & Luft", "i2c",
           (("VCC", "3V3"), ("GND", "GND"), ("SDA", "SDA"), ("SCL", "SCL")), strom_ma=0.5,
           adressen=(0x23, 0x5C),
           adress_hinweis="ADDR an GND/offen = 0x23, ADDR an 3V3 = 0x5C.",
           hinweise=("Sensor nicht direkt unter die Pflanzenlampe hängen – misst bis ca. 65 000 Lux.",)),
    Sensor("scd40", "SCD40 / SCD41 CO₂", "Licht & Luft", "i2c",
           (("VDD", "3V3"), ("GND", "GND"), ("SDA", "SDA"), ("SCL", "SCL")), strom_ma=20,
           adressen=(0x62,),
           adress_hinweis="SCD40 hat fest 0x62 – nur einer pro Bus.",
           hinweise=("Braucht kurz bis zu 175 mA beim Messen – dicht am ESP anschließen, kurze Kabel.",)),
    Sensor("schwimmer", "Schwimmerschalter (Wasserstand)", "Wasser & Schalten", "eingang",
           (("Kabel 1", "SIGNAL"), ("Kabel 2", "GND")), strom_ma=0.1,
           hinweise=("Der interne Pull-up des ESP reicht: offen = HIGH, Wasser hebt den Schwimmer = LOW "
                     "(oder umgekehrt, je nach Einbau).",
                     "Egal, welches Kabel wohin – ein Schalter hat keine Polung.")),
    Sensor("relais", "Relais-Modul 1 Kanal (z. B. 12-V-Pumpe)", "Wasser & Schalten", "ausgang",
           (("VCC", "5V"), ("GND", "GND"), ("IN", "SIGNAL")), strom_ma=0.5, strom_5v_ma=75,
           hinweise=("Nur Module mit Optokoppler nehmen – der ESP-Pin schaltet nur die Steuerseite.",
                     "Viele Module schalten bei LOW ein und klicken beim Start des ESP kurz – Pumpe erst "
                     "anschließen, wenn das getestet ist.",
                     "Kein 230 V selbst verdrahten – dafür gibt es WLAN-Steckdosen, die FloraSpec steuern kann.")),
]

NACH_KENNUNG = {s.kennung: s for s in KATALOG}
GRUPPEN = ["Boden", "Klima", "Licht & Luft", "Wasser & Schalten"]

# Zubehör für die Planung
ADS1115 = Sensor("ads1115", "ADS1115 Analog-Wandler (4 Eingänge)", "Boden", "i2c",
                 (("VDD", "3V3"), ("GND", "GND"), ("SCL", "SCL"), ("SDA", "SDA")), strom_ma=0.2,
                 adressen=(0x48, 0x49, 0x4A, 0x4B),
                 adress_hinweis="ADDR an GND = 0x48, an VDD = 0x49, an SDA = 0x4A, an SCL = 0x4B.",
                 hinweise=("Die Bodenfeuchte-Sensoren kommen mit AOUT an A0–A3 des ADS1115 (VCC/GND wie gewohnt).",
                           "FloraSpec liest den ADS1115 noch nicht aus – kommt später."))
