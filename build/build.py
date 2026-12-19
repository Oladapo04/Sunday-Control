"""Builds the Windows app into dist/Sunday_Control/ (run on Windows: python build/build.py)."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src = root / "src"
work = root / "build" / "work"
dist = root / "dist"

text = (src / "sunday_control.pyw").read_text(encoding="utf8")
version = re.search(r'^APP_VERSION = "([^"]+)"', text, re.M).group(1)
print("Building Sunday Control", version)

shutil.rmtree(work, ignore_errors=True)
work.mkdir(parents=True)
entry = work / "sunday_control_main.py"
shutil.copyfile(src / "sunday_control.pyw", entry)
ico = src / "sunday_control.ico"

cmd = [
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
    "--name", "Sunday_Control",
    "--distpath", str(dist), "--workpath", str(work / "pyi"), "--specpath", str(work),
    "--icon", str(ico), "--add-data", f"{ico}{os.pathsep}.",
    "--hidden-import", "PySide6.QtWebEngineWidgets", "--hidden-import", "PySide6.QtWebEngineCore",
    "--exclude-module", "tkinter", "--exclude-module", "webview", "--exclude-module", "clr",
    str(entry),
]
subprocess.run(cmd, check=True)
exe = dist / "Sunday_Control" / "Sunday_Control.exe"
if not exe.exists():
    sys.exit("The build finished but Sunday_Control.exe was not found.")
print("Done:", exe)
