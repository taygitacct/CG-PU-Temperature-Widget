# CG-PU Temperature Widget

**Author:** Gemini

A lightweight, borderless, transparent Windows 11 desktop widget that displays live CPU and GPU temperatures using **PawnIO** via `HardwareMonitor` (`LibreHardwareMonitorLib`).

## Prerequisites

- **Windows 11** with **PawnIO** installed (`winget install namazso.PawnIO` if not already installed)
- **Python 3.10+** (standard installer includes `tkinter`)

## Setup & Run

1. Install the Python dependency:
   ```powershell
   pip install -r requirements.txt
   ```
2. Launch **CG-PU Temperature Widget** (no console window):
   ```powershell
   pythonw temp_widget.pyw
   ```
   The widget automatically requests administrator elevation (UAC) so PawnIO can read CPU MSR temperature sensors. Pass `--no-elevate` if you want to skip elevation.

## Controls & Features

- **Left-drag**: Move **CG-PU Temperature Widget** anywhere on screen (position and settings are saved automatically to `%APPDATA%\CG-PU Temperature Widget\config.json`).
- **Right-click**: Open the context menu to toggle:
  - **Use Windows Accent Color** (pulls your Windows 11 accent color and auto-adjusts text contrast)
  - **Text-Only Transparent (No Box)** (fully transparent floating text)
  - **Opacity** (`100%`, `90%`, `80%`, `65%`, `50%`, `35%`, `20%`)
  - **Always on Top**
  - **Lock Position** (prevents accidental dragging once placed)
  - **Use Fahrenheit (°F)**
  - **Refresh Rate** (`1s`, `2s`, `5s`)
  - **Exit**

## Optional: Build a Standalone `.exe`

```powershell
pip install pyinstaller
pyinstaller --noconsole --onefile --uac-admin --name "CG-PU Temperature Widget" temp_widget.pyw
```

## Auto-Start on Login ("Place & Forget")

Because PawnIO needs administrator rights for CPU temperatures, use **Task Scheduler** instead of the Startup folder so Windows does not prompt for UAC on every login:

1. Open **Task Scheduler** → **Create Task...**
2. Name it **CG-PU Temperature Widget** and check **Run with highest privileges**.
3. Under **Triggers**, add **At log on**.
4. Under **Actions**, set **Program/script** to `pythonw.exe` (or your built `CG-PU Temperature Widget.exe`) and **Add arguments** to the full path of `temp_widget.pyw` (e.g. `"C:\Tools\CG-PU Temperature Widget\temp_widget.pyw"`).
