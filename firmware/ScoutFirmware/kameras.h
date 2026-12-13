// Bekannte Kamera-Pinbelegungen (aus den Espressif-Beispielen / FloraSpecCam).
// Reihenfolge der Felder: pwdn, reset, xclk, sda, scl, d7(Y9) … d0(Y2), vsync, href, pclk
#pragma once

struct KameraBelegung {
  const char *name;
  int pwdn, reset, xclk, sda, scl;
  int d7, d6, d5, d4, d3, d2, d1, d0;
  int vsync, href, pclk;
  int led;   // Blitz-/Status-LED, -1 = keine
};

#if CONFIG_IDF_TARGET_ESP32
static const KameraBelegung KAMERAS[] = {
  {"AI_THINKER",          32, -1,  0, 26, 27,  35, 34, 39, 36, 21, 19, 18,  5,  25, 23, 22,  4},
  {"WROVER_KIT",          -1, -1, 21, 26, 27,  35, 34, 39, 36, 19, 18,  5,  4,  25, 23, 22, -1},
  {"ESP_EYE",             -1, -1,  4, 18, 23,  36, 37, 38, 39, 35, 14, 13, 34,   5, 27, 25, 22},
  {"M5STACK_PSRAM",       -1, 15, 27, 25, 23,  19, 36, 18, 39,  5, 34, 35, 32,  22, 26, 21, -1},
  {"M5STACK_V2_WIDE",     -1, 15, 27, 22, 23,  19, 36, 18, 39,  5, 34, 35, 32,  25, 26, 21,  2},
  {"M5STACK_ESP32CAM",    -1, 15, 27, 25, 23,  19, 36, 18, 39,  5, 34, 35, 17,  22, 26, 21, -1},
  {"TTGO_T_JOURNAL",       0, 15, 27, 25, 23,  19, 36, 18, 39,  5, 34, 35, 17,  22, 26, 21, -1},
  {"ESP32_CAM_BOARD",     32, 33,  4, 18, 23,  36, 19, 21, 39, 35, 14, 13, 34,   5, 27, 25, -1},
};
#elif CONFIG_IDF_TARGET_ESP32S2
static const KameraBelegung KAMERAS[] = {
  {"ESP32S2_CAM_BOARD",    1,  2, 42, 41, 18,  16, 39, 40, 15, 13,  5, 12, 14,  38,  4,  3, -1},
};
#elif CONFIG_IDF_TARGET_ESP32S3
static const KameraBelegung KAMERAS[] = {
  // ESP32-S3-EYE-Belegung: auch die verbreiteten „ESP32-S3 WROOM CAM“-Boards (Freenove & Nachbauten)
  {"ESP32S3_EYE",         -1, -1, 15,  4,  5,  16, 17, 18, 12, 10,  8,  9, 11,   6,  7, 13, -1},
  {"XIAO_ESP32S3",        -1, -1, 10, 40, 39,  48, 11, 12, 14, 16, 18, 17, 15,  38, 47, 13, -1},
  {"ESP32S3_CAM_LCD",     -1, -1, 40, 17, 18,  39, 41, 42, 12,  3, 14, 47, 13,  21, 38, 11, -1},
  {"M5STACK_CAMS3_UNIT",  -1, 21, 11, 17, 41,  13,  4, 10,  5,  7, 16, 15,  6,  42, 18, 12, 14},
  {"DFROBOT_FIREBEETLE2", -1, -1, 45,  1,  2,  48, 46,  8,  7,  4, 41, 40, 39,   6, 42,  5, -1},
};
#endif

// Gefundener I²C-Bus (hier statt in der .ino, damit die Arduino-Prototypen ihn kennen)
struct I2cBus { int sda, scl; uint8_t adr[24]; int n; };
