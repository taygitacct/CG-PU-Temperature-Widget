"""
CG-PU Temperature Widget (v0.2.0)
Windows 11 Transparent Glass Hardware & UI Responsiveness Monitor
Uses PawnIO via LibreHardwareMonitorLib (HardwareMonitor Python package)
and Win32 DWM / UI latency probes.

Author: Gemini
"""

import colorsys
import ctypes
import ctypes.wintypes as wintypes
import json
import logging
import math
import os
import subprocess
import sys
import threading
import time
import traceback
import tkinter as tk
from pathlib import Path

if sys.platform == "win32":
    import winreg

APP_NAME = "CG-PU Temperature Widget"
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

STAT_DEFINITIONS = (
    ("cpu_temp", "CPU Temp", "temperature"),
    ("gpu_temp", "GPU Temp", "temperature"),
    ("cpu_usage", "CPU Usage", "percent"),
    ("gpu_usage", "GPU Usage", "percent"),
    ("ram_usage", "RAM Usage", "ram"),
    ("cpu_resp", "CPU Resp", "percent"),
    ("cpu_power", "CPU Power", "watt"),
    ("gpu_power", "GPU Power", "watt"),
    ("vram_usage", "VRAM Usage", "vram"),
    ("cpu_clock", "CPU Clock", "ghz"),
    ("gpu_clock", "GPU Clock", "mhz"),
    ("gpu_fan", "GPU Fan", "percent"),
)

DEFAULT_ENABLED_STATS = {
    "cpu_temp": True,
    "gpu_temp": True,
    "cpu_usage": True,
    "gpu_usage": True,
    "ram_usage": True,
    "cpu_resp": True,
    "cpu_power": True,
    "gpu_power": True,
    "vram_usage": False,
    "cpu_clock": False,
    "gpu_clock": False,
    "gpu_fan": False,
}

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
        "alpha": 0.82,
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
        "alpha": 0.85,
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
    "x": 40,
    "y": 40,
    "ui_scale": 1.0,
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
    "warn_color": "#FBBF24",
    "crit_color": "#F87171",
    "topmost": True,
    "locked": False,
    "click_through": False,
    "compact_mode": False,
    "fahrenheit": False,
    "interval_sec": 1.0,
    "alpha": 0.84,
    "show_min_max_avg": True,
    "show_bars": True,
    "enabled_stats": dict(DEFAULT_ENABLED_STATS),
}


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
            user32 = ctypes.windll.user32
            left = user32.GetSystemMetrics(76)
            top = user32.GetSystemMetrics(77)
            width = user32.GetSystemMetrics(78)
            height = user32.GetSystemMetrics(79)
            if width > 0 and height > 0:
                return left, top, left + width, top + height
        except Exception:
            pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def get_windows_accent_color() -> str:
    if sys.platform != "win32":
        return "#3B82F6"

    registry_sources = [
        (r"Software\Microsoft\Windows\DWM", "AccentColor"),
        (r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent", "AccentColorMenu"),
    ]
    for subkey, value_name in registry_sources:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as key:
                val, _ = winreg.QueryValueEx(key, value_name)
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
    r = int(c[0:2], 16)
    g = int(c[2:4], 16)
    b = int(c[4:6], 16)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0 > 0.58


def blend_hex(c1: str, c2: str, t: float) -> str:
    c1 = normalize_hex(c1)
    c2 = normalize_hex(c2)
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    return f"#{r:02X}{g:02X}{b:02X}"


def hex_to_abgr(hex_color: str, alpha_byte: int = 0xCC) -> int:
    c = normalize_hex(hex_color)
    r = int(c[1:3], 16)
    g = int(c[3:5], 16)
    b = int(c[5:7], 16)
    return (alpha_byte << 24) | (b << 16) | (g << 8) | r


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

        cwd = os.getcwd()
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, cwd, 1)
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
            res = subprocess.run(
                [
                    "schtasks",
                    "/Create",
                    "/TN",
                    TASK_NAME,
                    "/SC",
                    "ONLOGON",
                    "/RL",
                    "HIGHEST",
                    "/TR",
                    tr,
                    "/F",
                ],
                capture_output=True,
                text=True,
                creationflags=0x08000000,
            )
            return res.returncode == 0, res.stderr.strip() or res.stdout.strip()
        else:
            res = subprocess.run(
                ["schtasks", "/Delete", "/TN", TASK_NAME, "/F"],
                capture_output=True,
                text=True,
                creationflags=0x08000000,
            )
            return res.returncode == 0, res.stderr.strip() or res.stdout.strip()
    except Exception as exc:
        return False, str(exc)


def load_config() -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                enabled = loaded.pop("enabled_stats", None)
                cfg.update(loaded)
                if isinstance(enabled, dict):
                    cfg["enabled_stats"].update(enabled)
    except Exception:
        pass
    return cfg


def save_config(cfg: dict) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


# --- Win32 DWM & Window Helpers ---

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


def get_root_hwnd(root: tk.Tk) -> int:
    hwnd = root.winfo_id()
    if sys.platform == "win32":
        try:
            parent = ctypes.windll.user32.GetAncestor(hwnd, 2)  # GA_ROOT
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
        # DWMWA_WINDOW_CORNER_PREFERENCE = 33, DWMWCP_ROUND = 2
        pref = ctypes.c_int(2)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref)
        )

        # Acrylic blur via SetWindowCompositionAttribute
        user32 = ctypes.windll.user32
        set_wca = getattr(user32, "SetWindowCompositionAttribute", None)
        if set_wca is not None:
            policy = ACCENT_POLICY()
            if enable_acrylic:
                a_byte = max(0x28, min(0xEE, int(alpha * 255)))
                policy.AccentState = 4  # ACCENT_ENABLE_ACRYLICBLURBEHIND
                policy.AccentFlags = 2
                policy.GradientColor = hex_to_abgr(bg_hex, a_byte)
            else:
                policy.AccentState = 0  # ACCENT_DISABLED
                policy.AccentFlags = 0
                policy.GradientColor = 0
            data = WINDOWCOMPOSITIONATTRIBDATA()
            data.Attribute = 19  # WCA_ACCENT_POLICY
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
        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if enabled:
            style |= WS_EX_LAYERED | WS_EX_TRANSPARENT
        else:
            style &= ~WS_EX_TRANSPARENT
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
    except Exception:
        pass


class ResponsivenessMonitor:
    """
    Measures Windows UI / DWM subsystem responsiveness (100% = zero lag):
    1. SendMessageTimeoutW(WM_NULL) round-trip latency to the Windows shell UI thread.
    2. DwmGetCompositionTimingInfo late/dropped frame deltas.
    """

    def __init__(self):
        self._last_late: int | None = None
        self._last_dropped: int | None = None
        self._smoothed_pct: float = 100.0

    def sample(self) -> float | None:
        if sys.platform != "win32":
            return 100.0
        try:
            user32 = ctypes.windll.user32
            target = user32.GetShellWindow() or user32.FindWindowW("Shell_TrayWnd", None) or user32.GetDesktopWindow()

            result = ctypes.c_ulong(0)
            t0 = time.perf_counter()
            ok = user32.SendMessageTimeoutW(
                target,
                0x0000,  # WM_NULL
                0,
                0,
                0x0002 | 0x0001,  # SMTO_ABORTIFHUNG | SMTO_BLOCK
                250,
                ctypes.byref(result),
            )
            msg_ms = (time.perf_counter() - t0) * 1000.0
            if not ok:
                msg_ms = 250.0

            late_delta = 0
            dropped_delta = 0
            try:
                info = DWM_TIMING_INFO()
                info.cbSize = ctypes.sizeof(DWM_TIMING_INFO)
                hr = ctypes.windll.dwmapi.DwmGetCompositionTimingInfo(None, ctypes.byref(info))
                if hr == 0:
                    if self._last_late is not None:
                        late_delta = max(0, int(info.cFramesLate) - self._last_late)
                    if self._last_dropped is not None:
                        dropped_delta = max(0, int(info.cFramesDropped) - self._last_dropped)
                    self._last_late = int(info.cFramesLate)
                    self._last_dropped = int(info.cFramesDropped)
            except Exception:
                pass

            # Combine UI message queue latency + DWM late/dropped frame penalty
            effective_ms = msg_ms + min(late_delta, 10) * 4.0 + min(dropped_delta, 10) * 8.0
            raw_pct = 100.0 * math.exp(-0.014 * max(0.0, effective_ms - 1.5))
            raw_pct = max(0.0, min(100.0, raw_pct))

            self._smoothed_pct = self._smoothed_pct * 0.45 + raw_pct * 0.55
            return round(self._smoothed_pct, 1)
        except Exception:
            return None


class SensorReader:
    """Reads CPU, GPU, RAM, Power, Clocks, and Fans via LibreHardwareMonitorLib + PawnIO."""

    def __init__(self):
        from HardwareMonitor.Hardware import HardwareType, SensorType
        from HardwareMonitor.Util import OpenComputer

        self.HardwareType = HardwareType
        self.SensorType = SensorType
        self.computer = OpenComputer(cpu=True, gpu=True, memory=True)
        self.resp_monitor = ResponsivenessMonitor()

    def read_all(self) -> dict[str, float | None]:
        self.computer.Update()

        data: dict[str, float | None] = {
            "cpu_temp": None,
            "gpu_temp": None,
            "cpu_usage": None,
            "gpu_usage": None,
            "ram_usage": None,
            "ram_used_gb": None,
            "ram_total_gb": None,
            "cpu_resp": self.resp_monitor.sample(),
            "cpu_power": None,
            "gpu_power": None,
            "vram_usage": None,
            "vram_used_gb": None,
            "vram_total_gb": None,
            "cpu_clock": None,
            "gpu_clock": None,
            "gpu_fan": None,
        }

        gpu_priority = -1

        for hw in self.computer.Hardware:
            htype = hw.HardwareType

            if htype == self.HardwareType.Cpu:
                data["cpu_temp"] = self._pick_cpu_temp(hw)
                data["cpu_usage"] = self._pick_sensor(
                    hw, self.SensorType.Load, ("CPU Total",)
                )
                data["cpu_power"] = self._pick_sensor(
                    hw, self.SensorType.Power, ("CPU Package", "Package", "CPU Cores")
                )
                clocks = self._get_sensors(hw, self.SensorType.Clock)
                core_clocks = [float(s.Value) for s in clocks if "Core" in s.Name and float(s.Value) > 0]
                if core_clocks:
                    data["cpu_clock"] = sum(core_clocks) / len(core_clocks) / 1000.0

            elif htype == self.HardwareType.Memory:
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
                temp = self._pick_gpu_temp(hw)
                usage = self._pick_sensor(hw, self.SensorType.Load, ("GPU Core", "D3D 3D"))
                prio = 2 if htype in (self.HardwareType.GpuNvidia, self.HardwareType.GpuAmd) else 1
                if (temp is not None or usage is not None) and prio > gpu_priority:
                    gpu_priority = prio
                    data["gpu_temp"] = temp
                    data["gpu_usage"] = usage
                    data["gpu_power"] = self._pick_sensor(
                        hw, self.SensorType.Power, ("GPU Package", "GPU Power", "GPU Core")
                    )
                    data["gpu_clock"] = self._pick_sensor(
                        hw, self.SensorType.Clock, ("GPU Core",)
                    )
                    data["gpu_fan"] = self._pick_sensor(
                        hw, self.SensorType.Control, ("GPU Fan", "GPU Fan 1")
                    )
                    v_load = self._pick_sensor(hw, self.SensorType.Load, ("GPU Memory",))
                    v_used = self._pick_sensor(hw, self.SensorType.SmallData, ("GPU Memory Used",))
                    v_tot = self._pick_sensor(hw, self.SensorType.SmallData, ("GPU Memory Total",))
                    if v_used is not None and v_tot is not None and v_tot > 0:
                        # SmallData is in MB
                        data["vram_used_gb"] = v_used / 1024.0
                        data["vram_total_gb"] = v_tot / 1024.0
                        data["vram_usage"] = (v_used / v_tot) * 100.0
                    elif v_load is not None:
                        data["vram_usage"] = v_load

        return data

    def _get_sensors(self, hw, sensor_type) -> list:
        sensors = []
        for s in hw.Sensors:
            if s.SensorType == sensor_type and s.Value is not None:
                sensors.append(s)
        for sub in hw.SubHardware:
            for s in sub.Sensors:
                if s.SensorType == sensor_type and s.Value is not None:
                    sensors.append(s)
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
            for s in sensors:
                if target.lower() in s.Name.lower():
                    return float(s.Value)
        return float(sensors[0].Value)

    def _pick_cpu_temp(self, hw) -> float | None:
        sensors = self._get_sensors(hw, self.SensorType.Temperature)
        if not sensors:
            return None
        preferred = (
            "Core (Tctl/Tdie)",
            "Tctl/Tdie",
            "CPU Package",
            "Package",
            "Core Max",
            "CCD1 (Tdie)",
        )
        for target in preferred:
            for s in sensors:
                if s.Name == target:
                    return float(s.Value)
        core_vals = [float(s.Value) for s in sensors if "Core" in s.Name]
        if core_vals:
            return sum(core_vals) / len(core_vals)
        return float(sensors[0].Value)

    def _pick_gpu_temp(self, hw) -> float | None:
        return self._pick_sensor(
            hw, self.SensorType.Temperature, ("GPU Core", "GPU Hot Spot", "GPU Memory Junction")
        )

    def close(self):
        try:
            self.computer.Close()
        except Exception:
            pass


class StatTracker:
    """Thread-safe Min / Max / Avg tracker for all numeric stats."""

    def __init__(self):
        self._lock = threading.Lock()
        self._stats: dict[str, dict[str, float]] = {}

    def record(self, key: str, value: float | None):
        if value is None:
            return
        with self._lock:
            entry = self._stats.get(key)
            if entry is None:
                self._stats[key] = {"min": value, "max": value, "sum": value, "count": 1.0}
            else:
                if value < entry["min"]:
                    entry["min"] = value
                if value > entry["max"]:
                    entry["max"] = value
                entry["sum"] += value
                entry["count"] += 1.0

    def get(self, key: str) -> tuple[float | None, float | None, float | None]:
        with self._lock:
            entry = self._stats.get(key)
            if not entry or entry["count"] <= 0:
                return None, None, None
            return entry["min"], entry["max"], entry["sum"] / entry["count"]

    def reset(self):
        with self._lock:
            self._stats.clear()


# --- Color Wheel & Theme Studio Dialog ---

class ColorWheelDialog(tk.Toplevel):
    """Custom HSV Color Wheel + Brightness Slider + Hex Entry dialog."""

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

        self.canvas = tk.Canvas(
            self, width=self._wheel_size, height=self._wheel_size, bg="#1A1D24", highlightthickness=0
        )
        self.canvas.pack(pady=(0, 8))
        self._draw_wheel()

        self.canvas.bind("<Button-1>", self._on_wheel_drag)
        self.canvas.bind("<B1-Motion>", self._on_wheel_drag)

        val_row = tk.Frame(self, bg="#1A1D24")
        val_row.pack(fill="x", pady=(0, 8))
        tk.Label(val_row, text="Brightness", font=("Segoe UI", 9), fg="#D1D5DB", bg="#1A1D24").pack(side="left")
        self.val_scale = tk.Scale(
            val_row,
            from_=0,
            to=100,
            orient="horizontal",
            showvalue=False,
            bg="#1A1D24",
            fg="#F1F3F4",
            troughcolor="#2B303B",
            highlightthickness=0,
            length=120,
            command=self._on_val_change,
        )
        self.val_scale.set(int(self._v * 100))
        self.val_scale.pack(side="right")

        hex_row = tk.Frame(self, bg="#1A1D24")
        hex_row.pack(fill="x", pady=(0, 10))
        self.swatch = tk.Label(hex_row, width=4, bg=init_hex, relief="solid", bd=1)
        self.swatch.pack(side="left", padx=(0, 8))

        self.hex_var = tk.StringVar(value=init_hex)
        self.hex_entry = tk.Entry(
            hex_row,
            textvariable=self.hex_var,
            font=("Cascadia Mono", 10),
            bg="#262A34",
            fg="#F1F3F4",
            insertbackground="#F1F3F4",
            relief="flat",
            width=10,
        )
        self.hex_entry.pack(side="left", padx=(0, 6))
        self.hex_entry.bind("<Return>", lambda _e: self._apply_hex_entry())

        tk.Button(
            hex_row,
            text="Apply Hex",
            font=("Segoe UI", 8, "bold"),
            bg="#32363F",
            fg="#F1F3F4",
            relief="flat",
            padx=8,
            command=self._apply_hex_entry,
        ).pack(side="right")

        btn_row = tk.Frame(self, bg="#1A1D24")
        btn_row.pack(fill="x")
        tk.Button(
            btn_row,
            text="Done",
            font=("Segoe UI", 9, "bold"),
            bg="#3B82F6",
            fg="#FFFFFF",
            relief="flat",
            padx=14,
            pady=4,
            command=self.destroy,
        ).pack(side="right")

        self._update_cursor()

    def _draw_wheel(self):
        cx = cy = self._wheel_size // 2
        r_max = self._radius
        img = tk.PhotoImage(width=self._wheel_size, height=self._wheel_size)
        rows = []
        for y in range(self._wheel_size):
            dy = y - cy
            row_colors = []
            for x in range(self._wheel_size):
                dx = x - cx
                dist = math.hypot(dx, dy)
                if dist <= r_max:
                    sat = dist / r_max
                    hue = (math.atan2(dy, dx) / (2.0 * math.pi)) % 1.0
                    rr, gg, bb = colorsys.hsv_to_rgb(hue, sat, 1.0)
                    row_colors.append(f"#{int(rr*255):02x}{int(gg*255):02x}{int(bb*255):02x}")
                else:
                    row_colors.append("#1A1D24")
            rows.append("{" + " ".join(row_colors) + "}")
        img.put(" ".join(rows))
        self._wheel_img = img
        self.canvas.create_image(0, 0, anchor="nw", image=self._wheel_img)

    def _update_cursor(self):
        self.canvas.delete("cursor")
        cx = cy = self._wheel_size // 2
        angle = self._h * 2.0 * math.pi
        dist = self._s * self._radius
        px = cx + math.cos(angle) * dist
        py = cy + math.sin(angle) * dist
        self.canvas.create_oval(px - 5, py - 5, px + 5, py + 5, outline="#FFFFFF", width=2, tags="cursor")

    def _emit_color(self):
        rr, gg, bb = colorsys.hsv_to_rgb(self._h, self._s, self._v)
        hx = f"#{int(rr*255):02X}{int(gg*255):02X}{int(bb*255):02X}"
        self.hex_var.set(hx)
        self.swatch.configure(bg=hx)
        self._on_pick(hx)

    def _on_wheel_drag(self, event):
        cx = cy = self._wheel_size // 2
        dx = event.x - cx
        dy = event.y - cy
        dist = math.hypot(dx, dy)
        self._s = min(1.0, dist / self._radius)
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


class ThemeStudioDialog(tk.Toplevel):
    """Interactive theming, border, threshold, and preset studio."""

    def __init__(self, widget: "CGPUTemperatureWidget"):
        super().__init__(widget.root)
        self.widget = widget
        self.title(f"{APP_NAME} — Theme & Colors")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.configure(bg="#181B22", padx=14, pady=12)

        tk.Label(
            self, text="Presets", font=("Segoe UI", 9, "bold"), fg="#9CA3AF", bg="#181B22"
        ).pack(anchor="w")
        preset_row = tk.Frame(self, bg="#181B22")
        preset_row.pack(fill="x", pady=(4, 10))
        for name in THEME_PRESETS:
            tk.Button(
                preset_row,
                text=name,
                font=("Segoe UI", 8),
                bg="#262A34",
                fg="#F1F3F4",
                relief="flat",
                padx=8,
                pady=3,
                command=lambda n=name: self._apply_preset(n),
            ).pack(side="left", padx=(0, 5))

        self._rows: dict[str, tuple[tk.Label, tk.StringVar]] = {}
        color_targets = [
            ("bg_color", "Background Color"),
            ("border_color", "Border Color"),
            ("label_color", "Label Text Color"),
            ("value_color", "Value Text Color"),
            ("warn_color", "Warm Temp Color"),
            ("crit_color", "Hot Temp Color"),
        ]
        for key, title in color_targets:
            self._add_color_row(key, title)

        # Border & Temperature Thresholds
        sep = tk.Frame(self, bg="#2E333E", height=1)
        sep.pack(fill="x", pady=8)

        opts = tk.Frame(self, bg="#181B22")
        opts.pack(fill="x")

        self.border_var = tk.BooleanVar(value=bool(widget.cfg.get("border_enabled", True)))
        tk.Checkbutton(
            opts,
            text="Show Border",
            variable=self.border_var,
            bg="#181B22",
            fg="#F1F3F4",
            selectcolor="#262A34",
            activebackground="#181B22",
            activeforeground="#F1F3F4",
            command=self._sync_options,
        ).grid(row=0, column=0, sticky="w")

        self.border_accent_var = tk.BooleanVar(value=bool(widget.cfg.get("border_use_accent", True)))
        tk.Checkbutton(
            opts,
            text="Border = Windows Accent",
            variable=self.border_accent_var,
            bg="#181B22",
            fg="#F1F3F4",
            selectcolor="#262A34",
            activebackground="#181B22",
            activeforeground="#F1F3F4",
            command=self._sync_options,
        ).grid(row=0, column=1, sticky="w", padx=(10, 0))

        self.acrylic_var = tk.BooleanVar(value=bool(widget.cfg.get("acrylic_blur", True)))
        tk.Checkbutton(
            opts,
            text="Acrylic Glass Blur",
            variable=self.acrylic_var,
            bg="#181B22",
            fg="#F1F3F4",
            selectcolor="#262A34",
            activebackground="#181B22",
            activeforeground="#F1F3F4",
            command=self._sync_options,
        ).grid(row=1, column=0, sticky="w")

        bw_frame = tk.Frame(opts, bg="#181B22")
        bw_frame.grid(row=1, column=1, sticky="w", padx=(10, 0))
        tk.Label(bw_frame, text="Border px:", font=("Segoe UI", 9), fg="#D1D5DB", bg="#181B22").pack(side="left")
        self.bw_var = tk.IntVar(value=int(widget.cfg.get("border_width", 1)))
        for px in (1, 2, 3):
            tk.Radiobutton(
                bw_frame,
                text=str(px),
                variable=self.bw_var,
                value=px,
                bg="#181B22",
                fg="#F1F3F4",
                selectcolor="#262A34",
                activebackground="#181B22",
                command=self._sync_options,
            ).pack(side="left")

        thresh = tk.Frame(self, bg="#181B22")
        thresh.pack(fill="x", pady=(8, 6))
        tk.Label(thresh, text="Warm °C:", font=("Segoe UI", 9), fg="#D1D5DB", bg="#181B22").pack(side="left")
        self.warn_c_var = tk.StringVar(value=str(int(widget.cfg.get("warn_temp_c", 75))))
        tk.Entry(thresh, textvariable=self.warn_c_var, width=4, bg="#262A34", fg="#F1F3F4", relief="flat").pack(
            side="left", padx=(4, 12)
        )
        tk.Label(thresh, text="Hot °C:", font=("Segoe UI", 9), fg="#D1D5DB", bg="#181B22").pack(side="left")
        self.crit_c_var = tk.StringVar(value=str(int(widget.cfg.get("crit_temp_c", 88))))
        tk.Entry(thresh, textvariable=self.crit_c_var, width=4, bg="#262A34", fg="#F1F3F4", relief="flat").pack(
            side="left", padx=(4, 12)
        )
        tk.Button(
            thresh,
            text="Apply",
            font=("Segoe UI", 8, "bold"),
            bg="#32363F",
            fg="#F1F3F4",
            relief="flat",
            padx=8,
            command=self._apply_thresholds,
        ).pack(side="right")

        tk.Button(
            self,
            text="Close",
            font=("Segoe UI", 9, "bold"),
            bg="#3B82F6",
            fg="#FFFFFF",
            relief="flat",
            padx=14,
            pady=4,
            command=self.destroy,
        ).pack(anchor="e", pady=(6, 0))

    def _add_color_row(self, key: str, title: str):
        cur = normalize_hex(str(self.widget.cfg.get(key, "#3B82F6")))
        row = tk.Frame(self, bg="#181B22")
        row.pack(fill="x", pady=3)
        tk.Label(row, text=title, width=18, anchor="w", font=("Segoe UI", 9), fg="#E5E7EB", bg="#181B22").pack(
            side="left"
        )
        swatch = tk.Label(row, width=3, bg=cur, relief="solid", bd=1)
        swatch.pack(side="left", padx=(4, 6))
        var = tk.StringVar(value=cur)
        entry = tk.Entry(
            row, textvariable=var, width=9, font=("Cascadia Mono", 9), bg="#262A34", fg="#F1F3F4", relief="flat"
        )
        entry.pack(side="left", padx=(0, 6))
        entry.bind("<Return>", lambda _e, k=key, v=var, s=swatch: self._set_color(k, v.get(), s, v))

        tk.Button(
            row,
            text="Wheel...",
            font=("Segoe UI", 8),
            bg="#262A34",
            fg="#F1F3F4",
            relief="flat",
            padx=8,
            command=lambda k=key, t=title, v=var, s=swatch: ColorWheelDialog(
                self, t, v.get(), lambda hx: self._set_color(k, hx, s, v)
            ),
        ).pack(side="right")
        self._rows[key] = (swatch, var)

    def _set_color(self, key: str, raw_hex: str, swatch: tk.Label, var: tk.StringVar):
        hx = normalize_hex(raw_hex, "")
        if not hx:
            return
        var.set(hx)
        swatch.configure(bg=hx)
        if key == "bg_color":
            self.widget.cfg["use_accent_color"] = False
            self.widget.cfg["transparent_bg"] = False
        elif key == "border_color":
            self.widget.cfg["border_use_accent"] = False
            self.border_accent_var.set(False)
        self.widget.cfg[key] = hx
        self.widget.apply_theme_and_layout()
        save_config(self.widget.cfg)

    def _sync_options(self):
        self.widget.cfg["border_enabled"] = bool(self.border_var.get())
        self.widget.cfg["border_use_accent"] = bool(self.border_accent_var.get())
        self.widget.cfg["acrylic_blur"] = bool(self.acrylic_var.get())
        self.widget.cfg["border_width"] = int(self.bw_var.get())
        self.widget.apply_theme_and_layout()
        save_config(self.widget.cfg)

    def _apply_thresholds(self):
        try:
            self.widget.cfg["warn_temp_c"] = float(self.warn_c_var.get())
            self.widget.cfg["crit_temp_c"] = float(self.crit_c_var.get())
            self.widget.update_labels()
            save_config(self.widget.cfg)
        except ValueError:
            pass

    def _apply_preset(self, name: str):
        preset = THEME_PRESETS[name]
        self.widget.cfg.update(preset)
        self.border_var.set(bool(preset["border_enabled"]))
        self.border_accent_var.set(bool(preset["border_use_accent"]))
        self.acrylic_var.set(bool(preset["acrylic_blur"]))
        self.bw_var.set(int(preset["border_width"]))
        for k, (swatch, var) in self._rows.items():
            hx = normalize_hex(str(self.widget.cfg.get(k, "#3B82F6")))
            swatch.configure(bg=hx)
            var.set(hx)
        self.widget.apply_theme_and_layout()
        save_config(self.widget.cfg)


# --- Native Win32 System Tray Icon ---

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
    """Zero-dependency Win32 notification tray icon."""

    WM_TRAY = 0x8000 + 42

    def __init__(self, widget: "CGPUTemperatureWidget"):
        self.widget = widget
        self._hwnd = None
        self._thread = None
        self._nid = None
        self._wndproc_ref = None
        if sys.platform == "win32":
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def _load_icon(self) -> int:
        user32 = ctypes.windll.user32
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        ico_path = base / "cg-pu-temp-widget.ico"
        if ico_path.exists():
            hicon = user32.LoadImageW(0, str(ico_path), 1, 16, 16, 0x00000010)
            if hicon:
                return hicon
        return user32.LoadIconW(0, 32512)  # IDI_APPLICATION

    def _run(self):
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        shell32 = ctypes.windll.shell32

        user32.DefWindowProcW.restype = ctypes.c_ssize_t
        user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

        def wndproc(hwnd, msg, wparam, lparam):
            if msg == self.WM_TRAY:
                if lparam in (0x0202, 0x0203):  # LBUTTONUP / LBUTTONDBLCLK
                    self.widget.root.after(0, self.widget.bring_to_front)
                elif lparam == 0x0205:  # RBUTTONUP
                    self._show_popup_menu(hwnd)
                return 0
            if msg == 0x0111:  # WM_COMMAND
                cmd = wparam & 0xFFFF
                if cmd == 1:
                    self.widget.root.after(0, self.widget.bring_to_front)
                elif cmd == 2:
                    self.widget.root.after(0, self.widget.toggle_compact)
                elif cmd == 3:
                    self.widget.root.after(0, self.widget.toggle_click_through)
                elif cmd == 4:
                    self.widget.root.after(0, self.widget.reset_stats)
                elif cmd == 5:
                    self.widget.root.after(0, self.widget.request_quit)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc_ref = WNDPROCTYPE(wndproc)
        hinst = kernel32.GetModuleHandleW(None)
        cls_name = f"CgPuTray_{os.getpid()}"

        wc = WNDCLASSW()
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = hinst
        wc.lpszClassName = cls_name
        user32.RegisterClassW(ctypes.byref(wc))

        self._hwnd = user32.CreateWindowExW(0, cls_name, APP_NAME, 0, 0, 0, 0, 0, 0, 0, hinst, 0)
        if not self._hwnd:
            return

        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        nid.uFlags = 0x00000001 | 0x00000002 | 0x00000004  # NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = self.WM_TRAY
        nid.hIcon = self._load_icon()
        nid.szTip = APP_NAME
        self._nid = nid

        shell32.Shell_NotifyIconW(0x00000000, ctypes.byref(nid))  # NIM_ADD

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), 0, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _show_popup_menu(self, hwnd):
        user32 = ctypes.windll.user32
        hmenu = user32.CreatePopupMenu()
        MF_STRING = 0x0000
        MF_CHECKED = 0x0008
        MF_SEPARATOR = 0x0800

        user32.AppendMenuW(hmenu, MF_STRING, 1, "Bring to Front")
        user32.AppendMenuW(
            hmenu,
            MF_STRING | (MF_CHECKED if self.widget.cfg.get("compact_mode") else 0),
            2,
            "Compact Mode",
        )
        user32.AppendMenuW(
            hmenu,
            MF_STRING | (MF_CHECKED if self.widget.cfg.get("click_through") else 0),
            3,
            "Click-Through (Ghost Mode)",
        )
        user32.AppendMenuW(hmenu, MF_STRING, 4, "Reset Min / Max / Avg")
        user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(hmenu, MF_STRING, 5, "Exit")

        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(hwnd)
        user32.TrackPopupMenu(hmenu, 0x0000, pt.x, pt.y, 0, hwnd, None)
        user32.DestroyMenu(hmenu)

    def remove(self):
        if sys.platform == "win32" and self._nid is not None:
            try:
                ctypes.windll.shell32.Shell_NotifyIconW(0x00000002, ctypes.byref(self._nid))  # NIM_DELETE
            except Exception:
                pass


# --- Main Widget ---

class CGPUTemperatureWidget:
    def __init__(self, root: tk.Tk, reader: SensorReader):
        self.root = root
        self.reader = reader
        self.cfg = load_config()
        self.tracker = StatTracker()

        self._drag_start_x = 0
        self._drag_start_y = 0
        self._resize_start_x = 0
        self._resize_start_y = 0
        self._resize_start_w = 0
        self._resize_start_scale = 1.0

        self._stop_event = threading.Event()
        self._after_id: str | None = None
        self._lock = threading.Lock()
        self._latest_data: dict[str, float | None] = {}
        self._light_bg = False
        self._menu_win: tk.Toplevel | None = None
        self._theme_win: ThemeStudioDialog | None = None

        self._row_widgets: dict[str, dict] = {}
        self._header_widgets: list[tk.Widget] = []

        self._setup_window()
        self._build_ui()
        self.apply_theme_and_layout()
        self._bind_events()

        self.root.update_idletasks()
        self.root.deiconify()
        self.root.lift()
        self._apply_dwm_and_clickthrough()

        self.tray = TrayIcon(self)

        self._worker = threading.Thread(target=self._poll_loop, daemon=True)
        self._worker.start()
        self._refresh_ui()

    def _setup_window(self):
        self.root.title(APP_NAME)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", bool(self.cfg.get("topmost", True)))

        x = int(self.cfg.get("x", 40))
        y = int(self.cfg.get("y", 40))
        vleft, vtop, vright, vbottom = get_virtual_screen_bounds(self.root)
        x = max(vleft, min(x, max(vleft, vright - 180)))
        y = max(vtop, min(y, max(vtop, vbottom - 80)))
        self.root.geometry(f"+{x}+{y}")

    def _build_ui(self):
        self.border_frame = tk.Frame(self.root, bd=0, highlightthickness=0)
        self.border_frame.pack(fill="both", expand=True)

        self.container = tk.Frame(self.border_frame, bd=0, highlightthickness=0)
        self.container.pack(fill="both", expand=True)

        self.table_frame = tk.Frame(self.container, bd=0, highlightthickness=0)
        self.table_frame.pack(fill="both", expand=True)

        # Bottom-right resize grip
        self.grip = tk.Label(self.container, text="⋱", cursor="size_nw_se", bd=0)
        self.grip.place(relx=1.0, rely=1.0, anchor="se")

        self._rebuild_rows()

    def _rebuild_rows(self):
        for child in self.table_frame.winfo_children():
            child.destroy()
        self._row_widgets.clear()
        self._header_widgets.clear()

        scale = max(0.7, min(2.2, float(self.cfg.get("ui_scale", 1.0))))
        compact = bool(self.cfg.get("compact_mode", False))
        show_mma = bool(self.cfg.get("show_min_max_avg", True)) and not compact
        show_bars = bool(self.cfg.get("show_bars", True)) and not compact
        enabled = self.cfg.get("enabled_stats", DEFAULT_ENABLED_STATS)

        pad_x = max(6, int(10 * scale))
        pad_y = max(2, int(4 * scale))
        self.container.configure(padx=max(10, int(14 * scale)), pady=max(7, int(10 * scale)))

        font_hdr = ("Segoe UI", max(7, int(8 * scale)), "bold")
        font_lbl = ("Segoe UI", max(8, int(10 * scale)), "bold")
        font_val = ("Cascadia Mono", max(9, int(12 * scale)), "bold")
        font_stat = ("Cascadia Mono", max(7, int(9 * scale)))

        row_idx = 0
        if show_mma:
            hdr_stat = tk.Label(self.table_frame, text="STAT", font=font_hdr, anchor="w")
            hdr_stat.grid(row=0, column=0, sticky="w", padx=(0, pad_x), pady=(0, pad_y))
            hdr_now = tk.Label(self.table_frame, text="NOW", font=font_hdr, anchor="e")
            hdr_now.grid(row=0, column=1, sticky="e", padx=(0, pad_x), pady=(0, pad_y))
            hdr_min = tk.Label(self.table_frame, text="MIN", font=font_hdr, anchor="e")
            hdr_min.grid(row=0, column=2, sticky="e", padx=(0, pad_x), pady=(0, pad_y))
            hdr_max = tk.Label(self.table_frame, text="MAX", font=font_hdr, anchor="e")
            hdr_max.grid(row=0, column=3, sticky="e", padx=(0, pad_x), pady=(0, pad_y))
            hdr_avg = tk.Label(self.table_frame, text="AVG", font=font_hdr, anchor="e")
            hdr_avg.grid(row=0, column=4, sticky="e", pady=(0, pad_y))
            self._header_widgets.extend([hdr_stat, hdr_now, hdr_min, hdr_max, hdr_avg])
            row_idx = 1

        active_defs = [d for d in STAT_DEFINITIONS if enabled.get(d[0], False)]
        if not active_defs:
            active_defs = [STAT_DEFINITIONS[0], STAT_DEFINITIONS[1]]

        if compact:
            active_defs = active_defs[:4]

        for key, label_text, kind in active_defs:
            lbl = tk.Label(self.table_frame, text=label_text, font=font_lbl, anchor="w")
            lbl.grid(row=row_idx, column=0, sticky="w", padx=(0, pad_x), pady=pad_y // 2)

            val = tk.Label(self.table_frame, text="--", font=font_val, anchor="e")
            val.grid(row=row_idx, column=1, sticky="e", padx=(0, pad_x if show_mma else 0), pady=pad_y // 2)

            mma_labels = {}
            if show_mma:
                for col, stat_k in ((2, "min"), (3, "max"), (4, "avg")):
                    sl = tk.Label(self.table_frame, text="--", font=font_stat, anchor="e")
                    sl.grid(
                        row=row_idx,
                        column=col,
                        sticky="e",
                        padx=(0, pad_x if col < 4 else 0),
                        pady=pad_y // 2,
                    )
                    mma_labels[stat_k] = sl

            bar_canvas = None
            if show_bars and kind in ("percent", "ram", "vram"):
                row_idx += 1
                col_span = 5 if show_mma else 2
                bar_h = max(3, int(4 * scale))
                bar_canvas = tk.Canvas(
                    self.table_frame, height=bar_h, bd=0, highlightthickness=0
                )
                bar_canvas.grid(
                    row=row_idx, column=0, columnspan=col_span, sticky="ew", pady=(0, pad_y // 2 + 2)
                )

            self._row_widgets[key] = {
                "kind": kind,
                "label": lbl,
                "value": val,
                "mma": mma_labels,
                "bar": bar_canvas,
            }
            row_idx += 1

        self.grip.configure(font=("Segoe UI", max(8, int(9 * scale))))
        self._bind_drag_and_menu_recursive(self.table_frame)

    def _bind_drag_and_menu_recursive(self, widget: tk.Widget):
        for w in widget.winfo_children():
            w.bind("<ButtonPress-1>", self._on_drag_start)
            w.bind("<B1-Motion>", self._on_drag_motion)
            w.bind("<ButtonRelease-1>", self._on_drag_end)
            w.bind("<Double-Button-1>", lambda _e: self.toggle_compact())
            w.bind("<Button-3>", self._on_right_click)
            self._bind_drag_and_menu_recursive(w)

    def _bind_events(self):
        for w in (self.root, self.border_frame, self.container, self.table_frame):
            w.bind("<ButtonPress-1>", self._on_drag_start)
            w.bind("<B1-Motion>", self._on_drag_motion)
            w.bind("<ButtonRelease-1>", self._on_drag_end)
            w.bind("<Double-Button-1>", lambda _e: self.toggle_compact())
            w.bind("<Button-3>", self._on_right_click)

        self.grip.bind("<ButtonPress-1>", self._on_resize_start)
        self.grip.bind("<B1-Motion>", self._on_resize_motion)
        self.grip.bind("<ButtonRelease-1>", self._on_resize_end)
        self.grip.bind("<Button-3>", self._on_right_click)

    def _resolve_colors(self) -> tuple[str, str, str, str, str]:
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
            lbl_c = "#1F2937"
            val_c = "#111827"
            stat_c = "#374151"
        else:
            lbl_c = normalize_hex(str(self.cfg.get("label_color", "#D1D5DB")), "#D1D5DB")
            val_c = normalize_hex(str(self.cfg.get("value_color", "#F1F3F4")), "#F1F3F4")
            stat_c = blend_hex(lbl_c, bg if not transparent else "#14161A", 0.25)

        return bg, border_c, str(border_w), lbl_c, val_c + "|" + stat_c

    def apply_theme_and_layout(self):
        self._rebuild_rows()
        bg, border_c, border_w_str, lbl_c, val_stat = self._resolve_colors()
        val_c, stat_c = val_stat.split("|")
        border_w = int(border_w_str)
        transparent = bool(self.cfg.get("transparent_bg", False))

        self.root.configure(bg=bg)
        self.border_frame.configure(bg=border_c, padx=border_w, pady=border_w)
        self.container.configure(bg=bg)
        self.table_frame.configure(bg=bg)
        self.grip.configure(bg=bg, fg=stat_c)

        for hw in self._header_widgets:
            hw.configure(bg=bg, fg=stat_c)

        for rw in self._row_widgets.values():
            rw["label"].configure(bg=bg, fg=lbl_c)
            rw["value"].configure(bg=bg, fg=val_c)
            for sl in rw["mma"].values():
                sl.configure(bg=bg, fg=stat_c)
            if rw["bar"] is not None:
                rw["bar"].configure(bg=blend_hex(bg if not transparent else "#1F2937", "#FFFFFF", 0.10))

        alpha = max(0.20, min(1.0, float(self.cfg.get("alpha", 0.84))))
        if transparent:
            self.root.attributes("-transparentcolor", TRANSPARENT_KEY)
        else:
            self.root.attributes("-transparentcolor", "")
        self.root.attributes("-alpha", alpha)

        self.root.update_idletasks()
        req_w = self.root.winfo_reqwidth()
        req_h = self.root.winfo_reqheight()
        self.root.geometry(f"{req_w}x{req_h}")
        self._apply_dwm_and_clickthrough()
        self.update_labels()

    def _apply_dwm_and_clickthrough(self):
        transparent = bool(self.cfg.get("transparent_bg", False))
        acrylic = bool(self.cfg.get("acrylic_blur", True)) and not transparent
        bg = get_windows_accent_color() if self.cfg.get("use_accent_color") else str(self.cfg.get("bg_color", PILL_BG))
        alpha = float(self.cfg.get("alpha", 0.84))
        apply_win11_dwm_effects(self.root, acrylic, bg, alpha)
        set_click_through(self.root, bool(self.cfg.get("click_through", False)))

    # --- Drag & Resize ---

    def _on_drag_start(self, event):
        self._close_menu()
        if self.cfg.get("locked"):
            return
        self._drag_start_x = event.x_root - self.root.winfo_x()
        self._drag_start_y = event.y_root - self.root.winfo_y()

    def _on_drag_motion(self, event):
        if self.cfg.get("locked"):
            return
        x = event.x_root - self._drag_start_x
        y = event.y_root - self._drag_start_y
        self.root.geometry(f"+{x}+{y}")

    def _on_drag_end(self, _event):
        if self.cfg.get("locked"):
            return
        self.cfg["x"] = self.root.winfo_x()
        self.cfg["y"] = self.root.winfo_y()
        save_config(self.cfg)

    def _on_resize_start(self, event):
        self._close_menu()
        self._resize_start_x = event.x_root
        self._resize_start_y = event.y_root
        self._resize_start_w = max(120, self.root.winfo_width())
        self._resize_start_scale = float(self.cfg.get("ui_scale", 1.0))

    def _on_resize_motion(self, event):
        dx = event.x_root - self._resize_start_x
        dy = event.y_root - self._resize_start_y
        delta = (dx + dy) * 0.5
        new_scale = max(0.70, min(2.20, self._resize_start_scale + delta / 220.0))
        if abs(new_scale - float(self.cfg.get("ui_scale", 1.0))) >= 0.04:
            self.cfg["ui_scale"] = round(new_scale, 2)
            self.apply_theme_and_layout()

    def _on_resize_end(self, _event):
        save_config(self.cfg)

    # --- Context Menu ---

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

        menu_bg = "#202227"
        menu_fg = "#F1F3F4"
        hover_bg = "#32363F"
        sep_bg = "#383C46"

        win = tk.Toplevel(self.root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=sep_bg, padx=1, pady=1)

        frame = tk.Frame(win, bg=menu_bg, padx=4, pady=4)
        frame.pack(fill="both", expand=True)

        def add_item(text: str, cmd, checked: bool | None = None):
            prefix = "✓  " if checked is True else "    "
            lbl = tk.Label(
                frame,
                text=f"{prefix}{text}",
                font=("Segoe UI", 9),
                fg=menu_fg,
                bg=menu_bg,
                anchor="w",
                padx=10,
                pady=4,
                cursor="hand2",
            )
            lbl.pack(fill="x")
            lbl.bind("<Enter>", lambda _e: lbl.configure(bg=hover_bg))
            lbl.bind("<Leave>", lambda _e: lbl.configure(bg=menu_bg))
            lbl.bind("<Button-1>", lambda _e: (self._close_menu(), cmd()))

        def add_sep():
            tk.Frame(frame, bg=sep_bg, height=1).pack(fill="x", padx=6, pady=4)

        add_item("Theme & Colors (Wheel / Hex / Border)...", self.open_theme_studio)
        add_item(
            "Use Windows Accent Background",
            self._toggle_accent,
            checked=bool(self.cfg.get("use_accent_color", False)),
        )
        add_item(
            "Text-Only Transparent (No Box)",
            self._toggle_transparent,
            checked=bool(self.cfg.get("transparent_bg", False)),
        )
        cur_alpha = round(float(self.cfg.get("alpha", 0.84)), 2)
        add_item(f"Opacity: {int(cur_alpha * 100)}% (click to cycle)", self._cycle_opacity)

        add_sep()
        add_item(
            "Show Min / Max / Avg Columns",
            self._toggle_mma,
            checked=bool(self.cfg.get("show_min_max_avg", True)),
        )
        add_item(
            "Show Usage Bars",
            self._toggle_bars,
            checked=bool(self.cfg.get("show_bars", True)),
        )
        add_item(
            "Compact Mode (Double-Click)",
            self.toggle_compact,
            checked=bool(self.cfg.get("compact_mode", False)),
        )
        add_item("Reset Min / Max / Avg Stats", self.reset_stats)

        add_sep()
        enabled = self.cfg.get("enabled_stats", DEFAULT_ENABLED_STATS)
        for key, label_text, _kind in STAT_DEFINITIONS:
            add_item(
                f"Show {label_text}",
                lambda k=key: self._toggle_stat(k),
                checked=bool(enabled.get(key, False)),
            )

        add_sep()
        add_item(
            "Use Fahrenheit (°F)",
            self._toggle_unit,
            checked=bool(self.cfg.get("fahrenheit", False)),
        )
        cur_int = float(self.cfg.get("interval_sec", 1.0))
        add_item(f"Refresh Rate: {cur_int:g}s (click to cycle)", self._cycle_interval)
        add_item("Always on Top", self._toggle_topmost, checked=bool(self.cfg.get("topmost", True)))
        add_item("Lock Position", self._toggle_locked, checked=bool(self.cfg.get("locked", False)))
        add_item(
            "Click-Through (Ghost Mode)",
            self.toggle_click_through,
            checked=bool(self.cfg.get("click_through", False)),
        )
        add_item(
            "Start with Windows (Task Scheduler)",
            self._toggle_autostart,
            checked=is_autostart_enabled(),
        )

        add_sep()
        add_item("Exit", self.request_quit)

        win.update_idletasks()
        mw = win.winfo_reqwidth()
        mh = win.winfo_reqheight()
        vleft, vtop, vright, vbottom = get_virtual_screen_bounds(self.root)
        px = max(vleft, min(x_root, max(vleft, vright - mw - 4)))
        py = max(vtop, min(y_root, max(vtop, vbottom - mh - 4)))
        win.geometry(f"+{px}+{py}")
        win.deiconify()
        win.lift()
        win.focus_force()

        win.bind("<FocusOut>", lambda _e: self._close_menu())
        win.bind("<Escape>", lambda _e: self._close_menu())
        self._menu_win = win

    # --- Actions ---

    def open_theme_studio(self):
        if self._theme_win is not None and self._theme_win.winfo_exists():
            self._theme_win.lift()
            return
        self._theme_win = ThemeStudioDialog(self)

    def bring_to_front(self):
        if self.cfg.get("click_through"):
            self.cfg["click_through"] = False
            set_click_through(self.root, False)
            save_config(self.cfg)
        self.root.deiconify()
        self.root.lift()

    def toggle_compact(self):
        self.cfg["compact_mode"] = not bool(self.cfg.get("compact_mode", False))
        self.apply_theme_and_layout()
        save_config(self.cfg)

    def toggle_click_through(self):
        self.cfg["click_through"] = not bool(self.cfg.get("click_through", False))
        set_click_through(self.root, self.cfg["click_through"])
        save_config(self.cfg)

    def reset_stats(self):
        self.tracker.reset()
        self.update_labels()

    def _toggle_stat(self, key: str):
        enabled = self.cfg.setdefault("enabled_stats", dict(DEFAULT_ENABLED_STATS))
        enabled[key] = not bool(enabled.get(key, False))
        self.apply_theme_and_layout()
        save_config(self.cfg)

    def _toggle_mma(self):
        self.cfg["show_min_max_avg"] = not bool(self.cfg.get("show_min_max_avg", True))
        self.apply_theme_and_layout()
        save_config(self.cfg)

    def _toggle_bars(self):
        self.cfg["show_bars"] = not bool(self.cfg.get("show_bars", True))
        self.apply_theme_and_layout()
        save_config(self.cfg)

    def _toggle_accent(self):
        self.cfg["use_accent_color"] = not bool(self.cfg.get("use_accent_color", False))
        if self.cfg["use_accent_color"] and self.cfg.get("transparent_bg"):
            self.cfg["transparent_bg"] = False
        self.apply_theme_and_layout()
        save_config(self.cfg)

    def _toggle_transparent(self):
        self.cfg["transparent_bg"] = not bool(self.cfg.get("transparent_bg", False))
        if self.cfg["transparent_bg"]:
            self.cfg["use_accent_color"] = False
        self.apply_theme_and_layout()
        save_config(self.cfg)

    def _cycle_opacity(self):
        cur = round(float(self.cfg.get("alpha", 0.84)), 2)
        values = [v for _, v in OPACITY_LEVELS]
        nxt = values[(values.index(cur) + 1) % len(values)] if cur in values else values[0]
        self.cfg["alpha"] = nxt
        self.apply_theme_and_layout()
        save_config(self.cfg)

    def _toggle_topmost(self):
        self.cfg["topmost"] = not bool(self.cfg.get("topmost", True))
        self.root.attributes("-topmost", self.cfg["topmost"])
        save_config(self.cfg)

    def _toggle_locked(self):
        self.cfg["locked"] = not bool(self.cfg.get("locked", False))
        save_config(self.cfg)

    def _toggle_unit(self):
        self.cfg["fahrenheit"] = not bool(self.cfg.get("fahrenheit", False))
        save_config(self.cfg)
        self.update_labels()

    def _cycle_interval(self):
        cur = float(self.cfg.get("interval_sec", 1.0))
        nxt = REFRESH_RATES[(REFRESH_RATES.index(cur) + 1) % len(REFRESH_RATES)] if cur in REFRESH_RATES else 1.0
        self.cfg["interval_sec"] = nxt
        save_config(self.cfg)

    def _toggle_autostart(self):
        ok, msg = set_autostart(not is_autostart_enabled())
        if not ok and msg:
            show_error_box(APP_NAME, f"Task Scheduler update failed:\n{msg}")

    # --- Polling & Rendering ---

    def _poll_loop(self):
        while not self._stop_event.is_set():
            try:
                data = self.reader.read_all()
                for key, _lbl, _kind in STAT_DEFINITIONS:
                    self.tracker.record(key, data.get(key))
                with self._lock:
                    self._latest_data = data
            except Exception:
                if self._stop_event.is_set():
                    break
                logging.exception("Error reading sensors")
            interval = max(0.5, float(self.cfg.get("interval_sec", 1.0)))
            self._stop_event.wait(interval)

    def _format_value(self, key: str, kind: str, val: float | None, data: dict) -> str:
        if val is None:
            return "--"
        if kind == "temperature":
            if self.cfg.get("fahrenheit"):
                return f"{val * 9.0 / 5.0 + 32.0:.0f}°F"
            return f"{val:.0f}°C"
        if kind == "percent":
            return f"{val:.0f}%"
        if kind == "ram":
            used = data.get("ram_used_gb")
            tot = data.get("ram_total_gb")
            if used is not None and tot is not None:
                return f"{val:.0f}% ({used:.1f}/{tot:.0f}G)"
            return f"{val:.0f}%"
        if kind == "vram":
            used = data.get("vram_used_gb")
            tot = data.get("vram_total_gb")
            if used is not None and tot is not None:
                return f"{val:.0f}% ({used:.1f}/{tot:.0f}G)"
            return f"{val:.0f}%"
        if kind == "watt":
            return f"{val:.0f}W"
        if kind == "ghz":
            return f"{val:.2f}GHz"
        if kind == "mhz":
            return f"{val:.0f}MHz"
        return f"{val:.0f}"

    def _format_stat_short(self, kind: str, val: float | None) -> str:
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
        if kind == "mhz":
            return f"{val:.0f}"
        return f"{val:.0f}"

    def _value_color(self, key: str, kind: str, val: float | None) -> str:
        default_c = "#111827" if (self.cfg.get("use_accent_color") and self._light_bg) else normalize_hex(
            str(self.cfg.get("value_color", "#F1F3F4")), "#F1F3F4"
        )
        if val is None:
            return "#6B7280"
        if kind == "temperature":
            warn_c = float(self.cfg.get("warn_temp_c", 75.0))
            crit_c = float(self.cfg.get("crit_temp_c", 88.0))
            if val >= crit_c:
                return normalize_hex(str(self.cfg.get("crit_color", "#F87171")), "#F87171")
            if val >= warn_c:
                return normalize_hex(str(self.cfg.get("warn_color", "#FBBF24")), "#FBBF24")
        elif key == "cpu_resp":
            if val < 55.0:
                return normalize_hex(str(self.cfg.get("crit_color", "#F87171")), "#F87171")
            if val < 80.0:
                return normalize_hex(str(self.cfg.get("warn_color", "#FBBF24")), "#FBBF24")
        elif kind in ("percent", "ram", "vram"):
            if val >= 92.0:
                return normalize_hex(str(self.cfg.get("crit_color", "#F87171")), "#F87171")
            if val >= 80.0:
                return normalize_hex(str(self.cfg.get("warn_color", "#FBBF24")), "#FBBF24")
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
                mn, mx, av = self.tracker.get(key)
                rw["mma"]["min"].configure(text=self._format_stat_short(kind, mn))
                rw["mma"]["max"].configure(text=self._format_stat_short(kind, mx))
                rw["mma"]["avg"].configure(text=self._format_stat_short(kind, av))

            bar: tk.Canvas | None = rw["bar"]
            if bar is not None:
                bar.delete("fill")
                w = max(1, bar.winfo_width())
                h = max(1, bar.winfo_height())
                pct = max(0.0, min(100.0, val if val is not None else 0.0))
                fill_w = int(w * (pct / 100.0))
                bar_col = col if (kind == "percent" and key == "cpu_resp" and pct < 80.0) or pct >= 80.0 else accent
                if fill_w > 0:
                    bar.create_rectangle(0, 0, fill_w, h, fill=bar_col, width=0, tags="fill")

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
            self._after_id = None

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
    logging.info("%s v2 starting. exe=%s is_admin=%s", APP_NAME, sys.executable, is_admin())

    if "--no-elevate" not in sys.argv and "--elevated" not in sys.argv and not is_admin():
        if relaunch_as_admin():
            sys.exit(0)

    try:
        root = tk.Tk()
        reader = SensorReader()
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