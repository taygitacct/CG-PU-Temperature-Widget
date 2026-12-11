# CG-PU Temperature Widget v0.2.0

**Author:** Gemini

A major update to the Windows 11 transparent-glass desktop monitor—expanding from CPU/GPU temperatures into a customizable, resizable hardware & UI responsiveness overlay.

## What's New in v0.2.0

### New Sensors & Telemetry
- **Usage & Memory:** Added **CPU Usage %**, **GPU Usage %**, **RAM Usage %** (with GB used/total), and **VRAM Usage %** (with GB used/total).
- **Power, Clocks & Cooling:** Added **CPU Package Wattage (W)**, **GPU Wattage (W)**, **CPU Clock (GHz)**, **GPU Clock (MHz)**, and **GPU Fan (%)**.
- **CPU / System Responsiveness %:** Measures real-time Windows UI message-queue round-trip latency (`WM_NULL`) and DWM composition late/dropped frame deltas—dropping from `100%` as UI micro-lag increases.
- **Min / Max / Avg Columns:** Live per-stat Min, Max, and Average tracking with a one-click **Reset** option.
- **Per-Stat Toggles:** Individually show or hide any metric from the right-click menu.

### Visuals, Theming & Layout
- **Theme & Color Studio:** Interactive **HSV Color Wheel**, brightness slider, and **`#RRGGBB` hex inputs** for background, border, labels, values, and warm/hot temperature colors, plus 4 one-click presets (*Frosted Glass*, *Windows Accent*, *Midnight Neon*, *Text-Only Glass*).
- **Customizable Border:** Toggleable `1–3 px` border using your Windows 11 accent color or any custom hex color.
- **Windows 11 Glass Polish:** Added DWM rounded corners, optional **Acrylic glass blur**, slim usage progress bars, and configurable Warm/Hot °C alert thresholds.
- **Resizable & Auto-Fitting:** Drag the bottom-right `⋱` grip to scale the entire widget proportionally; the window also auto-grows and shrinks as you toggle stats or columns.

### Quality of Life
- **Compact Mode:** Double-click the widget to collapse/expand between a minimal strip and the full table.
- **System Tray Icon:** Bring the widget to front, toggle Compact Mode or **Click-Through (Ghost Mode)**, reset Min/Max/Avg, or exit cleanly.
- **One-Click Auto-Start:** Toggle **Start with Windows (Task Scheduler)** directly from the right-click menu for silent elevated startup at sign-in.

## Requirements
- Windows 11 with **PawnIO** installed (`winget install namazso.PawnIO`)
- Python 3.10+ (`pip install -r requirements.txt`) if running from source, or run the compiled `.exe` directly.
