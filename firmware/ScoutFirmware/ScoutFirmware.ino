// FloraSpec Scout – Scan-Firmware
// Prüft die Pins eines ESP32 (ESP32, S2, S3, C3, C6) und sucht Kamera, SD-Karte, Display/Touch
// und Sensoren (I²C, 1-Wire, DHT, analog). Das Ergebnis geht zeilenweise als JSON über die serielle
// Schnittstelle an die FloraSpec-Scout-App (Zeilen beginnen mit "@@S ").
//
// Grundregel: Pins werden nur gelesen oder kurz nach Masse gezogen (offener Kollektor, wie bei
// I²C/1-Wire/DHT üblich). Kein Pin wird aktiv auf 3,3 V getrieben – bis auf die Takt-/Datenleitungen
// bei den Kamera-, SD- und Display-Proben auf bekannten Board-Belegungen.
//
// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <SD.h>
#include "driver/gpio.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_chip_info.h"
#include "esp_flash.h"
#include "esp_adc/adc_oneshot.h"
#include "rom/ets_sys.h"
#include "esp_timer.h"
#include "kameras.h"

#if SOC_SDMMC_HOST_SUPPORTED
#include <SD_MMC.h>
#endif
#if __has_include("esp_camera.h") && (CONFIG_IDF_TARGET_ESP32 || CONFIG_IDF_TARGET_ESP32S2 || CONFIG_IDF_TARGET_ESP32S3)
#include "esp_camera.h"
#define MIT_KAMERA 1
#else
#define MIT_KAMERA 0
#endif

#define SCOUT_VERSION "0.1.0"

#if CONFIG_IDF_TARGET_ESP32
#define ZIEL "esp32"
#elif CONFIG_IDF_TARGET_ESP32S2
#define ZIEL "esp32s2"
#elif CONFIG_IDF_TARGET_ESP32S3
#define ZIEL "esp32s3"
#elif CONFIG_IDF_TARGET_ESP32C3
#define ZIEL "esp32c3"
#elif CONFIG_IDF_TARGET_ESP32C6
#define ZIEL "esp32c6"
#else
#error "Dieser Chip wird von FloraSpec Scout noch nicht unterstützt."
#endif

// ---------------------------------------------------------------- Ausgabe

static Stream *kanal = nullptr;      // Kanal, über den der Scan-Befehl kam (nullptr = alle)

static void ausgeben(const String &zeile) {
#if ARDUINO_USB_CDC_ON_BOOT
  if (!kanal || kanal == &Serial) { Serial.print(zeile); Serial.print('\n'); Serial.flush(); }
  if (!kanal || kanal == &Serial0) { Serial0.print(zeile); Serial0.print('\n'); Serial0.flush(); }
#else
  Serial.print(zeile); Serial.print('\n'); Serial.flush();
#endif
}

static String esc(const char *s) {
  String o;
  for (; *s; s++) {
    if (*s == '"' || *s == '\\') { o += '\\'; o += *s; }
    else if ((uint8_t)*s < 0x20) o += ' ';
    else o += *s;
  }
  return o;
}

static void melden(const String &json) { ausgeben("@@S " + json); }
static void log_(const char *text) { melden(String("{\"t\":\"log\",\"text\":\"") + esc(text) + "\"}"); }

// ---------------------------------------------------------------- Pin-Grundlagen

static const int MAX_PIN = 49;
enum Rolle : uint8_t { FREI = 0, AUSGELASSEN, KAMERA, SD_KARTE, DISPLAY_, I2C, EINDRAHT, DHT };
static Rolle rolle[MAX_PIN];
static const char *grund[MAX_PIN];
static bool hochgezogen[MAX_PIN];    // Pin bleibt trotz internem Pull-down oben -> externer Pull-up
static bool kanalUsb = false;        // Befehl kam über das eingebaute USB (nicht über USB-Seriell-Wandler)
static bool octal = false;           // ESP32-S3 mit Octal-PSRAM/-Flash (GPIO 33–37 belegt)

static bool gueltig(int p) { return p >= 0 && p < MAX_PIN && GPIO_IS_VALID_GPIO(p); }
static bool ausgang(int p) { return gueltig(p) && GPIO_IS_VALID_OUTPUT_GPIO(p); }
static bool nutzbar(int p) { return gueltig(p) && rolle[p] == FREI; }

static void auslassen(int p, const char *g) {
  if (gueltig(p) && rolle[p] == FREI) { rolle[p] = AUSGELASSEN; grund[p] = g; }
}

static void tabuSetzen() {
  for (int p = 0; p < MAX_PIN; p++) { rolle[p] = FREI; grund[p] = ""; hochgezogen[p] = false; }
#if CONFIG_IDF_TARGET_ESP32
  for (int p = 6; p <= 11; p++) auslassen(p, "flash");
  // PSRAM (WROVER) bzw. interner Flash (PICO-D4) liegen auf 16/17
  if (psramFound() || strstr(ESP.getChipModel(), "PICO")) {
    auslassen(16, "psram"); auslassen(17, "psram");
  }
  auslassen(1, "uart"); auslassen(3, "uart");
#elif CONFIG_IDF_TARGET_ESP32S2
  for (int p = 26; p <= 32; p++) auslassen(p, p == 26 ? "psram" : "flash");
  if (kanalUsb || !kanal) { auslassen(19, "usb"); auslassen(20, "usb"); }
  if (!kanalUsb || !kanal) { auslassen(43, "uart"); auslassen(44, "uart"); }
#elif CONFIG_IDF_TARGET_ESP32S3
  for (int p = 26; p <= 32; p++) auslassen(p, "flash");
  if (octal || psramFound()) for (int p = 33; p <= 37; p++) auslassen(p, "octal");
  if (kanalUsb || !kanal) { auslassen(19, "usb"); auslassen(20, "usb"); }
  if (!kanalUsb || !kanal) { auslassen(43, "uart"); auslassen(44, "uart"); }
#elif CONFIG_IDF_TARGET_ESP32C3
  for (int p = 12; p <= 17; p++) auslassen(p, "flash");
  auslassen(11, "vdd_spi");   // versorgt den Flash, außer per eFuse umgestellt
  if (kanalUsb || !kanal) { auslassen(18, "usb"); auslassen(19, "usb"); }
  if (!kanalUsb || !kanal) { auslassen(20, "uart"); auslassen(21, "uart"); }
#elif CONFIG_IDF_TARGET_ESP32C6
  for (int p = 24; p <= 30; p++) auslassen(p, "flash");
  if (kanalUsb || !kanal) { auslassen(12, "usb"); auslassen(13, "usb"); }
  if (!kanalUsb || !kanal) { auslassen(16, "uart"); auslassen(17, "uart"); }
#endif
}

static bool adcKanal(int p, int &einheit, int &kanalNr) {
  adc_unit_t u; adc_channel_t c;
  if (adc_oneshot_io_to_channel(p, &u, &c) != ESP_OK) return false;
  einheit = (int)u + 1; kanalNr = (int)c;
  return true;
}

static void pinRuhe(int p) { gpio_reset_pin((gpio_num_t)p); gpio_set_direction((gpio_num_t)p, GPIO_MODE_INPUT); }

// ---------------------------------------------------------------- 1. Passive Pinprüfung

static int mittelMv(int p) {
  long s = 0;
  for (int i = 0; i < 8; i++) s += analogReadMilliVolts(p);
  return s / 8;
}

static void pinsPruefen() {
  log_("Pins werden passiv gemessen …");
  for (int p = 0; p < MAX_PIN; p++) {
    if (!gueltig(p)) continue;
    if (rolle[p] != FREI) {
      melden(String("{\"t\":\"pin\",\"pin\":") + p + ",\"ausgelassen\":\"" + grund[p] + "\"}");
      continue;
    }
    gpio_num_t g = (gpio_num_t)p;
    bool zieh = ausgang(p);   // nur-Eingang-Pins (ESP32: 34–39) haben keine internen Pulls
    int pu = -1, pd = -1, puWechsel = 0;
    gpio_reset_pin(g);
    gpio_set_direction(g, GPIO_MODE_INPUT);
    if (zieh) {
      gpio_set_pull_mode(g, GPIO_PULLUP_ONLY); delay(3);
      pu = gpio_get_level(g);
      for (int i = 0; i < 20; i++) { if (gpio_get_level(g) != pu) puWechsel++; delayMicroseconds(150); }
      gpio_set_pull_mode(g, GPIO_PULLDOWN_ONLY); delay(3);
      pd = gpio_get_level(g);
      for (int i = 0; i < 20; i++) { if (gpio_get_level(g) != pd) puWechsel++; delayMicroseconds(150); }
      gpio_set_pull_mode(g, GPIO_FLOATING); delay(2);
    }
    int frei = gpio_get_level(g);
    int einheit = 0, knr = -1, mvPu = -1, mvPd = -1, mv = -1;
    bool adc = adcKanal(p, einheit, knr);
    if (adc) {
      if (zieh) {
        gpio_set_pull_mode(g, GPIO_PULLUP_ONLY); delay(3); mvPu = mittelMv(p);
        gpio_set_pull_mode(g, GPIO_PULLDOWN_ONLY); delay(3); mvPd = mittelMv(p);
        gpio_set_pull_mode(g, GPIO_FLOATING);
      }
      delay(3); mv = mittelMv(p);
    }
    pinRuhe(p);
    hochgezogen[p] = zieh && pu == 1 && pd == 1 && puWechsel == 0;
    String j = String("{\"t\":\"pin\",\"pin\":") + p + ",\"ausgang\":" + (zieh ? "true" : "false") +
               ",\"pu\":" + pu + ",\"pd\":" + pd + ",\"frei\":" + frei + ",\"wechsel\":" + puWechsel;
    if (adc) j += String(",\"adc\":") + einheit + ",\"adc_kanal\":" + knr + ",\"mv_pu\":" + mvPu + ",\"mv_pd\":" + mvPd + ",\"mv\":" + mv;
    j += "}";
    melden(j);
  }
}

// ---------------------------------------------------------------- 2. Kamera

#if MIT_KAMERA
static bool belegungMoeglich(const KameraBelegung &k) {
  const int pins[] = {k.pwdn, k.reset, k.xclk, k.sda, k.scl, k.d7, k.d6, k.d5, k.d4, k.d3, k.d2, k.d1, k.d0, k.vsync, k.href, k.pclk};
  for (int p : pins) if (p >= 0 && !nutzbar(p)) return false;
  for (int p : {k.pwdn, k.reset, k.xclk, k.sda, k.scl}) if (p >= 0 && !ausgang(p)) return false;
  return true;
}

static String pinsJson(const KameraBelegung &k) {
  String j = "{";
  j += String("\"pwdn\":") + k.pwdn + ",\"reset\":" + k.reset + ",\"xclk\":" + k.xclk + ",\"sda\":" + k.sda +
       ",\"scl\":" + k.scl + ",\"d7\":" + k.d7 + ",\"d6\":" + k.d6 + ",\"d5\":" + k.d5 + ",\"d4\":" + k.d4 +
       ",\"d3\":" + k.d3 + ",\"d2\":" + k.d2 + ",\"d1\":" + k.d1 + ",\"d0\":" + k.d0 + ",\"vsync\":" + k.vsync +
       ",\"href\":" + k.href + ",\"pclk\":" + k.pclk + ",\"led\":" + k.led + "}";
  return j;
}

static void kameraSuchen() {
  log_("Kamera wird gesucht …");
  String probiert;
  for (const KameraBelegung &k : KAMERAS) {
    if (!belegungMoeglich(k)) continue;
    if (probiert.length()) probiert += ",";
    probiert += String("\"") + k.name + "\"";
    camera_config_t c = {};
    c.pin_pwdn = k.pwdn; c.pin_reset = k.reset; c.pin_xclk = k.xclk;
    c.pin_sccb_sda = k.sda; c.pin_sccb_scl = k.scl;
    c.pin_d7 = k.d7; c.pin_d6 = k.d6; c.pin_d5 = k.d5; c.pin_d4 = k.d4;
    c.pin_d3 = k.d3; c.pin_d2 = k.d2; c.pin_d1 = k.d1; c.pin_d0 = k.d0;
    c.pin_vsync = k.vsync; c.pin_href = k.href; c.pin_pclk = k.pclk;
    c.xclk_freq_hz = 20000000;
    c.ledc_timer = LEDC_TIMER_0; c.ledc_channel = LEDC_CHANNEL_0;
    c.pixel_format = PIXFORMAT_JPEG; c.frame_size = FRAMESIZE_QVGA; c.jpeg_quality = 12;
    c.fb_count = 1; c.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
    c.fb_location = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
    esp_err_t e = esp_camera_init(&c);
    if (e == ESP_OK) {
      sensor_t *s = esp_camera_sensor_get();
      String sensor = "unbekannt";
      int pid = 0;
      if (s) {
        pid = s->id.PID;
        camera_sensor_info_t *info = esp_camera_sensor_get_info(&s->id);
        if (info && info->name) sensor = info->name;
      }
      bool bild = false; size_t bytes = 0;
      for (int i = 0; i < 3 && !bild; i++) {
        camera_fb_t *fb = esp_camera_fb_get();
        if (fb) { bild = fb->len > 100; bytes = fb->len; esp_camera_fb_return(fb); }
      }
      esp_camera_deinit();
      const int pins[] = {k.pwdn, k.reset, k.xclk, k.sda, k.scl, k.d7, k.d6, k.d5, k.d4, k.d3, k.d2, k.d1, k.d0, k.vsync, k.href, k.pclk};
      for (int p : pins) if (gueltig(p)) { rolle[p] = KAMERA; pinRuhe(p); }
      char pidText[12]; snprintf(pidText, sizeof pidText, "0x%04x", pid);
      melden(String("{\"t\":\"kamera\",\"gefunden\":true,\"belegung\":\"") + k.name + "\",\"sensor\":\"" + esc(sensor.c_str()) +
             "\",\"pid\":\"" + pidText + "\",\"bild\":" + (bild ? "true" : "false") + ",\"bild_bytes\":" + (int)bytes +
             ",\"pins\":" + pinsJson(k) + "}");
      return;
    }
    esp_camera_deinit();
    const int pins[] = {k.pwdn, k.reset, k.xclk, k.sda, k.scl, k.d7, k.d6, k.d5, k.d4, k.d3, k.d2, k.d1, k.d0, k.vsync, k.href, k.pclk};
    for (int p : pins) if (gueltig(p) && rolle[p] == FREI) pinRuhe(p);
    delay(20);
  }
  melden(String("{\"t\":\"kamera\",\"gefunden\":false,\"probiert\":[") + probiert + "]}");
}
#else
static void kameraSuchen() { melden("{\"t\":\"kamera\",\"gefunden\":false,\"moeglich\":false}"); }
#endif

// ---------------------------------------------------------------- 3. I²C

static I2cBus busse[8];
static int busAnzahl = 0;

static int i2cScan(int sda, int scl, uint8_t *gefunden, int max) {
  if (!Wire.begin(sda, scl, 100000)) { Wire.end(); return -1; }
  Wire.setTimeOut(15);
  int n = 0, alle = 0;
  for (int a = 0x08; a <= 0x77; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) { alle++; if (n < max) gefunden[n++] = a; }
  }
  Wire.end();
  pinRuhe(sda); pinRuhe(scl);
  if (alle > 40) return -2;   // Leitung hängt/kein echter Bus
  return n;
}

static bool busBekannt(int sda, int scl) {
  for (int i = 0; i < busAnzahl; i++)
    if ((busse[i].sda == sda && busse[i].scl == scl) || (busse[i].sda == scl && busse[i].scl == sda)) return true;
  return false;
}

static void i2cProbe(int sda, int scl, const char *quelle) {
  if (busAnzahl >= 8 || sda == scl || !nutzbar(sda) || !nutzbar(scl) || !ausgang(sda) || !ausgang(scl)) return;
  if (busBekannt(sda, scl)) return;
  uint8_t adr[24];
  int n = i2cScan(sda, scl, adr, 24);
  if (n <= 0) return;
  I2cBus &b = busse[busAnzahl++];
  b.sda = sda; b.scl = scl; b.n = n; memcpy(b.adr, adr, n);
  rolle[sda] = I2C; rolle[scl] = I2C; grund[sda] = "sda"; grund[scl] = "scl";
  String j = String("{\"t\":\"i2c\",\"sda\":") + sda + ",\"scl\":" + scl + ",\"quelle\":\"" + quelle + "\",\"adressen\":[";
  for (int i = 0; i < n; i++) { if (i) j += ","; j += adr[i]; }
  melden(j + "]}");
}

static void i2cSuchen() {
  log_("I2C-Geräte werden gesucht …");
  // Erst übliche Standard-Paare (mit internem Pull-up), dann alle Paare aus Pins mit externem Pull-up.
#if CONFIG_IDF_TARGET_ESP32
  const int std[][2] = {{21, 22}, {33, 32}, {27, 22}, {4, 15}, {13, 14}, {26, 27}};
#elif CONFIG_IDF_TARGET_ESP32S2
  const int std[][2] = {{8, 9}, {33, 35}, {1, 2}};
#elif CONFIG_IDF_TARGET_ESP32S3
  const int std[][2] = {{8, 9}, {19, 20}, {17, 18}, {1, 2}, {4, 5}, {41, 42}, {21, 47}, {38, 39}};
#elif CONFIG_IDF_TARGET_ESP32C3
  const int std[][2] = {{8, 9}, {4, 5}, {5, 6}, {0, 1}};
#elif CONFIG_IDF_TARGET_ESP32C6
  const int std[][2] = {{6, 7}, {23, 22}, {4, 5}, {0, 1}};
#endif
  for (auto &pp : std) i2cProbe(pp[0], pp[1], "standard");
  int kandidaten[24]; int k = 0;
  for (int p = 0; p < MAX_PIN && k < 24; p++) if (hochgezogen[p] && nutzbar(p) && ausgang(p)) kandidaten[k++] = p;
  if (k > 14) k = 14;   // Laufzeit begrenzen
  for (int i = 0; i < k; i++)
    for (int j = 0; j < k; j++)
      if (i != j) i2cProbe(kandidaten[i], kandidaten[j], "pullup");
}

static bool hatAdresse(const I2cBus &b, uint8_t a) {
  for (int i = 0; i < b.n; i++) if (b.adr[i] == a) return true;
  return false;
}

// ---------------------------------------------------------------- 4. SD-Karte

static const char *kartenTyp(uint8_t t) {
  switch (t) { case CARD_MMC: return "MMC"; case CARD_SD: return "SD"; case CARD_SDHC: return "SDHC/SDXC"; default: return "?"; }
}

static void sdGefunden(const char *art, const char *pins, uint8_t typ, uint64_t bytes, std::initializer_list<int> belegt) {
  for (int p : belegt) if (gueltig(p)) { rolle[p] = SD_KARTE; pinRuhe(p); }
  melden(String("{\"t\":\"sd\",\"gefunden\":true,\"art\":\"") + art + "\",\"pins\":" + pins + ",\"karte\":\"" +
         kartenTyp(typ) + "\",\"mb\":" + (uint32_t)(bytes >> 20) + "}");
}

static SPIClass sdSpi(
#if CONFIG_IDF_TARGET_ESP32
  VSPI
#else
  FSPI
#endif
);

static bool sdSpiProbe(int sck, int miso, int mosi, int cs, const char *name) {
  for (int p : {sck, miso, mosi, cs}) if (!nutzbar(p)) return false;
  for (int p : {sck, mosi, cs}) if (!ausgang(p)) return false;
  sdSpi.begin(sck, miso, mosi, cs);
  bool ok = SD.begin(cs, sdSpi, 4000000, "/sd", 2);
  if (ok && SD.cardType() != CARD_NONE) {
    char pins[96]; snprintf(pins, sizeof pins, "{\"sck\":%d,\"miso\":%d,\"mosi\":%d,\"cs\":%d}", sck, miso, mosi, cs);
    uint8_t t = SD.cardType(); uint64_t b = SD.cardSize();
    SD.end(); sdSpi.end();
    sdGefunden(name, pins, t, b, {sck, miso, mosi, cs});
    return true;
  }
  SD.end(); sdSpi.end();
  for (int p : {sck, miso, mosi, cs}) pinRuhe(p);
  return false;
}

#if SOC_SDMMC_HOST_SUPPORTED
static bool sdMmcProbe(int clk, int cmd, int d0, const char *name) {
  for (int p : {clk, cmd, d0}) if (!nutzbar(p) || !ausgang(p)) return false;
#if !CONFIG_IDF_TARGET_ESP32
  SD_MMC.setPins(clk, cmd, d0);
#endif
  bool ok = SD_MMC.begin("/sdcard", true /* 1-Bit */, false, 20000, 2);
  if (ok && SD_MMC.cardType() != CARD_NONE) {
    char pins[80]; snprintf(pins, sizeof pins, "{\"clk\":%d,\"cmd\":%d,\"d0\":%d}", clk, cmd, d0);
    uint8_t t = SD_MMC.cardType(); uint64_t b = SD_MMC.cardSize();
    SD_MMC.end();
    sdGefunden(name, pins, t, b, {clk, cmd, d0});
    return true;
  }
  SD_MMC.end();
  for (int p : {clk, cmd, d0}) pinRuhe(p);
  return false;
}
#endif

// 7"-Board (Waveshare ESP32-S3-Touch-LCD-7 & Nachbauten): CS der Karte hängt am IO-Expander 0x24
static bool sdExpanderProbe() {
#if CONFIG_IDF_TARGET_ESP32S3
  for (int i = 0; i < busAnzahl; i++) {
    I2cBus &b = busse[i];
    if (!(b.sda == 8 && b.scl == 9 && hatAdresse(b, 0x24))) continue;
    for (int p : {11, 12, 13}) if (!nutzbar(p)) return false;
    Wire.begin(8, 9, 100000);
    Wire.beginTransmission(0x24); Wire.write(0x02); Wire.write(0xFF); Wire.endTransmission();
    Wire.beginTransmission(0x24); Wire.write(0x03); Wire.write(0xFF); Wire.endTransmission();   // CS ab
    sdSpi.begin(12, 13, 11, -1);
    sdSpi.beginTransaction(SPISettings(400000, MSBFIRST, SPI_MODE0));
    for (int n = 0; n < 20; n++) sdSpi.transfer(0xFF);
    sdSpi.endTransaction();
    Wire.beginTransmission(0x24); Wire.write(0x03); Wire.write(0xEF); Wire.endTransmission();   // CS (Bit 4) an
    delay(2);
    bool ok = nutzbar(6) && SD.begin(6 /* Platzhalter-CS */, sdSpi, 4000000, "/sd", 2) && SD.cardType() != CARD_NONE;
    uint8_t t = ok ? SD.cardType() : 0; uint64_t bytes = ok ? SD.cardSize() : 0;
    SD.end(); sdSpi.end();
    Wire.beginTransmission(0x24); Wire.write(0x03); Wire.write(0xFF); Wire.endTransmission();
    Wire.end();
    pinRuhe(11); pinRuhe(12); pinRuhe(13); pinRuhe(6);
    if (ok) { sdGefunden("SPI (CS am IO-Expander)", "{\"sck\":12,\"miso\":13,\"mosi\":11,\"cs\":\"expander\"}", t, bytes, {11, 12, 13}); return true; }
  }
#endif
  return false;
}

static void sdSuchen() {
  log_("SD-Karte wird gesucht …");
  bool ok = false;
#if CONFIG_IDF_TARGET_ESP32
  ok = ok || sdMmcProbe(14, 15, 2, "SD_MMC 1-Bit");            // ESP32-CAM & Co.
  ok = ok || sdSpiProbe(18, 19, 23, 5, "SPI (VSPI)");          // CYD, SD-Module an VSPI
  ok = ok || sdSpiProbe(14, 12, 13, 15, "SPI (HSPI)");
  ok = ok || sdSpiProbe(18, 19, 23, 4, "SPI (VSPI, CS 4)");
  ok = ok || sdSpiProbe(18, 19, 23, 13, "SPI (VSPI, CS 13)");
#elif CONFIG_IDF_TARGET_ESP32S2
  ok = ok || sdSpiProbe(36, 37, 35, 34, "SPI");
  ok = ok || sdSpiProbe(12, 13, 11, 10, "SPI");
#elif CONFIG_IDF_TARGET_ESP32S3
  ok = ok || sdMmcProbe(39, 38, 40, "SD_MMC 1-Bit");           // S3-CAM-Boards (FloraSpec-Kamera)
  ok = ok || sdSpiProbe(7, 8, 9, 21, "SPI");                   // XIAO ESP32S3 Sense
  ok = ok || sdSpiProbe(12, 13, 11, 10, "SPI");                // Standard-FSPI, Sunton 7"
  ok = ok || sdExpanderProbe();                                // Waveshare 7"
  ok = ok || sdSpiProbe(36, 37, 35, 34, "SPI");
#elif CONFIG_IDF_TARGET_ESP32C3
  ok = ok || sdSpiProbe(4, 5, 6, 7, "SPI");
  ok = ok || sdSpiProbe(8, 9, 10, 20, "SPI");
#elif CONFIG_IDF_TARGET_ESP32C6
  ok = ok || sdSpiProbe(21, 20, 19, 18, "SPI");
  ok = ok || sdSpiProbe(6, 2, 7, 4, "SPI");
#endif
  if (!ok) melden("{\"t\":\"sd\",\"gefunden\":false}");
}

// ---------------------------------------------------------------- 5. SPI-Display-Kennung (CYD)

static uint32_t spiDisplayLesen(int sck, int mosi, int miso, int cs, int dc, uint8_t befehl, int dummy, int bytes) {
  pinMode(cs, OUTPUT); pinMode(dc, OUTPUT); pinMode(sck, OUTPUT); pinMode(mosi, OUTPUT); pinMode(miso, INPUT);
  digitalWrite(cs, HIGH); digitalWrite(sck, LOW); delayMicroseconds(5);
  digitalWrite(cs, LOW); digitalWrite(dc, LOW);
  for (int i = 7; i >= 0; i--) {
    digitalWrite(mosi, (befehl >> i) & 1); delayMicroseconds(2);
    digitalWrite(sck, HIGH); delayMicroseconds(2); digitalWrite(sck, LOW);
  }
  digitalWrite(dc, HIGH);
  for (int i = 0; i < dummy; i++) { digitalWrite(sck, HIGH); delayMicroseconds(2); digitalWrite(sck, LOW); delayMicroseconds(2); }
  uint32_t v = 0;
  for (int i = 0; i < bytes * 8; i++) {
    digitalWrite(sck, HIGH); delayMicroseconds(2);
    v = (v << 1) | digitalRead(miso);
    digitalWrite(sck, LOW); delayMicroseconds(2);
  }
  digitalWrite(cs, HIGH);
  return v;
}

static void displaySuchen() {
  log_("Display wird gesucht …");
#if CONFIG_IDF_TARGET_ESP32
  // Cheap Yellow Display (ESP32-2432S028): ILI9341/ST7789 an HSPI 14/13/12, CS 15, DC 2
  const int sck = 14, mosi = 13, miso = 12, cs = 15, dc = 2;
  bool frei = true;
  for (int p : {sck, mosi, miso, cs, dc}) if (!nutzbar(p)) frei = false;
  if (frei) {
    uint32_t d3 = spiDisplayLesen(sck, mosi, miso, cs, dc, 0xD3, 0, 4);   // ILI9341: xx 00 93 41
    uint32_t d4 = spiDisplayLesen(sck, mosi, miso, cs, dc, 0x04, 1, 3);   // RDDID (ST7789 u. a.)
    for (int p : {sck, mosi, miso, cs, dc}) pinRuhe(p);
    bool echt = (d4 != 0 && d4 != 0xFFFFFF) || ((d3 & 0xFFFF) != 0 && (d3 & 0xFFFF) != 0xFFFF);
    if (echt) {
      for (int p : {sck, mosi, miso, cs, dc}) rolle[p] = DISPLAY_;
      char t[200];
      snprintf(t, sizeof t, "{\"t\":\"display\",\"gefunden\":true,\"art\":\"spi\",\"belegung\":\"CYD\",\"id_d3\":\"%08lx\",\"id_04\":\"%06lx\","
               "\"pins\":{\"sck\":14,\"mosi\":13,\"miso\":12,\"cs\":15,\"dc\":2,\"licht\":21}}", (unsigned long)d3, (unsigned long)d4);
      melden(t);
      return;
    }
  }
#endif
  melden("{\"t\":\"display\",\"gefunden\":false,\"hinweis\":\"spi_ohne_kennung\"}");
}

// ---------------------------------------------------------------- 6. 1-Wire (DS18B20 & Co.)

static gpio_num_t owPin;
static portMUX_TYPE zeitMux = portMUX_INITIALIZER_UNLOCKED;

static void odStart(int p) {
  gpio_config_t c = {};
  c.pin_bit_mask = 1ULL << p; c.mode = GPIO_MODE_INPUT_OUTPUT_OD; c.pull_up_en = GPIO_PULLUP_ENABLE;
  gpio_config(&c);
  gpio_set_level((gpio_num_t)p, 1);
}

static bool owReset() {
  gpio_set_level(owPin, 0); ets_delay_us(480);
  portENTER_CRITICAL(&zeitMux);
  gpio_set_level(owPin, 1); ets_delay_us(70);
  bool da = gpio_get_level(owPin) == 0;
  portEXIT_CRITICAL(&zeitMux);
  ets_delay_us(410);
  return da && gpio_get_level(owPin) == 1;   // Leitung muss danach wieder frei sein
}

static void owBitSchreiben(int b) {
  portENTER_CRITICAL(&zeitMux);
  gpio_set_level(owPin, 0);
  ets_delay_us(b ? 6 : 60);
  gpio_set_level(owPin, 1);
  portEXIT_CRITICAL(&zeitMux);
  ets_delay_us(b ? 64 : 10);
}

static int owBitLesen() {
  portENTER_CRITICAL(&zeitMux);
  gpio_set_level(owPin, 0); ets_delay_us(3);
  gpio_set_level(owPin, 1); ets_delay_us(10);
  int b = gpio_get_level(owPin);
  portEXIT_CRITICAL(&zeitMux);
  ets_delay_us(53);
  return b;
}

static void owByte(uint8_t v) { for (int i = 0; i < 8; i++) owBitSchreiben((v >> i) & 1); }

static uint8_t owCrc(const uint8_t *d, int n) {
  uint8_t crc = 0;
  for (int i = 0; i < n; i++) {
    uint8_t b = d[i];
    for (int j = 0; j < 8; j++) { uint8_t mix = (crc ^ b) & 1; crc >>= 1; if (mix) crc ^= 0x8C; b >>= 1; }
  }
  return crc;
}

// Standard-Suchalgorithmus (Maxim AN187), liefert bis zu max ROM-Codes
static int owSuchen(uint8_t roms[][8], int max) {
  int anzahl = 0, letzteAbweichung = -1;
  uint8_t rom[8] = {0};
  bool fertig = false;
  while (!fertig && anzahl < max) {
    if (!owReset()) break;
    owByte(0xF0);
    int abweichung = -1;
    for (int bit = 0; bit < 64; bit++) {
      int a = owBitLesen(), b = owBitLesen();
      int richtung;
      if (a && b) return anzahl;   // niemand antwortet
      if (a != b) richtung = a;
      else {
        if (bit < letzteAbweichung) richtung = (rom[bit / 8] >> (bit % 8)) & 1;
        else richtung = (bit == letzteAbweichung);
        if (!richtung) abweichung = bit;
      }
      if (richtung) rom[bit / 8] |= 1 << (bit % 8); else rom[bit / 8] &= ~(1 << (bit % 8));
      owBitSchreiben(richtung);
    }
    if (owCrc(rom, 7) != rom[7]) break;
    memcpy(roms[anzahl++], rom, 8);
    letzteAbweichung = abweichung;
    if (letzteAbweichung < 0) fertig = true;
  }
  return anzahl;
}

static float dsTemperatur(const uint8_t *rom) {
  if (!owReset()) return NAN;
  owByte(0x55); for (int i = 0; i < 8; i++) owByte(rom[i]);
  owByte(0x44);
  uint32_t t0 = millis();
  while (millis() - t0 < 800) { if (owBitLesen()) break; delay(10); }
  if (!owReset()) return NAN;
  owByte(0x55); for (int i = 0; i < 8; i++) owByte(rom[i]);
  owByte(0xBE);
  uint8_t s[9];
  for (int i = 0; i < 9; i++) { s[i] = 0; for (int j = 0; j < 8; j++) s[i] |= owBitLesen() << j; }
  if (owCrc(s, 8) != s[8]) return NAN;
  int16_t roh = (s[1] << 8) | s[0];
  if (rom[0] == 0x10) return roh * 0.5f;   // DS18S20
  return roh / 16.0f;
}

static void eindrahtSuchen() {
  log_("1-Wire-Sensoren werden gesucht …");
  for (int p = 0; p < MAX_PIN; p++) {
    if (!nutzbar(p) || !ausgang(p)) continue;
    owPin = (gpio_num_t)p;
    odStart(p);
    delay(2);
    if (gpio_get_level(owPin) != 1 || !owReset()) { pinRuhe(p); continue; }
    uint8_t roms[16][8];
    int n = owSuchen(roms, 16);
    if (n <= 0) { pinRuhe(p); continue; }
    rolle[p] = EINDRAHT;
    String j = String("{\"t\":\"onewire\",\"pin\":") + p + ",\"extern_pullup\":" + (hochgezogen[p] ? "true" : "false") + ",\"geraete\":[";
    for (int i = 0; i < n; i++) {
      char id[17]; for (int b = 0; b < 8; b++) snprintf(id + b * 2, 3, "%02x", roms[i][7 - b]);
      float t = (roms[i][0] == 0x28 || roms[i][0] == 0x10 || roms[i][0] == 0x22) ? dsTemperatur(roms[i]) : NAN;
      if (i) j += ",";
      j += String("{\"id\":\"") + id + "\",\"familie\":" + roms[i][0];
      if (!isnan(t)) j += String(",\"temp\":") + String(t, 2);
      j += "}";
    }
    melden(j + "]}");
    pinRuhe(p);
  }
}

// ---------------------------------------------------------------- 7. DHT11/DHT22

static int dhtWarten(int pegel, int maxUs) {
  int64_t t0 = esp_timer_get_time(), t;
  while (gpio_get_level(owPin) == pegel) { t = esp_timer_get_time() - t0; if (t > maxUs) return -1; }
  return (int)(esp_timer_get_time() - t0);
}

static bool dhtLesen(int p, uint8_t d[5]) {
  owPin = (gpio_num_t)p;
  odStart(p);
  delay(5);
  if (gpio_get_level(owPin) != 1) return false;
  gpio_set_level(owPin, 0); delay(20);           // Startsignal (DHT11 braucht ≥18 ms)
  bool ok = true;
  portENTER_CRITICAL(&zeitMux);
  gpio_set_level(owPin, 1);
  if (dhtWarten(1, 200) < 0 || dhtWarten(0, 120) < 0 || dhtWarten(1, 120) < 0) ok = false;
  for (int i = 0; ok && i < 40; i++) {
    if (dhtWarten(0, 90) < 0) { ok = false; break; }
    int hoch = dhtWarten(1, 120);
    if (hoch < 0) { ok = false; break; }
    d[i / 8] = (d[i / 8] << 1) | (hoch > 40 ? 1 : 0);
  }
  portEXIT_CRITICAL(&zeitMux);
  pinRuhe(p);
  return ok && (uint8_t)(d[0] + d[1] + d[2] + d[3]) == d[4] && (d[0] | d[1] | d[2] | d[3]) != 0;
}

static void dhtSuchen() {
  log_("DHT-Sensoren werden gesucht …");
  while (millis() < 2500) delay(50);   // DHT22 braucht nach dem Einschalten ~2 s
  for (int p = 0; p < MAX_PIN; p++) {
    if (!nutzbar(p) || !ausgang(p)) continue;
    uint8_t d[5] = {0};
    bool ok = dhtLesen(p, d);
    if (!ok) { delay(30); memset(d, 0, 5); ok = dhtLesen(p, d); }
    if (!ok) continue;
    // DHT11: ganze Zahlen in d[0]/d[2]; DHT22: 16-Bit-Werte in Zehnteln
    float f22 = ((d[0] << 8) | d[1]) / 10.0f;
    float t22 = (((d[2] & 0x7F) << 8) | d[3]) / 10.0f * ((d[2] & 0x80) ? -1 : 1);
    bool ist22 = f22 > 0 && f22 <= 100 && t22 > -40 && t22 < 80 && d[0] < 4;
    const char *typ = ist22 ? "DHT22" : "DHT11";
    float feuchte = ist22 ? f22 : d[0] + d[1] / 10.0f;
    float temp = ist22 ? t22 : d[2] + (d[3] & 0x7F) / 10.0f;
    rolle[p] = DHT;
    melden(String("{\"t\":\"dht\",\"pin\":") + p + ",\"typ\":\"" + typ + "\",\"feuchte\":" + String(feuchte, 1) +
           ",\"temp\":" + String(temp, 1) + ",\"extern_pullup\":" + (hochgezogen[p] ? "true" : "false") + "}");
    delay(50);
  }
}

// ---------------------------------------------------------------- Chip-Angaben

static void chipMelden() {
  esp_chip_info_t ci; esp_chip_info(&ci);
  uint8_t mac[6]; esp_read_mac(mac, ESP_MAC_WIFI_STA);
  char m[18]; snprintf(m, sizeof m, "%02x:%02x:%02x:%02x:%02x:%02x", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
  uint32_t flash = 0; esp_flash_get_size(nullptr, &flash);
  String j = String("{\"t\":\"chip\",\"fw\":\"" SCOUT_VERSION "\",\"ziel\":\"" ZIEL "\",\"modell\":\"") + ESP.getChipModel() +
             "\",\"rev\":" + ci.revision + ",\"kerne\":" + ci.cores + ",\"flash\":" + flash + ",\"psram\":" + ESP.getPsramSize() +
             ",\"mac\":\"" + m + "\",\"kanal\":\"" + (kanalUsb ? "usb" : "uart") + "\",\"octal\":" + (octal ? "true" : "false") +
             ",\"kamera_moeglich\":" + (MIT_KAMERA ? "true" : "false") + "}";
  melden(j);
}

// ---------------------------------------------------------------- Ablauf

static void scan() {
  uint32_t t0 = millis();
  tabuSetzen();
  chipMelden();
  busAnzahl = 0;
  pinsPruefen();
  kameraSuchen();
  i2cSuchen();
  sdSuchen();
  displaySuchen();
  eindrahtSuchen();
  dhtSuchen();
  melden(String("{\"t\":\"fertig\",\"dauer_ms\":") + (millis() - t0) + "}");
}

static String zeile[2];

static bool befehlLesen(Stream &s, int nr) {
  while (s.available()) {
    char c = s.read();
    if (c == '\n' || c == '\r') {
      String z = zeile[nr]; zeile[nr] = "";
      z.trim();
      if (z.startsWith("SCAN")) {
        kanal = &s;
#if ARDUINO_USB_CDC_ON_BOOT
        kanalUsb = (&s == &Serial);
#else
        kanalUsb = false;
#endif
        octal = z.indexOf("opi=1") >= 0;
        return true;
      }
      if (z == "PING") melden("{\"t\":\"pong\",\"fw\":\"" SCOUT_VERSION "\",\"ziel\":\"" ZIEL "\"}");
    } else if (zeile[nr].length() < 80) zeile[nr] += c;
  }
  return false;
}

void setup() {
  esp_log_level_set("*", ESP_LOG_NONE);
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial0.begin(115200);
#endif
  uint32_t start = millis(), letztesHallo = 0;
  // Bis zu 25 s auf den Befehl der App warten, dann von selbst scannen (vorsichtige Annahmen)
  while (millis() - start < 25000) {
    if (millis() - letztesHallo > 1000) {
      letztesHallo = millis();
      melden("{\"t\":\"hallo\",\"fw\":\"" SCOUT_VERSION "\",\"ziel\":\"" ZIEL "\"}");
    }
    if (befehlLesen(Serial, 0)) { scan(); return; }
#if ARDUINO_USB_CDC_ON_BOOT
    if (befehlLesen(Serial0, 1)) { scan(); return; }
#endif
    delay(10);
  }
  kanal = nullptr;
#if ARDUINO_USB_CDC_ON_BOOT
  kanalUsb = true;   // unbekannt: USB-Pins schonen
#endif
  octal = true;      // unbekannt: S3-Pins 33–37 schonen
  scan();
}

void loop() {
  if (befehlLesen(Serial, 0)) scan();
#if ARDUINO_USB_CDC_ON_BOOT
  if (befehlLesen(Serial0, 1)) scan();
#endif
  delay(10);
}
