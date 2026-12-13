# Änderungen

## 0.1.0 – 2026-12-13

Erste Version.

- Scan-Firmware für ESP32, ESP32-S2, ESP32-S3, ESP32-C3, ESP32-C6: passive Pinprüfung, Kamera (bekannte
  Belegungen, Sensor-ID, Testbild), SD-Karte (SD_MMC/SPI, 7"-Display mit Expander-CS), CYD-Display-Kennung,
  I²C-Suche, 1-Wire (DS18B20 mit Messwert), DHT11/DHT22 (mit Messwert), analoge Signale.
- Fensterprogramm (Qt) für Linux und Windows: Firmware sichern → Scan → alte Firmware zurück,
  Übersicht, Pin-Tabelle mit „am Board herausgeführt“, Belegungsvorschlag mit Anschluss-Skizzen.
- Verkabelungsanleitung: Sensoren und Anzahl auswählen (Bodenfeuchte, DS18B20, DHT22/11, SHT3x/4x, AHT20,
  BME280, BH1750, SCD40, Schwimmerschalter, Relais) → Pinbelegung, Schritt-für-Schritt-Anleitung mit Skizzen
  und Widerständen, I²C-Adressen, Strombedarf, Zubehör; zu viele Bodensensoren → ADS1115-Vorschlag;
  HTML-Export zum Ausdrucken; Auswahl wird mit der Belegung gespeichert.
- Belegungen speichern, öffnen, importieren, als Text oder Datei exportieren.
- „Basteln lernen“: 3,3 V / 5 V / GND, Stromgrenzen, Sensoren, Startpins, typische Fehler.
- Leerer Kamera-Anschluss und leerer SD-Kartenleser (an den Pull-ups erkannt) werden als reserviert angezeigt.
- Getestet an ESP32 (DevKit) und zwei ESP32-S3-Kamera-Boards (mit/ohne Kamera, mit/ohne SD-Karte).
- Board-Datenbank mit 15 Boards; Hinweis, dass herausgeführte Pins am Board/beim Hersteller zu prüfen sind.
