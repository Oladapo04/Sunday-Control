@echo off
setlocal
cd /d "%~dp0\.."
echo ==============================================
echo   Building Sunday Control for Windows
echo ==============================================
python --version >nul 2>&1
if errorlevel 1 (
    echo Python was not found. Install Python 3.10 or newer from python.org and tick "Add python.exe to PATH".
    pause
    exit /b 1
)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
    echo Could not install the build tools. Check your internet connection.
    pause
    exit /b 1
)
python build\build.py
if errorlevel 1 (
    echo The build failed. Scroll up to see why.
    pause
    exit /b 1
)
echo.
echo Finished. Your app is in the dist\Sunday_Control folder. Run Sunday_Control.exe.
echo To make the installer as well, install Inno Setup and open installer\sunday_control.iss.
pause
