"""Builds the app with PyInstaller. Run it on the system you are building for:  python build/build.py
  Windows -> dist/Sunday_Control/Sunday_Control.exe
  macOS   -> dist/Sunday_Control.app
  Linux   -> dist/Sunday_Control/Sunday_Control
"""
import os
import plistlib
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
print("Building Sunday Control", version, "on", sys.platform)

shutil.rmtree(work, ignore_errors=True)
work.mkdir(parents=True)
entry = work / "sunday_control_main.py"
shutil.copyfile(src / "sunday_control.pyw", entry)
ico = src / "sunday_control.ico"
icns = src / "sunday_control.icns"
png = src / "sunday_control.png"

icon = ico if sys.platform == "win32" else icns if sys.platform == "darwin" else png
cmd = [
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
    "--name", "Sunday_Control",
    "--distpath", str(dist), "--workpath", str(work / "pyi"), "--specpath", str(work),
    "--icon", str(icon), "--add-data", f"{ico}{os.pathsep}.",
    "--hidden-import", "PySide6.QtWebEngineWidgets", "--hidden-import", "PySide6.QtWebEngineCore",
    "--exclude-module", "tkinter", "--exclude-module", "webview", "--exclude-module", "clr",
]
if sys.platform == "win32":                  # the "Details" tab of the .exe: who made it
    nums = (re.findall(r"\d+", version) + ["0", "0", "0", "0"])[:4]
    vf = work / "version_info.txt"
    vf.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=({",".join(nums)}), prodvers=({",".join(nums)}), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable("040904B0", [
    StringStruct("CompanyName", "Oladapo Adeniji"), StringStruct("FileDescription", "Sunday Control"),
    StringStruct("FileVersion", "{version}"), StringStruct("InternalName", "Sunday_Control"),
    StringStruct("LegalCopyright", "Copyright (C) Oladapo Adeniji"), StringStruct("OriginalFilename", "Sunday_Control.exe"),
    StringStruct("ProductName", "Sunday Control"), StringStruct("ProductVersion", "{version}")])]),
    VarFileInfo([VarStruct("Translation", [1033, 1200])])])
""", encoding="utf8")
    cmd += ["--version-file", str(vf)]
if sys.platform == "darwin":
    cmd += ["--osx-bundle-identifier", "org.sundaycontrol.app"]
cmd.append(str(entry))
subprocess.run(cmd, check=True)

if sys.platform == "win32":
    exe = dist / "Sunday_Control" / "Sunday_Control.exe"
elif sys.platform == "darwin":
    app = dist / "Sunday_Control.app"
    exe = app / "Contents" / "MacOS" / "Sunday_Control"
    plist = app / "Contents" / "Info.plist"
    if plist.exists():                       # the microphone and camera only work if the app says why it wants them
        info = plistlib.loads(plist.read_bytes())
        info["CFBundleShortVersionString"] = version
        info["CFBundleVersion"] = version
        info["NSMicrophoneUsageDescription"] = "Sunday Control listens to the sermon to write it down and open the scriptures that are read."
        info["NSCameraUsageDescription"] = "Sunday Control can show a camera on the Output screen."
        info["NSHighResolutionCapable"] = True
        plist.write_bytes(plistlib.dumps(info))
    # Apple Silicon refuses to start an app that carries no signature at all; this "ad hoc" one is free and only fixes that.
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=False)
else:
    exe = dist / "Sunday_Control" / "Sunday_Control"
if not exe.exists():
    sys.exit(f"The build finished but {exe} was not found.")
print("Done:", exe)
