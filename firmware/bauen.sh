#!/usr/bin/env bash
# Baut die Scan-Firmware für alle unterstützten Chips und legt sie als Gesamt-Image (Adresse 0x0)
# in app/scout/firmware/ ab. Braucht arduino-cli mit dem Core esp32:esp32 (getestet mit 4.0.0).
set -euo pipefail
hier="$(cd "$(dirname "$0")" && pwd)"
ziel="$hier/../app/scout/firmware"
bau="${TMPDIR:-/tmp}/scout-bau"
mkdir -p "$ziel" "$bau"

gemeinsam="FlashMode=dio,FlashSize=4M,DebugLevel=none"
declare -A BOARD=(
  [esp32]="esp32:esp32:esp32:PSRAM=enabled,$gemeinsam"
  [esp32s2]="esp32:esp32:esp32s2:CDCOnBoot=cdc,PSRAM=enabled,$gemeinsam"
  [esp32s3]="esp32:esp32:esp32s3:CDCOnBoot=cdc,PSRAM=opi,$gemeinsam"
  [esp32c3]="esp32:esp32:esp32c3:CDCOnBoot=cdc,$gemeinsam"
  [esp32c6]="esp32:esp32:esp32c6:CDCOnBoot=cdc,$gemeinsam"
)

for chip in "${!BOARD[@]}"; do
  echo "== $chip"
  # Pfade des Bau-Rechners (Benutzername) nicht in die Firmware schreiben
  arduino-cli compile --clean -b "${BOARD[$chip]}" --output-dir "$bau/$chip" \
    --build-property "compiler.c.extra_flags=-fmacro-prefix-map=$HOME=~" \
    --build-property "compiler.cpp.extra_flags=-fmacro-prefix-map=$HOME=~" \
    "$hier/ScoutFirmware" >/dev/null
  # Gesamt-Image ohne die 0xFF-Füllung am Ende (spart Zeit beim Flashen)
  python3 - "$bau/$chip/ScoutFirmware.ino.merged.bin" "$ziel/scout-$chip.bin" <<'EOF'
import sys
daten = open(sys.argv[1], "rb").read().rstrip(b"\xff")
daten += b"\xff" * (-len(daten) % 4096)
open(sys.argv[2], "wb").write(daten)
print(f"   {sys.argv[2]}: {len(daten)} Bytes")
EOF
done
version=$(grep -oP '#define SCOUT_VERSION "\K[^"]+' "$hier/ScoutFirmware/ScoutFirmware.ino")
echo "{\"version\": \"$version\"}" > "$ziel/version.json"
echo "Fertig: Scan-Firmware $version"
