# FloraSpec Scout

**Der Pin-Scanner für ESP32-Boards.** Scout prüft dein Board und sagt dir, was du wo anschließen kannst –
damit du es mit Sensoren bestücken und in [FloraSpec](https://github.com/artetremo-cell/floraspec) einbinden kannst.

<p align="center"><a href="README.md">🇬🇧 English</a> · <a href="https://github.com/artetremo-cell/floraspec-scout/releases">⬇ Download</a> · <a href="https://github.com/artetremo-cell/floraspec-scout/issues">🐞 Problem melden</a> · <a href="https://discord.gg/wp8vjTJ9bn">💬 Discord</a></p>

## Was Scout macht

1. Er sichert die Firmware, die gerade auf deinem ESP ist (auf Wunsch).
2. Er spielt kurz eine Prüf-Firmware auf.
3. Die Prüf-Firmware misst alle Pins und sucht:
   - **Kamera** (OV2640, OV3660, OV5640 … auf den bekannten Kamera-Boards) – inklusive der Pins, die erst belegt sind, wenn die Kamera läuft
   - **SD-Karte** (SD_MMC und SPI, auch beim 7"-Display mit Karten-CS am IO-Expander)
   - **Display und Touch** (CYD-Display, OLEDs, Touch-Controller wie GT911, FT6x36, CST816)
   - **Sensoren**, die schon dranhängen: DHT11/DHT22, DS18B20 (1-Wire), I²C-Sensoren (SHT3x/SHT4x, AHT20, BME280, BH1750, SCD40, ADS1115 …) und analoge Sensoren wie kapazitive Bodenfeuchte
4. Er spielt deine alte Firmware wieder auf.
5. Du bekommst eine Übersicht: welche Pins frei sind, welche nur mit Vorsicht, wie viele Sensoren jeder Art noch passen – und einen fertigen Belegungsvorschlag mit Anschluss-Skizzen.

Mit der **Verkabelungsanleitung** wählst du aus, welche Sensoren du anschließen willst und wie viele (Bodenfeuchte,
DHT22, DS18B20, SHT31/SHT40, BME280, BH1750, SCD40, Schwimmerschalter, Relais …). Scout verteilt sie auf passende Pins
und zeigt Schritt für Schritt mit Skizzen, was wohin kommt – inklusive Widerständen, I²C-Adressen und Strombedarf.
Als HTML zum Ausdrucken speicherbar.

Belegungen lassen sich **speichern** (mit Board, Notizen und herausgeführten Pins) und später wieder öffnen,
als Text exportieren oder als Datei weitergeben.

Dazu gehört **„Basteln lernen“**: eine Einsteiger-Anleitung zu 3,3 V, 5 V und GND, Stromgrenzen,
den gängigen Sensoren, Startpins und typischen Fehlern.

## Unterstützte Chips

ESP32 · ESP32-S2 · ESP32-S3 · ESP32-C3 · ESP32-C6

Bekannte Boards (Scout erkennt einige davon selbst an Kamera, Display oder Touch): ESP32 DevKitC/DevKit V1,
ESP32-CAM (AI-Thinker), Cheap Yellow Display (ESP32-2432S028), ESP32-S3 DevKitC-1, ESP32-S3 WROOM CAM
(FloraSpec-Kamera), XIAO ESP32S3/C3/C6, ESP32-C3 SuperMini, ESP32-C6 DevKitC-1, LOLIN S2 mini,
7"-Displays (Waveshare-Bauart, Sunton 8048S070).

> **Welche Pins dein Board herausführt, kann kein Programm messen.** Das steht auf dem Board selbst
> (Aufdruck neben den Pins) oder im *Pinout* beim Verkäufer bzw. Hersteller. Scout kennt die Boards oben;
> bei allen anderen hakst du in der Pin-Tabelle an, welche Pins dein Board hat – das wird mitgespeichert.

## Herunterladen und starten

Unter [Releases](https://github.com/artetremo-cell/floraspec-scout/releases) liegen fertige Pakete:

- **Windows:** `FloraSpec-Scout-…-windows-….zip` entpacken, `FloraSpec-Scout.exe` starten.
  Boards mit CH340-Chip brauchen evtl. den Treiber *CH341SER* vom Hersteller WCH.
- **Linux:** `FloraSpec-Scout-…-linux-….tar.gz` entpacken, `./FloraSpec-Scout` starten.
  `./einrichten-linux.sh` legt einen Startmenü-Eintrag an. Für USB-Zugriff einmalig
  `sudo usermod -aG dialout $USER` und neu anmelden.

### Aus dem Quellcode

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd app && ../.venv/bin/python -m scout
```

`python -m scout --beispiel` zeigt einen Beispiel-Scan ohne angeschlossenes Board.

## Vor dem Scan

- **Relais, Pumpen und Lampen abklemmen** – beim Prüfen werden Pins kurz geschaltet.
- Sensoren dürfen dranbleiben, dann findet Scout sie mit.
- Eine SD-Karte einstecken, wenn du wissen willst, ob der Kartenleser funktioniert (ohne Karte ist er nicht erkennbar).

Die Firmware-Sicherungen landen im Datenordner (Linux `~/.local/share/FloraSpec Scout`,
Windows `%APPDATA%\FloraSpec Scout`). Sie enthalten den kompletten Flash – auch gespeicherte WLAN-Passwörter.
Nicht weitergeben.

## Was Scout nicht kann

- Herausgeführte Pins erkennen (siehe oben).
- Displays erkennen, die nichts zurückmelden (viele SPI- und alle RGB-Displays) – dafür gibt es die Board-Auswahl.
- Einen leeren Kartenleser erkennen.
- Sensoren erkennen, die nur analog oder nur als Schalter arbeiten und keine feste Spannung liefern.

## Projekt

- Scan-Firmware: `firmware/ScoutFirmware` (Arduino, Core esp32 4.x), bauen mit `firmware/bauen.sh`
- Programm: `app/scout` (Python, Qt/PySide6, esptool)
- Technische Details und Protokoll: [docs/TECHNIK.md](docs/TECHNIK.md)

Fragen, Boards ergänzen, Fehler melden: gern über die [Issues](https://github.com/artetremo-cell/floraspec-scout/issues) oder auf unserem **[Discord-Server](https://discord.gg/wp8vjTJ9bn)** (Deutsch und Englisch).

## Lizenz

[PolyForm Noncommercial 1.0.0](LICENSE.md) – frei für private und nicht-kommerzielle Nutzung.
Enthält das eigenständige esptool von Espressif (GPL-2.0, eigenes Programm im Ordner `werkzeug`, Quellcode: github.com/espressif/esptool), Qt for Python (LGPL-3.0) und pyserial (BSD-3).
