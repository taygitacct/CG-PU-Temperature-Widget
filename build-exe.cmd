@echo off
setlocal
cd /d "%~dp0"

if exist "%~dp0.venv\Scripts\activate.bat" (
    call "%~dp0.venv\Scripts\activate.bat"
) else if exist "%~dp0venv\Scripts\activate.bat" (
    call "%~dp0venv\Scripts\activate.bat"
)

python -m pip install --upgrade pip
python -m pip install -r "%~dp0requirements.txt" pyinstaller

set "ICON_ARG="
if exist "%~dp0cg-pu-temp-widget.ico" (
    set "ICON_ARG=--icon="%~dp0cg-pu-temp-widget.ico""
)

pyinstaller --noconsole --onefile --uac-admin --collect-all HardwareMonitor %ICON_ARG% --add-data "cg-pu-temp-widget.ico;." --name "CG-PU Temperature Widget" "%~dp0cg-pu.temperature.widget.pyw"

if %errorlevel% neq 0 (
    echo.
    echo Build failed.
    pause
    exit /b 1
)

echo.
echo Done! Executable created at: "%~dp0dist\CG-PU Temperature Widget.exe"
pause