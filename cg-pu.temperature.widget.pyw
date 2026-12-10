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

OPACITY_LEVELS = (
    ("100%", 1.00),
    ("90%", 0.90),
    ("80%", 0.80),
    ("65%", 0.65),
    ("50%", 0.50),
    ("35%", 0.35),
    ("20%", 0.20),
)

REFRESH_RATES = (1.0, 2.0, 5.0)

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


def get_virtual_screen_bounds(root: tk.Tk) -> tuple[int, int, int, int]:
    """Return (left, top, right, bottom) across all connected monitors."""
    if sys.platform == "win32":
        try:
            user32 = ctypes.windll.user32
            left = user32.GetSystemMetrics(76)    # SM_XVIRTUALSCREEN
            top = user32.GetSystemMetrics(77)     # SM_YVIRTUALSCREEN
            width = user32.GetSystemMetrics(78)   # SM_CXVIRTUALSCREEN
            height = user32.GetSystemMetrics(79)  # SM_CYVIRTUALSCREEN
            if width > 0 and height > 0:
                return left, top, left + width, top + height
        except Exception:
            pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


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
        self._stop_event = threading.Event()
        self._after_id: str | None = None
        self._latest_cpu: float | None = None
        self._latest_gpu: float | None = None
        self._lock = threading.Lock()
        self._light_bg = False
        self._menu_win: tk.Toplevel | None = None

        self._setup_window()
        self._build_ui()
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
        vleft, vtop, vright, vbottom = get_virtual_screen_bounds(self.root)
        x = max(vleft, min(x, max(vleft, vright - 160)))
        y = max(vtop, min(y, max(vtop, vbottom - 60)))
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

    def _close_menu(self):
        if self._menu_win is not None:
            try:
                self._menu_win.destroy()
            except Exception:
                pass
            self._menu_win = None
            try:
                self.root.update()
            except Exception:
                pass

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
                pady=5,
                cursor="hand2",
            )
            lbl.pack(fill="x")
            lbl.bind("<Enter>", lambda _e: lbl.configure(bg=hover_bg))
            lbl.bind("<Leave>", lambda _e: lbl.configure(bg=menu_bg))
            lbl.bind("<Button-1>", lambda _e: cmd())

        def add_sep():
            tk.Frame(frame, bg=sep_bg, height=1).pack(fill="x", padx=6, pady=4)

        def run_and_close(fn):
            self._close_menu()
            fn()

        add_item(
            "Use Windows Accent Color",
            lambda: run_and_close(self._toggle_accent),
            checked=bool(self.cfg.get("use_accent_color", True)),
        )
        add_item(
            "Text-Only Transparent (No Box)",
            lambda: run_and_close(self._toggle_transparent),
            checked=bool(self.cfg.get("transparent_bg", False)),
        )

        cur_alpha = round(float(self.cfg.get("alpha", 0.80)), 2)
        add_item(
            f"Opacity: {int(cur_alpha * 100)}% (click to cycle)",
            lambda: run_and_close(self._cycle_opacity),
        )

        add_item(
            "Always on Top",
            lambda: run_and_close(self._toggle_topmost),
            checked=bool(self.cfg.get("topmost", True)),
        )
        add_item(
            "Lock Position",
            lambda: run_and_close(self._toggle_locked),
            checked=bool(self.cfg.get("locked", False)),
        )
        add_item(
            "Use Fahrenheit (°F)",
            lambda: run_and_close(self._toggle_unit),
            checked=bool(self.cfg.get("fahrenheit", False)),
        )

        cur_interval = float(self.cfg.get("interval_sec", 2.0))
        add_item(
            f"Refresh Rate: {int(cur_interval)}s (click to cycle)",
            lambda: run_and_close(self._cycle_interval),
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

        alpha = max(0.20, min(1.0, float(self.cfg.get("alpha", 0.80))))
        if transparent:
            self.root.attributes("-transparentcolor", TRANSPARENT_KEY)
        else:
            self.root.attributes("-transparentcolor", "")
        self.root.attributes("-alpha", alpha)

    def _bind_events(self):
        widgets = (self.root, self.container, self.cpu_label, self.cpu_val, self.gpu_label, self.gpu_val)
        for w in widgets:
            w.bind("<ButtonPress-1>", self._on_drag_start)
            w.bind("<B1-Motion>", self._on_drag_motion)
            w.bind("<ButtonRelease-1>", self._on_drag_end)
            w.bind("<Button-3>", self._on_right_click)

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

    def _on_right_click(self, event):
        self._show_menu(event.x_root, event.y_root)

    def _toggle_accent(self):
        self.cfg["use_accent_color"] = not bool(self.cfg.get("use_accent_color", True))
        if self.cfg["use_accent_color"] and self.cfg["transparent_bg"]:
            self.cfg["transparent_bg"] = False
        self._apply_style()
        self._update_labels()
        save_config(self.cfg)

    def _toggle_transparent(self):
        self.cfg["transparent_bg"] = not bool(self.cfg.get("transparent_bg", False))
        self._apply_style()
        self._update_labels()
        save_config(self.cfg)

    def _cycle_opacity(self):
        cur = round(float(self.cfg.get("alpha", 0.80)), 2)
        values = [v for _, v in OPACITY_LEVELS]
        if cur in values:
            nxt = values[(values.index(cur) + 1) % len(values)]
        else:
            nxt = values[0]
        self.cfg["alpha"] = nxt
        self._apply_style()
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
        self._update_labels()

    def _cycle_interval(self):
        cur = float(self.cfg.get("interval_sec", 2.0))
        if cur in REFRESH_RATES:
            nxt = REFRESH_RATES[(REFRESH_RATES.index(cur) + 1) % len(REFRESH_RATES)]
        else:
            nxt = REFRESH_RATES[0]
        self.cfg["interval_sec"] = nxt
        save_config(self.cfg)

    def _poll_loop(self):
        while not self._stop_event.is_set():
            try:
                cpu, gpu = self.reader.read_temps()
                with self._lock:
                    self._latest_cpu = cpu
                    self._latest_gpu = gpu
            except Exception:
                if self._stop_event.is_set():
                    break
                logging.exception("Error reading sensors")
            interval = max(0.5, float(self.cfg.get("interval_sec", 2.0)))
            self._stop_event.wait(interval)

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
        if self._stop_event.is_set():
            return
        self._update_labels()
        self._after_id = self.root.after(500, self._refresh_ui)

    def request_quit(self):
        """Close the menu first, pause briefly, then close the widget cleanly."""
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

        if sys.platform == "win32":
            try:
                hwnd = self.root.winfo_id()
                root_hwnd = ctypes.windll.user32.GetAncestor(hwnd, 2) or hwnd
                ctypes.windll.user32.ShowWindow(root_hwnd, 0)  # SW_HIDE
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