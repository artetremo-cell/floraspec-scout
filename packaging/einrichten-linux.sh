#!/usr/bin/env bash
# Legt einen Startmenü-Eintrag für FloraSpec Scout an und prüft den Zugriff auf USB-Anschlüsse.
set -e
hier="$(cd "$(dirname "$0")" && pwd)"
ziel="$HOME/.local/share/applications/floraspec-scout.desktop"
mkdir -p "$(dirname "$ziel")"
cat > "$ziel" <<EOT
[Desktop Entry]
Type=Application
Name=FloraSpec Scout
Comment=ESP32-Pins prüfen und Sensoren planen
Exec="$hier/FloraSpec-Scout"
Icon=$hier/symbol.png
Terminal=false
Categories=Development;Electronics;
EOT
chmod +x "$ziel"
echo "Startmenü-Eintrag angelegt: FloraSpec Scout"
if ! id -nG "$USER" | grep -qw dialout; then
  echo
  echo "Hinweis: Für den Zugriff auf USB-Anschlüsse gehört dein Benutzer in die Gruppe „dialout“:"
  echo "    sudo usermod -aG dialout $USER"
  echo "Danach einmal ab- und wieder anmelden."
fi
