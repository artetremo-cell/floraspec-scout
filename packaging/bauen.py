"""Baut FloraSpec Scout als Programmordner (Linux oder Windows) und packt ihn als Archiv.

    python packaging/bauen.py

Ergebnis: dist/FloraSpec-Scout-<version>-<system>.zip (Windows) bzw. .tar.gz (Linux).
"""
import argparse
import io
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ESPTOOL_VERSION = "v5.7.0"
ESPTOOL_URL = "https://github.com/espressif/esptool/releases/download/{v}/esptool-{v}-{p}.{e}"

wurzel = Path(__file__).resolve().parent.parent
version = re.search(r'VERSION = "([^"]+)"', (wurzel / "app" / "scout" / "__init__.py").read_text()).group(1)


def icon_bauen():
    """symbol.svg → symbol.ico (für Windows), mit Qt gerendert."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    app = QGuiApplication.instance() or QGuiApplication([])
    r = QSvgRenderer(str(wurzel / "app" / "scout" / "symbol.svg"))
    bild = QImage(256, 256, QImage.Format_ARGB32)
    bild.fill(Qt.transparent)
    p = QPainter(bild)
    r.render(p)
    p.end()
    bild.save(str(wurzel / "packaging" / "symbol.ico"))
    bild.save(str(wurzel / "packaging" / "symbol.png"))
    del app


def esptool_holen(ziel, lokal=None):
    """Legt das eigenständige esptool von Espressif in ziel/ ab – als eigenes Programm neben Scout
    (esptool steht unter GPL-2.0 und wird deshalb nicht in Scout hineingebaut)."""
    ziel.mkdir(parents=True, exist_ok=True)
    name = "esptool.exe" if sys.platform == "win32" else "esptool"
    if lokal:
        shutil.copy(lokal, ziel / name)
    else:
        p, e = ("windows-amd64", "zip") if sys.platform == "win32" else ("linux-amd64", "tar.gz")
        url = ESPTOOL_URL.format(v=ESPTOOL_VERSION, p=p, e=e)
        print("Lade", url)
        daten = urllib.request.urlopen(url, timeout=120).read()
        if e == "zip":
            with zipfile.ZipFile(io.BytesIO(daten)) as z:
                for n in z.namelist():
                    basis = n.rsplit("/", 1)[-1]
                    if basis in (name, "LICENSE", "README.md"):
                        (ziel / ("esptool-" + basis if basis != name else basis)).write_bytes(z.read(n))
        else:
            with tarfile.open(fileobj=io.BytesIO(daten), mode="r:gz") as t:
                for m in t.getmembers():
                    basis = m.name.rsplit("/", 1)[-1]
                    if m.isfile() and basis in (name, "LICENSE", "README.md"):
                        (ziel / ("esptool-" + basis if basis != name else basis)).write_bytes(t.extractfile(m).read())
    (ziel / name).chmod(0o755)
    if not (ziel / "esptool-LICENSE").exists():
        (ziel / "esptool-LIZENZ.txt").write_text(
            "esptool – Copyright Espressif Systems und Mitwirkende – GPL-2.0-or-later.\n"
            "Quellcode: https://github.com/espressif/esptool\n", encoding="utf-8")


def main():
    arg = argparse.ArgumentParser()
    arg.add_argument("--esptool", help="vorhandenes eigenständiges esptool verwenden statt herunterladen")
    arg = arg.parse_args()
    for teil in ("esp32", "esp32s2", "esp32s3", "esp32c3", "esp32c6"):
        if not (wurzel / "app" / "scout" / "firmware" / f"scout-{teil}.bin").is_file():
            sys.exit(f"Scan-Firmware fehlt: scout-{teil}.bin – erst firmware/bauen.sh ausführen.")
    icon_bauen()
    shutil.rmtree(wurzel / "build", ignore_errors=True)
    shutil.rmtree(wurzel / "dist", ignore_errors=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    "--distpath", str(wurzel / "dist"), "--workpath", str(wurzel / "build"),
                    str(wurzel / "packaging" / "scout.spec")], check=True)
    ordner = wurzel / "dist" / "FloraSpec-Scout"
    esptool_holen(ordner / "werkzeug", arg.esptool)
    for datei in ("LICENSE.md", "README.md", "README.de.md"):
        shutil.copy(wurzel / datei, ordner / datei)
    system = "windows" if sys.platform == "win32" else "linux"
    name = f"FloraSpec-Scout-{version}-{system}-{platform.machine().lower()}"
    if system == "windows":
        archiv = shutil.make_archive(str(wurzel / "dist" / name), "zip", wurzel / "dist", "FloraSpec-Scout")
    else:
        shutil.copy(wurzel / "packaging" / "einrichten-linux.sh", ordner / "einrichten-linux.sh")
        shutil.copy(wurzel / "packaging" / "symbol.png", ordner / "symbol.png")
        archiv = str(wurzel / "dist" / f"{name}.tar.gz")
        with tarfile.open(archiv, "w:gz") as t:
            t.add(ordner, arcname="FloraSpec-Scout")
    print("Fertig:", archiv)


if __name__ == "__main__":
    main()
