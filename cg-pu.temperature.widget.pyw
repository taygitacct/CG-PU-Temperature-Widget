"""
CG-PU Temperature Widget (v0.3.0)
Windows 11 Transparent Glass Hardware, Clock & DWM Responsiveness Monitor
Uses PawnIO via LibreHardwareMonitorLib (HardwareMonitor Python package)
and native Win32 DWM / UI latency telemetry.

Author: Gemini
"""

import collections
import colorsys
import ctypes
import ctypes.wintypes as wintypes
import json
import logging
import math
import os
import re
import subprocess
import sys
import threading
import time
import traceback
import tkinter as tk
from tkinter import ttk
from pathlib import Path

if sys.platform == "win32":
    import winreg

APP_NAME = "CG-PU Temperature Widget"
APP_VERSION = "0.3.0"
APP_DIR = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
CONFIG_PATH = APP_DIR / "config.json"
LOG_PATH = APP_DIR / "cgpu_temperature_widget.log"
TRANSPARENT_KEY = "#010101"
PILL_BG = "#14161A"
TASK_NAME = "CG-PU Temperature Widget"

OPACITY_LEVELS = (
    ("100%", 1.00),
    ("90%", 0.90),
    ("80%", 0.80),
    ("65%", 0.65),
    ("50%", 0.50),
    ("35%", 0.35),
    ("20%", 0.20),
)

REFRESH_RATES = (0.5, 1.0, 2.0, 5.0)
FONT_CHOICES = ("Cascadia Mono", "Consolas", "Segoe UI", "Courier New")
LAYOUT_MODES = (
    ("auto", "Auto (1–3 Columns)"),
    ("1", "1 Column"),
    ("2", "2 Columns"),
    ("3", "3 Columns"),
    ("strip", "Horizontal Strip"),
)

# (key, label, kind, group, hw_domain, default_enabled)
STAT_DEFINITIONS = (
    # Temperatures
    ("cpu_temp", "CPU Temp", "temperature", "Temperatures", "cpu", True),
    ("gpu_temp", "GPU Temp", "temperature", "Temperatures", "gpu", True),
    ("gpu_hotspot", "GPU Hot", "temperature", "Temperatures", "gpu", False),
    ("gpu_mem_temp", "VRAM Temp", "temperature", "Temperatures", "gpu", False),
    ("mb_temp", "Mobo Temp", "temperature", "Temperatures", "motherboard", False),
    ("drive_temp", "Drive Temp", "temperature", "Temperatures", "storage", False),
    # Usage & Memory
    ("cpu_usage", "CPU Load", "percent", "Usage & Memory", "cpu", True),
    ("gpu_usage", "GPU Load", "percent", "Usage & Memory", "gpu", True),
    ("ram_usage", "RAM Load", "ram", "Usage & Memory", "memory", True),
    ("vram_usage", "VRAM Load", "vram", "Usage & Memory", "gpu", False),
    # Clocks & Power
    ("cpu_clock", "CPU Clock", "ghz", "Clocks & Power", "cpu", True),
    ("cpu_boost", "CPU Peak", "ghz", "Clocks & Power", "cpu", False),
    ("gpu_clock", "GPU Clock", "mhz", "Clocks & Power", "gpu", True),
    ("gpu_mem_clock", "VRAM Clk", "mhz", "Clocks & Power", "gpu", False),
    ("cpu_power", "CPU Power", "watt", "Clocks & Power", "cpu", True),
    ("gpu_power", "GPU Power", "watt", "Clocks & Power", "gpu", True),
    ("gpu_fan", "GPU Fan", "percent", "Clocks & Power", "gpu", False),
    ("cpu_fan", "CPU Fan", "rpm", "Clocks & Power", "motherboard", False),
    # DWM & Responsiveness
    ("cpu_resp", "UI Resp", "percent", "DWM & Latency", "dwm", True),
    ("ui_latency_ms", "UI Delay", "ms", "DWM & Latency", "dwm", False),
    ("dwm_late", "Late Fr/s", "rate", "DWM & Latency", "dwm", False),
    ("dwm_dropped", "Drop Fr/s", "rate", "DWM & Latency", "dwm", False),
    ("refresh_hz", "Display Hz", "hz", "DWM & Latency", "dwm", False),
    ("compose_ms", "Frame ms", "ms", "DWM & Latency", "dwm", False),
    # Storage & Network
    ("disk_read", "Disk Read", "mbs", "Storage & Network", "storage", False),
    ("disk_write", "Disk Write", "mbs", "Storage & Network", "storage", False),
    ("net_down", "Net Down", "net", "Storage & Network", "network", False),
    ("net_up", "Net Up", "net", "Storage & Network", "network", False),
)

STAT_META = {d[0]: d for d in STAT_DEFINITIONS}
STAT_GROUPS = (
    "Temperatures",
    "Usage & Memory",
    "Clocks & Power",
    "DWM & Latency",
    "Storage & Network",
)
DEFAULT_STAT_ORDER = [d[0] for d in STAT_DEFINITIONS]
DEFAULT_ENABLED_STATS = {d[0]: d[5] for d in STAT_DEFINITIONS}

THEME_PRESETS = {
    "Frosted Glass": {
        "transparent_bg": False,
        "use_accent_color": False,
        "acrylic_blur": True,
        "bg_color": "#14161A",
        "border_enabled": True,
        "border_use_accent": True,
        "border_color": "#3B82F6",
        "border_width": 1,
        "label_color": "#D1D5DB",
        "value_color": "#F1F3F4",
        "alpha": 0.84,
    },
    "Windows Accent": {
        "transparent_bg": False,
        "use_accent_color": True,
        "acrylic_blur": False,
        "bg_color": "#1F2937",
        "border_enabled": True,
        "border_use_accent": False,
        "border_color": "#E5E7EB",
        "border_width": 1,
        "label_color": "#E5E7EB",
        "value_color": "#FFFFFF",
        "alpha": 0.86,
    },
    "Midnight Neon": {
        "transparent_bg": False,
        "use_accent_color": False,
        "acrylic_blur": True,
        "bg_color": "#0B0E14",
        "border_enabled": True,
        "border_use_accent": False,
        "border_color": "#00E5FF",
        "border_width": 2,
        "label_color": "#94A3B8",
        "value_color": "#E2E8F0",
        "alpha": 0.88,
    },
    "Text-Only Glass": {
        "transparent_bg": True,
        "use_accent_color": False,
        "acrylic_blur": False,
        "bg_color": "#14161A",
        "border_enabled": False,
        "border_use_accent": True,
        "border_color": "#3B82F6",
        "border_width": 1,
        "label_color": "#E5E7EB",
        "value_color": "#FFFFFF",
        "alpha": 0.92,
    },
}

DEFAULT_CONFIG = {
    "config_version": 3,
    "x": 40,
    "y": 40,
    "ui_scale": 1.0,
    "layout_mode": "auto",
    "value_font": "Cascadia Mono",
    "transparent_bg": False,
    "use_accent_color": False,
    "acrylic_blur": True,
    "bg_color": "#14161A",
    "border_enabled": True,
    "border_use_accent": True,
    "border_color": "#3B82F6",
    "border_width": 1,
    "label_color": "#D1D5DB",
    "value_color": "#F1F3F4",
    "warn_temp_c": 75.0,
    "crit_temp_c": 88.0,
    "warn_resp_pct": 80.0,
    "crit_resp_pct": 55.0,
    "warn_color": "#FBBF24",
    "crit_color": "#F87171",
    "toast_alerts": False,
    "topmost": True,
    "locked": False,
    "click_through": False,
    "compact_mode": False,
    "fahrenheit": False,
    "interval_sec": 1.0,
    "alpha": 0.84,
    "show_min_max_avg": True,
    "show_bars": True,
    "show_sparklines": False,
    "show_footer": True,
    "stat_order": list(DEFAULT_STAT_ORDER),
    "enabled_stats": dict(DEFAULT_ENABLED_STATS),
    "custom_presets": {},
}


# ---------------------------------------------------------------------------
# Logging, DPI, Config & Color Helpers
# ---------------------------------------------------------------------------

def setup_logging():
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            filename=str(LOG_PATH),
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
        )
    except Exception:
        pass


def show_error_box(title: str, message: str):
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)
            return
        except Exception:
            pass
    print(f"{title}: {message}", file=sys.stderr)


if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def get_virtual_screen_bounds(root: tk.Tk) -> tuple[int, int, int, int]:
    if sys.platform == "win32":
        try:
            u32 = ctypes.windll.user32
            left = u32.GetSystemMetrics(76)
            top = u32.GetSystemMetrics(77)
            width = u32.GetSystemMetrics(78)
            height = u32.GetSystemMetrics(79)
            if width > 0 and height > 0:
                return left, top, left + width, top + height
        except Exception:
            pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def get_windows_accent_color() -> str:
    if sys.platform != "win32":
        return "#3B82F6"
    sources = (
        (r"Software\Microsoft\Windows\DWM", "AccentColor"),
        (r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent", "AccentColorMenu"),
    )
    for subkey, name in sources:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as key:
                val, _ = winreg.QueryValueEx(key, name)
                r = val & 0xFF
                g = (val >> 8) & 0xFF
                b = (val >> 16) & 0xFF
                return f"#{r:02X}{g:02X}{b:02X}"
        except OSError:
            continue
    return "#3B82F6"


def normalize_hex(hex_str: str, fallback: str = "#14161A") -> str:
    s = hex_str.strip()
    if not s.startswith("#"):
        s = "#" + s
    if len(s) == 4 and all(c in "0123456789abcdefABCDEF" for c in s[1:]):
        s = "#" + "".join(ch * 2 for ch in s[1:])
    if len(s) == 7 and all(c in "0123456789abcdefABCDEF" for c in s[1:]):
        return s.upper()
    return fallback


def is_light_color(hex_color: str) -> bool:
    c = hex_color.lstrip("#")
    if len(c) != 6:
        return False
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0 > 0.58


def blend_hex(c1: str, c2: str, t: float) -> str:
    c1, c2 = normalize_hex(c1), normalize_hex(c2)
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    return f"#{int(r1 + (r2 - r1) * t):02X}{int(g1 + (g2 - g1) * t):02X}{int(b1 + (b2 - b1) * t):02X}"


def hex_to_abgr(hex_color: str, alpha_byte: int = 0xCC) -> int:
    c = normalize_hex(hex_color)
    r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    return (alpha_byte << 24) | (b << 16) | (g << 8) | r


def load_config() -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                enabled = loaded.pop("enabled_stats", None)
                order = loaded.pop("stat_order", None)
                custom = loaded.pop("custom_presets", None)
                cfg.update(loaded)
                if isinstance(enabled, dict):
                    for k, v in enabled.items():
                        if k in cfg["enabled_stats"]:
                            cfg["enabled_stats"][k] = bool(v)
                if isinstance(order, list):
                    valid = [k for k in order if k in STAT_META]
                    for k in DEFAULT_STAT_ORDER:
                        if k not in valid:
                            valid.append(k)
                    cfg["stat_order"] = valid
                if isinstance(custom, dict):
                    cfg["custom_presets"] = custom
                cfg["config_version"] = 3
    except Exception:
        logging.exception("Failed to load config; using defaults")
    return cfg


def save_config(cfg: dict) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG_PATH.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        os.replace(tmp, CONFIG_PATH)
    except Exception:
        logging.exception("Failed to save config")


def is_admin() -> bool:
    if sys.platform != "win32":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin() -> bool:
    if sys.platform != "win32":
        return False
    try:
        if getattr(sys, "frozen", False):
            exe = sys.executable
            args = [a for a in sys.argv[1:] if a != "--elevated"] + ["--elevated"]
            params = " ".join(f'"{a}"' for a in args)
        else:
            exe = sys.executable
            if exe.lower().endswith("python.exe"):
                pythonw = exe[:-10] + "pythonw.exe"
                if os.path.exists(pythonw):
                    exe = pythonw
            script = os.path.abspath(__file__)
            args = [script] + [a for a in sys.argv[1:] if a != "--elevated"] + ["--elevated"]
            params = " ".join(f'"{a}"' for a in args)
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, os.getcwd(), 1)
        return ret > 32
    except Exception:
        logging.exception("Failed to relaunch as admin")
        return False


def get_launch_command() -> tuple[str, str]:
    if getattr(sys, "frozen", False):
        return sys.executable, "--elevated"
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        pythonw = exe[:-10] + "pythonw.exe"
        if os.path.exists(pythonw):
            exe = pythonw
    return exe, f'"{os.path.abspath(__file__)}" --elevated'


def is_autostart_enabled() -> bool:
    if sys.platform != "win32":
        return False
    try:
        res = subprocess.run(
            ["schtasks", "/Query", "/TN", TASK_NAME],
            capture_output=True,
            creationflags=0x08000000,
        )
        return res.returncode == 0
    except Exception:
        return False


def set_autostart(enable: bool) -> tuple[bool, str]:
    if sys.platform != "win32":
        return False, "Windows only"
    try:
        if enable:
            exe, args = get_launch_command()
            tr = f'"{exe}" {args}'.strip()
            cmd = [
                "schtasks", "/Create", "/TN", TASK_NAME,
                "/SC", "ONLOGON", "/RL", "HIGHEST", "/TR", tr, "/F",
            ]
        else:
            cmd = ["schtasks", "/Delete", "/TN", TASK_NAME, "/F"]
        res = subprocess.run(cmd, capture_output=True, text=True, creationflags=0x08000000)
        return res.returncode == 0, res.stderr.strip() or res.stdout.strip()
    except Exception as exc:
        return False, str(exc)


# ---------------------------------------------------------------------------
# Win32 DWM, Power, Uptime & Window Interop
# ---------------------------------------------------------------------------

class ACCENT_POLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_int),
        ("AccentFlags", ctypes.c_int),
        ("GradientColor", ctypes.c_uint),
        ("AnimationId", ctypes.c_int),
    ]


class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.POINTER(ACCENT_POLICY)),
        ("SizeOfData", ctypes.c_size_t),
    ]


class UNSIGNED_RATIO(ctypes.Structure):
    _fields_ = [("uiNumerator", ctypes.c_uint32), ("uiDenominator", ctypes.c_uint32)]


class DWM_TIMING_INFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint32),
        ("rateRefresh", UNSIGNED_RATIO),
        ("qpcRefreshPeriod", ctypes.c_uint64),
        ("rateCompose", UNSIGNED_RATIO),
        ("qpcVBlank", ctypes.c_uint64),
        ("cRefresh", ctypes.c_uint64),
        ("cDXRefresh", ctypes.c_uint32),
        ("qpcCompose", ctypes.c_uint64),
        ("cFrame", ctypes.c_uint64),
        ("cDXPresent", ctypes.c_uint32),
        ("cRefreshFrame", ctypes.c_uint64),
        ("cFrameSubmitted", ctypes.c_uint64),
        ("cDXPresentSubmitted", ctypes.c_uint32),
        ("cFrameConfirmed", ctypes.c_uint64),
        ("cDXPresentConfirmed", ctypes.c_uint32),
        ("cRefreshConfirmed", ctypes.c_uint64),
        ("cDXRefreshConfirmed", ctypes.c_uint32),
        ("cFramesLate", ctypes.c_uint64),
        ("cFramesOutstanding", ctypes.c_uint32),
        ("cFrameDisplayed", ctypes.c_uint64),
        ("qpcFrameDisplayed", ctypes.c_uint64),
        ("cRefreshFrameDisplayed", ctypes.c_uint64),
        ("cFrameComplete", ctypes.c_uint64),
        ("qpcFrameComplete", ctypes.c_uint64),
        ("cFramePending", ctypes.c_uint64),
        ("qpcFramePending", ctypes.c_uint64),
        ("cFramesDisplayed", ctypes.c_uint64),
        ("cFramesComplete", ctypes.c_uint64),
        ("cFramesPending", ctypes.c_uint64),
        ("cFramesAvailable", ctypes.c_uint64),
        ("cFramesDropped", ctypes.c_uint64),
        ("cFramesMissed", ctypes.c_uint64),
        ("cRefreshNextDisplayed", ctypes.c_uint64),
        ("cRefreshNextPresented", ctypes.c_uint64),
        ("cRefreshesDisplayed", ctypes.c_uint64),
        ("cRefreshesPresented", ctypes.c_uint64),
        ("cRefreshStarted", ctypes.c_uint64),
        ("cPixelsReceived", ctypes.c_uint64),
        ("cPixelsDrawn", ctypes.c_uint64),
        ("cBuffersEmpty", ctypes.c_uint64),
    ]


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_byte),
        ("BatteryFlag", ctypes.c_byte),
        ("BatteryLifePercent", ctypes.c_byte),
        ("SystemStatusFlag", ctypes.c_byte),
        ("BatteryLifeTime", wintypes.DWORD),
        ("BatteryFullLifeTime", wintypes.DWORD),
    ]


def get_root_hwnd(root: tk.Tk) -> int:
    hwnd = root.winfo_id()
    if sys.platform == "win32":
        try:
            parent = ctypes.windll.user32.GetAncestor(hwnd, 2)
            if parent:
                return parent
        except Exception:
            pass
    return hwnd


def apply_win11_dwm_effects(root: tk.Tk, enable_acrylic: bool, bg_hex: str, alpha: float):
    if sys.platform != "win32":
        return
    try:
        hwnd = get_root_hwnd(root)
        pref = ctypes.c_int(2)  # DWMWCP_ROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref)
        )
        set_wca = getattr(ctypes.windll.user32, "SetWindowCompositionAttribute", None)
        if set_wca is not None:
            policy = ACCENT_POLICY()
            if enable_acrylic:
                a_byte = max(0x28, min(0xEE, int(alpha * 255)))
                policy.AccentState = 4  # ACCENT_ENABLE_ACRYLICBLURBEHIND
                policy.AccentFlags = 2
                policy.GradientColor = hex_to_abgr(bg_hex, a_byte)
            else:
                policy.AccentState = 0
            data = WINDOWCOMPOSITIONATTRIBDATA()
            data.Attribute = 19
            data.Data = ctypes.pointer(policy)
            data.SizeOfData = ctypes.sizeof(policy)
            set_wca(hwnd, ctypes.byref(data))
    except Exception:
        pass


def set_click_through(root: tk.Tk, enabled: bool):
    if sys.platform != "win32":
        return
    try:
        hwnd = get_root_hwnd(root)
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        WS_EX_TRANSPARENT = 0x00000020
        u32 = ctypes.windll.user32
        style = u32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style = (style | WS_EX_LAYERED | WS_EX_TRANSPARENT) if enabled else (style & ~WS_EX_TRANSPARENT)
        u32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
    except Exception:
        pass


def get_system_uptime_str() -> str:
    if sys.platform != "win32":
        return ""
    try:
        ms = ctypes.windll.kernel32.GetTickCount64()
        total_min = int(ms // 60000)
        days, rem = divmod(total_min, 1440)
        hrs, mins = divmod(rem, 60)
        if days > 0:
            return f"{days}d {hrs}h"
        return f"{hrs}h {mins:02d}m"
    except Exception:
        return ""


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


def get_ram_status_win32() -> tuple[float | None, float | None, float | None]:
    """Return (percent_used, used_gb, total_gb) via Win32 GlobalMemoryStatusEx."""
    if sys.platform != "win32":
        return None, None, None
    try:
        ms = MEMORYSTATUSEX()
        ms.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)) and ms.ullTotalPhys > 0:
            total_gb = ms.ullTotalPhys / (1024.0 ** 3)
            avail_gb = ms.ullAvailPhys / (1024.0 ** 3)
            used_gb = max(0.0, total_gb - avail_gb)
            pct = (used_gb / total_gb) * 100.0
            return pct, used_gb, total_gb
    except Exception:
        pass
    return None, None, None


class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * 32),
        ("dmSpecVersion", wintypes.WORD),
        ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD),
        ("dmDriverExtra", wintypes.WORD),
        ("dmFields", wintypes.DWORD),
        ("dmPositionX", wintypes.LONG),
        ("dmPositionY", wintypes.LONG),
        ("dmDisplayOrientation", wintypes.DWORD),
        ("dmDisplayFixedOutput", wintypes.DWORD),
        ("dmColor", ctypes.c_short),
        ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short),
        ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short),
        ("dmFormName", wintypes.WCHAR * 32),
        ("dmLogPixels", wintypes.WORD),
        ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD),
        ("dmPelsHeight", wintypes.DWORD),
        ("dmDisplayFlags", wintypes.DWORD),
        ("dmDisplayFrequency", wintypes.DWORD),
        ("dmICMMethod", wintypes.DWORD),
        ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD),
        ("dmDitherType", wintypes.DWORD),
        ("dmReserved1", wintypes.DWORD),
        ("dmReserved2", wintypes.DWORD),
        ("dmPanningWidth", wintypes.DWORD),
        ("dmPanningHeight", wintypes.DWORD),
    ]


def get_display_hz_win32() -> float | None:
    if sys.platform != "win32":
        return None
    try:
        dm = DEVMODEW()
        dm.dmSize = ctypes.sizeof(DEVMODEW)
        if ctypes.windll.user32.EnumDisplaySettingsW(None, -1, ctypes.byref(dm)):
            if dm.dmDisplayFrequency > 1:
                return float(dm.dmDisplayFrequency)
    except Exception:
        pass
    return None


def get_battery_str() -> str:
    if sys.platform != "win32":
        return ""
    try:
        sps = SYSTEM_POWER_STATUS()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(sps)):
            if sps.BatteryFlag != 128 and 0 <= sps.BatteryLifePercent <= 100:
                plug = "⚡" if sps.ACLineStatus == 1 else ""
                return f"BAT {sps.BatteryLifePercent}%{plug}"
    except Exception:
        pass
    return ""


def get_power_plan_name() -> str:
    if sys.platform != "win32":
        return ""
    try:
        res = subprocess.run(
            ["powercfg", "/getactivescheme"],
            capture_output=True,
            text=True,
            timeout=2,
            creationflags=0x08000000,
        )
        m = re.search(r"\(([^)]+)\)", res.stdout or "")
        return m.group(1) if m else ""
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# DWM & UI Responsiveness Monitor
# ---------------------------------------------------------------------------

class ResponsivenessMonitor:
    """
    Measures Windows UI message-queue round-trip latency and DWM composition
    frame health (late/dropped frames per second, refresh rate, frame time).
    """

    def __init__(self):
        self._last_late: int | None = None
        self._last_dropped: int | None = None
        self._last_time: float | None = None
        self._smoothed_pct: float = 100.0

    def sample(self) -> dict[str, float | None]:
        out: dict[str, float | None] = {
            "cpu_resp": 100.0,
            "ui_latency_ms": 0.0,
            "dwm_late": 0.0,
            "dwm_dropped": 0.0,
            "refresh_hz": None,
            "compose_ms": None,
        }
        if sys.platform != "win32":
            return out

        try:
            u32 = ctypes.windll.user32
            target = u32.GetShellWindow() or u32.FindWindowW("Shell_TrayWnd", None) or u32.GetDesktopWindow()
            result = ctypes.c_ulong(0)
            t0 = time.perf_counter()
            ok = u32.SendMessageTimeoutW(target, 0x0000, 0, 0, 0x0003, 250, ctypes.byref(result))
            msg_ms = (time.perf_counter() - t0) * 1000.0 if ok else 250.0
            out["ui_latency_ms"] = msg_ms

            now = time.perf_counter()
            dt = max(0.1, now - self._last_time) if self._last_time else 1.0
            late_rate = 0.0
            drop_rate = 0.0

            try:
                info = DWM_TIMING_INFO()
                info.cbSize = ctypes.sizeof(DWM_TIMING_INFO)
                if ctypes.windll.dwmapi.DwmGetCompositionTimingInfo(None, ctypes.byref(info)) == 0:
                    if info.rateRefresh.uiDenominator > 0:
                        hz = info.rateRefresh.uiNumerator / info.rateRefresh.uiDenominator
                        if hz > 1:
                            out["refresh_hz"] = hz
                            out["compose_ms"] = 1000.0 / hz
                    if self._last_late is not None:
                        late_rate = max(0, int(info.cFramesLate) - self._last_late) / dt
                    if self._last_dropped is not None:
                        drop_rate = max(0, int(info.cFramesDropped) - self._last_dropped) / dt
                    self._last_late = int(info.cFramesLate)
                    self._last_dropped = int(info.cFramesDropped)
            except Exception:
                pass

            if out["refresh_hz"] is None:
                hz_fb = get_display_hz_win32()
                if hz_fb is not None:
                    out["refresh_hz"] = hz_fb
                    out["compose_ms"] = 1000.0 / hz_fb

            self._last_time = now
            out["dwm_late"] = late_rate
            out["dwm_dropped"] = drop_rate

            effective_ms = msg_ms + min(late_rate, 20.0) * 3.5 + min(drop_rate, 20.0) * 7.5
            raw_pct = 100.0 * math.exp(-0.014 * max(0.0, effective_ms - 1.5))
            raw_pct = max(0.0, min(100.0, raw_pct))
            self._smoothed_pct = self._smoothed_pct * 0.45 + raw_pct * 0.55
            out["cpu_resp"] = self._smoothed_pct
        except Exception:
            pass
        return out


# ---------------------------------------------------------------------------
# Hardware Sensor Reader (Domain-Aware OpenComputer)
# ---------------------------------------------------------------------------

class SensorReader:
    def __init__(self, domains: set[str]):
        from HardwareMonitor.Hardware import HardwareType, SensorType
        from HardwareMonitor.Util import OpenComputer

        self.HardwareType = HardwareType
        self.SensorType = SensorType
        self.resp_monitor = ResponsivenessMonitor()
        self._computer_lock = threading.Lock()
        self.domains: set[str] = set()
        self.computer = None
        self.OpenComputer = OpenComputer
        self.device_names: dict[str, str] = {}
        self._logged_gpu_temps: bool = False
        self.reconfigure_domains(domains)

    def reconfigure_domains(self, domains: set[str]):
        wanted = {d for d in domains if d != "dwm"}
        if wanted == self.domains and self.computer is not None:
            return
        with self._computer_lock:
            if self.computer is not None:
                try:
                    self.computer.Close()
                except Exception:
                    pass
            self.domains = wanted
            self.computer = self.OpenComputer(
                cpu="cpu" in wanted,
                gpu="gpu" in wanted,
                memory="memory" in wanted,
                motherboard="motherboard" in wanted,
                storage="storage" in wanted,
                network="network" in wanted,
            )

    def read_all(self) -> dict[str, float | None]:
        data: dict[str, float | None] = {d[0]: None for d in STAT_DEFINITIONS}
        data.update(
            {
                "ram_used_gb": None,
                "ram_total_gb": None,
                "vram_used_gb": None,
                "vram_total_gb": None,
            }
        )
        data.update(self.resp_monitor.sample())

        with self._computer_lock:
            if self.computer is None:
                return data
            self.computer.Update()
            gpu_prio = -1

            for hw in self.computer.Hardware:
                htype = hw.HardwareType

                if htype == self.HardwareType.Cpu:
                    self.device_names["cpu"] = str(hw.Name)
                    data["cpu_temp"] = self._pick_cpu_temp(hw)
                    data["cpu_usage"] = self._pick_sensor(hw, self.SensorType.Load, ("CPU Total",))
                    data["cpu_power"] = self._pick_sensor(
                        hw, self.SensorType.Power, ("CPU Package", "Package", "CPU Cores")
                    )
                    clocks = [
                        float(s.Value) for s in self._get_sensors(hw, self.SensorType.Clock)
                        if "Core" in s.Name and float(s.Value) > 0
                    ]
                    if clocks:
                        data["cpu_clock"] = (sum(clocks) / len(clocks)) / 1000.0
                        data["cpu_boost"] = max(clocks) / 1000.0

                elif htype == self.HardwareType.Memory:
                    if "virtual" not in str(hw.Name).lower():
                        self.device_names["memory"] = str(hw.Name)
                        mem_load = self._pick_sensor(hw, self.SensorType.Load, ("Memory",))
                        used = self._pick_sensor(hw, self.SensorType.Data, ("Memory Used",))
                        avail = self._pick_sensor(hw, self.SensorType.Data, ("Memory Available",))
                        if mem_load is not None:
                            data["ram_usage"] = mem_load
                        if used is not None and avail is not None:
                            data["ram_used_gb"] = used
                            data["ram_total_gb"] = used + avail
                            if data["ram_usage"] is None and data["ram_total_gb"] > 0:
                                data["ram_usage"] = (used / data["ram_total_gb"]) * 100.0

                elif htype in (
                    self.HardwareType.GpuNvidia,
                    self.HardwareType.GpuAmd,
                    self.HardwareType.GpuIntel,
                ):
                    temp = self._pick_sensor(hw, self.SensorType.Temperature, ("GPU Core",))
                    usage = self._pick_sensor(hw, self.SensorType.Load, ("GPU Core", "D3D 3D"))
                    prio = 2 if htype in (self.HardwareType.GpuNvidia, self.HardwareType.GpuAmd) else 1
                    if (temp is not None or usage is not None) and prio > gpu_prio:
                        gpu_prio = prio
                        self.device_names["gpu"] = str(hw.Name)
                        data["gpu_temp"] = temp
                        if not self._logged_gpu_temps:
                            self._logged_gpu_temps = True
                            t_sensors = self._get_sensors(hw, self.SensorType.Temperature)
                            logging.info(
                                "GPU temperature sensors on %s: %s",
                                hw.Name,
                                [(str(s.Name), round(float(s.Value), 1)) for s in t_sensors],
                            )
                        data["gpu_hotspot"] = self._pick_gpu_hotspot(hw)
                        data["gpu_mem_temp"] = self._pick_sensor(
                            hw, self.SensorType.Temperature, ("GPU Memory Junction", "Memory")
                        )
                        data["gpu_usage"] = usage
                        data["gpu_power"] = self._pick_sensor(
                            hw, self.SensorType.Power, ("GPU Package", "GPU Power", "GPU Core")
                        )
                        data["gpu_clock"] = self._pick_sensor(hw, self.SensorType.Clock, ("GPU Core",))
                        data["gpu_mem_clock"] = self._pick_sensor(hw, self.SensorType.Clock, ("GPU Memory",))
                        data["gpu_fan"] = self._pick_sensor(
                            hw, self.SensorType.Control, ("GPU Fan", "GPU Fan 1")
                        )
                        v_load = self._pick_sensor(hw, self.SensorType.Load, ("GPU Memory",))
                        v_used = self._pick_sensor(hw, self.SensorType.SmallData, ("GPU Memory Used",))
                        v_tot = self._pick_sensor(hw, self.SensorType.SmallData, ("GPU Memory Total",))
                        if v_used is not None and v_tot is not None and v_tot > 0:
                            data["vram_used_gb"] = v_used / 1024.0
                            data["vram_total_gb"] = v_tot / 1024.0
                            data["vram_usage"] = (v_used / v_tot) * 100.0
                        elif v_load is not None:
                            data["vram_usage"] = v_load

                elif htype == self.HardwareType.Motherboard:
                    self.device_names["motherboard"] = str(hw.Name)
                    mb_t = self._pick_sensor(hw, self.SensorType.Temperature, ("Temperature #1", "System", "Chipset"))
                    if mb_t is not None and data["mb_temp"] is None:
                        data["mb_temp"] = mb_t
                    cpu_f = self._pick_sensor(hw, self.SensorType.Fan, ("Fan #1", "CPU Fan", "CPU"))
                    if cpu_f is not None and data["cpu_fan"] is None:
                        data["cpu_fan"] = cpu_f

                elif htype == self.HardwareType.Storage:
                    dt = self._pick_sensor(hw, self.SensorType.Temperature, ("Temperature", "Composite"))
                    if dt is not None and (data["drive_temp"] is None or dt > data["drive_temp"]):
                        data["drive_temp"] = dt
                        self.device_names["storage"] = str(hw.Name)
                    rr = self._pick_sensor(hw, self.SensorType.Throughput, ("Read Rate",))
                    wr = self._pick_sensor(hw, self.SensorType.Throughput, ("Write Rate",))
                    if rr is not None:
                        data["disk_read"] = (data["disk_read"] or 0.0) + (rr / 1048576.0)
                    if wr is not None:
                        data["disk_write"] = (data["disk_write"] or 0.0) + (wr / 1048576.0)

                elif htype == self.HardwareType.Network:
                    dl = self._pick_sensor(hw, self.SensorType.Throughput, ("Download Speed",))
                    ul = self._pick_sensor(hw, self.SensorType.Throughput, ("Upload Speed",))
                    if dl is not None:
                        data["net_down"] = (data["net_down"] or 0.0) + (dl / 1024.0)
                    if ul is not None:
                        data["net_up"] = (data["net_up"] or 0.0) + (ul / 1024.0)

        if data["ram_usage"] is None or data["ram_used_gb"] is None or data["ram_total_gb"] is None:
            r_pct, r_used, r_tot = get_ram_status_win32()
            if r_pct is not None:
                data["ram_usage"] = data["ram_usage"] if data["ram_usage"] is not None else r_pct
                data["ram_used_gb"] = data["ram_used_gb"] if data["ram_used_gb"] is not None else r_used
                data["ram_total_gb"] = data["ram_total_gb"] if data["ram_total_gb"] is not None else r_tot
                self.device_names.setdefault("memory", "System RAM")

        return data

    def _get_sensors(self, hw, sensor_type) -> list:
        sensors = [s for s in hw.Sensors if s.SensorType == sensor_type and s.Value is not None]
        for sub in hw.SubHardware:
            sensors.extend(s for s in sub.Sensors if s.SensorType == sensor_type and s.Value is not None)
        return sensors

    def _pick_sensor(self, hw, sensor_type, preferred_names: tuple[str, ...]) -> float | None:
        sensors = self._get_sensors(hw, sensor_type)
        if not sensors:
            return None
        for target in preferred_names:
            for s in sensors:
                if s.Name == target:
                    return float(s.Value)
        for target in preferred_names:
            tl = target.lower()
            for s in sensors:
                if tl in s.Name.lower():
                    return float(s.Value)
        return None

    def _pick_gpu_hotspot(self, hw) -> float | None:
        sensors = self._get_sensors(hw, self.SensorType.Temperature)
        if not sensors:
            return None
        preferred = ("GPU Hot Spot", "GPU Hotspot", "Hot Spot", "HotSpot", "Hotspot", "Junction")
        for target in preferred:
            tl = target.lower()
            for s in sensors:
                nl = str(s.Name).lower()
                if "memory" in nl:
                    continue
                if nl == tl:
                    return float(s.Value)
        matches = []
        for s in sensors:
            nl = str(s.Name).lower()
            if "memory" in nl:
                continue
            if any(k in nl for k in ("hot spot", "hotspot", "junction")):
                matches.append(float(s.Value))
        return max(matches) if matches else None

    def _pick_cpu_temp(self, hw) -> float | None:
        sensors = self._get_sensors(hw, self.SensorType.Temperature)
        if not sensors:
            return None
        for target in ("Core (Tctl/Tdie)", "Tctl/Tdie", "CPU Package", "Package", "Core Max", "CCD1 (Tdie)"):
            for s in sensors:
                if s.Name == target:
                    return float(s.Value)
        cores = [float(s.Value) for s in sensors if "Core" in s.Name]
        return sum(cores) / len(cores) if cores else float(sensors[0].Value)

    def close(self):
        with self._computer_lock:
            try:
                if self.computer is not None:
                    self.computer.Close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Statistics & Sparkline History Ring Buffers
# ---------------------------------------------------------------------------

class StatTracker:
    def __init__(self, history_len: int = 36):
        self._lock = threading.Lock()
        self._stats: dict[str, dict] = {}
        self._history: dict[str, collections.deque] = {}
        self._history_len = history_len

    def record(self, key: str, value: float | None):
        if value is None:
            return
        with self._lock:
            entry = self._stats.get(key)
            now_str = time.strftime("%H:%M:%S")
            if entry is None:
                self._stats[key] = {
                    "min": value,
                    "max": value,
                    "sum": value,
                    "count": 1.0,
                    "peak_time": now_str,
                }
            else:
                if value < entry["min"]:
                    entry["min"] = value
                if value > entry["max"]:
                    entry["max"] = value
                    entry["peak_time"] = now_str
                entry["sum"] += value
                entry["count"] += 1.0
            dq = self._history.get(key)
            if dq is None:
                dq = collections.deque(maxlen=self._history_len)
                self._history[key] = dq
            dq.append(value)

    def get(self, key: str) -> tuple[float | None, float | None, float | None, str]:
        with self._lock:
            entry = self._stats.get(key)
            if not entry or entry["count"] <= 0:
                return None, None, None, ""
            return entry["min"], entry["max"], entry["sum"] / entry["count"], entry["peak_time"]

    def get_history(self, key: str) -> list[float]:
        with self._lock:
            dq = self._history.get(key)
            return list(dq) if dq else []

    def reset(self):
        with self._lock:
            self._stats.clear()
            self._history.clear()


# ---------------------------------------------------------------------------
# Hover Tooltip Helper
# ---------------------------------------------------------------------------

class Tooltip:
    def __init__(self, parent: tk.Widget, text_fn):
        self.parent = parent
        self.text_fn = text_fn
        self._win: tk.Toplevel | None = None
        parent.bind("<Enter>", self._show, add="+")
        parent.bind("<Leave>", self._hide, add="+")

    def _show(self, event):
        text = self.text_fn()
        if not text:
            return
        self._hide()
        win = tk.Toplevel(self.parent)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#383C46", padx=1, pady=1)
        lbl = tk.Label(
            win,
            text=text,
            font=("Segoe UI", 8),
            fg="#F1F3F4",
            bg="#1C1F26",
            justify="left",
            padx=8,
            pady=5,
        )
        lbl.pack()
        win.update_idletasks()
        win.geometry(f"+{event.x_root + 12}+{event.y_root + 14}")
        win.deiconify()
        self._win = win

    def _hide(self, _event=None):
        if self._win is not None:
            try:
                self._win.destroy()
            except Exception:
                pass
            self._win = None


# ---------------------------------------------------------------------------
# HSV Color Wheel Dialog
# ---------------------------------------------------------------------------

class ColorWheelDialog(tk.Toplevel):
    def __init__(self, parent, title: str, initial_hex: str, on_pick):
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.configure(bg="#1A1D24", padx=14, pady=12)
        self._on_pick = on_pick

        init_hex = normalize_hex(initial_hex, "#3B82F6")
        r, g, b = int(init_hex[1:3], 16) / 255.0, int(init_hex[3:5], 16) / 255.0, int(init_hex[5:7], 16) / 255.0
        self._h, self._s, self._v = colorsys.rgb_to_hsv(r, g, b)

        self._wheel_size = 180
        self._radius = self._wheel_size // 2 - 4

        self.canvas = tk.Canvas(self, width=self._wheel_size, height=self._wheel_size, bg="#1A1D24", highlightthickness=0)
        self.canvas.pack(pady=(0, 8))
        self._draw_wheel()
        self.canvas.bind("<Button-1>", self._on_wheel_drag)
        self.canvas.bind("<B1-Motion>", self._on_wheel_drag)

        val_row = tk.Frame(self, bg="#1A1D24")
        val_row.pack(fill="x", pady=(0, 8))
        tk.Label(val_row, text="Brightness", font=("Segoe UI", 9), fg="#D1D5DB", bg="#1A1D24").pack(side="left")
        self.val_scale = tk.Scale(
            val_row, from_=0, to=100, orient="horizontal", showvalue=False,
            bg="#1A1D24", fg="#F1F3F4", troughcolor="#2B303B", highlightthickness=0,
            length=120, command=self._on_val_change,
        )
        self.val_scale.set(int(self._v * 100))
        self.val_scale.pack(side="right")

        hex_row = tk.Frame(self, bg="#1A1D24")
        hex_row.pack(fill="x", pady=(0, 10))
        self.swatch = tk.Label(hex_row, width=4, bg=init_hex, relief="solid", bd=1)
        self.swatch.pack(side="left", padx=(0, 8))
        self.hex_var = tk.StringVar(value=init_hex)
        entry = tk.Entry(
            hex_row, textvariable=self.hex_var, font=("Cascadia Mono", 10),
            bg="#262A34", fg="#F1F3F4", insertbackground="#F1F3F4", relief="flat", width=10,
        )
        entry.pack(side="left", padx=(0, 6))
        entry.bind("<Return>", lambda _e: self._apply_hex_entry())
        tk.Button(
            hex_row, text="Apply Hex", font=("Segoe UI", 8, "bold"),
            bg="#32363F", fg="#F1F3F4", relief="flat", padx=8, command=self._apply_hex_entry,
        ).pack(side="right")

        tk.Button(
            self, text="Done", font=("Segoe UI", 9, "bold"),
            bg="#3B82F6", fg="#FFFFFF", relief="flat", padx=14, pady=4, command=self.destroy,
        ).pack(anchor="e")
        self._update_cursor()

    def _draw_wheel(self):
        cx = cy = self._wheel_size // 2
        r_max = self._radius
        img = tk.PhotoImage(width=self._wheel_size, height=self._wheel_size)
        rows = []
        for y in range(self._wheel_size):
            dy = y - cy
            row = []
            for x in range(self._wheel_size):
                dx = x - cx
                dist = math.hypot(dx, dy)
                if dist <= r_max:
                    rr, gg, bb = colorsys.hsv_to_rgb((math.atan2(dy, dx) / (2.0 * math.pi)) % 1.0, dist / r_max, 1.0)
                    row.append(f"#{int(rr * 255):02x}{int(gg * 255):02x}{int(bb * 255):02x}")
                else:
                    row.append("#1A1D24")
            rows.append("{" + " ".join(row) + "}")
        img.put(" ".join(rows))
        self._wheel_img = img
        self.canvas.create_image(0, 0, anchor="nw", image=self._wheel_img)

    def _update_cursor(self):
        self.canvas.delete("cursor")
        cx = cy = self._wheel_size // 2
        px = cx + math.cos(self._h * 2.0 * math.pi) * (self._s * self._radius)
        py = cy + math.sin(self._h * 2.0 * math.pi) * (self._s * self._radius)
        self.canvas.create_oval(px - 5, py - 5, px + 5, py + 5, outline="#FFFFFF", width=2, tags="cursor")

    def _emit_color(self):
        rr, gg, bb = colorsys.hsv_to_rgb(self._h, self._s, self._v)
        hx = f"#{int(rr * 255):02X}{int(gg * 255):02X}{int(bb * 255):02X}"
        self.hex_var.set(hx)
        self.swatch.configure(bg=hx)
        self._on_pick(hx)

    def _on_wheel_drag(self, event):
        cx = cy = self._wheel_size // 2
        dx, dy = event.x - cx, event.y - cy
        self._s = min(1.0, math.hypot(dx, dy) / self._radius)
        self._h = (math.atan2(dy, dx) / (2.0 * math.pi)) % 1.0
        self._update_cursor()
        self._emit_color()

    def _on_val_change(self, val):
        self._v = float(val) / 100.0
        self._emit_color()

    def _apply_hex_entry(self):
        hx = normalize_hex(self.hex_var.get(), "")
        if not hx:
            return
        r, g, b = int(hx[1:3], 16) / 255.0, int(hx[3:5], 16) / 255.0, int(hx[5:7], 16) / 255.0
        self._h, self._s, self._v = colorsys.rgb_to_hsv(r, g, b)
        self.val_scale.set(int(self._v * 100))
        self._update_cursor()
        self.swatch.configure(bg=hx)
        self._on_pick(hx)


# ---------------------------------------------------------------------------
# Tabbed Settings Studio (Replaces the Oversized Flat Right-Click Menu)
# ---------------------------------------------------------------------------

class SettingsDialog(tk.Toplevel):
    def __init__(self, widget: "CGPUTemperatureWidget"):
        super().__init__(widget.root)
        self.widget = widget
        self.title(f"{APP_NAME} v{APP_VERSION} — Settings")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.configure(bg="#181B22", padx=12, pady=12)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Dark.TNotebook", background="#181B22", borderwidth=0)
        style.configure("Dark.TNotebook.Tab", background="#232732", foreground="#D1D5DB", padding=(12, 6))
        style.map("Dark.TNotebook.Tab", background=[("selected", "#3B82F6")], foreground=[("selected", "#FFFFFF")])

        nb = ttk.Notebook(self, style="Dark.TNotebook")
        nb.pack(fill="both", expand=True)

        self._tab_sensors = tk.Frame(nb, bg="#181B22", padx=12, pady=10)
        self._tab_layout = tk.Frame(nb, bg="#181B22", padx=12, pady=10)
        self._tab_theme = tk.Frame(nb, bg="#181B22", padx=12, pady=10)
        self._tab_alerts = tk.Frame(nb, bg="#181B22", padx=12, pady=10)

        nb.add(self._tab_sensors, text="Sensors")
        nb.add(self._tab_layout, text="Layout")
        nb.add(self._tab_theme, text="Theme & Colors")
        nb.add(self._tab_alerts, text="Alerts & Behavior")

        self._build_sensors_tab()
        self._build_layout_tab()
        self._build_theme_tab()
        self._build_alerts_tab()

        footer = tk.Frame(self, bg="#181B22")
        footer.pack(fill="x", pady=(10, 0))
        tk.Label(footer, text="Changes apply live and save automatically.", font=("Segoe UI", 8), fg="#9CA3AF", bg="#181B22").pack(side="left")
        tk.Button(
            footer, text="Close", font=("Segoe UI", 9, "bold"),
            bg="#3B82F6", fg="#FFFFFF", relief="flat", padx=14, pady=4, command=self.destroy,
        ).pack(side="right")

    def _chk(self, parent, text, var, cmd):
        return tk.Checkbutton(
            parent, text=text, variable=var, command=cmd,
            bg="#181B22", fg="#F1F3F4", selectcolor="#262A34",
            activebackground="#181B22", activeforeground="#F1F3F4",
            font=("Segoe UI", 9),
        )

    # --- Tab 1: Sensors ---
    def _build_sensors_tab(self):
        left = tk.Frame(self._tab_sensors, bg="#181B22")
        left.pack(side="left", fill="both", expand=True, padx=(0, 14))

        self._sensor_vars: dict[str, tk.BooleanVar] = {}
        enabled = self.widget.cfg.get("enabled_stats", DEFAULT_ENABLED_STATS)

        grid_col = 0
        for g_idx, group_name in enumerate(STAT_GROUPS):
            col_frame = tk.Frame(left, bg="#181B22")
            col_frame.grid(row=g_idx // 2, column=g_idx % 2, sticky="nw", padx=(0, 14), pady=(0, 8))
            tk.Label(col_frame, text=group_name, font=("Segoe UI", 8, "bold"), fg="#60A5FA", bg="#181B22").pack(anchor="w")
            for key, label, _kind, grp, _dom, _def in STAT_DEFINITIONS:
                if grp == group_name:
                    var = tk.BooleanVar(value=bool(enabled.get(key, False)))
                    self._sensor_vars[key] = var
                    self._chk(col_frame, label, var, lambda k=key, v=var: self._set_sensor(k, v.get())).pack(anchor="w")

        quick = tk.Frame(left, bg="#181B22")
        quick.grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        for text, mode in (("Default", "default"), ("Minimal", "minimal"), ("Select All", "all")):
            tk.Button(
                quick, text=text, font=("Segoe UI", 8), bg="#262A34", fg="#F1F3F4",
                relief="flat", padx=8, pady=3, command=lambda m=mode: self._apply_sensor_preset(m),
            ).pack(side="left", padx=(0, 6))

        # Row Order pane
        right = tk.Frame(self._tab_sensors, bg="#181B22")
        right.pack(side="right", fill="y")
        tk.Label(right, text="Display Order", font=("Segoe UI", 8, "bold"), fg="#60A5FA", bg="#181B22").pack(anchor="w")
        self._order_lb = tk.Listbox(
            right, height=14, width=16, bg="#232732", fg="#F1F3F4",
            selectbackground="#3B82F6", relief="flat", font=("Segoe UI", 9),
        )
        self._order_lb.pack(pady=(4, 6))
        self._reload_order_list()

        btns = tk.Frame(right, bg="#181B22")
        btns.pack(fill="x")
        tk.Button(btns, text="↑ Up", font=("Segoe UI", 8), bg="#262A34", fg="#F1F3F4", relief="flat", command=lambda: self._move_order(-1)).pack(side="left", expand=True, fill="x", padx=(0, 2))
        tk.Button(btns, text="↓ Down", font=("Segoe UI", 8), bg="#262A34", fg="#F1F3F4", relief="flat", command=lambda: self._move_order(1)).pack(side="right", expand=True, fill="x", padx=(2, 0))

    def _reload_order_list(self):
        self._order_lb.delete(0, "end")
        for key in self.widget.cfg.get("stat_order", DEFAULT_STAT_ORDER):
            if key in STAT_META:
                self._order_lb.insert("end", f"{STAT_META[key][1]}")

    def _move_order(self, delta: int):
        sel = self._order_lb.curselection()
        if not sel:
            return
        idx = sel[0]
        order = self.widget.cfg.setdefault("stat_order", list(DEFAULT_STAT_ORDER))
        new_idx = idx + delta
        if 0 <= new_idx < len(order):
            order[idx], order[new_idx] = order[new_idx], order[idx]
            self._reload_order_list()
            self._order_lb.selection_set(new_idx)
            self.widget.apply_theme_and_layout(rebuild=True)
            save_config(self.widget.cfg)

    def _set_sensor(self, key: str, val: bool):
        self.widget.cfg.setdefault("enabled_stats", dict(DEFAULT_ENABLED_STATS))[key] = bool(val)
        self.widget.sync_sensor_domains()
        self.widget.apply_theme_and_layout(rebuild=True)
        save_config(self.widget.cfg)

    def _apply_sensor_preset(self, mode: str):
        enabled = self.widget.cfg.setdefault("enabled_stats", dict(DEFAULT_ENABLED_STATS))
        for key, _lbl, _k, _g, _d, default_on in STAT_DEFINITIONS:
            if mode == "all":
                val = True
            elif mode == "minimal":
                val = key in ("cpu_temp", "gpu_temp", "cpu_usage", "gpu_usage")
            else:
                val = default_on
            enabled[key] = val
            self._sensor_vars[key].set(val)
        self.widget.sync_sensor_domains()
        self.widget.apply_theme_and_layout(rebuild=True)
        save_config(self.widget.cfg)

    # --- Tab 2: Layout ---
    def _build_layout_tab(self):
        cfg = self.widget.cfg
        tk.Label(self._tab_layout, text="Layout Mode (Width & Columns)", font=("Segoe UI", 9, "bold"), fg="#60A5FA", bg="#181B22").pack(anchor="w")
        lm_frame = tk.Frame(self._tab_layout, bg="#181B22")
        lm_frame.pack(fill="x", pady=(4, 10))
        self._layout_var = tk.StringVar(value=str(cfg.get("layout_mode", "auto")))
        for val, text in LAYOUT_MODES:
            tk.Radiobutton(
                lm_frame, text=text, variable=self._layout_var, value=val,
                bg="#181B22", fg="#F1F3F4", selectcolor="#262A34",
                activebackground="#181B22", activeforeground="#F1F3F4",
                command=self._apply_layout_opts,
            ).pack(side="left", padx=(0, 8))

        cols = tk.Frame(self._tab_layout, bg="#181B22")
        cols.pack(fill="x", pady=(0, 10))
        self._mma_var = tk.BooleanVar(value=bool(cfg.get("show_min_max_avg", True)))
        self._bars_var = tk.BooleanVar(value=bool(cfg.get("show_bars", True)))
        self._spark_var = tk.BooleanVar(value=bool(cfg.get("show_sparklines", False)))
        self._footer_var = tk.BooleanVar(value=bool(cfg.get("show_footer", True)))
        self._compact_var = tk.BooleanVar(value=bool(cfg.get("compact_mode", False)))
        self._fahr_var = tk.BooleanVar(value=bool(cfg.get("fahrenheit", False)))

        self._chk(cols, "Show Min / Max / Avg Columns", self._mma_var, self._apply_layout_opts).grid(row=0, column=0, sticky="w", padx=(0, 18))
        self._chk(cols, "Show Usage Progress Bars", self._bars_var, self._apply_layout_opts).grid(row=0, column=1, sticky="w")
        self._chk(cols, "Show Inline Sparkline Graphs", self._spark_var, self._apply_layout_opts).grid(row=1, column=0, sticky="w", padx=(0, 18))
        self._chk(cols, "Show System Footer (Uptime / Plan)", self._footer_var, self._apply_layout_opts).grid(row=1, column=1, sticky="w")
        self._chk(cols, "Compact Mode (Double-Click)", self._compact_var, self._apply_layout_opts).grid(row=2, column=0, sticky="w", padx=(0, 18))
        self._chk(cols, "Use Fahrenheit (°F)", self._fahr_var, self._apply_layout_opts).grid(row=2, column=1, sticky="w")

        scale_row = tk.Frame(self._tab_layout, bg="#181B22")
        scale_row.pack(fill="x", pady=(6, 4))
        tk.Label(scale_row, text="UI Scale", font=("Segoe UI", 9), fg="#D1D5DB", bg="#181B22").pack(side="left")
        self._scale_lbl = tk.Label(scale_row, text=f"{int(float(cfg.get('ui_scale', 1.0)) * 100)}%", font=("Cascadia Mono", 9), fg="#60A5FA", bg="#181B22", width=5)
        self._scale_lbl.pack(side="right")
        self._scale_var = tk.IntVar(value=int(float(cfg.get("ui_scale", 1.0)) * 100))
        tk.Scale(
            scale_row, from_=70, to=200, orient="horizontal", showvalue=False,
            variable=self._scale_var, bg="#181B22", troughcolor="#2B303B",
            highlightthickness=0, length=240, command=self._on_scale_change,
        ).pack(side="right", padx=8)

        font_row = tk.Frame(self._tab_layout, bg="#181B22")
        font_row.pack(fill="x", pady=(6, 4))
        tk.Label(font_row, text="Value Font:", font=("Segoe UI", 9), fg="#D1D5DB", bg="#181B22").pack(side="left")
        self._font_var = tk.StringVar(value=str(cfg.get("value_font", "Cascadia Mono")))
        for fn in FONT_CHOICES:
            tk.Radiobutton(
                font_row, text=fn, variable=self._font_var, value=fn,
                bg="#181B22", fg="#F1F3F4", selectcolor="#262A34",
                activebackground="#181B22", command=self._apply_layout_opts,
            ).pack(side="left", padx=(8, 0))

    def _apply_layout_opts(self):
        cfg = self.widget.cfg
        cfg["layout_mode"] = self._layout_var.get()
        cfg["show_min_max_avg"] = bool(self._mma_var.get())
        cfg["show_bars"] = bool(self._bars_var.get())
        cfg["show_sparklines"] = bool(self._spark_var.get())
        cfg["show_footer"] = bool(self._footer_var.get())
        cfg["compact_mode"] = bool(self._compact_var.get())
        cfg["fahrenheit"] = bool(self._fahr_var.get())
        cfg["value_font"] = self._font_var.get()
        self.widget.apply_theme_and_layout(rebuild=True)
        save_config(cfg)

    def _on_scale_change(self, val):
        pct = int(val)
        self._scale_lbl.configure(text=f"{pct}%")
        self.widget.cfg["ui_scale"] = round(pct / 100.0, 2)
        self.widget.apply_theme_and_layout(rebuild=False)
        save_config(self.widget.cfg)

    # --- Tab 3: Theme & Colors ---
    def _build_theme_tab(self):
        cfg = self.widget.cfg
        tk.Label(self._tab_theme, text="Presets", font=("Segoe UI", 8, "bold"), fg="#60A5FA", bg="#181B22").pack(anchor="w")
        prow = tk.Frame(self._tab_theme, bg="#181B22")
        prow.pack(fill="x", pady=(4, 8))
        self._preset_frame = prow
        self._render_preset_buttons()

        self._color_rows: dict[str, tuple[tk.Label, tk.StringVar]] = {}
        for key, title in (
            ("bg_color", "Background Color"),
            ("border_color", "Border Color"),
            ("label_color", "Label Text Color"),
            ("value_color", "Value Text Color"),
            ("warn_color", "Warm / Caution Color"),
            ("crit_color", "Hot / Critical Color"),
        ):
            self._add_color_row(key, title)

        opts = tk.Frame(self._tab_theme, bg="#181B22")
        opts.pack(fill="x", pady=(8, 4))
        self._border_var = tk.BooleanVar(value=bool(cfg.get("border_enabled", True)))
        self._border_accent_var = tk.BooleanVar(value=bool(cfg.get("border_use_accent", True)))
        self._acrylic_var = tk.BooleanVar(value=bool(cfg.get("acrylic_blur", True)))
        self._bg_accent_var = tk.BooleanVar(value=bool(cfg.get("use_accent_color", False)))
        self._trans_var = tk.BooleanVar(value=bool(cfg.get("transparent_bg", False)))

        self._chk(opts, "Show Border", self._border_var, self._sync_theme_opts).grid(row=0, column=0, sticky="w", padx=(0, 12))
        self._chk(opts, "Border = Windows Accent", self._border_accent_var, self._sync_theme_opts).grid(row=0, column=1, sticky="w", padx=(0, 12))
        self._chk(opts, "Acrylic Glass Blur", self._acrylic_var, self._sync_theme_opts).grid(row=0, column=2, sticky="w")
        self._chk(opts, "Windows Accent Background", self._bg_accent_var, self._sync_theme_opts).grid(row=1, column=0, sticky="w", columnspan=2)
        self._chk(opts, "Text-Only Transparent", self._trans_var, self._sync_theme_opts).grid(row=1, column=2, sticky="w")

        op_row = tk.Frame(self._tab_theme, bg="#181B22")
        op_row.pack(fill="x", pady=(6, 0))
        tk.Label(op_row, text="Opacity:", font=("Segoe UI", 9), fg="#D1D5DB", bg="#181B22").pack(side="left")
        self._alpha_var = tk.IntVar(value=int(float(cfg.get("alpha", 0.84)) * 100))
        tk.Scale(
            op_row, from_=20, to=100, orient="horizontal", showvalue=True,
            variable=self._alpha_var, bg="#181B22", fg="#F1F3F4", troughcolor="#2B303B",
            highlightthickness=0, length=180, command=self._on_alpha_change,
        ).pack(side="left", padx=8)
        tk.Label(op_row, text="Border px:", font=("Segoe UI", 9), fg="#D1D5DB", bg="#181B22").pack(side="left", padx=(10, 4))
        self._bw_var = tk.IntVar(value=int(cfg.get("border_width", 1)))
        for px in (1, 2, 3):
            tk.Radiobutton(
                op_row, text=str(px), variable=self._bw_var, value=px,
                bg="#181B22", fg="#F1F3F4", selectcolor="#262A34",
                activebackground="#181B22", command=self._sync_theme_opts,
            ).pack(side="left")

    def _render_preset_buttons(self):
        for w in self._preset_frame.winfo_children():
            w.destroy()
        all_presets = dict(THEME_PRESETS)
        all_presets.update(self.widget.cfg.get("custom_presets", {}))
        for name in all_presets:
            tk.Button(
                self._preset_frame, text=name, font=("Segoe UI", 8),
                bg="#262A34", fg="#F1F3F4", relief="flat", padx=7, pady=3,
                command=lambda n=name: self._apply_preset(n),
            ).pack(side="left", padx=(0, 4))

    def _add_color_row(self, key: str, title: str):
        cur = normalize_hex(str(self.widget.cfg.get(key, "#3B82F6")))
        row = tk.Frame(self._tab_theme, bg="#181B22")
        row.pack(fill="x", pady=2)
        tk.Label(row, text=title, width=20, anchor="w", font=("Segoe UI", 9), fg="#E5E7EB", bg="#181B22").pack(side="left")
        swatch = tk.Label(row, width=3, bg=cur, relief="solid", bd=1)
        swatch.pack(side="left", padx=(4, 6))
        var = tk.StringVar(value=cur)
        entry = tk.Entry(row, textvariable=var, width=9, font=("Cascadia Mono", 9), bg="#262A34", fg="#F1F3F4", relief="flat")
        entry.pack(side="left", padx=(0, 6))
        entry.bind("<Return>", lambda _e, k=key, v=var, s=swatch: self._set_color(k, v.get(), s, v))
        tk.Button(
            row, text="Color Wheel…", font=("Segoe UI", 8), bg="#262A34", fg="#F1F3F4", relief="flat", padx=8,
            command=lambda k=key, t=title, v=var, s=swatch: ColorWheelDialog(self, t, v.get(), lambda hx: self._set_color(k, hx, s, v)),
        ).pack(side="right")
        self._color_rows[key] = (swatch, var)

    def _set_color(self, key: str, raw: str, swatch: tk.Label, var: tk.StringVar):
        hx = normalize_hex(raw, "")
        if not hx:
            return
        var.set(hx)
        swatch.configure(bg=hx)
        if key == "bg_color":
            self.widget.cfg["use_accent_color"] = False
            self.widget.cfg["transparent_bg"] = False
            self._bg_accent_var.set(False)
            self._trans_var.set(False)
        elif key == "border_color":
            self.widget.cfg["border_use_accent"] = False
            self._border_accent_var.set(False)
        self.widget.cfg[key] = hx
        self.widget.apply_theme_and_layout(rebuild=False)
        save_config(self.widget.cfg)

    def _sync_theme_opts(self):
        cfg = self.widget.cfg
        cfg["border_enabled"] = bool(self._border_var.get())
        cfg["border_use_accent"] = bool(self._border_accent_var.get())
        cfg["acrylic_blur"] = bool(self._acrylic_var.get())
        cfg["use_accent_color"] = bool(self._bg_accent_var.get())
        cfg["transparent_bg"] = bool(self._trans_var.get())
        cfg["border_width"] = int(self._bw_var.get())
        if cfg["transparent_bg"]:
            cfg["use_accent_color"] = False
            self._bg_accent_var.set(False)
        self.widget.apply_theme_and_layout(rebuild=False)
        save_config(cfg)

    def _on_alpha_change(self, val):
        self.widget.cfg["alpha"] = round(int(val) / 100.0, 2)
        self.widget.apply_theme_and_layout(rebuild=False)
        save_config(self.widget.cfg)

    def _apply_preset(self, name: str):
        all_presets = dict(THEME_PRESETS)
        all_presets.update(self.widget.cfg.get("custom_presets", {}))
        preset = all_presets.get(name)
        if not preset:
            return
        self.widget.cfg.update(preset)
        self._border_var.set(bool(self.widget.cfg.get("border_enabled", True)))
        self._border_accent_var.set(bool(self.widget.cfg.get("border_use_accent", True)))
        self._acrylic_var.set(bool(self.widget.cfg.get("acrylic_blur", True)))
        self._bg_accent_var.set(bool(self.widget.cfg.get("use_accent_color", False)))
        self._trans_var.set(bool(self.widget.cfg.get("transparent_bg", False)))
        self._bw_var.set(int(self.widget.cfg.get("border_width", 1)))
        self._alpha_var.set(int(float(self.widget.cfg.get("alpha", 0.84)) * 100))
        for k, (swatch, var) in self._color_rows.items():
            hx = normalize_hex(str(self.widget.cfg.get(k, "#3B82F6")))
            swatch.configure(bg=hx)
            var.set(hx)
        self.widget.apply_theme_and_layout(rebuild=False)
        save_config(self.widget.cfg)

    # --- Tab 4: Alerts & Behavior ---
    def _build_alerts_tab(self):
        cfg = self.widget.cfg
        th = tk.Frame(self._tab_alerts, bg="#181B22")
        th.pack(fill="x", pady=(0, 8))
        tk.Label(th, text="Warm Temp (°C):", font=("Segoe UI", 9), fg="#D1D5DB", bg="#181B22").grid(row=0, column=0, sticky="w", pady=3)
        self._warn_c = tk.StringVar(value=str(int(cfg.get("warn_temp_c", 75))))
        tk.Entry(th, textvariable=self._warn_c, width=6, bg="#262A34", fg="#F1F3F4", relief="flat").grid(row=0, column=1, padx=6)

        tk.Label(th, text="Hot Temp (°C):", font=("Segoe UI", 9), fg="#D1D5DB", bg="#181B22").grid(row=0, column=2, sticky="w", padx=(12, 0))
        self._crit_c = tk.StringVar(value=str(int(cfg.get("crit_temp_c", 88))))
        tk.Entry(th, textvariable=self._crit_c, width=6, bg="#262A34", fg="#F1F3F4", relief="flat").grid(row=0, column=3, padx=6)

        tk.Label(th, text="Low UI Resp (%):", font=("Segoe UI", 9), fg="#D1D5DB", bg="#181B22").grid(row=1, column=0, sticky="w", pady=3)
        self._warn_resp = tk.StringVar(value=str(int(cfg.get("warn_resp_pct", 80))))
        tk.Entry(th, textvariable=self._warn_resp, width=6, bg="#262A34", fg="#F1F3F4", relief="flat").grid(row=1, column=1, padx=6)

        tk.Button(
            th, text="Apply Thresholds", font=("Segoe UI", 8, "bold"),
            bg="#32363F", fg="#F1F3F4", relief="flat", padx=8, command=self._apply_thresholds,
        ).grid(row=1, column=2, columnspan=2, sticky="e", padx=6)

        rr = tk.Frame(self._tab_alerts, bg="#181B22")
        rr.pack(fill="x", pady=(6, 8))
        tk.Label(rr, text="Polling Interval:", font=("Segoe UI", 9), fg="#D1D5DB", bg="#181B22").pack(side="left")
        self._int_var = tk.DoubleVar(value=float(cfg.get("interval_sec", 1.0)))
        for sec in REFRESH_RATES:
            tk.Radiobutton(
                rr, text=f"{sec:g}s", variable=self._int_var, value=sec,
                bg="#181B22", fg="#F1F3F4", selectcolor="#262A34",
                activebackground="#181B22", command=self._apply_behavior,
            ).pack(side="left", padx=(8, 0))

        self._toast_var = tk.BooleanVar(value=bool(cfg.get("toast_alerts", False)))
        self._top_var = tk.BooleanVar(value=bool(cfg.get("topmost", True)))
        self._lock_var = tk.BooleanVar(value=bool(cfg.get("locked", False)))
        self._ghost_var = tk.BooleanVar(value=bool(cfg.get("click_through", False)))
        self._auto_var = tk.BooleanVar(value=is_autostart_enabled())

        for text, var, cmd in (
            ("Overheat Toast Alert (Tray Notification)", self._toast_var, self._apply_behavior),
            ("Always on Top", self._top_var, self._apply_behavior),
            ("Lock Position", self._lock_var, self._apply_behavior),
            ("Click-Through (Ghost Mode)", self._ghost_var, self._apply_behavior),
            ("Start with Windows (Task Scheduler)", self._auto_var, self._toggle_auto),
        ):
            self._chk(self._tab_alerts, text, var, cmd).pack(anchor="w", pady=1)

        tk.Button(
            self._tab_alerts, text="Reset Min / Max / Avg Stats", font=("Segoe UI", 8, "bold"),
            bg="#262A34", fg="#F1F3F4", relief="flat", padx=10, pady=4,
            command=self.widget.reset_stats,
        ).pack(anchor="w", pady=(10, 0))

    def _apply_thresholds(self):
        try:
            self.widget.cfg["warn_temp_c"] = float(self._warn_c.get())
            self.widget.cfg["crit_temp_c"] = float(self._crit_c.get())
            self.widget.cfg["warn_resp_pct"] = float(self._warn_resp.get())
            self.widget.update_labels()
            save_config(self.widget.cfg)
        except ValueError:
            pass

    def _apply_behavior(self):
        cfg = self.widget.cfg
        cfg["interval_sec"] = float(self._int_var.get())
        cfg["toast_alerts"] = bool(self._toast_var.get())
        cfg["topmost"] = bool(self._top_var.get())
        cfg["locked"] = bool(self._lock_var.get())
        cfg["click_through"] = bool(self._ghost_var.get())
        self.widget.root.attributes("-topmost", cfg["topmost"])
        set_click_through(self.widget.root, cfg["click_through"])
        save_config(cfg)

    def _toggle_auto(self):
        ok, msg = set_autostart(bool(self._auto_var.get()))
        if not ok and msg:
            show_error_box(APP_NAME, f"Task Scheduler error:\n{msg}")
            self._auto_var.set(is_autostart_enabled())


# ---------------------------------------------------------------------------
# Native Win32 System Tray Icon (with Toast/Balloon Alerts)
# ---------------------------------------------------------------------------

class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
    ]


WNDPROCTYPE = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROCTYPE),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HICON),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


class TrayIcon:
    WM_TRAY = 0x8000 + 42

    def __init__(self, widget: "CGPUTemperatureWidget"):
        self.widget = widget
        self._hwnd = None
        self._nid = None
        self._wndproc_ref = None
        if sys.platform == "win32":
            threading.Thread(target=self._run, daemon=True).start()

    def _load_icon(self) -> int:
        u32 = ctypes.windll.user32
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        ico = base / "cg-pu-temp-widget.ico"
        if ico.exists():
            h = u32.LoadImageW(0, str(ico), 1, 16, 16, 0x00000010)
            if h:
                return h
        return u32.LoadIconW(0, 32512)

    def _run(self):
        u32, k32, s32 = ctypes.windll.user32, ctypes.windll.kernel32, ctypes.windll.shell32
        u32.DefWindowProcW.restype = ctypes.c_ssize_t
        u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

        def wndproc(hwnd, msg, wparam, lparam):
            if msg == self.WM_TRAY:
                if lparam in (0x0202, 0x0203):
                    self.widget.root.after(0, self.widget.bring_to_front)
                elif lparam == 0x0205:
                    self._show_popup(hwnd)
                return 0
            if msg == 0x0111:
                cmd = wparam & 0xFFFF
                actions = {
                    1: self.widget.bring_to_front,
                    2: self.widget.open_settings,
                    3: self.widget.toggle_compact,
                    4: self.widget.toggle_click_through,
                    5: self.widget.reset_stats,
                    6: self.widget.request_quit,
                }
                if cmd in actions:
                    self.widget.root.after(0, actions[cmd])
                return 0
            return u32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc_ref = WNDPROCTYPE(wndproc)
        hinst = k32.GetModuleHandleW(None)
        cls_name = f"CgPuTray_{os.getpid()}"
        wc = WNDCLASSW(lpfnWndProc=self._wndproc_ref, hInstance=hinst, lpszClassName=cls_name)
        u32.RegisterClassW(ctypes.byref(wc))
        self._hwnd = u32.CreateWindowExW(0, cls_name, APP_NAME, 0, 0, 0, 0, 0, 0, 0, hinst, 0)
        if not self._hwnd:
            return

        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        nid.uFlags = 0x0007
        nid.uCallbackMessage = self.WM_TRAY
        nid.hIcon = self._load_icon()
        nid.szTip = f"{APP_NAME} v{APP_VERSION}"
        self._nid = nid
        s32.Shell_NotifyIconW(0x0000, ctypes.byref(nid))

        msg = wintypes.MSG()
        while u32.GetMessageW(ctypes.byref(msg), 0, 0, 0) > 0:
            u32.TranslateMessage(ctypes.byref(msg))
            u32.DispatchMessageW(ctypes.byref(msg))

    def _show_popup(self, hwnd):
        u32 = ctypes.windll.user32
        hm = u32.CreatePopupMenu()
        u32.AppendMenuW(hm, 0, 1, "Bring to Front")
        u32.AppendMenuW(hm, 0, 2, "Settings…")
        u32.AppendMenuW(hm, 0x0008 if self.widget.cfg.get("compact_mode") else 0, 3, "Compact Mode")
        u32.AppendMenuW(hm, 0x0008 if self.widget.cfg.get("click_through") else 0, 4, "Click-Through (Ghost Mode)")
        u32.AppendMenuW(hm, 0, 5, "Reset Min / Max / Avg")
        u32.AppendMenuW(hm, 0x0800, 0, None)
        u32.AppendMenuW(hm, 0, 6, "Exit")
        pt = wintypes.POINT()
        u32.GetCursorPos(ctypes.byref(pt))
        u32.SetForegroundWindow(hwnd)
        u32.TrackPopupMenu(hm, 0, pt.x, pt.y, 0, hwnd, None)
        u32.DestroyMenu(hm)

    def notify(self, title: str, body: str):
        if sys.platform != "win32" or self._nid is None:
            return
        try:
            self._nid.uFlags = 0x0010  # NIF_INFO
            self._nid.szInfoTitle = title[:63]
            self._nid.szInfo = body[:255]
            self._nid.dwInfoFlags = 0x0002  # NIIF_WARNING
            ctypes.windll.shell32.Shell_NotifyIconW(0x0001, ctypes.byref(self._nid))
        except Exception:
            pass

    def remove(self):
        if sys.platform == "win32" and self._nid is not None:
            try:
                ctypes.windll.shell32.Shell_NotifyIconW(0x0002, ctypes.byref(self._nid))
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Main Widget Controller (Dynamic Multi-Column + Flicker-Free Scaling)
# ---------------------------------------------------------------------------

class CGPUTemperatureWidget:
    def __init__(self, root: tk.Tk, reader: SensorReader):
        self.root = root
        self.reader = reader
        self.cfg = load_config()
        self.tracker = StatTracker(history_len=36)

        self._drag_start_x = 0
        self._drag_start_y = 0
        self._resize_start_x = 0
        self._resize_start_y = 0
        self._resize_start_scale = 1.0

        self._stop_event = threading.Event()
        self._after_id: str | None = None
        self._lock = threading.Lock()
        self._latest_data: dict[str, float | None] = {}
        self._light_bg = False
        self._menu_win: tk.Toplevel | None = None
        self._settings_win: SettingsDialog | None = None
        self._last_alert_ts = 0.0
        self._power_plan_cache = ""
        self._power_plan_ts = 0.0

        self._row_widgets: dict[str, dict] = {}
        self._header_widgets: list[tk.Label] = []
        self._divider_widgets: list[tk.Frame] = []
        self._footer_lbl: tk.Label | None = None
        self._last_layout_sig = None

        self._setup_window()
        self._build_shell()
        self.apply_theme_and_layout(rebuild=True)
        self._bind_shell_events()

        self.root.update_idletasks()
        self.root.deiconify()
        self.root.lift()
        self._apply_dwm_and_clickthrough()

        self.tray = TrayIcon(self)
        threading.Thread(target=self._poll_loop, daemon=True).start()
        self._refresh_ui()

    def _setup_window(self):
        self.root.title(APP_NAME)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", bool(self.cfg.get("topmost", True)))
        vleft, vtop, vright, vbottom = get_virtual_screen_bounds(self.root)
        x = max(vleft, min(int(self.cfg.get("x", 40)), max(vleft, vright - 180)))
        y = max(vtop, min(int(self.cfg.get("y", 40)), max(vtop, vbottom - 80)))
        self.root.geometry(f"+{x}+{y}")

    def _build_shell(self):
        self.border_frame = tk.Frame(self.root, bd=0, highlightthickness=0)
        self.border_frame.pack(fill="both", expand=True)

        self.container = tk.Frame(self.border_frame, bd=0, highlightthickness=0)
        self.container.pack(fill="both", expand=True)

        self.grid_frame = tk.Frame(self.container, bd=0, highlightthickness=0)
        self.grid_frame.pack(fill="both", expand=True)

        self.footer_frame = tk.Frame(self.container, bd=0, highlightthickness=0)
        self.footer_frame.pack(fill="x", pady=(4, 0))
        self._footer_lbl = tk.Label(self.footer_frame, text="", anchor="w")
        self._footer_lbl.pack(side="left")

        self.grip = tk.Label(self.container, text="⋱", cursor="size_nw_se", bd=0)
        self.grip.place(relx=1.0, rely=1.0, anchor="se")

    def _active_stat_keys(self) -> list[str]:
        enabled = self.cfg.get("enabled_stats", DEFAULT_ENABLED_STATS)
        order = self.cfg.get("stat_order", DEFAULT_STAT_ORDER)
        active = [k for k in order if k in STAT_META and enabled.get(k, False)]
        if not active:
            active = ["cpu_temp", "gpu_temp"]
        if bool(self.cfg.get("compact_mode", False)):
            active = active[:4]
        return active

    def _compute_columns(self, count: int) -> int:
        mode = str(self.cfg.get("layout_mode", "auto"))
        if mode == "strip":
            return count
        if mode in ("1", "2", "3"):
            return max(1, min(int(mode), count))
        if count <= 6:
            return 1
        if count <= 12:
            return 2
        return 3

    def sync_sensor_domains(self):
        enabled = self.cfg.get("enabled_stats", DEFAULT_ENABLED_STATS)
        domains = {STAT_META[k][4] for k, on in enabled.items() if on and k in STAT_META}
        threading.Thread(target=self.reader.reconfigure_domains, args=(domains,), daemon=True).start()

    def _rebuild_grid(self):
        for w in self.grid_frame.winfo_children():
            w.destroy()
        self._row_widgets.clear()
        self._header_widgets.clear()
        self._divider_widgets.clear()

        active_keys = self._active_stat_keys()
        mode = str(self.cfg.get("layout_mode", "auto"))
        compact = bool(self.cfg.get("compact_mode", False))
        show_mma = bool(self.cfg.get("show_min_max_avg", True)) and not compact and mode != "strip"
        show_bars = bool(self.cfg.get("show_bars", True)) and not compact and mode != "strip"
        show_spark = bool(self.cfg.get("show_sparklines", False)) and not compact and mode != "strip"

        if mode == "strip":
            for i, key in enumerate(active_keys):
                _k, label_text, kind, _grp, _dom, _def = STAT_META[key]
                f = tk.Frame(self.grid_frame, bd=0, highlightthickness=0)
                f.grid(row=0, column=i * 2, sticky="w")
                lbl = tk.Label(f, text=label_text, anchor="w")
                lbl.pack(side="left", padx=(0, 4))
                val = tk.Label(f, text="--", anchor="w")
                val.pack(side="left")
                self._row_widgets[key] = {"kind": kind, "frame": f, "label": lbl, "value": val, "mma": {}, "bar": None, "spark": None}
                if i < len(active_keys) - 1:
                    sep = tk.Frame(self.grid_frame, width=1)
                    sep.grid(row=0, column=i * 2 + 1, sticky="ns", padx=8, pady=2)
                    self._divider_widgets.append(sep)
        else:
            num_cols = self._compute_columns(len(active_keys))
            per_col = math.ceil(len(active_keys) / num_cols)

            for c_idx in range(num_cols):
                slice_keys = active_keys[c_idx * per_col : (c_idx + 1) * per_col]
                if not slice_keys:
                    continue
                col_box = tk.Frame(self.grid_frame, bd=0, highlightthickness=0)
                col_box.grid(row=0, column=c_idx * 2, sticky="nw")

                row_i = 0
                if show_mma:
                    for col_j, txt, anc in ((0, "STAT", "w"), (1, "NOW", "e"), (2, "MIN", "e"), (3, "MAX", "e"), (4, "AVG", "e")):
                        hl = tk.Label(col_box, text=txt, anchor=anc)
                        hl.grid(row=0, column=col_j, sticky=anc, padx=(0, 8 if col_j < 4 else 0), pady=(0, 3))
                        self._header_widgets.append(hl)
                    row_i = 1

                for key in slice_keys:
                    _k, label_text, kind, _grp, _dom, _def = STAT_META[key]
                    lbl = tk.Label(col_box, text=label_text, anchor="w")
                    lbl.grid(row=row_i, column=0, sticky="w", padx=(0, 8))
                    val = tk.Label(col_box, text="--", anchor="e")
                    val.grid(row=row_i, column=1, sticky="e", padx=(0, 8 if show_mma else 0))

                    mma_labels = {}
                    if show_mma:
                        for col_j, sk in ((2, "min"), (3, "max"), (4, "avg")):
                            sl = tk.Label(col_box, text="--", anchor="e")
                            sl.grid(row=row_i, column=col_j, sticky="e", padx=(0, 8 if col_j < 4 else 0))
                            mma_labels[sk] = sl

                    spark = None
                    if show_spark:
                        col_j = 5 if show_mma else 2
                        spark = tk.Canvas(col_box, width=48, height=14, bd=0, highlightthickness=0)
                        spark.grid(row=row_i, column=col_j, sticky="e", padx=(8, 0))

                    bar = None
                    if show_bars and kind in ("percent", "ram", "vram"):
                        row_i += 1
                        span = (5 if show_mma else 2) + (1 if show_spark else 0)
                        bar = tk.Canvas(col_box, height=3, bd=0, highlightthickness=0)
                        bar.grid(row=row_i, column=0, columnspan=span, sticky="ew", pady=(1, 3))

                    self._row_widgets[key] = {
                        "kind": kind, "frame": col_box, "label": lbl, "value": val,
                        "mma": mma_labels, "bar": bar, "spark": spark,
                    }
                    Tooltip(lbl, lambda k=key: self._tooltip_text(k))
                    row_i += 1

                if c_idx < num_cols - 1:
                    sep = tk.Frame(self.grid_frame, width=1)
                    sep.grid(row=0, column=c_idx * 2 + 1, sticky="ns", padx=12, pady=2)
                    self._divider_widgets.append(sep)

        self._bind_recursive(self.grid_frame)

    def _tooltip_text(self, key: str) -> str:
        _k, label, kind, _grp, dom, _def = STAT_META[key]
        dev = self.reader.device_names.get(dom, dom.upper())
        mn, mx, av, peak_t = self.tracker.get(key)
        lines = [f"{label} — {dev}"]
        if mn is not None:
            lines.append(
                f"Min: {self._format_short(kind, mn)}  |  Max: {self._format_short(kind, mx)}  |  Avg: {self._format_short(kind, av)}"
            )
            if peak_t:
                lines.append(f"Peak recorded at {peak_t}")
        return "\n".join(lines)

    def _resolve_colors(self):
        transparent = bool(self.cfg.get("transparent_bg", False))
        use_accent = bool(self.cfg.get("use_accent_color", False))
        accent = get_windows_accent_color()

        if transparent:
            bg = TRANSPARENT_KEY
            self._light_bg = False
        elif use_accent:
            bg = accent
            self._light_bg = is_light_color(bg)
        else:
            bg = normalize_hex(str(self.cfg.get("bg_color", PILL_BG)), PILL_BG)
            self._light_bg = is_light_color(bg)

        if bool(self.cfg.get("border_enabled", True)) and not transparent:
            border_c = accent if bool(self.cfg.get("border_use_accent", True)) else normalize_hex(
                str(self.cfg.get("border_color", accent)), accent
            )
            border_w = max(1, min(4, int(self.cfg.get("border_width", 1))))
        else:
            border_c = bg
            border_w = 0

        if use_accent and self._light_bg:
            lbl_c, val_c, stat_c = "#1F2937", "#111827", "#374151"
        else:
            lbl_c = normalize_hex(str(self.cfg.get("label_color", "#D1D5DB")), "#D1D5DB")
            val_c = normalize_hex(str(self.cfg.get("value_color", "#F1F3F4")), "#F1F3F4")
            stat_c = blend_hex(lbl_c, bg if not transparent else "#14161A", 0.28)
        div_c = blend_hex(bg if not transparent else "#374151", "#FFFFFF", 0.16)
        return bg, border_c, border_w, lbl_c, val_c, stat_c, div_c, transparent

    def apply_theme_and_layout(self, rebuild: bool = False):
        if rebuild or not self._row_widgets:
            self._rebuild_grid()

        scale = max(0.7, min(2.2, float(self.cfg.get("ui_scale", 1.0))))
        bg, border_c, border_w, lbl_c, val_c, stat_c, div_c, transparent = self._resolve_colors()
        vfont = str(self.cfg.get("value_font", "Cascadia Mono"))

        font_hdr = ("Segoe UI", max(7, int(8 * scale)), "bold")
        font_lbl = ("Segoe UI", max(8, int(9.5 * scale)), "bold")
        font_val = (vfont, max(9, int(11 * scale)), "bold")
        font_stat = (vfont, max(7, int(8.5 * scale)))
        font_ftr = ("Segoe UI", max(7, int(7.5 * scale)))

        self.root.configure(bg=bg)
        self.border_frame.configure(bg=border_c, padx=border_w, pady=border_w)
        self.container.configure(bg=bg, padx=max(9, int(13 * scale)), pady=max(6, int(9 * scale)))
        self.grid_frame.configure(bg=bg)
        self.footer_frame.configure(bg=bg)
        self.grip.configure(bg=bg, fg=stat_c, font=("Segoe UI", max(8, int(9 * scale))))

        for sep in self._divider_widgets:
            sep.configure(bg=div_c)
        for hl in self._header_widgets:
            hl.configure(bg=bg, fg=stat_c, font=font_hdr)

        bar_bg = blend_hex(bg if not transparent else "#1F2937", "#FFFFFF", 0.10)
        for rw in self._row_widgets.values():
            rw["frame"].configure(bg=bg)
            rw["label"].configure(bg=bg, fg=lbl_c, font=font_lbl)
            rw["value"].configure(bg=bg, fg=val_c, font=font_val)
            for sl in rw["mma"].values():
                sl.configure(bg=bg, fg=stat_c, font=font_stat)
            if rw["bar"] is not None:
                rw["bar"].configure(bg=bar_bg, height=max(3, int(3.5 * scale)))
            if rw["spark"] is not None:
                rw["spark"].configure(bg=bg, width=max(36, int(50 * scale)), height=max(11, int(14 * scale)))

        show_footer = bool(self.cfg.get("show_footer", True)) and not bool(self.cfg.get("compact_mode", False)) and str(self.cfg.get("layout_mode", "auto")) != "strip"
        if show_footer:
            self.footer_frame.pack(fill="x", pady=(4, 0))
            self._footer_lbl.configure(bg=bg, fg=stat_c, font=font_ftr)
        else:
            self.footer_frame.pack_forget()

        alpha = max(0.20, min(1.0, float(self.cfg.get("alpha", 0.84))))
        self.root.attributes("-transparentcolor", TRANSPARENT_KEY if transparent else "")
        self.root.attributes("-alpha", alpha)

        self.root.update_idletasks()
        self.root.geometry(f"{self.root.winfo_reqwidth()}x{self.root.winfo_reqheight()}")
        self._apply_dwm_and_clickthrough()
        self.update_labels()

    def _apply_dwm_and_clickthrough(self):
        transparent = bool(self.cfg.get("transparent_bg", False))
        acrylic = bool(self.cfg.get("acrylic_blur", True)) and not transparent
        bg = get_windows_accent_color() if self.cfg.get("use_accent_color") else str(self.cfg.get("bg_color", PILL_BG))
        apply_win11_dwm_effects(self.root, acrylic, bg, float(self.cfg.get("alpha", 0.84)))
        set_click_through(self.root, bool(self.cfg.get("click_through", False)))

    # --- Event Binding, Drag & Smooth In-Place Resize ---

    def _bind_recursive(self, widget: tk.Widget):
        for w in widget.winfo_children():
            if isinstance(w, (tk.Label, tk.Frame, tk.Canvas)):
                w.bind("<ButtonPress-1>", self._on_drag_start)
                w.bind("<B1-Motion>", self._on_drag_motion)
                w.bind("<ButtonRelease-1>", self._on_drag_end)
                w.bind("<Double-Button-1>", lambda _e: self.toggle_compact())
                w.bind("<Button-3>", self._on_right_click)
            self._bind_recursive(w)

    def _bind_shell_events(self):
        for w in (self.root, self.border_frame, self.container, self.grid_frame, self.footer_frame, self._footer_lbl):
            w.bind("<ButtonPress-1>", self._on_drag_start)
            w.bind("<B1-Motion>", self._on_drag_motion)
            w.bind("<ButtonRelease-1>", self._on_drag_end)
            w.bind("<Double-Button-1>", lambda _e: self.toggle_compact())
            w.bind("<Button-3>", self._on_right_click)
        self.grip.bind("<ButtonPress-1>", self._on_resize_start)
        self.grip.bind("<B1-Motion>", self._on_resize_motion)
        self.grip.bind("<ButtonRelease-1>", self._on_resize_end)
        self.grip.bind("<Button-3>", self._on_right_click)

    def _on_drag_start(self, event):
        self._close_menu()
        if not self.cfg.get("locked"):
            self._drag_start_x = event.x_root - self.root.winfo_x()
            self._drag_start_y = event.y_root - self.root.winfo_y()

    def _on_drag_motion(self, event):
        if not self.cfg.get("locked"):
            self.root.geometry(f"+{event.x_root - self._drag_start_x}+{event.y_root - self._drag_start_y}")

    def _on_drag_end(self, _event):
        if not self.cfg.get("locked"):
            self.cfg["x"] = self.root.winfo_x()
            self.cfg["y"] = self.root.winfo_y()
            save_config(self.cfg)

    def _on_resize_start(self, event):
        self._close_menu()
        self._resize_start_x = event.x_root
        self._resize_start_y = event.y_root
        self._resize_start_scale = float(self.cfg.get("ui_scale", 1.0))

    def _on_resize_motion(self, event):
        delta = ((event.x_root - self._resize_start_x) + (event.y_root - self._resize_start_y)) * 0.5
        new_scale = max(0.70, min(2.20, self._resize_start_scale + delta / 220.0))
        if abs(new_scale - float(self.cfg.get("ui_scale", 1.0))) >= 0.03:
            self.cfg["ui_scale"] = round(new_scale, 2)
            self.apply_theme_and_layout(rebuild=False)

    def _on_resize_end(self, _event):
        save_config(self.cfg)

    # --- Slim Right-Click Menu ---

    def _on_right_click(self, event):
        self._show_menu(event.x_root, event.y_root)

    def _close_menu(self):
        if self._menu_win is not None:
            try:
                self._menu_win.destroy()
            except Exception:
                pass
            self._menu_win = None

    def _show_menu(self, x_root: int, y_root: int):
        self._close_menu()
        win = tk.Toplevel(self.root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#383C46", padx=1, pady=1)

        frame = tk.Frame(win, bg="#202227", padx=4, pady=4)
        frame.pack(fill="both", expand=True)

        def item(text, fn, checked=None):
            prefix = "✓  " if checked is True else "    "
            lbl = tk.Label(
                frame, text=f"{prefix}{text}", font=("Segoe UI", 9),
                fg="#F1F3F4", bg="#202227", anchor="w", padx=10, pady=5, cursor="hand2",
            )
            lbl.pack(fill="x")
            lbl.bind("<Enter>", lambda _e: lbl.configure(bg="#32363F"))
            lbl.bind("<Leave>", lambda _e: lbl.configure(bg="#202227"))
            lbl.bind("<Button-1>", lambda _e: (self._close_menu(), fn()))

        def sep():
            tk.Frame(frame, bg="#383C46", height=1).pack(fill="x", padx=6, pady=4)

        item("Settings…", self.open_settings)
        item("Compact Mode (Double-Click)", self.toggle_compact, checked=bool(self.cfg.get("compact_mode", False)))
        item(f"Opacity: {int(round(float(self.cfg.get('alpha', 0.84)) * 100))}% (cycle)", self._cycle_opacity)
        item("Lock Position", self._toggle_locked, checked=bool(self.cfg.get("locked", False)))
        item("Click-Through (Ghost Mode)", self.toggle_click_through, checked=bool(self.cfg.get("click_through", False)))
        sep()
        item("Reset Min / Max / Avg", self.reset_stats)
        sep()
        item("Exit", self.request_quit)

        win.update_idletasks()
        vleft, vtop, vright, vbottom = get_virtual_screen_bounds(self.root)
        px = max(vleft, min(x_root, max(vleft, vright - win.winfo_reqwidth() - 4)))
        py = max(vtop, min(y_root, max(vtop, vbottom - win.winfo_reqheight() - 4)))
        win.geometry(f"+{px}+{py}")
        win.deiconify()
        win.lift()
        win.focus_force()
        win.bind("<FocusOut>", lambda _e: self._close_menu())
        win.bind("<Escape>", lambda _e: self._close_menu())
        self._menu_win = win

    # --- Actions ---

    def open_settings(self):
        if self._settings_win is not None and self._settings_win.winfo_exists():
            self._settings_win.lift()
            return
        self._settings_win = SettingsDialog(self)

    def bring_to_front(self):
        if self.cfg.get("click_through"):
            self.cfg["click_through"] = False
            set_click_through(self.root, False)
            save_config(self.cfg)
        self.root.deiconify()
        self.root.lift()

    def toggle_compact(self):
        self.cfg["compact_mode"] = not bool(self.cfg.get("compact_mode", False))
        self.apply_theme_and_layout(rebuild=True)
        save_config(self.cfg)

    def toggle_click_through(self):
        self.cfg["click_through"] = not bool(self.cfg.get("click_through", False))
        set_click_through(self.root, self.cfg["click_through"])
        save_config(self.cfg)

    def _toggle_locked(self):
        self.cfg["locked"] = not bool(self.cfg.get("locked", False))
        save_config(self.cfg)

    def _cycle_opacity(self):
        cur = round(float(self.cfg.get("alpha", 0.84)), 2)
        vals = [v for _, v in OPACITY_LEVELS]
        self.cfg["alpha"] = vals[(vals.index(cur) + 1) % len(vals)] if cur in vals else vals[0]
        self.apply_theme_and_layout(rebuild=False)
        save_config(self.cfg)

    def reset_stats(self):
        self.tracker.reset()
        self.update_labels()

    # --- Polling & Formatting ---

    def _poll_loop(self):
        while not self._stop_event.is_set():
            try:
                data = self.reader.read_all()
                for key, _lbl, _k, _g, _d, _def in STAT_DEFINITIONS:
                    self.tracker.record(key, data.get(key))
                with self._lock:
                    self._latest_data = data
                self._check_overheat_alert(data)
            except Exception:
                if self._stop_event.is_set():
                    break
                logging.exception("Error reading sensors")
            self._stop_event.wait(max(0.5, float(self.cfg.get("interval_sec", 1.0))))

    def _check_overheat_alert(self, data: dict):
        if not self.cfg.get("toast_alerts", False):
            return
        now = time.time()
        if now - self._last_alert_ts < 60.0:
            return
        crit = float(self.cfg.get("crit_temp_c", 88.0))
        hot = []
        for k, name in (("cpu_temp", "CPU"), ("gpu_temp", "GPU")):
            v = data.get(k)
            if v is not None and v >= crit:
                hot.append(f"{name} {v:.0f}°C")
        if hot:
            self._last_alert_ts = now
            self.tray.notify(f"{APP_NAME} — High Temp", " / ".join(hot) + f" exceeded {crit:.0f}°C.")

    def _format_value(self, key: str, kind: str, val: float | None, data: dict) -> str:
        if val is None:
            return "--"
        if kind == "temperature":
            return f"{val * 9.0 / 5.0 + 32.0:.0f}°F" if self.cfg.get("fahrenheit") else f"{val:.0f}°C"
        if kind == "percent":
            return f"{val:.0f}%"
        if kind == "ram":
            u, t = data.get("ram_used_gb"), data.get("ram_total_gb")
            return f"{val:.0f}% ({u:.1f}/{t:.0f}G)" if (u is not None and t is not None) else f"{val:.0f}%"
        if kind == "vram":
            u, t = data.get("vram_used_gb"), data.get("vram_total_gb")
            return f"{val:.0f}% ({u:.1f}/{t:.0f}G)" if (u is not None and t is not None) else f"{val:.0f}%"
        if kind == "watt":
            return f"{val:.0f}W"
        if kind == "ghz":
            return f"{val:.2f}GHz"
        if kind == "mhz":
            return f"{val:.0f}MHz"
        if kind == "rpm":
            return f"{val:.0f}RPM"
        if kind == "ms":
            return f"{val:.1f}ms"
        if kind == "rate":
            return f"{val:.1f}/s"
        if kind == "hz":
            return f"{val:.0f}Hz"
        if kind == "mbs":
            return f"{val:.1f}MB/s"
        if kind == "net":
            return f"{val / 1024.0:.2f}MB/s" if val >= 1024.0 else f"{val:.0f}KB/s"
        return f"{val:.0f}"

    def _format_short(self, kind: str, val: float | None) -> str:
        if val is None:
            return "--"
        if kind == "temperature":
            return f"{val * 9.0 / 5.0 + 32.0:.0f}°" if self.cfg.get("fahrenheit") else f"{val:.0f}°"
        if kind in ("percent", "ram", "vram"):
            return f"{val:.0f}%"
        if kind == "watt":
            return f"{val:.0f}W"
        if kind == "ghz":
            return f"{val:.1f}G"
        if kind in ("mhz", "rpm", "hz"):
            return f"{val:.0f}"
        if kind in ("ms", "rate", "mbs"):
            return f"{val:.1f}"
        if kind == "net":
            return f"{val / 1024.0:.1f}M" if val >= 1024.0 else f"{val:.0f}K"
        return f"{val:.0f}"

    def _value_color(self, key: str, kind: str, val: float | None) -> str:
        default_c = "#111827" if (self.cfg.get("use_accent_color") and self._light_bg) else normalize_hex(
            str(self.cfg.get("value_color", "#F1F3F4")), "#F1F3F4"
        )
        if val is None:
            return "#6B7280"
        warn_col = normalize_hex(str(self.cfg.get("warn_color", "#FBBF24")), "#FBBF24")
        crit_col = normalize_hex(str(self.cfg.get("crit_color", "#F87171")), "#F87171")
        if kind == "temperature":
            if val >= float(self.cfg.get("crit_temp_c", 88.0)):
                return crit_col
            if val >= float(self.cfg.get("warn_temp_c", 75.0)):
                return warn_col
        elif key == "cpu_resp":
            if val < float(self.cfg.get("crit_resp_pct", 55.0)):
                return crit_col
            if val < float(self.cfg.get("warn_resp_pct", 80.0)):
                return warn_col
        elif kind in ("percent", "ram", "vram"):
            if val >= 92.0:
                return crit_col
            if val >= 80.0:
                return warn_col
        return default_c

    def update_labels(self):
        with self._lock:
            data = dict(self._latest_data)

        accent = get_windows_accent_color() if self.cfg.get("border_use_accent", True) else normalize_hex(
            str(self.cfg.get("border_color", "#3B82F6")), "#3B82F6"
        )

        for key, rw in self._row_widgets.items():
            kind = rw["kind"]
            val = data.get(key)
            col = self._value_color(key, kind, val)
            rw["value"].configure(text=self._format_value(key, kind, val, data), fg=col)

            if rw["mma"]:
                mn, mx, av, _pt = self.tracker.get(key)
                rw["mma"]["min"].configure(text=self._format_short(kind, mn))
                rw["mma"]["max"].configure(text=self._format_short(kind, mx))
                rw["mma"]["avg"].configure(text=self._format_short(kind, av))

            bar: tk.Canvas | None = rw["bar"]
            if bar is not None:
                bar.delete("fill")
                w = max(1, bar.winfo_width())
                h = max(1, bar.winfo_height())
                pct = max(0.0, min(100.0, val if val is not None else 0.0))
                fill_w = int(w * (pct / 100.0))
                if fill_w > 0:
                    bar_col = col if (key == "cpu_resp" and pct < 80.0) or pct >= 80.0 else accent
                    bar.create_rectangle(0, 0, fill_w, h, fill=bar_col, width=0, tags="fill")

            spark: tk.Canvas | None = rw["spark"]
            if spark is not None:
                spark.delete("line")
                hist = self.tracker.get_history(key)
                if len(hist) >= 2:
                    sw = max(10, int(spark.cget("width")))
                    sh = max(6, int(spark.cget("height")))
                    lo, hi = min(hist), max(hist)
                    span = max(1e-3, hi - lo)
                    pts = []
                    step = sw / max(1, len(hist) - 1)
                    for idx, v in enumerate(hist):
                        x = idx * step
                        y = sh - 2 - ((v - lo) / span) * (sh - 4)
                        pts.extend((x, y))
                    spark.create_line(*pts, fill=col if val is not None else accent, width=1.5, tags="line")

        if self.footer_frame.winfo_ismapped():
            now = time.time()
            if now - self._power_plan_ts > 30.0:
                self._power_plan_ts = now
                self._power_plan_cache = get_power_plan_name()
            parts = []
            up = get_system_uptime_str()
            if up:
                parts.append(f"UP {up}")
            if self._power_plan_cache:
                parts.append(self._power_plan_cache)
            bat = get_battery_str()
            if bat:
                parts.append(bat)
            self._footer_lbl.configure(text="  •  ".join(parts))

        # Keep window sized cleanly to fit widened text values (prevents clipping right columns)
        try:
            self.root.update_idletasks()
            req_w = self.root.winfo_reqwidth()
            req_h = self.root.winfo_reqheight()
            cur_w = self.root.winfo_width()
            cur_h = self.root.winfo_height()
            if req_w > cur_w or req_h > cur_h:
                self.root.geometry(f"{max(req_w, cur_w)}x{max(req_h, cur_h)}")
        except Exception:
            pass

    def _refresh_ui(self):
        if self._stop_event.is_set():
            return
        self.update_labels()
        self._after_id = self.root.after(500, self._refresh_ui)

    def request_quit(self):
        self._stop_event.set()
        self._close_menu()
        self.root.after(150, self.quit)

    def quit(self):
        self._stop_event.set()
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except Exception:
                pass
        try:
            self.cfg["x"] = self.root.winfo_x()
            self.cfg["y"] = self.root.winfo_y()
            save_config(self.cfg)
        except Exception:
            pass
        self.tray.remove()
        if sys.platform == "win32":
            try:
                ctypes.windll.user32.ShowWindow(get_root_hwnd(self.root), 0)
            except Exception:
                pass
        try:
            self.root.withdraw()
            self.root.destroy()
            self.root.quit()
        except Exception:
            pass
        closer = threading.Thread(target=self.reader.close, daemon=True)
        closer.start()
        closer.join(timeout=0.5)
        os._exit(0)


def main():
    setup_logging()
    logging.info("%s v%s starting. is_admin=%s", APP_NAME, APP_VERSION, is_admin())

    if "--no-elevate" not in sys.argv and "--elevated" not in sys.argv and not is_admin():
        if relaunch_as_admin():
            sys.exit(0)

    try:
        cfg = load_config()
        enabled = cfg.get("enabled_stats", DEFAULT_ENABLED_STATS)
        domains = {STAT_META[k][4] for k, on in enabled.items() if on and k in STAT_META}
        root = tk.Tk()
        reader = SensorReader(domains)
        app = CGPUTemperatureWidget(root, reader)
        root.protocol("WM_DELETE_WINDOW", app.quit)
        root.mainloop()
    except Exception:
        err = traceback.format_exc()
        logging.error("Unhandled exception:\n%s", err)
        show_error_box(
            f"{APP_NAME} Error",
            f"{APP_NAME} encountered an error:\n\n{err}\n\nLog saved to:\n{LOG_PATH}",
        )
        sys.exit(1)


if __name__ == "__main__":
    main()