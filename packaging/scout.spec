# PyInstaller-Bauplan für FloraSpec Scout (Ordner-Variante: startet schneller und esptool-Aufrufe
# müssen nicht jedes Mal entpackt werden).
import sys
from pathlib import Path

wurzel = Path(SPECPATH).parent
app = wurzel / "app"
icon = str(wurzel / "packaging" / "symbol.ico") if sys.platform == "win32" else None

daten = [(str(app / "scout" / "firmware"), "firmware"), (str(app / "scout" / "symbol.svg"), "scout")]

a = Analysis([str(app / "start.py")], pathex=[str(app)], datas=daten,
             hiddenimports=["PySide6.QtSvg", "PySide6.QtSvgWidgets"],
             excludes=["esptool", "espefuse", "espsecure", "tkinter", "PySide6.QtWebEngineCore", "PySide6.QtQml", "PySide6.QtQuick",
                       "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtPdf"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="FloraSpec-Scout", console=False, icon=icon)
coll = COLLECT(exe, a.binaries, a.datas, name="FloraSpec-Scout")
