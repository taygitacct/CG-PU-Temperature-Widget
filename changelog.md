# Changelog — CG-PU Temperature Widget

**Author:** Gemini

## [0.3.0] — 2026-12-13

### Added
- **Dynamic Multi-Column Layout:** New **Auto (1–3 Columns)** mode automatically expands width and columns based on enabled stats, alongside explicit **1 / 2 / 3 Column** and **Horizontal Strip** modes.
- **Tabbed Settings Studio:** Replaced the long flat right-click menu with a live-apply 4-tab window (**Sensors**, **Layout**, **Theme & Colors**, **Alerts & Behavior**), plus a streamlined 7-item right-click menu.
- **Expanded Clocks & Sensors:** Added **CPU Peak Boost Clock (GHz)**, **GPU Memory Clock (MHz)**, **GPU Hotspot Temp**, **VRAM Temp**, **Motherboard Temp**, **Drive Temp**, **CPU Fan RPM**, **Disk Read/Write (MB/s)**, and **Network Down/Up (KB/s or MB/s)**.
- **DWM & Display Telemetry:** Added **UI Queue Delay (ms)**, **DWM Late Frames/s**, **DWM Dropped Frames/s**, **Display Refresh Rate (Hz)**, and **Compose Frame Time (ms)** with Win32 `EnumDisplaySettingsW` fallback.
- **Inline Sparklines & Hover Tooltips:** Optional 36-sample sparkline graphs per row and hover tooltips showing device model, Min/Max/Avg, and peak timestamp.
- **System Info Footer:** Optional footer strip showing **System Uptime**, active **Windows Power Plan**, and **Battery %** (laptops).
- **Display Order & Sensor Presets:** Reorder any sensor row with **↑/↓** buttons or quickly switch between *Default*, *Minimal*, and *Select All*.
- **Overheat Toast Alerts:** Optional Windows tray balloon notification when CPU or GPU exceeds the Hot °C threshold (with a 60s cooldown).
- **Font Picker & Opacity Slider:** Select between `Cascadia Mono`, `Consolas`, `Segoe UI`, and `Courier New`.
- **GPU Sensor Diagnostic Logging:** Logs detected GPU temperature sensors once on startup to `%APPDATA%\CG-PU Temperature Widget\cgpu_temperature_widget.log` to help diagnose missing sensors (such as older `HardwareMonitor` builds on RTX 50-series GPUs).

### Changed & Optimized
- **Flicker-Free In-Place Scaling:** Resizing with the `⋱` grip or scale slider now updates fonts and layout in place instead of destroying and recreating labels every tick.
- **Domain-Aware Polling:** `OpenComputer` only enables hardware domains required by your active sensors, reducing background overhead.
- **Atomic Config Saves:** Writes `config.json` via temp file + `os.replace()` with automatic migration from v0.2.0 configs.

### Fixed
- **RAM Load Display:** Skips `Virtual Memory` nodes from `LibreHardwareMonitorLib` and falls back to Win32 `GlobalMemoryStatusEx` so **RAM Load** always displays `% (used/totalG)` identically to **VRAM Load**.
- **Right-Edge Clipping:** Dynamically grows window width and height inside `update_labels()` when live numbers widen so rightmost `MAX` / `AVG` columns stay fully visible.
- **GPU Hotspot Detection:** Added `_pick_gpu_hotspot()` to match `GPU Hot Spot`, `GPU Hotspot`, `Hot Spot`, `HotSpot`, and `Junction` (excluding `Memory` Junction sensors and selecting the peak value if multiple hotspot sensors are reported).

## [0.2.0] — 2026-12-11

### Added
- CPU/GPU/RAM usage %, VRAM usage %, CPU/GPU wattage, clocks, GPU fan %, and Win32 DWM UI Responsiveness %.
- Min / Max / Avg columns with reset option and per-stat toggles.
- Theme & Color Studio with HSV color wheel, hex inputs, customizable Windows Accent border, presets, and Acrylic glass blur.
- Resizable scaling grip, Compact Mode (double-click), Click-Through (Ghost Mode), native Win32 system tray icon, and Task Scheduler auto-start toggle.

## [0.1.0] — Initial Release

- Minimalist borderless transparent Windows 11 desktop widget for CPU & GPU temperatures via PawnIO (`HardwareMonitor`).
- Windows 11 accent color background, opacity cycling, lock position, always-on-top, °C/°F toggle, refresh rate cycling, and automatic UAC elevation.