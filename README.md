# FloraSpec Scout

**The pin scanner for ESP32 boards.** Scout checks your board and tells you what you can connect where –
so you can fit it with sensors and use it with [FloraSpec](https://github.com/artetremo-cell/floraspec).

<p align="center"><a href="README.de.md">🇩🇪 Deutsch</a> · <a href="https://github.com/artetremo-cell/floraspec-scout/releases">⬇ Download</a> · <a href="https://github.com/artetremo-cell/floraspec-scout/issues">🐞 Report a problem</a> · <a href="https://discord.gg/wp8vjTJ9bn">💬 Discord</a></p>

The app itself is currently in German.

## What Scout does

1. Backs up the firmware currently on your ESP (optional).
2. Briefly flashes a test firmware.
3. The test firmware measures every pin and looks for:
   - **Camera** (OV2640, OV3660, OV5640 … on the known camera boards) – including the pins that are only used once the camera runs
   - **SD card** (SD_MMC and SPI, including 7" displays with the card CS on an IO expander)
   - **Display and touch** (CYD display, OLEDs, touch controllers such as GT911, FT6x36, CST816)
   - **Sensors** already attached: DHT11/DHT22, DS18B20 (1-Wire), I²C sensors (SHT3x/SHT4x, AHT20, BME280, BH1750, SCD40, ADS1115 …) and analog sensors such as capacitive soil moisture
4. Restores your old firmware.
5. Shows an overview: which pins are free, which only with care, how many sensors of each kind still fit – plus a ready-made pin plan with wiring sketches.

A **wiring guide** lets you pick which sensors you want and how many; Scout assigns pins and shows step by step
with sketches what goes where – including resistors, I²C addresses and power budget (exportable as HTML).

Pin plans can be **saved** (with board, notes and exposed pins), reopened later, exported as text or shared as a file.

A beginner's guide (**„Basteln lernen“**) covers 3.3 V vs. 5 V and GND, current limits, common sensors,
strapping pins and typical mistakes.

## Supported chips

ESP32 · ESP32-S2 · ESP32-S3 · ESP32-C3 · ESP32-C6

> **No program can measure which pins your board exposes.** Check the board itself (labels next to the pins)
> or the *pinout* from the seller or manufacturer. Scout knows a number of common boards; for others you tick
> the exposed pins in the pin table – this is saved with the pin plan.

## Download

See [Releases](https://github.com/artetremo-cell/floraspec-scout/releases):

- **Windows:** unzip `FloraSpec-Scout-…-windows-….zip`, run `FloraSpec-Scout.exe`. CH340 boards may need the *CH341SER* driver from WCH.
- **Linux:** unpack `FloraSpec-Scout-…-linux-….tar.gz`, run `./FloraSpec-Scout`; `./einrichten-linux.sh` adds a menu entry. For USB access: `sudo usermod -aG dialout $USER`, then log in again.

From source:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd app && ../.venv/bin/python -m scout
```

## Before scanning

Disconnect relays, pumps and lamps – pins are switched briefly during the scan. Sensors may stay connected.
Firmware backups contain the full flash including stored Wi-Fi passwords – don't share them.

## Community

Questions, ideas, new boards: [issues](https://github.com/artetremo-cell/floraspec-scout/issues) or our **[Discord server](https://discord.gg/wp8vjTJ9bn)** (English and German).

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md). Ships the standalone esptool from Espressif (GPL-2.0, separate program in `werkzeug/`, source: github.com/espressif/esptool),
Qt for Python (LGPL-3.0) and pyserial (BSD-3).
