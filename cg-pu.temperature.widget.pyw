"""
CG-PU Temperature Widget
Minimalist Windows 11 Transparent CPU & GPU Temperature Widget
Uses PawnIO via LibreHardwareMonitorLib (HardwareMonitor Python package).

Author: Gemini
"""

import ctypes
import json
import logging
import os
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

DEFAULT_CONFIG = {
    "x": 40,
    "y": 40,
    "transparent_bg": False,
    "use_accent_color": True,
    "topmost": True,
    "locked": False,
    "fahrenheit": False,
    "interval_sec": 2.0,
    "alpha": 0.80,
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


# Ensure sharp text on high-DPI Windows 11 displays
if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def get_windows_accent_color() -> str:
    """Read the Windows 11 accent color from the registry (returns #RRGGBB)."""
    if sys.platform != "win32":
        return PILL_BG

    registry_sources = [
        (r"Software\Microsoft\Windows\DWM", "AccentColor"),
        (r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent", "AccentColorMenu"),
    ]
    for subkey, value_name in registry_sources:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as key:
                val, _ = winreg.QueryValueEx(key, value_name)
                # Windows stores AccentColor as 0xAABBGGRR
                r = val & 0xFF
                g = (val >> 8) & 0xFF
                b = (val >> 16) & 0xFF
                return f"#{r:02X}{g:02X}{b:02X}"
        except OSError:
            continue

    return PILL_BG


def is_light_color(hex_color: str) -> bool:
    hex_color = hex_color.lstrip("#")
    if len(hex_color) != 6:
        return False
    r = int(hex_color[0:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    return luminance > 0.58


def is_admin() -> bool:
    if sys.platform != "win32":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin() -> bool:
    """Relaunch the current script/executable with UAC elevation for PawnIO MSR access."""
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
        logging.info("Relaunching elevated: exe=%s params=%s cwd=%s", exe, params, cwd)
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, cwd, 1)
        logging.info("ShellExecuteW returned %s", ret)
        return ret > 32
    except Exception:
        logging.exception("Failed to relaunch as admin")
        return False


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    try:
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                cfg.update(loaded)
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


class SensorReader:
    """Reads CPU and GPU temperatures via HardwareMonitor (LibreHardwareMonitorLib + PawnIO)."""

    def __init__(self):
        from HardwareMonitor.Hardware import HardwareType, SensorType
        from HardwareMonitor.Util import OpenComputer

        self.HardwareType = HardwareType
        self.SensorType = SensorType
        self.computer = OpenComputer(cpu=True, gpu=True)

    def read_temps(self) -> tuple[float | None, float | None]:
        self.computer.Update()
        cpu_temp = None
        gpu_temp = None
        gpu_priority = -1

        for hw in self.computer.Hardware:
            htype = hw.HardwareType

            if htype == self.HardwareType.Cpu:
                cpu_temp = self._pick_cpu_temp(hw)

            elif htype in (
                self.HardwareType.GpuNvidia,
                self.HardwareType.GpuAmd,
                self.HardwareType.GpuIntel,
            ):
                temp = self._pick_gpu_temp(hw)
                if temp is not None:
                    prio = 2 if htype in (self.HardwareType.GpuNvidia, self.HardwareType.GpuAmd) else 1
                    if prio > gpu_priority:
                        gpu_temp = temp
                        gpu_priority = prio

        return cpu_temp, gpu_temp

    def _get_temp_sensors(self, hw) -> list:
        sensors = []
        for s in hw.Sensors:
            if s.SensorType == self.SensorType.Temperature and s.Value is not None:
                sensors.append(s)
        for sub in hw.SubHardware:
            for s in sub.Sensors:
                if s.SensorType == self.SensorType.Temperature and s.Value is not None:
                    sensors.append(s)
        return sensors

    def _pick_cpu_temp(self, hw) -> float | None:
        sensors = self._get_temp_sensors(hw)
        if not sensors:
            return None

        preferred_names = (
            "Core (Tctl/Tdie)",
            "Tctl/Tdie",
            "CPU Package",
            "Package",
            "Core Max",
            "CCD1 (Tdie)",
        )
        for target in preferred_names:
            for s in sensors:
                if s.Name == target:
                    return float(s.Value)

        core_vals = [float(s.Value) for s in sensors if "Core" in s.Name]
        if core_vals:
            return sum(core_vals) / len(core_vals)
        return float(sensors[0].Value)

    def _pick_gpu_temp(self, hw) -> float | None:
        sensors = self._get_temp_sensors(hw)
        if not sensors:
            return None

        preferred_names = ("GPU Core", "GPU Hot Spot", "GPU Memory Junction")
        for target in preferred_names:
            for s in sensors:
                if s.Name == target:
                    return float(s.Value)
        return float(sensors[0].Value)

    def close(self):
        try:
            self.computer.Close()
        except Exception:
            pass


class CGPUTemperatureWidget:
    def __init__(self, root: tk.Tk, reader: SensorReader):
        self.root = root
        self.reader = reader
        self.cfg = load_config()
        self._drag_start_x = 0
        self._drag_start_y = 0
        self._running = True
        self._latest_cpu: float | None = None
        self._latest_gpu: float | None = None
        self._lock = threading.Lock()
        self._light_bg = False

        self._setup_window()
        self._build_ui()
        self._build_menu()
        self._apply_style()
        self._bind_events()

        self.root.update_idletasks()
        self.root.deiconify()
        self.root.lift()

        self._worker = threading.Thread(target=self._poll_loop, daemon=True)
        self._worker.start()
        self._refresh_ui()

    def _setup_window(self):
        self.root.title(APP_NAME)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", bool(self.cfg["topmost"]))

        x = int(self.cfg.get("x", 40))
        y = int(self.cfg.get("y", 40))
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(0, min(x, max(0, sw - 160)))
        y = max(0, min(y, max(0, sh - 60)))
        self.root.geometry(f"+{x}+{y}")

    def _build_ui(self):
        self.container = tk.Frame(self.root, padx=14, pady=9, bd=0, highlightthickness=0)
        self.container.pack(fill="both", expand=True)

        font_label = ("Segoe UI", 10, "bold")
        font_value = ("Cascadia Mono", 14, "bold")

        self.cpu_label = tk.Label(
            self.container, text="CPU", font=font_label, fg="#D1D5DB", anchor="w"
        )
        self.cpu_label.grid(row=0, column=0, sticky="w", padx=(0, 10))

        self.cpu_val = tk.Label(
            self.container, text="--°C", font=font_value, fg="#F1F3F4", anchor="e", width=6
        )
        self.cpu_val.grid(row=0, column=1, sticky="e")

        self.gpu_label = tk.Label(
            self.container, text="GPU", font=font_label, fg="#D1D5DB", anchor="w"
        )
        self.gpu_label.grid(row=1, column=0, sticky="w", padx=(0, 10), pady=(2, 0))

        self.gpu_val = tk.Label(
            self.container, text="--°C", font=font_value, fg="#F1F3F4", anchor="e", width=6
        )
        self.gpu_val.grid(row=1, column=1, sticky="e", pady=(2, 0))

    def _build_menu(self):
        self.menu = tk.Menu(self.root, tearoff=0)

        self.var_accent = tk.BooleanVar(value=bool(self.cfg.get("use_accent_color", True)))
        self.var_transparent = tk.BooleanVar(value=bool(self.cfg["transparent_bg"]))
        self.var_topmost = tk.BooleanVar(value=bool(self.cfg["topmost"]))
        self.var_locked = tk.BooleanVar(value=bool(self.cfg["locked"]))
        self.var_fahrenheit = tk.BooleanVar(value=bool(self.cfg["fahrenheit"]))

        self.menu.add_checkbutton(
            label="Use Windows Accent Color",
            variable=self.var_accent,
            command=self._toggle_accent,
        )
        self.menu.add_checkbutton(
            label="Text-Only Transparent (No Box)",
            variable=self.var_transparent,
            command=self._toggle_transparent,
        )
        self.menu.add_checkbutton(
            label="Always on Top",
            variable=self.var_topmost,
            command=self._toggle_topmost,
        )
        self.menu.add_checkbutton(
            label="Lock Position",
            variable=self.var_locked,
            command=self._toggle_locked,
        )
        self.menu.add_checkbutton(
            label="Use Fahrenheit (°F)",
            variable=self.var_fahrenheit,
            command=self._toggle_unit,
        )

        interval_menu = tk.Menu(self.menu, tearoff=0)
        for sec in (1.0, 2.0, 5.0):
            interval_menu.add_command(
                label=f"{int(sec)}s",
                command=lambda s=sec: self._set_interval(s),
            )
        self.menu.add_cascade(label="Refresh Rate", menu=interval_menu)

        self.menu.add_separator()
        self.menu.add_command(label="Exit", command=self.quit)

    def _apply_style(self):
        transparent = bool(self.cfg["transparent_bg"])
        use_accent = bool(self.cfg.get("use_accent_color", True))

        if transparent:
            bg = TRANSPARENT_KEY
            self._light_bg = False
        elif use_accent:
            bg = get_windows_accent_color()
            self._light_bg = is_light_color(bg)
        else:
            bg = PILL_BG
            self._light_bg = False

        label_fg = "#374151" if self._light_bg else "#D1D5DB"

        self.root.configure(bg=bg)
        self.container.configure(bg=bg)
        for widget in (self.cpu_label, self.cpu_val, self.gpu_label, self.gpu_val):
            widget.configure(bg=bg)
        self.cpu_label.configure(fg=label_fg)
        self.gpu_label.configure(fg=label_fg)

        if transparent:
            self.root.attributes("-transparentcolor", TRANSPARENT_KEY)
            self.root.attributes("-alpha", 1.0)
        else:
            self.root.attributes("-transparentcolor", "")
            self.root.attributes("-alpha", float(self.cfg.get("alpha", 0.80)))

    def _bind_events(self):
        widgets = (self.root, self.container, self.cpu_label, self.cpu_val, self.gpu_label, self.gpu_val)
        for w in widgets:
            w.bind("<ButtonPress-1>", self._on_drag_start)
            w.bind("<B1-Motion>", self._on_drag_motion)
            w.bind("<ButtonRelease-1>", self._on_drag_end)
            w.bind("<Button-3>", self._on_right_click)

    def _on_drag_start(self, event):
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

    def _on_right_click(self, event):
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _toggle_accent(self):
        self.cfg["use_accent_color"] = bool(self.var_accent.get())
        if self.cfg["use_accent_color"] and self.cfg["transparent_bg"]:
            self.cfg["transparent_bg"] = False
            self.var_transparent.set(False)
        self._apply_style()
        self._update_labels()
        save_config(self.cfg)

    def _toggle_transparent(self):
        self.cfg["transparent_bg"] = bool(self.var_transparent.get())
        self._apply_style()
        self._update_labels()
        save_config(self.cfg)

    def _toggle_topmost(self):
        self.cfg["topmost"] = bool(self.var_topmost.get())
        self.root.attributes("-topmost", self.cfg["topmost"])
        save_config(self.cfg)

    def _toggle_locked(self):
        self.cfg["locked"] = bool(self.var_locked.get())
        save_config(self.cfg)

    def _toggle_unit(self):
        self.cfg["fahrenheit"] = bool(self.var_fahrenheit.get())
        save_config(self.cfg)
        self._update_labels()

    def _set_interval(self, sec: float):
        self.cfg["interval_sec"] = sec
        save_config(self.cfg)

    def _poll_loop(self):
        while self._running:
            try:
                cpu, gpu = self.reader.read_temps()
                with self._lock:
                    self._latest_cpu = cpu
                    self._latest_gpu = gpu
            except Exception:
                logging.exception("Error reading sensors")
            time.sleep(max(0.5, float(self.cfg.get("interval_sec", 2.0))))

    def _temp_color(self, celsius: float | None) -> str:
        if self._light_bg:
            if celsius is None:
                return "#4B5563"
            if celsius >= 88.0:
                return "#B91C1C"
            if celsius >= 75.0:
                return "#B45309"
            return "#111317"

        if celsius is None:
            return "#7F868D"
        if celsius >= 88.0:
            return "#F87171"
        if celsius >= 75.0:
            return "#FBBF24"
        return "#F1F3F4"

    def _format_temp(self, celsius: float | None) -> str:
        if celsius is None:
            return "--°F" if self.cfg.get("fahrenheit") else "--°C"
        if self.cfg.get("fahrenheit"):
            val = celsius * 9.0 / 5.0 + 32.0
            return f"{val:.0f}°F"
        return f"{celsius:.0f}°C"

    def _update_labels(self):
        with self._lock:
            cpu = self._latest_cpu
            gpu = self._latest_gpu

        self.cpu_val.configure(text=self._format_temp(cpu), fg=self._temp_color(cpu))
        self.gpu_val.configure(text=self._format_temp(gpu), fg=self._temp_color(gpu))

    def _refresh_ui(self):
        if not self._running:
            return
        self._update_labels()
        self.root.after(500, self._refresh_ui)

    def quit(self):
        self._running = False
        self.cfg["x"] = self.root.winfo_x()
        self.cfg["y"] = self.root.winfo_y()
        save_config(self.cfg)
        self.reader.close()
        self.root.destroy()


def main():
    setup_logging()
    logging.info("%s starting. exe=%s args=%s is_admin=%s", APP_NAME, sys.executable, sys.argv, is_admin())

    if "--no-elevate" not in sys.argv and "--elevated" not in sys.argv and not is_admin():
        if relaunch_as_admin():
            sys.exit(0)
        logging.warning("Elevation did not launch; continuing without elevation")

    try:
        logging.info("Initializing Tk...")
        root = tk.Tk()
        logging.info("Initializing SensorReader...")
        reader = SensorReader()
        logging.info("Building %s UI...", APP_NAME)
        app = CGPUTemperatureWidget(root, reader)
        root.protocol("WM_DELETE_WINDOW", app.quit)
        logging.info("Entering mainloop")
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