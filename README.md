# CG-PU Temperature Widget (v0.3.0)

**Author:** Gemini

A lightweight, borderless, transparent-glass Windows 11 desktop monitor that tracks CPU/GPU temperatures, usage, clocks, wattage, storage/network throughput, and real-time DWM UI responsiveness using **PawnIO** via `HardwareMonitor` (`LibreHardwareMonitorLib`) and native Win32 APIs.

## Prerequisites

- **Windows 11** with **PawnIO** installed (`winget install namazso.PawnIO`)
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
   The widget requests administrator elevation (UAC) automatically so PawnIO can read CPU MSR sensors. Pass `--no-elevate` if you want to skip elevation.

## Controls & Features

- **Left-drag**: Move the widget anywhere on screen (position, scale, layout, theme, stat toggles, and order save atomically to `%APPDATA%\CG-PU Temperature Widget\config.json`).
- **Resize (`⋱` bottom-right grip)**: Smoothly scale text, spacing, sparklines, and usage bars in place. The window also auto-grows and shrinks dynamically as you toggle sensors or as live values widen.
- **Double-click**: Toggle **Compact Mode** (collapses to a minimal strip without Min/Max/Avg columns, bars, or footer).
- **Hover Tooltip**: Hover any stat label to inspect the device model, Min/Max/Avg values, and peak timestamp.
- **Right-click Menu** (streamlined):
  - **Settings…** — opens the tabbed Settings Studio (*Sensors*, *Layout*, *Theme & Colors*, *Alerts & Behavior*)
  - **Compact Mode**, **Opacity** cycle, **Lock Position**, **Click-Through (Ghost Mode)**
  - **Reset Min / Max / Avg**, **Exit**
- **System Tray Icon**: Left-click to bring the widget to front (and disable Click-Through if active), or right-click for Settings, Compact Mode, Click-Through, Reset Stats, or Exit.

## Tabbed Settings Studio

- **Sensors:** Grouped toggles across *Temperatures* (CPU, GPU, Hotspot, VRAM, Mobo, Drive), *Usage & Memory* (CPU, GPU, RAM GB/%, VRAM GB/%), *Clocks & Power* (CPU Avg/Peak GHz, GPU Core/VRAM MHz, CPU/GPU W, GPU/CPU Fans), *DWM & Latency* (UI Resp %, UI Delay ms, Late/Dropped Frames/s, Display Hz, Frame ms), and *Storage & Network* (Disk Read/Write MB/s, Net Down/Up). Includes *Default / Minimal / Select All* presets and **↑/↓ Display Order** controls. Only needed `OpenComputer` hardware domains are polled.
- **Layout:** Choose **Auto (1–3 Columns)**, **1/2/3 Columns**, or **Horizontal Strip**; toggle *Min/Max/Avg*, *Usage Progress Bars*, *Inline Sparklines*, *System Footer* (Uptime, Power Plan, Battery), *°C/°F*, *UI Scale slider*, and value font (*Cascadia Mono*, *Consolas*, *Segoe UI*, *Courier New*).
- **Theme & Colors:** Built-in presets (*Frosted Glass*, *Windows Accent*, *Midnight Neon*, *Text-Only Glass*), **HSV Color Wheel**, `#RRGGBB` hex inputs, Acrylic glass blur toggle, opacity slider, and customizable `1–3 px` border (Windows Accent or custom color).
- **Alerts & Behavior:** Editable Warm/Hot °C and Low UI Resp % thresholds, optional **Overheat Toast Alert** (tray notification with 60s cooldown), polling interval (`0.5s`, `1s`, `2s`, `5s`), Always on Top, Lock Position, Click-Through, and **Start with Windows (Task Scheduler)**.

## Notes & Troubleshooting

- **GPU Hotspot (`--`) on RTX 50-series (Blackwell):** On startup, the widget logs all detected GPU temperature sensors to `%APPDATA%\CG-PU Temperature Widget\cgpu_temperature_widget.log` (`GPU temperature sensors on ...`). If no hotspot sensor appears there, your installed `HardwareMonitor` / `LibreHardwareMonitorLib` build predates Blackwell hotspot support—try `pip install --upgrade HardwareMonitor`.

## Build a Standalone `.exe`

Run `build-exe.cmd` or:

```powershell
pip install pyinstaller
pyinstaller --noconsole --onefile --uac-admin --icon cg-pu-temp-widget.ico --add-data "cg-pu-temp-widget.ico;." --name "CG-PU Temperature Widget" cg-pu.temperature.widget.pyw
```
