# FloraSpec Scout – Technik

## Ablauf eines Scans

1. `esptool flash-id` → Chip, MAC, Flash-Größe, Merkmale (Octal-PSRAM/-Flash beim S3).
2. Optional: kompletter Flash wird gelesen (`read-flash`), beim eingebauten USB (303a:1001) ohne Stub in 1-MB-Blöcken.
3. Das Image `app/scout/firmware/scout-<chip>.bin` wird an 0x0 geschrieben (`write-flash`, danach Hard-Reset).
4. Die App öffnet den Anschluss mit 115200 Baud (DTR/RTS aus) und schickt `SCAN` bzw. `SCAN opi=1`.
5. Die Firmware antwortet zeilenweise, jede Zeile beginnt mit `@@S ` und enthält ein JSON-Objekt.
6. Optional: die Sicherung wird an 0x0 zurückgeschrieben. Schlägt der Scan fehl, wird trotzdem zurückgespielt.

## Protokoll (Firmware → App)

| `t` | Inhalt |
|---|---|
| `hallo` | `fw`, `ziel` – jede Sekunde, bis ein `SCAN` kommt (max. 25 s, danach Scan mit vorsichtigen Annahmen) |
| `chip` | `modell`, `rev`, `kerne`, `flash`, `psram`, `mac`, `kanal` (`usb`/`uart`), `octal`, `kamera_moeglich` |
| `log` | Fortschrittstext |
| `pin` | `pin`, `ausgang`, `pu`/`pd` (Pegel mit internem Pull-up/-down), `frei`, `wechsel`; bei ADC-Pins `adc` (Einheit), `mv_pu`/`mv_pd`/`mv`; oder `ausgelassen` (`flash`, `psram`, `octal`, `vdd_spi`, `usb`, `uart`) |
| `kamera` | `gefunden`, `belegung`, `sensor`, `pid`, `bild`, `pins` – oder `probiert` |
| `i2c` | `sda`, `scl`, `quelle` (`standard`/`pullup`), `adressen` |
| `sd` | `gefunden`, `art`, `pins`, `karte`, `mb` |
| `display` | `gefunden`, `belegung`, `id_d3`, `id_04`, `pins` |
| `onewire` | `pin`, `extern_pullup`, `geraete` (`id`, `familie`, `temp`) |
| `dht` | `pin`, `typ`, `feuchte`, `temp`, `extern_pullup` |
| `fertig` | `dauer_ms` |

## Reihenfolge und Schonung der Pins

1. **Passiv:** jeder freie Pin wird mit internem Pull-up und Pull-down gelesen (ADC-Pins zusätzlich gemessen).
   Pins für Flash/PSRAM, die gerade benutzte Verbindung (USB-D−/D+ bzw. UART0) und beim S3 mit Octal-PSRAM
   GPIO 33–37 werden nie angefasst.
2. **Kamera:** bekannte Belegungen werden mit `esp_camera_init` probiert, der Sensor über seine ID benannt,
   ein Testbild aufgenommen.
3. **I²C:** zuerst übliche Standard-Paare, dann alle Paare aus Pins mit externem Pull-up (max. 14 Pins).
4. **SD-Karte:** SD_MMC 1-Bit und SPI auf bekannten Belegungen; beim 7"-Display (IO-Expander 0x24 an 8/9)
   wird der Karten-CS über den Expander gesetzt.
5. **Display:** CYD – ILI9341/ST7789-Kennung per Software-SPI gelesen.
6. **1-Wire:** Reset-Puls + ROM-Suche auf allen noch freien Ausgangs-Pins, DS18B20 wird einmal gemessen.
7. **DHT:** Startsignal (20 ms LOW) auf allen noch freien Ausgangs-Pins, DHT11/DHT22 werden am Datenformat
   unterschieden.

Aktiv getrieben werden nur die bekannten Kamera-, SD- und Display-Belegungen; I²C, 1-Wire und DHT ziehen
Leitungen ausschließlich per Open-Drain nach GND.

## Auswertung in der App

- `chips.py` – feste Chipdaten (ADC1/ADC2, Startpins, nur-Eingang, Flash-/USB-/UART-Pins).
- `boards.py` – Boards mit herausgeführten Pins, Bauteilen auf dem Board und Erkennungsmerkmalen.
- `i2c_geraete.py` – I²C-Adressen → wahrscheinliche Bauteile.
- `auswertung.py` – Pin-Klassen (`tabu`, `belegt`, `bus`, `sensor`, `vorsicht`, `frei`, `nicht_da`, `unklar`),
  Kapazität und Belegungsvorschlag (I²C-Bus → 1-Wire → analoge Sensoren auf ADC1 → DHT auf den Rest).

## Neue Boards / Kameras ergänzen

- Kamera-Belegung: `firmware/ScoutFirmware/kameras.h`, danach `firmware/bauen.sh`.
- Board: Eintrag in `app/scout/boards.py` (`header` = herausgeführte GPIOs, `kamera` = Name der Belegung).

## Bauen

- Firmware: `firmware/bauen.sh` (arduino-cli, Core esp32:esp32 4.x) → `app/scout/firmware/scout-*.bin`
- Programm: `python packaging/bauen.py` (PyInstaller, Ordner-Variante) – lädt das eigenständige esptool
  von Espressif in `werkzeug/`. Releases baut GitHub Actions für Linux und Windows beim Tag `v*`.
