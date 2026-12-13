"""Bekannte I²C-Adressen und was dort typischerweise sitzt.

Eine Adresse ist kein Fingerabdruck – mehrere Bausteine teilen sich Adressen. Scout nennt deshalb
die wahrscheinlichsten Kandidaten, zuerst die, die für Pflanzen/FloraSpec relevant sind.
"""

# art: klima, boden, licht, co2, display, touch, expander, adc, multiplexer, uhr, kamera, sonstiges
GERAETE = {
    0x10: [("VEML7700 Lichtsensor", "licht")],
    0x14: [("GT911 Touch-Controller (alternative Adresse)", "touch")],
    0x15: [("CST816 Touch-Controller", "touch")],
    0x18: [("MCP9808 Temperatursensor", "klima"), ("LIS3DH Beschleunigung", "sonstiges")],
    0x20: [("Chirp! Bodenfeuchte (I²C)", "boden"), ("PCF8574/MCP23017 IO-Expander", "expander")],
    0x21: [("PCF8574/MCP23017 IO-Expander", "expander")],
    0x22: [("PCF8574/MCP23017 IO-Expander", "expander")],
    0x23: [("BH1750 Lichtsensor", "licht"), ("PCF8574 IO-Expander", "expander")],
    0x24: [("IO-Expander des 7\"-Displays (Waveshare) / CH422G", "expander"), ("PCF8574", "expander")],
    0x25: [("PCF8574/MCP23017 IO-Expander", "expander")],
    0x26: [("PCF8574/MCP23017 IO-Expander", "expander")],
    0x27: [("PCF8574 (z. B. LCD-Adapter)", "expander")],
    0x29: [("TSL2591 Lichtsensor", "licht"), ("VL53L0X Abstand", "sonstiges"), ("TCS34725 Farbe", "licht")],
    0x30: [("Kamerasensor OV2640/OV3660 (SCCB)", "kamera")],
    0x36: [("Adafruit STEMMA Bodenfeuchte", "boden"), ("MAX17048 Akku-Anzeige", "sonstiges")],
    0x37: [("Adafruit STEMMA Bodenfeuchte", "boden")],
    0x38: [("AHT10/AHT20 Temperatur & Luftfeuchte", "klima"), ("FT6x36 Touch-Controller", "touch")],
    0x39: [("TSL2561 Lichtsensor", "licht"), ("APDS-9960", "licht"), ("AS7341 Spektralsensor", "licht")],
    0x3C: [("OLED-Display SSD1306/SH1106", "display"), ("Kamerasensor OV5640 (SCCB)", "kamera")],
    0x3D: [("OLED-Display SSD1306/SH1106", "display")],
    0x40: [("SHT20/HTU21D/Si7021 Temperatur & Luftfeuchte", "klima"), ("INA219 Strommessung", "sonstiges"),
           ("HDC1080", "klima")],
    0x41: [("INA219 Strommessung", "sonstiges")],
    0x44: [("SHT3x/SHT4x Temperatur & Luftfeuchte", "klima")],
    0x45: [("SHT3x/SHT4x (zweite Adresse)", "klima")],
    0x46: [("SHT4x (Variante)", "klima")],
    0x48: [("ADS1115/ADS1015 Analog-Wandler (für Bodenfeuchte)", "adc"), ("PCF8591", "adc"),
           ("TMP102", "klima")],
    0x49: [("ADS1115/ADS1015 Analog-Wandler", "adc")],
    0x4A: [("ADS1115/ADS1015 Analog-Wandler", "adc")],
    0x4B: [("ADS1115/ADS1015 Analog-Wandler", "adc")],
    0x50: [("EEPROM (AT24C…)", "sonstiges")],
    0x51: [("RTC PCF8563 (Uhr)", "uhr")],
    0x53: [("ADXL345 Beschleunigung", "sonstiges")],
    0x57: [("EEPROM / MAX30102", "sonstiges")],
    0x58: [("SGP30 Luftqualität", "co2")],
    0x59: [("SGP40/SGP41 Luftqualität", "co2")],
    0x5A: [("CCS811 Luftqualität", "co2"), ("MLX90614 Infrarot-Thermometer", "klima")],
    0x5B: [("CCS811 Luftqualität", "co2")],
    0x5C: [("AM2320 Temperatur & Luftfeuchte", "klima"), ("BH1750 (zweite Adresse)", "licht")],
    0x5D: [("GT911 Touch-Controller", "touch")],
    0x60: [("SI1145 UV/Licht", "licht"), ("MCP4725", "sonstiges")],
    0x61: [("SCD30 CO₂-Sensor", "co2")],
    0x62: [("SCD40/SCD41 CO₂-Sensor", "co2")],
    0x68: [("DS3231/DS1307 Echtzeituhr", "uhr"), ("MPU6050", "sonstiges")],
    0x69: [("MPU6050 (zweite Adresse)", "sonstiges")],
    0x70: [("TCA9548A I²C-Multiplexer", "multiplexer"), ("HT16K33", "display")],
    0x71: [("TCA9548A I²C-Multiplexer", "multiplexer")],
    0x72: [("TCA9548A I²C-Multiplexer", "multiplexer")],
    0x73: [("TCA9548A I²C-Multiplexer", "multiplexer")],
    0x74: [("TCA9548A I²C-Multiplexer", "multiplexer")],
    0x75: [("TCA9548A I²C-Multiplexer", "multiplexer")],
    0x76: [("BME280/BMP280/BME680 Klima & Luftdruck", "klima"), ("TCA9548A", "multiplexer")],
    0x77: [("BME280/BMP280/BME680 Klima & Luftdruck", "klima"), ("TCA9548A", "multiplexer")],
}

ART_TEXT = {
    "klima": "Klima", "boden": "Boden", "licht": "Licht", "co2": "Luftqualität", "display": "Display",
    "touch": "Touch", "expander": "IO-Expander", "adc": "Analog-Wandler", "multiplexer": "Multiplexer",
    "uhr": "Uhr", "kamera": "Kamera", "sonstiges": "Sonstiges",
}


def deuten(adresse):
    """→ (Hauptname, art, alle Kandidaten als Text)"""
    liste = GERAETE.get(adresse)
    if not liste:
        return ("Unbekanntes I²C-Gerät", "sonstiges", "")
    return (liste[0][0], liste[0][1], " · ".join(n for n, _ in liste))


# I²C-Sensoren, die FloraSpec kennt, mit den möglichen Adressen → wie viele gleiche an einen Bus passen
I2C_SENSOREN = [
    ("SHT3x / SHT4x (Temperatur, Luftfeuchte)", (0x44, 0x45)),
    ("AHT20 (Temperatur, Luftfeuchte)", (0x38,)),
    ("BME280 / BMP280 (Klima, Luftdruck)", (0x76, 0x77)),
    ("BH1750 (Licht)", (0x23, 0x5C)),
    ("SCD40/41 (CO₂)", (0x62,)),
    ("ADS1115 (4 analoge Eingänge, z. B. Bodenfeuchte)", (0x48, 0x49, 0x4A, 0x4B)),
]
