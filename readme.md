# CG-PU Temperature Widget (v0.2.0)

**Author:** Gemini

A lightweight, borderless, transparent-glass Windows 11 desktop widget that monitors live CPU/GPU temperatures, usage, wattage, clocks, and Windows UI responsiveness using **PawnIO** via `HardwareMonitor` (`LibreHardwareMonitorLib`) and Win32 DWM telemetry.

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
   pythonw cg-pu.temperature.widget.pyw
   ```
   *(Or run `run-widget.cmd`.)*  
   The widget automatically requests administrator elevation (UAC) so PawnIO can read CPU MSR sensors. Pass `--no-elevate` if you want to skip elevation.

## Controls & Features

- **Left-drag**: Move the widget anywhere on screen (position, scale, theme, and stat toggles save automatically to `%APPDATA%\CG-PU Temperature Widget\config.json`).
- **Resize (`⋱` bottom-right grip)**: Drag to proportionally scale text, spacing, and usage bars while keeping the layout crisp. The window also auto-grows and shrinks as you toggle stats or columns.
- **Double-click**: Toggle **Compact Mode** (collapses to a minimal strip without Min/Max/Avg columns or bars).
- **Right-click**: Open the context menu:
  - **Theme & Colors (Wheel / Hex / Border)...**: Interactive HSV color wheel, brightness slider, `#RRGGBB` hex inputs, custom or Windows Accent border (`1–3 px`), Acrylic glass blur toggle, customizable Warm/Hot °C thresholds, and quick presets (*Frosted Glass*, *Windows Accent*, *Midnight Neon*, *Text-Only Glass*).
  - **Use Windows Accent Background** / **Text-Only Transparent (No Box)** / **Opacity** (`100%` down to `20%`).
  - **Show Min / Max / Avg Columns** & **Reset Min / Max / Avg Stats**.
  - **Show Usage Bars** (thin progress bars under percentage stats).
  - **Toggle Individual Stats**: CPU Temp, GPU Temp, CPU Usage %, GPU Usage %, RAM Usage (with GB used/total), CPU Resp % (Windows UI/DWM message & frame latency probe), CPU Power (W), GPU Power (W), VRAM Usage, CPU Clock (GHz), GPU Clock (MHz), and GPU Fan %.
  - **Use Fahrenheit (°F)**, **Refresh Rate** (`0.5s`, `1s`, `2s`, `5s`), **Always on Top**, **Lock Position**, **Click-Through (Ghost Mode)**, **Start with Windows (Task Scheduler)**, and **Exit**.
- **System Tray Icon**: Left-click to bring the widget to front (and disable Click-Through if active), or right-click to toggle Compact Mode, Click-Through, reset Min/Max/Avg, or exit.

## Optional: Build a Standalone `.exe`

Run `build-exe.cmd` or:

```powershell
pip install pyinstaller
pyinstaller --noconsole --onefile --uac-admin --icon cg-pu-temp-widget.ico --name "CG-PU Temperature Widget" cg-pu.temperature.widget.pyw
```

## Auto-Start on Login

Right-click the widget and enable **Start with Windows (Task Scheduler)**—it registers a highest-privilege `ONLOGON` task so Windows launches the widget silently without a UAC prompt at every sign-in.
