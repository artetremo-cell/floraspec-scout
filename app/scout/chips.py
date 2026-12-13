"""Feste Eigenschaften der ESP32-Chipfamilien: welche GPIOs es gibt, welche analog können,
welche beim Start eine Rolle spielen (Strapping) und welche intern belegt sind.

Quellen: Espressif-Datenblätter und Technical Reference Manuals der jeweiligen Chips.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Chip:
    kennung: str            # esp32, esp32s3 …
    name: str
    gpios: tuple
    adc1: frozenset
    adc2: frozenset
    nur_eingang: frozenset = frozenset()
    flash: frozenset = frozenset()          # intern für den Flash-Speicher
    octal: frozenset = frozenset()          # nur bei Octal-PSRAM/-Flash belegt (S3)
    psram_pins: frozenset = frozenset()     # nur bei PSRAM belegt (ESP32 WROVER)
    usb: tuple = ()                         # D-, D+ des eingebauten USB
    uart: tuple = ()                        # TX, RX von UART0 (Programmieren/Ausgaben)
    strapping: dict = field(default_factory=dict)
    strapping_mild: frozenset = frozenset()   # Startpins, die in der Praxis kaum stören
    touch: frozenset = frozenset()
    dac: frozenset = frozenset()
    jtag: frozenset = frozenset()
    selten: frozenset = frozenset()          # gibt es am Chip, sind aber fast nie herausgeführt
    i2c_standard: tuple = ()
    kamera_moeglich: bool = False
    hinweise: tuple = ()


CHIPS = {
    "esp32": Chip(
        kennung="esp32", name="ESP32",
        gpios=tuple(list(range(0, 20)) + [21, 22, 23, 25, 26, 27] + list(range(32, 40))),
        adc1=frozenset(range(32, 40)),
        adc2=frozenset({0, 2, 4, 12, 13, 14, 15, 25, 26, 27}),
        nur_eingang=frozenset(range(34, 40)),
        flash=frozenset(range(6, 12)),
        psram_pins=frozenset({16, 17}),
        uart=(1, 3),
        strapping={
            0: "BOOT-Pin: Liegt er beim Einschalten auf GND, startet der ESP im Flash-Modus statt normal.",
            2: "Muss beim Einschalten LOW oder offen sein, sonst klappt das Flashen nicht.",
            5: "Beim Einschalten sollte er HIGH sein (Timing des Flash-Speichers).",
            12: "Wichtig: Beim Einschalten NICHT auf HIGH ziehen – sonst bekommt der Flash die falsche "
                "Spannung und der ESP startet nicht.",
            15: "Beim Einschalten LOW schaltet die Startmeldungen ab – sonst harmlos.",
        },
        strapping_mild=frozenset({15}),
        selten=frozenset({37, 38}),
        touch=frozenset({0, 2, 4, 12, 13, 14, 15, 27, 32, 33}),
        dac=frozenset({25, 26}),
        jtag=frozenset({12, 13, 14, 15}),
        i2c_standard=(21, 22),
        kamera_moeglich=True,
        hinweise=("GPIO 34–39 können nur lesen (Eingang) und haben keine internen Pull-up-Widerstände.",
                  "Die analogen Pins von ADC2 funktionieren nicht, solange WLAN an ist – für FloraSpec "
                  "also nur ADC1 (GPIO 32–39) für analoge Sensoren nehmen."),
    ),
    "esp32s2": Chip(
        kennung="esp32s2", name="ESP32-S2",
        gpios=tuple(list(range(0, 22)) + list(range(26, 47))),
        adc1=frozenset(range(1, 11)),
        adc2=frozenset(range(11, 21)),
        nur_eingang=frozenset({46}),
        flash=frozenset(range(27, 33)),
        psram_pins=frozenset({26}),
        usb=(19, 20),
        uart=(43, 44),
        strapping={
            0: "BOOT-Pin: Liegt er beim Einschalten auf GND, startet der ESP im Flash-Modus.",
            45: "Legt die Flash-Spannung fest – beim Einschalten nicht auf HIGH ziehen.",
            46: "Beim Einschalten nicht auf HIGH ziehen (nur Eingang).",
        },
        touch=frozenset(range(1, 15)),
        dac=frozenset({17, 18}),
        jtag=frozenset({39, 40, 41, 42}),
        i2c_standard=(8, 9),
        kamera_moeglich=True,
        hinweise=("ADC2 (GPIO 11–20) ist mit WLAN unzuverlässig – für FloraSpec ADC1 (GPIO 1–10) nehmen.",),
    ),
    "esp32s3": Chip(
        kennung="esp32s3", name="ESP32-S3",
        gpios=tuple(list(range(0, 22)) + list(range(26, 49))),
        adc1=frozenset(range(1, 11)),
        adc2=frozenset(range(11, 21)),
        flash=frozenset(range(26, 33)),
        octal=frozenset(range(33, 38)),
        usb=(19, 20),
        uart=(43, 44),
        strapping={
            0: "BOOT-Pin: Liegt er beim Einschalten auf GND, startet der ESP im Flash-Modus.",
            3: "Wählt beim Einschalten die JTAG-Quelle – meist egal, aber besser nicht fest verdrahten.",
            45: "Legt die Flash-Spannung fest – beim Einschalten nicht auf HIGH ziehen, sonst startet der ESP nicht.",
            46: "Beim Einschalten nicht auf HIGH ziehen.",
        },
        strapping_mild=frozenset({3}),
        touch=frozenset(range(1, 15)),
        jtag=frozenset({39, 40, 41, 42}),
        i2c_standard=(8, 9),
        kamera_moeglich=True,
        hinweise=("ADC2 (GPIO 11–20) ist mit WLAN unzuverlässig – für FloraSpec ADC1 (GPIO 1–10) nehmen.",
                  "Bei Modulen mit Octal-PSRAM (z. B. N8R8, N16R8) sind GPIO 33–37 intern belegt."),
    ),
    "esp32c3": Chip(
        kennung="esp32c3", name="ESP32-C3",
        gpios=tuple(range(0, 22)),
        adc1=frozenset(range(0, 5)),
        adc2=frozenset({5}),
        flash=frozenset(list(range(11, 18))),
        usb=(18, 19),
        uart=(21, 20),
        strapping={
            2: "Muss beim Einschalten HIGH oder offen sein.",
            8: "Muss beim Einschalten HIGH sein, sonst klappt das Flashen nicht (oft mit LED belegt).",
            9: "BOOT-Pin: Liegt er beim Einschalten auf GND, startet der ESP im Flash-Modus.",
        },
        jtag=frozenset({4, 5, 6, 7}),
        i2c_standard=(8, 9),
        hinweise=("Nur GPIO 0–4 können analog messen (ADC1). GPIO 5 (ADC2) ist mit WLAN nicht nutzbar.",
                  "Der ESP32-C3 hat keinen Kamera-Anschluss."),
    ),
    "esp32c6": Chip(
        kennung="esp32c6", name="ESP32-C6",
        gpios=tuple(range(0, 31)),
        adc1=frozenset(range(0, 7)),
        adc2=frozenset(),
        flash=frozenset(range(24, 31)),
        usb=(12, 13),
        uart=(16, 17),
        strapping={
            8: "Muss beim Einschalten HIGH sein, sonst klappt das Flashen nicht (oft mit LED belegt).",
            9: "BOOT-Pin: Liegt er beim Einschalten auf GND, startet der ESP im Flash-Modus.",
            15: "Wählt beim Einschalten die JTAG-Quelle – besser nicht fest verdrahten.",
        },
        strapping_mild=frozenset({15}),
        jtag=frozenset({4, 5, 6, 7}),
        i2c_standard=(6, 7),
        hinweise=("Nur GPIO 0–6 können analog messen.", "Der ESP32-C6 hat keinen Kamera-Anschluss."),
    ),
}

GRUND_TEXT = {
    "flash": "intern für den Flash-Speicher – nie anschließen",
    "psram": "intern für den PSRAM – nie anschließen",
    "octal": "intern für Octal-PSRAM/-Flash – nie anschließen",
    "vdd_spi": "versorgt den Flash-Speicher – nicht anschließen",
    "usb": "eingebautes USB (D−/D+) – nur nutzbar, wenn das Board über einen USB-Seriell-Chip programmiert wird",
    "uart": "Programmier-/Ausgabe-Schnittstelle (TX/RX) – lieber frei lassen",
}


def chip_aus_text(text):
    """'ESP32-S3' / 'ESP32-D0WD-V3' / 'esp32s3' → Kennung."""
    t = (text or "").lower().replace("-", "").replace(" ", "")
    for k in ("esp32s3", "esp32s2", "esp32c3", "esp32c6"):
        if t.startswith(k):
            return k
    if t.startswith("esp32"):
        return "esp32"
    return ""
