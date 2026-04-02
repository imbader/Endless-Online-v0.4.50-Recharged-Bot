from typing import Any, Dict, List, Optional, Tuple, Set, Union, Protocol
from dataclasses import dataclass, field
import pydirectinput
import time
import pymem
import threading
import frida
import pyautogui
import bresenham
import json
import math
import tkinter as tk
try:
    from ttkthemes import ThemedTk
    TTKTHEMES_AVAILABLE = True
except ImportError:
    ThemedTk = tk.Tk  # Fallback to regular Tk for macOS
    TTKTHEMES_AVAILABLE = False
from pynput import keyboard
from tkinter import ttk
from tkinter import messagebox as _tk_messagebox

try:
    from colorama import Fore as _ColoramaFore, Style as _ColoramaStyle, init as _colorama_init
    _colorama_init()
    _COLORAMA_AVAILABLE = True
except ImportError:
    _ColoramaFore = None
    _ColoramaStyle = None
    _COLORAMA_AVAILABLE = False

ANSI_COLORS = {
    "red": "\033[91m",
    "green": "\033[92m",
    "yellow": "\033[93m",
    "blue": "\033[94m",
    "magenta": "\033[95m",
    "cyan": "\033[96m",
    "white": "\033[97m",
}
ANSI_RESET = "\033[0m"

_COLORAMA_FORE_MAP = {
    "red": "LIGHTRED_EX",
    "green": "LIGHTGREEN_EX",
    "yellow": "LIGHTYELLOW_EX",
    "blue": "LIGHTBLUE_EX",
    "magenta": "LIGHTMAGENTA_EX",
    "cyan": "LIGHTCYAN_EX",
    "white": "WHITE",
}

CHAT_COLOR_MAP = {
    "red": "#f87171",
    "strategy": "#38bdf8",
}

NSBOT_UI_VERSION = "4.1"
# Main window / product title (Endless Online client build this release targets).
NS_PRODUCT_WINDOW_TITLE = f"NSBOT {NSBOT_UI_VERSION} - (EndlessOnline 0.50 -2026MARCH-)"

BOOT_BANNER = r"""
██████╗ ███████╗██████╗  █████╗ ██████╗  ██████╗ ████████╗
██╔══██╗██╔════╝██╔══██╗██╔══██╗██╔══██╗██╔═══██╗╚══██╔══╝
██████╔╝█████╗  ██████╔╝███████║██████╔╝██║   ██║   ██║   
██╔══██╗██╔══╝  ██╔══██╗██╔══██║██╔══██╗██║   ██║   ██║   
██║  ██║███████╗██║  ██║██║  ██║██║  ██║╚██████╔╝   ██║   
╚═╝  ╚═╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝    ╚═╝   
       *===================================================*
       *     NSBOT-4.1  ·  Endless Online client v0.50    *
       *===================================================*
"""

def _format_console_text(text: str, color: Optional[str] = None) -> str:
    if not color:
        return text
    if _COLORAMA_AVAILABLE and _ColoramaFore and _ColoramaStyle:
        fore_name = _COLORAMA_FORE_MAP.get(color)
        fore = getattr(_ColoramaFore, fore_name, "") if fore_name else ""
        reset = getattr(_ColoramaStyle, "RESET_ALL", "")
        return f"{fore}{text}{reset}" if fore else text
    prefix = ANSI_COLORS.get(color)
    if prefix:
        return f"{prefix}{text}{ANSI_RESET}"
    return text

def _print_boot_banner():
    """Console banner aligned with tools/_Start-NSBOT-console-art.ps1 (Discord #36393F palette)."""
    _terminal_emit_discord_background()
    raw_lines = [ln.rstrip() for ln in BOOT_BANNER.strip("\n").splitlines() if ln.strip()]
    ascii_lines = ["       " + ln for ln in raw_lines]
    if _terminal_plain():
        _RAW_PRINT("\n".join(raw_lines))
        _RAW_PRINT(_format_console_text("  NSBOT-4.1 · launch pipeline", "cyan"))
        return
    inner = 62
    rule = "─" * inner
    muted_e = _DISCORD_PANEL_BG + _DISCORD_MUTED
    accent_e = _DISCORD_PANEL_BG + _DISCORD_BLURPLE
    _RAW_PRINT(f"{muted_e}  ╭{rule}╮{_TTY_RESET}")
    _RAW_PRINT(f"{accent_e}  │{' NSBOT-4.1 '.ljust(inner)}│{_TTY_RESET}")
    _RAW_PRINT(f"{muted_e}  │{' Endless Online Recharged · trainer '.ljust(inner)}│{_TTY_RESET}")
    _RAW_PRINT(f"{muted_e}  ╰{rule}╯{_TTY_RESET}")
    _RAW_PRINT("")
    for ln in ascii_lines:
        _RAW_PRINT(f"{_DISCORD_WHITE_ON_PANEL}{ln}{_TTY_RESET}")
    _RAW_PRINT("")
    _RAW_PRINT(
        f"{_DISCORD_PANEL_BG}{_DISCORD_GREEN}  ▶  Runtime ready  ·  Frida / hooks / GUI{_DISCORD_PANEL_FG}{_TTY_RESET}"
    )
    _RAW_PRINT(f"{muted_e}  {'─' * inner}{_TTY_RESET}")
    _RAW_PRINT("")

def _boot_progress(step: int, total: int, label: str):
    total = max(total, 1)
    step = max(0, min(step, total))
    bar_len = 32
    filled = int(bar_len * step / total)
    bar = "█" * filled + "░" * (bar_len - filled)
    pct = int((step / total) * 100)
    msg = f"[BOOT] [{bar}] {pct:3d}% — {label}"
    _log_info(_format_console_text(msg, color="cyan"))
    sp = globals().get("_BOOT_SPLASH")
    if sp is not None:
        try:
            sp.set_status(f"{label} ({pct}%)")
            sp.pulse()
        except Exception:
            pass


def _boot_splash_process_events() -> None:
    """Let NS-Loader repaint while the main dashboard builds (avoids Windows 'Not responding' ghosting)."""
    sp = globals().get("_BOOT_SPLASH")
    if sp is None:
        return
    try:
        sp.root.update_idletasks()
        sp.root.update()
    except (tk.TclError, RuntimeError):
        pass


def _hide_console_window() -> bool:
    """Hide the attached console on Windows (python.exe). No-op if NSBOT_SHOW_CONSOLE=1 (legacy: CERABOT_SHOW_CONSOLE)."""
    raw = (_nsbot_env("NSBOT_SHOW_CONSOLE", "CERABOT_SHOW_CONSOLE") or "").strip().lower()
    if raw in ("1", "true", "yes", "on"):
        return False
    if sys.platform != "win32":
        return False
    try:
        whnd = ctypes.windll.kernel32.GetConsoleWindow()
        if whnd:
            ctypes.windll.user32.ShowWindow(whnd, 0)
            return True
    except Exception:
        pass
    return False


def _show_console_window() -> None:
    if sys.platform != "win32":
        return
    try:
        whnd = ctypes.windll.kernel32.GetConsoleWindow()
        if whnd:
            ctypes.windll.user32.ShowWindow(whnd, 5)
    except Exception:
        pass


_CONSOLE_CTRL_HANDLER_REF: Any = None
_CONSOLE_EXIT_HOOK_REGISTERED = False


def _close_attached_console_host_on_exit() -> None:
    """
    Close the hosting console window when the trainer exits (Windows).
    Skipped if NSBOT_KEEP_CONSOLE_ON_EXIT=1 or there is no attached console (e.g. pythonw).
    Uses SendMessage(WM_CLOSE) first so ConHost / cmd actually processes shutdown; PostMessage alone is unreliable.
    """
    if sys.platform != "win32":
        return
    raw = (_nsbot_env("NSBOT_KEEP_CONSOLE_ON_EXIT", "", "") or "").strip().lower()
    if raw in ("1", "true", "yes", "on"):
        return
    try:
        whnd = ctypes.windll.kernel32.GetConsoleWindow()
        if not whnd:
            return
        WM_CLOSE = 0x0010
        u32 = ctypes.windll.user32
        # Synchronous close request (works better than PostMessage for the console hwnd).
        try:
            u32.SendMessageW(int(whnd), WM_CLOSE, 0, 0)
        except Exception:
            pass
        try:
            u32.PostMessageW(int(whnd), WM_CLOSE, 0, 0)
        except Exception:
            pass
    except Exception:
        pass


def _register_close_console_on_process_exit_once() -> None:
    """Register atexit hook once so cmd closes after a normal shutdown (GUI closed or fatal dialog OK)."""
    global _CONSOLE_EXIT_HOOK_REGISTERED
    if _CONSOLE_EXIT_HOOK_REGISTERED:
        return
    import atexit

    _CONSOLE_EXIT_HOOK_REGISTERED = True
    atexit.register(_close_attached_console_host_on_exit)


def _install_windows_console_ctrl_handler() -> None:
    """
    If the user closes the console window (X), request a graceful GUI shutdown instead of an abrupt kill
    when the dashboard is running. Requires keeping a reference to the callback for the DLL lifetime.
    """
    global _CONSOLE_CTRL_HANDLER_REF
    if sys.platform != "win32":
        return
    try:
        HandlerRoutine = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_uint)

        def _handler_event(ctrl_type: int) -> bool:
            if int(ctrl_type) != 2:  # CTRL_CLOSE_EVENT
                return False
            gui = globals().get("BOT_GUI")
            if gui is None or not hasattr(gui, "root"):
                return False
            try:
                gui.root.after(0, gui.on_closing)
            except Exception:
                return False
            return True

        _CONSOLE_CTRL_HANDLER_REF = HandlerRoutine(_handler_event)
        ctypes.windll.kernel32.SetConsoleCtrlHandler(_CONSOLE_CTRL_HANDLER_REF, True)
    except Exception:
        _CONSOLE_CTRL_HANDLER_REF = None


def _center_tk_window_on_screen(win: tk.Misc, w: int, h: int) -> None:
    """Place a Tk window in the center of the primary screen."""
    try:
        win.update_idletasks()
        sw = int(win.winfo_screenwidth())
        sh = int(win.winfo_screenheight())
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2)
        win.geometry(f"{w}x{h}+{x}+{y}")
    except tk.TclError:
        win.geometry(f"{w}x{h}")


class BootSplash:
    """Centered NS-Loader window before the main dashboard (same process, pre-mainloop)."""

    def __init__(self) -> None:
        self._drag_dx = 0
        self._drag_dy = 0
        self.root = tk.Tk()
        self.root.title(f"NS-Loader — NSBOT {NSBOT_UI_VERSION}")
        self.root.configure(bg="#0f132a")
        _apply_tk_window_icon(self.root, self)
        self.root.resizable(False, False)
        self._topmost_applied = False
        try:
            self.root.overrideredirect(True)
        except tk.TclError:
            pass

        outer = tk.Frame(self.root, bg="#0f132a")
        outer.pack(fill="both", expand=True)

        def _bind_drag_zone(w: tk.Misc) -> None:
            w.bind("<ButtonPress-1>", self._drag_start, add="+")
            w.bind("<B1-Motion>", self._drag_move, add="+")

        header_dims = _boot_splash_load_header_image(self)
        img_w = 0
        if header_dims:
            header_photo, img_w, _img_h = header_dims
            banner_fr = tk.Frame(outer, bg="#0f132a")
            banner_fr.pack(fill="x", pady=(10, 4))
            lbl_b = tk.Label(
                banner_fr,
                image=header_photo,
                bg="#0f132a",
                bd=0,
                highlightthickness=0,
            )
            lbl_b.pack(anchor="center")
            _bind_drag_zone(banner_fr)
            _bind_drag_zone(lbl_b)

        body = tk.Frame(outer, bg="#0f132a")
        body.pack(fill="both", expand=True, padx=14, pady=(4, 14))
        text_wrap = max(420, img_w) if img_w else 440

        self._title_lbl = tk.Label(
            body,
            text=f"NSBOT {NSBOT_UI_VERSION}",
            fg="#f8fafc",
            bg="#0f132a",
            font=("Segoe UI", 18, "bold"),
        )
        self._title_lbl.pack(anchor="w", pady=(0, 4))
        self._status = tk.Label(
            body,
            text="Loading…",
            fg="#94a3b8",
            bg="#0f132a",
            font=("Segoe UI", 10),
            wraplength=text_wrap,
            justify="left",
        )
        self._status.pack(anchor="w", pady=(0, 10))
        pb_len = max(320, min(img_w, 920)) if img_w else 400
        self._pb = ttk.Progressbar(body, mode="indeterminate", length=pb_len)
        self._pb.pack(fill="x", pady=(0, 4))
        self._pb.start(12)

        _bind_drag_zone(outer)
        _bind_drag_zone(body)
        _bind_drag_zone(self._title_lbl)
        _bind_drag_zone(self._status)
        try:
            self._pb.bind("<ButtonPress-1>", self._drag_start, add="+")
            self._pb.bind("<B1-Motion>", self._drag_move, add="+")
        except tk.TclError:
            pass

        try:
            self.root.attributes("-topmost", True)
            self._topmost_applied = True
        except tk.TclError:
            pass
        try:
            self.root.update_idletasks()
            rw = max(int(self.root.winfo_reqwidth()), img_w + 28 if img_w else 480)
            rh = int(self.root.winfo_reqheight())
            _center_tk_window_on_screen(self.root, rw, rh)
        except Exception:
            _center_tk_window_on_screen(self.root, 480 if not img_w else max(480, img_w + 28), 260)
        self.pulse()

    def _drag_start(self,  event: tk.Event) -> None:
        try:
            self._drag_dx = int(event.x_root) - int(self.root.winfo_rootx())
            self._drag_dy = int(event.y_root) - int(self.root.winfo_rooty())
        except (tk.TclError, ValueError, TypeError):
            self._drag_dx = self._drag_dy = 0

    def _drag_move(self, event: tk.Event) -> None:
        try:
            x = int(event.x_root) - int(self._drag_dx)
            y = int(event.y_root) - int(self._drag_dy)
            self.root.geometry(f"+{x}+{y}")
        except (tk.TclError, ValueError, TypeError):
            pass

    def recenter_on_screen(self) -> None:
        """Keep the loader framed in the primary monitor center as status text changes size."""
        try:
            self.root.update_idletasks()
            rw = int(self.root.winfo_reqwidth())
            rh = int(self.root.winfo_reqheight())
            rw = max(rw, 320)
            rh = max(rh, 120)
            _center_tk_window_on_screen(self.root, rw, rh)
        except tk.TclError:
            pass

    def set_status(self, msg: str) -> None:
        try:
            self._status.config(text=str(msg))
            self.recenter_on_screen()
        except tk.TclError:
            pass

    def pulse(self) -> None:
        try:
            self.root.update_idletasks()
            self.root.update()
        except tk.TclError:
            pass

    def withdraw(self) -> None:
        try:
            self.root.withdraw()
            self.pulse()
        except tk.TclError:
            pass

    def deiconify(self) -> None:
        try:
            self.root.deiconify()
            if self._topmost_applied:
                try:
                    self.root.attributes("-topmost", True)
                except tk.TclError:
                    pass
            self.root.lift()
            self.recenter_on_screen()
            self.pulse()
        except tk.TclError:
            pass

    def show_fatal(
        self,
        title: str,
        message: str,
        *,
        discord_support: bool = False,
        discord_handle: str = "Imbader",
    ) -> None:
        _show_console_window()
        try:
            self._pb.stop()
        except Exception:
            pass
        if discord_support:
            self._show_fatal_discord_dialog(title, message, discord_handle)
        else:
            try:
                _tk_messagebox.showerror(title, message, parent=self.root)
            except Exception:
                try:
                    _tk_messagebox.showerror(title, message)
                except Exception:
                    pass
        self.close()

    def _show_fatal_discord_dialog(self, title: str, message: str, discord_handle: str) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title(title)
        dlg.resizable(False, False)
        _apply_tk_window_icon(dlg, dlg)
        try:
            dlg.transient(self.root)
        except tk.TclError:
            pass
        bg = "#ececec"
        try:
            dlg.configure(bg=bg)
        except tk.TclError:
            bg = "#f0f0f0"
        body = tk.Frame(dlg, bg=bg, padx=20, pady=18)
        body.pack(fill="both", expand=True)
        tk.Label(
            body,
            text=message,
            bg=bg,
            fg="#111827",
            font=("Segoe UI", 10),
            wraplength=440,
            justify="left",
        ).pack(anchor="w", pady=(0, 16))
        btns = tk.Frame(body, bg=bg)
        btns.pack(fill="x")

        def on_discord() -> None:
            _tk_messagebox.showinfo(
                "Discord support",
                f"Discord username:\n\n{discord_handle}\n\nAdd this user on Discord for support.",
                parent=dlg,
            )

        tk.Button(
            btns,
            text="= support via discord =",
            command=on_discord,
            font=("Segoe UI", 9),
        ).pack(side="left", padx=(0, 10))

        def on_ok() -> None:
            try:
                dlg.destroy()
            except tk.TclError:
                pass

        tk.Button(btns, text="OK", command=on_ok, font=("Segoe UI", 9), width=12).pack(side="right")
        dlg.protocol("WM_DELETE_WINDOW", on_ok)
        try:
            dlg.grab_set()
        except tk.TclError:
            pass
        try:
            dlg.update_idletasks()
            rw = max(int(dlg.winfo_reqwidth()), 460)
            rh = int(dlg.winfo_reqheight())
            _center_tk_window_on_screen(dlg, rw, rh)
            dlg.focus_force()
        except tk.TclError:
            pass
        try:
            self.root.wait_window(dlg)
        except tk.TclError:
            pass

    def close(self) -> None:
        global _BOOT_SPLASH
        try:
            self._pb.stop()
        except Exception:
            pass
        try:
            self.root.destroy()
        except tk.TclError:
            pass
        if _BOOT_SPLASH is self:
            _BOOT_SPLASH = None

    def clear_topmost_soon(self) -> None:
        try:
            self.root.after(400, lambda: self._drop_topmost())
        except tk.TclError:
            pass

    def _drop_topmost(self) -> None:
        try:
            self.root.attributes("-topmost", False)
        except tk.TclError:
            pass


_BOOT_SPLASH: Optional[Any] = None
from pathlib import Path
import os, sys, argparse
from collections import deque


def _nsbot_env(primary: str, legacy: str = "", default: str = "") -> str:
    """Environment lookup: ``primary`` (NSBOT_*), then optional ``legacy`` (CERABOT_*), else ``default``."""
    v = os.environ.get(primary)
    if v is not None and str(v).strip() != "":
        return str(v)
    if legacy:
        lv = os.environ.get(legacy)
        if lv is not None and str(lv).strip() != "":
            return str(lv)
    return default


import heapq
import re
import copy
import shutil
import ctypes
from ctypes import wintypes
from tkinter import messagebox, simpledialog, filedialog
try:
    import win32gui
    import win32con
    import win32process
except Exception:
    win32gui = None
    win32con = None
    win32process = None

def _app_base_dir() -> Path:
    """Return the writable base folder for config/data files."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent
BOT_GUI = None  # Global reference to the GUI instance
pydirectinput.FAILSAFE = False  # Disable fail-safe to allow corner screen interactions
pyautogui.PAUSE = 0

NPC_AOB    = "66 89 90 A0 00 00 00"
npcAddress = None
# Walk / session XY anchor: v0.50 changed LEA disp (last 4 bytes) vs v0.49 — try current build first, then legacy.
WALK_AOB = "BA 02 00 00 00 89 41 08 8D 85 E8 FD FF FF"
WALK_AOB_LEGACY_V49 = "BA 02 00 00 00 89 41 08 8D 85 F4 FD FF FF"
walkAddress = None
DIRECTIONAL_AOB = "88 53 56 8B 0D ?? ?? ?? ?? 8B 01 8B 90 ?? ?? 00 00"
directionalAddress = None
SPEECH_AOB = "89 8B 8C 02 00 00"  # mov [ebx+28C], ecx
NPC_NAME_OFFSET = 0x20
TEXT_OFFSET = 0x24

EXP_AOB = "8B 55 0C 33 F6 89 53 28 81 FE ?? ?? 00 00"
HP_AOB = "89 B4 8B F0 01 00 00"
MANA_AOB = "89 B4 8B 88 03 00 00"
OTHER_PLAYERS_AOB = "66 89 91 50 01 00 00"
MAP_ID_AOB = "89 4B 14 8B 85 1C FF FF FF 89 43 1C"
# Session kill counter path: ... call <fn>; inc dword ptr [ebx+10]
KILL_COUNTER_AOB = "8B D7 E8 ?? ?? ?? ?? FF 43 10 8B C3 8B 10 FF 52 70"

NPC_ADD1_AOB = "66 01 81 A0 00 00 00"
NPC_ADD2_AOB = "66 01 82 A2 00 00 00"

# Populated by _nsbot_init_aob_runtime_patterns(); scans try list order then fall back to built-ins.
NPC_AOB_PATTERNS: List[str] = []
WALK_AOB_PATTERNS: List[str] = []
DIRECTIONAL_AOB_PATTERNS: List[str] = []
SPEECH_AOB_PATTERNS: List[str] = []
EXP_AOB_PATTERNS: List[str] = []
HP_AOB_PATTERNS: List[str] = []
MANA_AOB_PATTERNS: List[str] = []
OTHER_PLAYERS_AOB_PATTERNS: List[str] = []
MAP_ID_AOB_PATTERNS: List[str] = []
KILL_COUNTER_AOB_PATTERNS: List[str] = []
NPC_ADD1_AOB_PATTERNS: List[str] = []
NPC_ADD2_AOB_PATTERNS: List[str] = []

# Character field / hook-site tuning (override via config/aob_overrides.json "meta").
PLAYER_EXP_FIELD_OFFSET: int = 0x28
WALK_HOOK_RVA_DELTA: int = 5
EXP_HOOK_RVA_DELTA: int = 5
KILL_COUNTER_HOOK_RVA_DELTA: int = 7
EXP_HOOK_BASE_REG: str = "ebx"
EXP_HOOK_VALUE_REG: str = "edx"
HP_HOOK_VALUE_REG: str = "esi"
MANA_HOOK_VALUE_REG: str = "esi"

_LAST_AOB_MISSING: List[str] = []
NSBOT_CLI_AOB_EXPORT: bool = False

NPC_VAR_OFFSET = 0xA0
# Frida stores the X-coordinate pointer. got_hit is read at x_ptr + 0x1D0 (int) — avoid HP pairs overlapping that dword.
NPC_HP_XPTR_INT_PAIRS: Tuple[Tuple[int, int], ...] = (
    (0x180, 0x184),
    (0x188, 0x18C),
    (0x190, 0x194),
    (0x198, 0x19C),
    (0x1A0, 0x1A4),
    (0x1A8, 0x1AC),
    (0x1B0, 0x1B4),
    (0x1B8, 0x1BC),
    (0x1C0, 0x1C4),
    (0x1C8, 0x1CC),
    (0x1D4, 0x1D8),
    (0x1D8, 0x1DC),
    (0x1DC, 0x1E0),
    (0x1E0, 0x1E4),
    (0x1E8, 0x1EC),
    (0x1F0, 0x1F4),
)
NPC_HP_XPTR_SHORT_PAIRS: Tuple[Tuple[int, int], ...] = (
    (0x188, 0x18A),
    (0x190, 0x192),
    (0x198, 0x19A),
    (0x1A0, 0x1A2),
    (0x1A8, 0x1AA),
    (0x1B0, 0x1B2),
    (0x1B8, 0x1BA),
    (0x1BC, 0x1BE),
    (0x1C0, 0x1C2),
    (0x1C4, 0x1C6),
    (0x1C8, 0x1CA),
    (0x1CC, 0x1CE),
    (0x1D4, 0x1D6),
    (0x1D8, 0x1DA),
    (0x1DC, 0x1DE),
    (0x1EC, 0x1EE),
    (0x1F0, 0x1F2),
)
# Entity base = x_ptr - NPC_VAR_OFFSET (eax in primary NPC hook layout).
NPC_HP_ENTITY_INT_PAIRS: Tuple[Tuple[int, int], ...] = (
    (0x218, 0x21C),
    (0x220, 0x224),
    (0x248, 0x24C),
    (0x250, 0x254),
    (0x258, 0x25C),
)
NPC_HP_ENTITY_SHORT_PAIRS: Tuple[Tuple[int, int], ...] = (
    (0x248, 0x24A),
    (0x250, 0x252),
    (0x254, 0x256),
    (0x258, 0x25A),
    (0x268, 0x26A),
)
# Primary NPC hook only hits `mov [eax+0xA0], dx`. Gatherables may use ecx/edx/etc.; scan those too.
ENTITY_EXTRA_MOV_MAX_HOOKS = 40
# mov word ptr [reg+0xA0], 0 — approximate despawn / slot clear (capped scan)
ENTITY_EXTRA_CLEAR_MAX_HOOKS = 15
NPC_CLEAR_WORD_AOB = "66 C7 ?? A0 00 00 00 00 00"


def _nsbot_coerce_pattern_list(entry: Any, default: str) -> List[str]:
    """Build an ordered pattern list: user entries first, then built-in default if absent."""
    seq: List[str] = []
    if isinstance(entry, list):
        seq = [str(x).strip() for x in entry if str(x).strip()]
    elif isinstance(entry, str) and entry.strip():
        seq = [entry.strip()]
    if default not in seq:
        seq.append(default)
    return seq


def _nsbot_frida_reg_ptr_expr(reg: str) -> str:
    """JavaScript expression reading a 32/64-bit CPU register as a NativePointer."""
    r = (reg or "esi").lower()
    alias = {
        "eax": "(this.context.eax || this.context.rax)",
        "ebx": "(this.context.ebx || this.context.rbx)",
        "ecx": "(this.context.ecx || this.context.rcx)",
        "edx": "(this.context.edx || this.context.rdx)",
        "esi": "(this.context.esi || this.context.rsi)",
        "edi": "(this.context.edi || this.context.rdi)",
        "ebp": "(this.context.ebp || this.context.rbp)",
        "esp": "(this.context.esp || this.context.rsp)",
    }
    return alias.get(r, alias["esi"])


def _nsbot_aob_overrides_path() -> Path:
    return _app_base_dir() / "config" / "aob_overrides.json"


def _nsbot_init_aob_runtime_patterns() -> None:
    """Load config/aob_overrides.json if present; merge into pattern lists and meta."""
    global NPC_AOB_PATTERNS, WALK_AOB_PATTERNS, DIRECTIONAL_AOB_PATTERNS, SPEECH_AOB_PATTERNS
    global EXP_AOB_PATTERNS, HP_AOB_PATTERNS, MANA_AOB_PATTERNS, OTHER_PLAYERS_AOB_PATTERNS
    global MAP_ID_AOB_PATTERNS, KILL_COUNTER_AOB_PATTERNS, NPC_ADD1_AOB_PATTERNS, NPC_ADD2_AOB_PATTERNS
    global PLAYER_EXP_FIELD_OFFSET, WALK_HOOK_RVA_DELTA, EXP_HOOK_RVA_DELTA, KILL_COUNTER_HOOK_RVA_DELTA
    global EXP_HOOK_BASE_REG, EXP_HOOK_VALUE_REG, HP_HOOK_VALUE_REG, MANA_HOOK_VALUE_REG
    global MOB_PROBE_PAIRS

    NPC_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(None, NPC_AOB)
    WALK_AOB_PATTERNS[:] = [WALK_AOB, WALK_AOB_LEGACY_V49]
    DIRECTIONAL_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(None, DIRECTIONAL_AOB)
    SPEECH_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(None, SPEECH_AOB)
    EXP_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(None, EXP_AOB)
    HP_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(None, HP_AOB)
    MANA_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(None, MANA_AOB)
    OTHER_PLAYERS_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(None, OTHER_PLAYERS_AOB)
    MAP_ID_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(None, MAP_ID_AOB)
    KILL_COUNTER_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(None, KILL_COUNTER_AOB)
    NPC_ADD1_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(None, NPC_ADD1_AOB)
    NPC_ADD2_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(None, NPC_ADD2_AOB)

    path = _nsbot_aob_overrides_path()
    if not path.is_file():
        return
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[AOB] Failed to read {path}: {exc}")
        return
    pats = raw.get("patterns") or {}
    if isinstance(pats, dict):
        if "npc" in pats:
            NPC_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(pats.get("npc"), NPC_AOB)
        if "walk" in pats:
            WALK_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(pats.get("walk"), WALK_AOB)
            if WALK_AOB_LEGACY_V49 not in WALK_AOB_PATTERNS:
                WALK_AOB_PATTERNS.append(WALK_AOB_LEGACY_V49)
        if "directional" in pats:
            DIRECTIONAL_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(pats.get("directional"), DIRECTIONAL_AOB)
        if "speech" in pats:
            SPEECH_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(pats.get("speech"), SPEECH_AOB)
        if "exp" in pats:
            EXP_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(pats.get("exp"), EXP_AOB)
        if "hp" in pats:
            HP_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(pats.get("hp"), HP_AOB)
        if "mana" in pats:
            MANA_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(pats.get("mana"), MANA_AOB)
        if "other_players" in pats:
            OTHER_PLAYERS_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(
                pats.get("other_players"), OTHER_PLAYERS_AOB
            )
        if "map_id" in pats:
            MAP_ID_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(pats.get("map_id"), MAP_ID_AOB)
        if "kill_counter" in pats:
            KILL_COUNTER_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(
                pats.get("kill_counter"), KILL_COUNTER_AOB
            )
        if "npc_add1" in pats:
            NPC_ADD1_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(pats.get("npc_add1"), NPC_ADD1_AOB)
        if "npc_add2" in pats:
            NPC_ADD2_AOB_PATTERNS[:] = _nsbot_coerce_pattern_list(pats.get("npc_add2"), NPC_ADD2_AOB)
    meta = raw.get("meta")
    if not isinstance(meta, dict):
        return

    def _meta_int_val(key: str) -> Optional[int]:
        if key not in meta:
            return None
        try:
            return int(meta[key], 0) if isinstance(meta[key], str) else int(meta[key])
        except Exception:
            return None

    v = _meta_int_val("player_exp_field_offset")
    if v is not None:
        PLAYER_EXP_FIELD_OFFSET = v
    v = _meta_int_val("walk_hook_rva_delta")
    if v is not None:
        WALK_HOOK_RVA_DELTA = v
    v = _meta_int_val("exp_hook_rva_delta")
    if v is not None:
        EXP_HOOK_RVA_DELTA = v
    v = _meta_int_val("kill_counter_hook_rva_delta")
    if v is not None:
        KILL_COUNTER_HOOK_RVA_DELTA = v

    if isinstance(meta.get("exp_hook_base_reg"), str) and meta["exp_hook_base_reg"].strip():
        EXP_HOOK_BASE_REG = meta["exp_hook_base_reg"].strip()
    if isinstance(meta.get("exp_hook_value_reg"), str) and meta["exp_hook_value_reg"].strip():
        EXP_HOOK_VALUE_REG = meta["exp_hook_value_reg"].strip()
    if isinstance(meta.get("hp_hook_value_reg"), str) and meta["hp_hook_value_reg"].strip():
        HP_HOOK_VALUE_REG = meta["hp_hook_value_reg"].strip()
    if isinstance(meta.get("mana_hook_value_reg"), str) and meta["mana_hook_value_reg"].strip():
        MANA_HOOK_VALUE_REG = meta["mana_hook_value_reg"].strip()

    raw_pairs = meta.get("mob_probe_pairs")
    if isinstance(raw_pairs, list) and raw_pairs:
        parsed: List[Tuple[int, int]] = []
        for row in raw_pairs:
            if isinstance(row, (list, tuple)) and len(row) >= 2:
                try:
                    a = int(row[0], 0) if isinstance(row[0], str) else int(row[0])
                    b = int(row[1], 0) if isinstance(row[1], str) else int(row[1])
                    parsed.append((a, b))
                except (TypeError, ValueError):
                    continue
        if parsed:
            MOB_PROBE_PAIRS[:] = parsed


_nsbot_init_aob_runtime_patterns()

SPAWN_UID_OFFSET = 0xA0
MOB_ID_OFFSET = 0x98     # we read short at address_x - 0x98
# Tried in order for each entity until uid/suid look valid (v0.50 may shift layout). Override via aob_overrides.json "meta"."mob_probe_pairs".
MOB_PROBE_PAIRS: List[Tuple[int, int]] = [
    (MOB_ID_OFFSET, SPAWN_UID_OFFSET),
    (0x90, 0xA0),
    (0x88, 0xA0),
    (0x9C, 0xA4),
    (0xA0, 0xB0),
    (0x80, 0xA0),
    (0x94, 0xA0),
]
MOB_ID_FILTERS = {285, 302, 188, 422, 538, 286, 292, 672, 301, 543, 325, 321, 
                  319, 305, 502, 511, 512, 513, 514, 754, 413, 15, 324, 412, 84, 
                  421, 422, 417}
# Game object IDs for gatherables (ore, trees, etc.) — same memory path as NPCs; used for map highlight only (not combat).
RESOURCE_MAP_IDS: Set[int] = set()
PRIORITY_TARGETS: List[int] = []

COMBAT_STRATEGY_DEFAULT = "default"
COMBAT_STRATEGY_CENTAUR = "centaur"
CENTAUR_NPC_UID = 296
CENTAUR_SWING_BUDGET = 4
CENTAUR_SWING_ESTIMATE_S = 0.38
CENTAUR_KITE_ONCE_THEN_BURN = False
CENTAUR_XP_GATE_TIMEOUT_S = 6.0
CENTAUR_XP_GATE_ACTIVE: bool = False
CENTAUR_XP_GATE_BASELINE: Optional[int] = None
CENTAUR_XP_GATE_DEADLINE_MONO: float = 0.0
STRATEGY_PRESET_CHOICES: Tuple[Tuple[str, str], ...] = (
    ("Default", COMBAT_STRATEGY_DEFAULT),
    ("Centaur (NPC 296)", COMBAT_STRATEGY_CENTAUR),
)
COMBAT_STRATEGY = COMBAT_STRATEGY_DEFAULT

# Multi-target queue (optional): viewport proxy in tiles — see CONFIG_STATE / GUI; env NSBOT_MT_VIEWPORT_TILES (legacy: CERABOT_*) overrides radius.
MULTI_TARGET_QUEUE_ENABLE = False
MULTI_TARGET_VIEWPORT_TILES = 15

LAST_MOVED_TIMER_SECONDS = 35     # how long before unmoved NPC is stale
NPC_STALE_LAST_SEEN_SEC = 2.0     # drop manager entry if not refreshed (see last_seen)
FLANK_RANGE = 1
WEAPON_MODE_UNARMED = "unarmed"
WEAPON_MODE_MELEE = "melee"
WEAPON_MODE_BOW = "bow"
WEAPON_MODE_BOW_LOTUS = "bow_lotus"
WEAPON_PRESET_CHOICES: Tuple[Tuple[str, str], ...] = (
    ("Unarmed", WEAPON_MODE_UNARMED),
    ("Melee (1 tile)", WEAPON_MODE_MELEE),
    ("Bow (2 tiles)", WEAPON_MODE_BOW),
    ("Bow · Lotus (3 then 2)", WEAPON_MODE_BOW_LOTUS),
)
WEAPON_MODE = WEAPON_MODE_MELEE
INVALID_COORD_LIMIT = 100    # legacy cap for small brute-force fills / old helpers (see MAP_COORD_MAX)
try:
    _MAP_COORD_ENV = int(str(_nsbot_env("NSBOT_MAP_COORD_MAX", "CERABOT_MAP_COORD_MAX", "2048")).strip(), 0)
except ValueError:
    _MAP_COORD_ENV = 2048
MAP_COORD_MAX = max(100, _MAP_COORD_ENV)  # world tile bounds for live memory + map (EO maps can exceed 100)
# Map canvas: draw NPCs/players farther than the walkable tile diamond so "Wide" radius modes reveal distant spawns.
MAP_ENTITY_RENDER_RADIUS_SCALE = 2.9   # multiplier on grid_radius (Chebyshev tile distance)
MAP_ENTITY_RENDER_RADIUS_EXTRA = 14   # tiles added after scaling
MAP_ENTITY_RENDER_RADIUS_CAP = 180    # clamp (avoid huge off-screen lists)
RANGE_MODE = {}
# Bow Lotus: adjacency volley tick count per target (combat_thread); cleared on target drop.
lotus_d1_volley_tick_count: Dict[str, int] = {}
COMBAT_STICKY_TARGET = True  # bow/ranged commit gating; target lock always held while current NPC still in valid_npcs
COMBAT_DASH_ENABLED = False
COMBAT_DASH_MIN_TILES = 10
COMBAT_DASH_COOLDOWN_S = 2.5
COMBAT_DASH_SKIP_TILES = 2  # in-game dash advances ~2 cardinal tiles
COMBAT_DASH_KEY = "f2"
COMBAT_STUCK_SECONDS = 1.2
COMBAT_STUCK_AGGRESSIVE_SECONDS = 2.5
# Bow Lotus: force kite after this many combat-loop ticks while adjacent (approx. two volleys at ~20ms tick).
LOTUS_DIST1_VOLLEY_TICKS = 18
# After kite/sidestep/dash facing, block generic flank this long: face-only + lotus_align/approach only
# (_apply_path_step rejects any in-band step with Chebyshev strictly closer to NPC).
LOTUS_NO_DEFAULT_PATH_S = 0.60
# Max arrow hold for Lotus combat steps — default 0.12s allowed double-tile drifts on EO.
LOTUS_MOVE_HOLD_S = 0.038
AVOID_OTHER_PLAYERS = False
map_data_lock = threading.Lock()
# Skip deep map_data list compare each tick; bump MAP_DATA_VERSION only when world-relevant fields change.
_LAST_PUBLISHED_MAP_WORLD_SIG: Optional[Tuple[Any, ...]] = None
# #region agent log
_AGENT_DEBUG_SESSION = "547d84"
_AGENT_DEBUG_LOG = Path(__file__).resolve().parent / f"debug-{_AGENT_DEBUG_SESSION}.log"
_last_force_reload_mono: float = 0.0
# NDJSON agent debug log (debug-<session>.log): on by default; set NSBOT_AGENT_DEBUG=0|off|false|no to disable (legacy: CERABOT_*).
_ADL_RAW = str(_nsbot_env("NSBOT_AGENT_DEBUG", "CERABOT_AGENT_DEBUG", "") or "").strip().lower()
_AGENT_DEBUG_FILE_LOG: bool = _ADL_RAW not in ("0", "false", "no", "off")


def _agent_debug_ndjson(
    hypothesis_id: str,
    location: str,
    message: str,
    data: Optional[Dict[str, Any]] = None,
    *,
    run_id: str = "pre",
) -> None:
    if not _AGENT_DEBUG_FILE_LOG:
        return
    try:
        payload = {
            "sessionId": _AGENT_DEBUG_SESSION,
            "runId": run_id,
            "hypothesisId": hypothesis_id,
            "location": location,
            "message": message,
            "data": data or {},
            "timestamp": int(time.time() * 1000),
        }
        with _AGENT_DEBUG_LOG.open("a", encoding="utf-8") as _af:
            _af.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except Exception:
        pass


_AGENT_DEBUG_NDJ_THROTTLE_LAST: Dict[str, float] = {}


def _agent_debug_ndjson_throttled(
    throttle_key: str,
    interval_s: float,
    hypothesis_id: str,
    location: str,
    message: str,
    data: Optional[Dict[str, Any]] = None,
    *,
    run_id: str = "pre",
) -> None:
    """Rate-limit NDJSON lines per throttle_key (state change = new key still logs immediately)."""
    if not _AGENT_DEBUG_FILE_LOG:
        return
    try:
        now_m = time.monotonic()
        prev = _AGENT_DEBUG_NDJ_THROTTLE_LAST.get(throttle_key, 0.0)
        if now_m - prev < float(interval_s):
            return
        _AGENT_DEBUG_NDJ_THROTTLE_LAST[throttle_key] = now_m
    except Exception:
        pass
    _agent_debug_ndjson(hypothesis_id, location, message, data, run_id=run_id)


# #endregion
# Faster map/NPC paint after combat resync; lower = more CPU (user-tunable).
# check_player_data loop delay: lower = fresher NPC dots / map_data (more CPU + pymem reads).
MAP_DATA_POLL_SLEEP_S = 0.02
# Map tab: when many NPCs are drawn, cap redraw rate and use LOD (see _render_map).
MAP_UI_HEAVY_NPC_THRESHOLD = 10
MAP_UI_REDRAW_INTERVAL_HEAVY_S = 0.06
MAP_UI_NPC_LOD_DETAIL_CHEB_EXTRA = 3
MAP_UI_MT_QPATH_CACHE_TTL_S = 0.28

# Quick presets for GUI: Map tab "Performance" (also persisted as individual fields in config).
_UI_PERF_PRESETS: Dict[str, Dict[str, float]] = {
    "smooth": {
        "ui_map_refresh_s": 0.016,
        "ui_update_interval_ms": 16.0,
        "map_data_poll_sleep_s": 0.016,
        "map_ui_heavy_npc_threshold": 12.0,
        "map_ui_redraw_interval_heavy_s": 0.05,
        "map_ui_npc_lod_detail_cheb_extra": 4.0,
        "ui_other_players_refresh_s": 0.22,
    },
    "balanced": {
        "ui_map_refresh_s": 0.02,
        "ui_update_interval_ms": 20.0,
        "map_data_poll_sleep_s": 0.02,
        "map_ui_heavy_npc_threshold": 10.0,
        "map_ui_redraw_interval_heavy_s": 0.06,
        "map_ui_npc_lod_detail_cheb_extra": 3.0,
        "ui_other_players_refresh_s": 0.20,
    },
    "low_cpu": {
        "ui_map_refresh_s": 0.05,
        "ui_update_interval_ms": 40.0,
        "map_data_poll_sleep_s": 0.04,
        "map_ui_heavy_npc_threshold": 6.0,
        "map_ui_redraw_interval_heavy_s": 0.12,
        "map_ui_npc_lod_detail_cheb_extra": 1.0,
        "ui_other_players_refresh_s": 0.45,
    },
}


def _clamp_config_ui_performance_state() -> None:
    """Keep UI/hook tuning fields in safe ranges; mutates CONFIG_STATE."""
    CONFIG_STATE.ui_map_refresh_s = max(0.012, min(0.30, float(CONFIG_STATE.ui_map_refresh_s)))
    CONFIG_STATE.ui_update_interval_ms = max(10, min(100, int(CONFIG_STATE.ui_update_interval_ms)))
    CONFIG_STATE.map_data_poll_sleep_s = max(0.01, min(0.12, float(CONFIG_STATE.map_data_poll_sleep_s)))
    CONFIG_STATE.map_ui_heavy_npc_threshold = max(3, min(40, int(CONFIG_STATE.map_ui_heavy_npc_threshold)))
    CONFIG_STATE.map_ui_redraw_interval_heavy_s = max(0.04, min(0.50, float(CONFIG_STATE.map_ui_redraw_interval_heavy_s)))
    CONFIG_STATE.map_ui_npc_lod_detail_cheb_extra = max(0, min(8, int(CONFIG_STATE.map_ui_npc_lod_detail_cheb_extra)))
    CONFIG_STATE.ui_other_players_refresh_s = max(0.10, min(3.0, float(CONFIG_STATE.ui_other_players_refresh_s)))


def _apply_ui_performance_config_to_globals() -> None:
    """Copy clamped CONFIG_STATE UI/hook tuning into module globals used by GUI and check_player_data."""
    global UI_MAP_REFRESH_S, UI_UPDATE_INTERVAL_MS, MAP_DATA_POLL_SLEEP_S
    global MAP_UI_HEAVY_NPC_THRESHOLD, MAP_UI_REDRAW_INTERVAL_HEAVY_S, MAP_UI_NPC_LOD_DETAIL_CHEB_EXTRA
    global UI_OTHER_PLAYERS_REFRESH_S

    _clamp_config_ui_performance_state()
    UI_MAP_REFRESH_S = float(CONFIG_STATE.ui_map_refresh_s)
    UI_UPDATE_INTERVAL_MS = int(CONFIG_STATE.ui_update_interval_ms)
    MAP_DATA_POLL_SLEEP_S = float(CONFIG_STATE.map_data_poll_sleep_s)
    MAP_UI_HEAVY_NPC_THRESHOLD = int(CONFIG_STATE.map_ui_heavy_npc_threshold)
    MAP_UI_REDRAW_INTERVAL_HEAVY_S = float(CONFIG_STATE.map_ui_redraw_interval_heavy_s)
    MAP_UI_NPC_LOD_DETAIL_CHEB_EXTRA = int(CONFIG_STATE.map_ui_npc_lod_detail_cheb_extra)
    UI_OTHER_PLAYERS_REFRESH_S = float(CONFIG_STATE.ui_other_players_refresh_s)


current_path_tiles: List[Tuple[int, int]] = []
path_fade_timestamp: Optional[float] = None
RECENT_REMOVALS: Dict[str, Tuple[str, float]] = {}
player_base = None
_FRIDA_HOOKS_LOCK = threading.Lock()
_FRIDA_HOOKS: List[Tuple[str, Any, Any]] = []
_RUNTIME_STATE_LOCK = threading.RLock()

recent_speech_log = deque(maxlen=120)
npc_last_speech = {}             # addr_hex -> {"text": str, "ts": float}
speech_quarantine_until = 0.0
speech_quarantine_reason = ""
speech_quarantine_source = ""

def _append_recent_chat(source_label: str, text: str, *, color: Optional[str] = None):
    """Add a line to the recent chat log with optional color metadata."""
    try:
        ts = time.time()
    except Exception:
        ts = 0.0
    recent_speech_log.append((ts, source_label, text, color))
TRIGGERS = [
    r'\bmax\b',
    r'\bnecklace\b',
    r'\bdecoy\b',
    r'\bdcoy\b',
    r'\bplease stop\b',
    r'\b5\b',
]  # optional regex triggers
SPEECH_QUARANTINE_SEC = 120.0
other_players = {}  # Dict to store found player X addresses (used by get_nearby_players)
other_players_lock = threading.Lock()

TARGET_PID = None  # Selected Endless.exe PID when multiple clients are open

# When the game client exits, watchdog triggers full GUI shutdown (see _game_client_watchdog_loop).
_GAME_EXIT_SHUTDOWN_STARTED = threading.Event()
_GAME_WATCHDOG_POLL_S = 1.0
_GAME_WATCHDOG_CONSECUTIVE_MISSES = 2

x_address = None
y_address = None
directional_address = None
mapIdAddress = None
killCounterAddress = None
current_target_npc = None
current_secondary_target_npc = None  # Queued mob while multi-target mode engages primary (address hex str).
pm = None  # Global pymem instance
stat_base = None  
CLICKING_ENABLED = True
resurrect_points = []
player_click_point = None  # Client pixel for self-heal click on player after F6
movement_allowed = threading.Event()
movement_allowed.set()
clicks_in_progress = threading.Event()
WANDER_TIMEOUT_S = 15.0  # max time to wander with no targets before re-running Home
game_win = None
STOP_HOME_IF_TARGET = True
IGNORE_PROTECTION = False          # False = protection ON, True = ignore (boss mode)
POST_PROTECT_GRACE_S = 2.0       # tiny debounce after protection ends
NEARBY_THREAT_RADIUS = 1         # radius for threat detection
DARK_MODE = True                   # Forced dark mode

HOME_POS = (3, 12)     # <<< SET THIS to your desired (X, Y) "home" tile
RUN_HOME_AFTER_KILL = True
HOME_NEAR_THRESH = 1       # distance in tiles considered "arrived
HOME_TRAVEL_TIMEOUT = 0.0  # <= 0 disables home-navigation timeout
# Session tile captured at Start; XP-panic walkback target (separate from HOME_POS).
BOT_SESSION_ANCHOR_XY: Optional[Tuple[int, int]] = None
NPC_PERIODIC_RELOAD_ENABLE = True
NPC_PERIODIC_RELOAD_S = 60.0
NPC_RELOAD_MIN_GAP_S = 30.0
XP_PANIC_ENABLE = True
XP_PANIC_NO_PROGRESS_S = 30.0
_BOT_SANITY_WATCHDOG_POLL_S = 0.5
_bot_sanity_last_progress_mono: float = 0.0
_bot_sanity_last_exp: Optional[int] = None
_bot_sanity_hp_track_addr: Optional[str] = None
_bot_sanity_hp_last_cur: Optional[int] = None
_bot_sanity_periodic_last_mono: float = 0.0
_xp_panic_recovery_lock = threading.Lock()
HP_HOME_ENABLED   = False   # master toggle for HP-based home logic
HP_HOME_ACTIVE    = False
HP_HOME_LOW_PCT   = 30.0    # go home if HP <= this %
HP_HOME_HIGH_PCT  = 60.0    # stand up again when HP >= this %
AUTO_LOAD_MAP_BY_ID = False
START_MAP_ID: Optional[int] = None
_wander_damage_abort = False
HP_HOME_ABORT_LOCK = False
HP_HOME_LAST_ABORT = 0.0
home_routine_running = threading.Event()
WALKABLE_ARG: Optional[str] = None  # Set in main via _parse_nsbot_cli_early()
_WALKABLE_CACHE_LOCK = threading.Lock()
_WALKABLE_CACHE_TILES: Optional[Set[Tuple[int, int]]] = None
_WALKABLE_CACHE_PATH: Optional[Path] = None
_WALKABLE_CACHE_MTIME: Optional[float] = None
IMMUNITY_SEC = 0.0  # first N seconds to ignore death detection for a fresh target
_target_immunity_until = {}  # addr_hex -> monotonic deadline
BOSS_AGGRO_TOGGLE = True  # <<< Toggle for boss aggro detection during sitting
SIT_TIMER_SECONDS = 70   # <<< Configurable sit timer in seconds
APP_BASE_DIR = _app_base_dir()
WALKABLE_MAPS_DIR = APP_BASE_DIR / "walkable_maps"
CONFIG_DIR = APP_BASE_DIR / "config"
WALKABLE_RECENTS_FILE = CONFIG_DIR / "walkable_recents.json"
RECENT_WALKABLE_MAPS_MAX = 8
DEBUG_SESSION_LOG = APP_BASE_DIR / "debug-2161dc.log"
EO_APP_ICON_NAME = "eo_ns.png"
_APP_ICON_CANDIDATES = ("eo_ns.png", "nsbot_icon.png", "app_icon.png")
# Boot splash banner (JPEG); placed in config/. Native pixel size is preserved in the window.
SPLASH_HEADER_JPG_NAME = "header.jpg"
WHATS_NEW_ACK_FILENAME = "whats_new_ack.json"
# Bump when you ship a new What's New splash for the same product line.
WHATS_NEW_SPLASH_ID = "ns41_eo050_202603"


def _resolved_app_icon_path() -> Optional[Path]:
    """PNG in config/, icons/, assets/, or repo root (see ``_APP_ICON_CANDIDATES``)."""
    bases = (CONFIG_DIR, APP_BASE_DIR / "icons", APP_BASE_DIR / "assets", APP_BASE_DIR)
    for base in bases:
        for name in _APP_ICON_CANDIDATES:
            try:
                p = (base / name).resolve()
                if p.is_file():
                    return p
            except Exception:
                pass
    return None


def _apply_macos_dock_icon(icon_path: Optional[Path]) -> None:
    """
    macOS shows the Python app icon in the Dock when you run ``python ns-3.01.py``.
    Setting NSApplication's icon updates the Dock for this process when PyObjC is available:
    ``pip install pyobjc-framework-Cocoa`` (macOS only).
    """
    if sys.platform != "darwin" or not icon_path or not icon_path.is_file():
        return
    try:
        from AppKit import NSApplication, NSImage  # type: ignore[import-not-found]
    except Exception:
        return
    try:
        app = NSApplication.sharedApplication()
        img = NSImage.alloc().initWithContentsOfFile_(str(icon_path))
        if img is not None:
            app.setApplicationIconImage_(img)
    except Exception:
        pass


def _load_tk_icon_image(holder: Any) -> Optional[Any]:
    """``PhotoImage`` for title bar: PNG from disk, else ``config/header.jpg`` via Pillow (64px)."""
    p = _resolved_app_icon_path()
    if p:
        try:
            img = tk.PhotoImage(file=str(p))
            setattr(holder, "_tk_app_icon_image", img)
            return img
        except Exception:
            pass
    header = _boot_splash_header_path()
    if not header:
        return None
    try:
        from PIL import Image, ImageTk  # type: ignore[import-not-found]

        try:
            resample = Image.Resampling.LANCZOS  # type: ignore[attr-defined]
        except AttributeError:
            resample = Image.LANCZOS  # type: ignore[attr-defined]
        im = Image.open(header).convert("RGBA")
        im.thumbnail((64, 64), resample)
        photo = ImageTk.PhotoImage(im)
        setattr(holder, "_tk_app_icon_from_header", photo)
        return photo
    except Exception:
        return None


def _apply_tk_window_icon(root: tk.Misc, holder: Any) -> None:
    """Window / taskbar icon; keep ref on ``holder`` for Tk PhotoImage GC."""
    img = _load_tk_icon_image(holder)
    if not img:
        return
    try:
        root.iconphoto(True, img)
    except Exception:
        pass
    dock = _resolved_app_icon_path() or _boot_splash_header_path()
    _apply_macos_dock_icon(dock)


def _boot_splash_header_path() -> Optional[Path]:
    try:
        p = (CONFIG_DIR / SPLASH_HEADER_JPG_NAME).resolve()
        if p.is_file():
            return p
    except Exception:
        pass
    return None


def _boot_splash_load_header_image(holder: Any) -> Optional[Tuple[Any, int, int]]:
    """
    Load ``config/header.jpg`` for BootSplash at native resolution (requires Pillow for JPEG).
    Returns (ImageTk.PhotoImage, width, height) and stores ref on ``holder`` for GC.
    """
    path_ob = _boot_splash_header_path()
    if not path_ob:
        return None
    try:
        from PIL import Image, ImageTk  # type: ignore[import-not-found]
    except ImportError:
        print(
            f"[BOOT] Splash header {SPLASH_HEADER_JPG_NAME} requires Pillow: pip install Pillow",
            file=sys.stderr,
        )
        return None
    try:
        pil_img = Image.open(path_ob).convert("RGB")
        iw, ih = pil_img.size
        photo = ImageTk.PhotoImage(pil_img)
        setattr(holder, "_splash_header_photo", photo)
        return (photo, int(iw), int(ih))
    except Exception as exc:
        print(f"[BOOT] Could not load splash header {path_ob}: {exc}", file=sys.stderr)
        return None


def _whats_new_ack_path() -> Path:
    return CONFIG_DIR / WHATS_NEW_ACK_FILENAME


def _whats_new_acknowledged() -> bool:
    path = _whats_new_ack_path()
    if not path.is_file():
        return False
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return bool(isinstance(data, dict) and data.get(WHATS_NEW_SPLASH_ID))
    except Exception:
        return False


def _persist_whats_new_ack() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    path = _whats_new_ack_path()
    payload: Dict[str, Any] = {}
    if path.is_file():
        try:
            with path.open("r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                payload = raw
        except Exception:
            pass
    payload[WHATS_NEW_SPLASH_ID] = True
    tmp = CONFIG_DIR / ".whats_new_ack_write.tmp"
    try:
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        tmp.replace(path)
    except Exception:
        try:
            if tmp.is_file():
                tmp.unlink()
        except Exception:
            pass


def _debug_session_log(message: str, data: dict, hypothesis_id: str = "") -> None:
    # region agent log
    try:
        rec = {
            "sessionId": "2161dc",
            "timestamp": int(time.time() * 1000),
            "message": message,
            "data": data,
            "hypothesisId": hypothesis_id,
        }
        with DEBUG_SESSION_LOG.open("a", encoding="utf-8") as _df:
            _df.write(json.dumps(rec, default=str) + "\n")
    except Exception:
        pass
    # endregion
DEFAULT_CONFIG_FILE_NAME = "nsbot_config.json"
# Older installs used this name; still read when nsbot_config.json is absent (not renamed on disk automatically).
MIGRATE_FROM_CONFIG_NAME = "cerabot_config.json"
LEGACY_CONFIG_FILE_NAME = "cerafrog_config.json"
CONFIG_FILE = str((CONFIG_DIR / DEFAULT_CONFIG_FILE_NAME).resolve())  # Active config file path
KILL_QUARANTINE_SEC = 1.0        # keep a killed NPC muted for ~8s (prevents re-targeting during home routine)
MAP_NPC_HIDE_AFTER_KILL_S = 22.0  # pointer-based ghost suppression (no global mob-id fingerprint — that hid live duplicates)
MAP_NPC_HIDE_AFTER_REMOVAL_S = 4.0  # short; avoid masking a reused pointer
RECENTLY_KILLED: Dict[str, float] = {}  # addr_hex -> time.monotonic()
_last_kill_ts: Dict[str, float] = {}
_kill_lock = threading.Lock()
KILL_DEBOUNCE_SEC = 0.25
CLIENT_REFRESH_F12_COOLDOWN_S = 4.0
_last_client_refresh_f12_mono: float = 0.0
DIRECTIONAL_LOOT = True          # pick 1 of 4, based on facing
LOOT_HOLD_SECONDS = 3.0       # how long to keep clicking one spot

HARVEST_MODE = False
_harvest_thread: Optional[threading.Thread] = None
HARVEST_CANCEL = threading.Event()
_current_harvest_node: Optional[Tuple[int, int]] = None
_harvest_node_timers: Dict[Tuple[int, int], float] = {}
_harvest_first_cycle_complete = False
DEBUG_HARVEST = False
DEBUG_MOVEMENT = False
_MOVEMENT_DEBUG_STATS: Dict[str, int] = {
    "astar_calls": 0,
    "astar_expanded_total": 0,
    "goto_replans": 0,
    "goto_path_reuses": 0,
}
HARVEST_PROFILES: Dict[str, Dict[str, Any]] = {}
_HARVEST_WALKABLE_MIGRATION_TRIED: Set[str] = set()
_last_harvest_dash_mono: float = 0.0
FAST_CLICK = False
FAST_CLICK_BURST_COUNT = 3
FAST_CLICK_GAP_S = 0.12 
PICKUP_CLICK_BURST = 3
PICKUP_CLICK_GAP_S = 0.06
PICKUP_ATTEMPT_COOLDOWN_S = 0.35
UNARMED_CLICK_BURST = 3
UNARMED_CLICK_GAP_S = 0.05
UNARMED_ACTION_COOLDOWN_S = 0.14
ATTACK_RECENCY_S = 0.3
last_attack_time = 0.0
last_attack_addr = None
ATTACK_ACTIVE = False
vanish_timer: Dict[str, float] = {}
get_player_coords = None
_HP_FRIDA_SESSION = None
_HP_FRIDA_SCRIPT  = None  # Keep Python-side reference so hook script is not GC'd.
_MANA_FRIDA_SESSION = None
_MANA_FRIDA_SCRIPT  = None  # Keep Python-side reference so hook script is not GC'd.
_MAP_ID_FRIDA_SESSION = None
_MAP_ID_FRIDA_SCRIPT = None
_KILL_COUNTER_FRIDA_SESSION = None
_KILL_COUNTER_FRIDA_SCRIPT = None
NO_CLICK_UNTIL = 0.0
F5_TAP_COUNT = 24
HOME_AFTER_KILLS_N = 1
KILLS_SINCE_HOME = 0

HEAL_X_ENABLED = False
_heal_x_combat_motion_busy = False
heal_x_suppress_f6_toggle_until = 0.0
# Set by HealX evade: combat will only engage this mob type until it disappears (then cleared).
HEALX_COUNTERATTACK_UID: Optional[int] = None
_heal_x_post_kill_mono: float = 0.0

UI_UPDATE_INTERVAL_MS = 20
UI_RUNTIME_REFRESH_S = 0.10
UI_MAP_REFRESH_S = 0.02
UI_OTHER_PLAYERS_REFRESH_S = 0.20
UI_STATS_REFRESH_S = 0.50
UI_CHAT_REFRESH_S = 0.20

_WARN_THROTTLE: Dict[str, float] = {}
LOG_VERBOSITY = int(str(_nsbot_env("NSBOT_LOG_VERBOSITY", "CERABOT_LOG_VERBOSITY", "1")).strip() or "1")  # 0=warn/error, 1=info, 2=debug
_RAW_PRINT = print

_MAP_ID_LOCK = threading.Lock()
CURRENT_MAP_ID: Optional[int] = None
LAST_MAP_ID_TS: float = 0.0

_WALKABLE_SOURCE_LOCK = threading.Lock()
WALKABLE_SOURCE_MODE = "file"  # "file" or "default_grid"
WALKABLE_SOURCE_MESSAGE = ""
WALKABLE_SOURCE_PATH: Optional[str] = None
_INITIAL_CONFIG_STATE: Optional["ConfigState"] = None

DIR_TO_SLOT = {
    0: 2,  # 0 = Down  -> points[2]
    1: 3,  # 1 = Left  -> points[3]
    2: 0,  # 2 = Up    -> points[0]
    3: 1,  # 3 = Right -> points[1]
}

FACING_NAME_TO_CODE = {"DOWN": 0, "LEFT": 1, "UP": 2, "RIGHT": 3}

bot_running = False  # set true only when Start is pressed

HOTKEY_BINDINGS = {
    "mine": "f1",        # Tool hotkey for mining
    "chop": "f2",        # Tool hotkey for chopping
    "buff": "f5",        # Buff hotkey
    "heal_x_skill": "f6",   # Heal X in-game skill key (F6 + click sequence)
    "sit_cancel": "f7",  # Sit animation cancel
    "weapon": "f8",      # Combat weapon switch
    "stand": "f11",      # Stand up from sit
}

@dataclass
class ConfigState:
    boss_aggro_toggle: bool = True
    sit_timer_seconds: int = 70
    last_moved_timer_seconds: int = 35
    mob_id_filters: Set[int] = field(default_factory=set)
    resource_map_ids: Set[int] = field(default_factory=set)
    priority_targets: List[int] = field(default_factory=list)
    home_pos: Tuple[int, int] = (3, 12)
    flank_range: int = 1
    weapon_mode: str = WEAPON_MODE_MELEE
    combat_sticky_target: bool = True
    combat_dash_enabled: bool = False
    combat_dash_min_tiles: int = 10
    combat_dash_cooldown_s: float = 2.5
    combat_dash_key: str = "f2"
    combat_stuck_seconds: float = 1.2
    combat_stuck_aggressive_seconds: float = 2.5
    run_home_after_kill: bool = True
    clicking_enabled: bool = True
    fast_click: bool = False
    fast_click_burst_count: int = 3
    fast_click_gap_s: float = 0.12
    heal_x_enabled: bool = False
    ignore_protection: bool = False
    f5_tap_count: int = 24
    wander_timeout_s: float = 15.0
    home_after_kills_n: int = 1
    avoid_other_players: bool = False
    hp_home_enabled: bool = False
    hp_home_low_pct: float = 30.0
    hp_home_high_pct: float = 60.0
    auto_load_map_by_id: bool = False
    start_map_id: Optional[int] = None
    resurrect_points: List[Tuple[int, int]] = field(default_factory=list)
    player_click_point: Optional[Tuple[int, int]] = None
    dark_mode: bool = True
    hotkey_bindings: Dict[str, str] = field(default_factory=dict)
    harvest_profiles: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    combat_strategy: str = COMBAT_STRATEGY_DEFAULT
    npc_periodic_reload_enable: bool = True
    npc_periodic_reload_s: float = 60.0
    npc_reload_min_gap_s: float = 30.0
    xp_panic_enable: bool = True
    xp_panic_no_progress_s: float = 30.0
    multi_target_queue_enable: bool = False
    multi_target_viewport_tiles: int = 15
    # Map/GUI refresh and game poll (see Map tab Performance; saved in nsbot_config.json).
    ui_map_refresh_s: float = 0.02
    ui_update_interval_ms: int = 20
    map_data_poll_sleep_s: float = 0.02
    map_ui_heavy_npc_threshold: int = 10
    map_ui_redraw_interval_heavy_s: float = 0.06
    map_ui_npc_lod_detail_cheb_extra: int = 3
    ui_other_players_refresh_s: float = 0.20

@dataclass
class RuntimeState:
    bot_running: bool = False
    attack_active: bool = False
    last_attack_time: float = 0.0
    last_attack_addr: Optional[str] = None
    no_click_until: float = 0.0
    target_pid: Optional[int] = None

CONFIG_STATE = ConfigState()
RUNTIME_STATE = RuntimeState()

def _coerce_int_set(values: Any, fallback: Optional[Set[int]] = None) -> Set[int]:
    out: Set[int] = set()
    src = values if values is not None else (fallback or set())
    for v in src:
        try:
            out.add(int(v))
        except Exception:
            pass
    return out

def _coerce_priority_list(values: Any, limit: int = 3) -> List[int]:
    cleaned: List[int] = []
    if not values:
        return cleaned
    for raw in values:
        try:
            npc_id = int(raw)
        except (TypeError, ValueError):
            continue
        if npc_id in cleaned:
            continue
        cleaned.append(npc_id)
        if len(cleaned) >= limit:
            break
    return cleaned


def _coerce_harvest_profiles(raw: Any) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if not isinstance(raw, dict):
        return out
    for k, v in raw.items():
        if not isinstance(v, dict):
            continue
        key = _harvest_profile_storage_key(str(k) if k is not None else None)
        nodes = v.get("harvest_nodes")
        if not isinstance(nodes, list):
            nodes = []
        disp = v.get("display_name")
        if not disp:
            disp = str(k) if k is not None else key
        try:
            hd = int(v.get("harvest_dash_min_tiles", 10))
        except Exception:
            hd = 10
        hd = max(3, min(30, hd))
        out[key] = {
            "display_name": str(disp),
            "harvest_nodes": copy.deepcopy(nodes),
            "harvest_random_mode": bool(v.get("harvest_random_mode", False)),
            "harvest_intelligent_mode": bool(v.get("harvest_intelligent_mode", False)),
            "harvest_dash_min_tiles": hd,
        }
    return out


def _harvest_profiles_for_json_export(profiles: Any) -> Dict[str, Any]:
    if not isinstance(profiles, dict) or not profiles:
        return {}
    payload: Dict[str, Any] = {}
    for key, prof in profiles.items():
        if not isinstance(prof, dict):
            continue
        sk = str(key) if key else "__default__"
        try:
            hd = int(prof.get("harvest_dash_min_tiles", 10))
        except Exception:
            hd = 10
        hd = max(3, min(30, hd))
        payload[sk] = {
            "display_name": str(prof.get("display_name") or sk),
            "harvest_nodes": copy.deepcopy(prof.get("harvest_nodes") or []),
            "harvest_random_mode": bool(prof.get("harvest_random_mode", False)),
            "harvest_intelligent_mode": bool(prof.get("harvest_intelligent_mode", False)),
            "harvest_dash_min_tiles": hd,
        }
    return payload


def _default_harvest_profile_shell(player_display: Optional[str] = None) -> Dict[str, Any]:
    dn = (player_display or "").strip() or "Unknown"
    return {
        "display_name": dn,
        "harvest_nodes": [],
        "harvest_random_mode": False,
        "harvest_intelligent_mode": False,
        "harvest_dash_min_tiles": 10,
    }


def _harvest_profile_storage_key(name: Optional[str] = None) -> str:
    k = _player_name_key(name if name is not None else globals().get("self_player_name"))
    return k if k else "__default__"


def _harvest_profiles_copy() -> Dict[str, Dict[str, Any]]:
    return copy.deepcopy(HARVEST_PROFILES) if HARVEST_PROFILES else {}


def _harvest_touch_display_name(profiles: Dict[str, Dict[str, Any]], key: str) -> None:
    spn = globals().get("self_player_name")
    if isinstance(spn, str) and spn.strip():
        profiles.setdefault(key, _default_harvest_profile_shell(spn))
        profiles[key]["display_name"] = spn.strip()


def _harvest_profiles_write_and_save(profiles: Dict[str, Dict[str, Any]], active_key: Optional[str] = None) -> None:
    if active_key:
        _harvest_touch_display_name(profiles, active_key)
    CONFIG_STATE.harvest_profiles = copy.deepcopy(profiles)
    _apply_config_state_to_globals()
    save_settings()


def _try_migrate_harvest_from_walkable(key: str, profiles: Dict[str, Dict[str, Any]]) -> bool:
    global _HARVEST_WALKABLE_MIGRATION_TRIED
    if key in _HARVEST_WALKABLE_MIGRATION_TRIED:
        return False
    prof = profiles.get(key)
    if prof and prof.get("harvest_nodes"):
        _HARVEST_WALKABLE_MIGRATION_TRIED.add(key)
        return False
    try:
        data, _p = load_walkable_json()
        nodes = data.get("harvest_nodes") or []
        if not isinstance(nodes, list) or not nodes:
            _HARVEST_WALKABLE_MIGRATION_TRIED.add(key)
            return False
        if key not in profiles:
            profiles[key] = _default_harvest_profile_shell(globals().get("self_player_name"))
        profiles[key]["harvest_nodes"] = copy.deepcopy(nodes)
        if "harvest_random_mode" in data:
            profiles[key]["harvest_random_mode"] = bool(data["harvest_random_mode"])
        if "harvest_intelligent_mode" in data:
            profiles[key]["harvest_intelligent_mode"] = bool(data["harvest_intelligent_mode"])
        _log_info(f"[HARVEST] Imported {len(nodes)} node(s) from walkable.json into profile '{key}' (one-time)")
        _HARVEST_WALKABLE_MIGRATION_TRIED.add(key)
        return True
    except Exception:
        _HARVEST_WALKABLE_MIGRATION_TRIED.add(key)
        return False


def _harvest_active_context() -> Tuple[str, Dict[str, Any], Dict[str, Dict[str, Any]]]:
    """
    Active player profile key, that profile's dict (mutate via full profiles copy), and full profiles map.
    Call _harvest_profiles_write_and_save(profiles) after mutations.
    """
    _refresh_config_state_from_globals()
    profiles = _harvest_profiles_copy()
    key = _harvest_profile_storage_key()
    if key not in profiles:
        profiles[key] = _default_harvest_profile_shell(globals().get("self_player_name"))
    if _try_migrate_harvest_from_walkable(key, profiles):
        _harvest_profiles_write_and_save(profiles, active_key=key)
    return key, profiles[key], profiles


def _refresh_config_state_from_globals():
    CONFIG_STATE.boss_aggro_toggle = bool(BOSS_AGGRO_TOGGLE)
    CONFIG_STATE.sit_timer_seconds = int(SIT_TIMER_SECONDS)
    CONFIG_STATE.last_moved_timer_seconds = int(LAST_MOVED_TIMER_SECONDS)
    CONFIG_STATE.mob_id_filters = _coerce_int_set(MOB_ID_FILTERS)
    CONFIG_STATE.resource_map_ids = _coerce_int_set(RESOURCE_MAP_IDS)
    CONFIG_STATE.priority_targets = list(PRIORITY_TARGETS)
    CONFIG_STATE.home_pos = tuple(HOME_POS) if isinstance(HOME_POS, (list, tuple)) and len(HOME_POS) == 2 else (3, 12)
    CONFIG_STATE.flank_range = int(FLANK_RANGE)
    CONFIG_STATE.weapon_mode = _normalize_weapon_mode(globals().get("WEAPON_MODE", WEAPON_MODE_MELEE))
    # While unarmed, globals force COMBAT_STICKY_TARGET False; do not overwrite saved preference in CONFIG_STATE.
    if CONFIG_STATE.weapon_mode != WEAPON_MODE_UNARMED:
        CONFIG_STATE.combat_sticky_target = bool(COMBAT_STICKY_TARGET)
    CONFIG_STATE.combat_dash_enabled = bool(COMBAT_DASH_ENABLED)
    CONFIG_STATE.combat_dash_min_tiles = int(COMBAT_DASH_MIN_TILES)
    CONFIG_STATE.combat_dash_cooldown_s = float(COMBAT_DASH_COOLDOWN_S)
    CONFIG_STATE.combat_dash_key = str(COMBAT_DASH_KEY or "f2").strip().lower() or "f2"
    CONFIG_STATE.combat_stuck_seconds = float(COMBAT_STUCK_SECONDS)
    CONFIG_STATE.combat_stuck_aggressive_seconds = float(COMBAT_STUCK_AGGRESSIVE_SECONDS)
    CONFIG_STATE.run_home_after_kill = bool(RUN_HOME_AFTER_KILL)
    CONFIG_STATE.clicking_enabled = bool(CLICKING_ENABLED)
    CONFIG_STATE.fast_click = bool(FAST_CLICK)
    CONFIG_STATE.fast_click_burst_count = int(FAST_CLICK_BURST_COUNT)
    CONFIG_STATE.fast_click_gap_s = float(FAST_CLICK_GAP_S)
    CONFIG_STATE.heal_x_enabled = bool(HEAL_X_ENABLED)
    CONFIG_STATE.ignore_protection = bool(IGNORE_PROTECTION)
    CONFIG_STATE.f5_tap_count = int(F5_TAP_COUNT)
    CONFIG_STATE.wander_timeout_s = float(WANDER_TIMEOUT_S)
    CONFIG_STATE.home_after_kills_n = int(HOME_AFTER_KILLS_N)
    CONFIG_STATE.avoid_other_players = bool(AVOID_OTHER_PLAYERS)
    CONFIG_STATE.hp_home_enabled = bool(HP_HOME_ENABLED)
    CONFIG_STATE.hp_home_low_pct = float(HP_HOME_LOW_PCT)
    CONFIG_STATE.hp_home_high_pct = float(HP_HOME_HIGH_PCT)
    CONFIG_STATE.auto_load_map_by_id = bool(AUTO_LOAD_MAP_BY_ID)
    CONFIG_STATE.start_map_id = int(START_MAP_ID) if START_MAP_ID is not None else None
    CONFIG_STATE.resurrect_points = [tuple(p) for p in resurrect_points if isinstance(p, (list, tuple)) and len(p) == 2]
    CONFIG_STATE.player_click_point = tuple(player_click_point) if isinstance(player_click_point, (list, tuple)) and len(player_click_point) == 2 else None
    CONFIG_STATE.dark_mode = bool(DARK_MODE)
    CONFIG_STATE.hotkey_bindings = HOTKEY_BINDINGS.copy()
    CONFIG_STATE.harvest_profiles = copy.deepcopy(HARVEST_PROFILES) if HARVEST_PROFILES else {}
    CONFIG_STATE.combat_strategy = _normalize_combat_strategy(
        globals().get("COMBAT_STRATEGY", CONFIG_STATE.combat_strategy)
    )
    CONFIG_STATE.npc_periodic_reload_enable = bool(NPC_PERIODIC_RELOAD_ENABLE)
    CONFIG_STATE.npc_periodic_reload_s = float(NPC_PERIODIC_RELOAD_S)
    CONFIG_STATE.npc_reload_min_gap_s = float(NPC_RELOAD_MIN_GAP_S)
    CONFIG_STATE.xp_panic_enable = bool(XP_PANIC_ENABLE)
    CONFIG_STATE.xp_panic_no_progress_s = float(XP_PANIC_NO_PROGRESS_S)
    CONFIG_STATE.multi_target_queue_enable = bool(MULTI_TARGET_QUEUE_ENABLE)
    CONFIG_STATE.multi_target_viewport_tiles = max(4, min(80, int(MULTI_TARGET_VIEWPORT_TILES)))
    CONFIG_STATE.ui_map_refresh_s = float(UI_MAP_REFRESH_S)
    CONFIG_STATE.ui_update_interval_ms = int(UI_UPDATE_INTERVAL_MS)
    CONFIG_STATE.map_data_poll_sleep_s = float(MAP_DATA_POLL_SLEEP_S)
    CONFIG_STATE.map_ui_heavy_npc_threshold = int(MAP_UI_HEAVY_NPC_THRESHOLD)
    CONFIG_STATE.map_ui_redraw_interval_heavy_s = float(MAP_UI_REDRAW_INTERVAL_HEAVY_S)
    CONFIG_STATE.map_ui_npc_lod_detail_cheb_extra = int(MAP_UI_NPC_LOD_DETAIL_CHEB_EXTRA)
    CONFIG_STATE.ui_other_players_refresh_s = float(UI_OTHER_PLAYERS_REFRESH_S)

def _apply_config_state_to_globals():
    global BOSS_AGGRO_TOGGLE, SIT_TIMER_SECONDS, LAST_MOVED_TIMER_SECONDS, MOB_ID_FILTERS, RESOURCE_MAP_IDS, HOME_POS
    global HARVEST_PROFILES, COMBAT_STRATEGY
    global FLANK_RANGE, WEAPON_MODE, COMBAT_STICKY_TARGET, COMBAT_DASH_ENABLED, COMBAT_DASH_MIN_TILES, COMBAT_DASH_COOLDOWN_S
    global COMBAT_DASH_KEY, COMBAT_STUCK_SECONDS, COMBAT_STUCK_AGGRESSIVE_SECONDS
    global RUN_HOME_AFTER_KILL, CLICKING_ENABLED, FAST_CLICK, FAST_CLICK_BURST_COUNT
    global FAST_CLICK_GAP_S, IGNORE_PROTECTION, HOME_AFTER_KILLS_N, F5_TAP_COUNT, WANDER_TIMEOUT_S
    global HP_HOME_ENABLED, HP_HOME_LOW_PCT, HP_HOME_HIGH_PCT, AVOID_OTHER_PLAYERS
    global HEAL_X_ENABLED, AUTO_LOAD_MAP_BY_ID, START_MAP_ID, player_click_point, DARK_MODE
    global PRIORITY_TARGETS
    global NPC_PERIODIC_RELOAD_ENABLE, NPC_PERIODIC_RELOAD_S, NPC_RELOAD_MIN_GAP_S
    global XP_PANIC_ENABLE, XP_PANIC_NO_PROGRESS_S
    global MULTI_TARGET_QUEUE_ENABLE, MULTI_TARGET_VIEWPORT_TILES

    BOSS_AGGRO_TOGGLE = bool(CONFIG_STATE.boss_aggro_toggle)
    SIT_TIMER_SECONDS = int(CONFIG_STATE.sit_timer_seconds)
    LAST_MOVED_TIMER_SECONDS = int(CONFIG_STATE.last_moved_timer_seconds)
    MOB_ID_FILTERS = _coerce_int_set(CONFIG_STATE.mob_id_filters, fallback=MOB_ID_FILTERS)
    RESOURCE_MAP_IDS = _coerce_int_set(CONFIG_STATE.resource_map_ids, fallback=RESOURCE_MAP_IDS)
    normalized_priorities = _coerce_priority_list(CONFIG_STATE.priority_targets)
    if not normalized_priorities and CONFIG_STATE.mob_id_filters:
        normalized_priorities = sorted(CONFIG_STATE.mob_id_filters)[:3]
    PRIORITY_TARGETS = normalized_priorities
    for pid in PRIORITY_TARGETS:
        MOB_ID_FILTERS.add(pid)
    HOME_POS = tuple(CONFIG_STATE.home_pos) if isinstance(CONFIG_STATE.home_pos, (list, tuple)) and len(CONFIG_STATE.home_pos) == 2 else HOME_POS
    CONFIG_STATE.weapon_mode = _normalize_weapon_mode(CONFIG_STATE.weapon_mode)
    WEAPON_MODE = CONFIG_STATE.weapon_mode
    FLANK_RANGE = int(_flank_range_for_weapon(WEAPON_MODE))
    CONFIG_STATE.flank_range = FLANK_RANGE
    if WEAPON_MODE == WEAPON_MODE_UNARMED:
        COMBAT_STICKY_TARGET = False
    else:
        COMBAT_STICKY_TARGET = bool(CONFIG_STATE.combat_sticky_target)
    COMBAT_DASH_ENABLED = bool(CONFIG_STATE.combat_dash_enabled)
    COMBAT_DASH_MIN_TILES = max(3, min(30, int(CONFIG_STATE.combat_dash_min_tiles)))
    COMBAT_DASH_COOLDOWN_S = max(0.5, float(CONFIG_STATE.combat_dash_cooldown_s))
    COMBAT_DASH_KEY = str(CONFIG_STATE.combat_dash_key or "f2").strip().lower() or "f2"
    COMBAT_STUCK_SECONDS = max(0.3, float(CONFIG_STATE.combat_stuck_seconds))
    COMBAT_STUCK_AGGRESSIVE_SECONDS = max(0.3, float(CONFIG_STATE.combat_stuck_aggressive_seconds))
    RUN_HOME_AFTER_KILL = bool(CONFIG_STATE.run_home_after_kill)
    CLICKING_ENABLED = bool(CONFIG_STATE.clicking_enabled)
    FAST_CLICK = bool(CONFIG_STATE.fast_click)
    FAST_CLICK_BURST_COUNT = int(CONFIG_STATE.fast_click_burst_count)
    FAST_CLICK_GAP_S = float(CONFIG_STATE.fast_click_gap_s)
    HEAL_X_ENABLED = bool(CONFIG_STATE.heal_x_enabled)
    IGNORE_PROTECTION = bool(CONFIG_STATE.ignore_protection)
    F5_TAP_COUNT = int(CONFIG_STATE.f5_tap_count)
    WANDER_TIMEOUT_S = float(CONFIG_STATE.wander_timeout_s)
    HOME_AFTER_KILLS_N = max(1, int(CONFIG_STATE.home_after_kills_n))
    AVOID_OTHER_PLAYERS = bool(CONFIG_STATE.avoid_other_players)
    HP_HOME_ENABLED = bool(CONFIG_STATE.hp_home_enabled)
    HP_HOME_LOW_PCT = float(CONFIG_STATE.hp_home_low_pct)
    HP_HOME_HIGH_PCT = float(CONFIG_STATE.hp_home_high_pct)
    AUTO_LOAD_MAP_BY_ID = bool(CONFIG_STATE.auto_load_map_by_id)
    START_MAP_ID = int(CONFIG_STATE.start_map_id) if CONFIG_STATE.start_map_id is not None else None
    resurrect_points[:] = [tuple(p) for p in CONFIG_STATE.resurrect_points if isinstance(p, (list, tuple)) and len(p) == 2]
    player_click_point = tuple(CONFIG_STATE.player_click_point) if isinstance(CONFIG_STATE.player_click_point, (list, tuple)) and len(CONFIG_STATE.player_click_point) == 2 else None
    DARK_MODE = bool(CONFIG_STATE.dark_mode)
    HOTKEY_BINDINGS.clear()
    HOTKEY_BINDINGS.update(CONFIG_STATE.hotkey_bindings)
    HOTKEY_BINDINGS.pop("hp_buff", None)
    if "buff_self" in HOTKEY_BINDINGS and "heal_x_skill" not in HOTKEY_BINDINGS:
        HOTKEY_BINDINGS["heal_x_skill"] = HOTKEY_BINDINGS.pop("buff_self")
    if "heal_x_skill" not in HOTKEY_BINDINGS:
        HOTKEY_BINDINGS["heal_x_skill"] = "f6"
    HARVEST_PROFILES = copy.deepcopy(CONFIG_STATE.harvest_profiles) if CONFIG_STATE.harvest_profiles else {}
    CONFIG_STATE.combat_strategy = _normalize_combat_strategy(CONFIG_STATE.combat_strategy)
    COMBAT_STRATEGY = str(CONFIG_STATE.combat_strategy)
    NPC_PERIODIC_RELOAD_ENABLE = bool(CONFIG_STATE.npc_periodic_reload_enable)
    NPC_PERIODIC_RELOAD_S = max(10.0, float(CONFIG_STATE.npc_periodic_reload_s))
    NPC_RELOAD_MIN_GAP_S = max(5.0, float(CONFIG_STATE.npc_reload_min_gap_s))
    XP_PANIC_ENABLE = bool(CONFIG_STATE.xp_panic_enable)
    XP_PANIC_NO_PROGRESS_S = max(10.0, float(CONFIG_STATE.xp_panic_no_progress_s))
    MULTI_TARGET_QUEUE_ENABLE = bool(CONFIG_STATE.multi_target_queue_enable)
    MULTI_TARGET_VIEWPORT_TILES = max(4, min(80, int(CONFIG_STATE.multi_target_viewport_tiles)))
    _apply_ui_performance_config_to_globals()

def _refresh_runtime_state_from_globals():
    with _RUNTIME_STATE_LOCK:
        RUNTIME_STATE.bot_running = bool(bot_running)
        RUNTIME_STATE.attack_active = bool(ATTACK_ACTIVE)
        RUNTIME_STATE.last_attack_time = float(last_attack_time)
        RUNTIME_STATE.last_attack_addr = last_attack_addr
        RUNTIME_STATE.no_click_until = float(NO_CLICK_UNTIL)
        RUNTIME_STATE.target_pid = int(TARGET_PID) if TARGET_PID is not None else None

def _apply_runtime_state_to_globals():
    global bot_running, ATTACK_ACTIVE, last_attack_time, last_attack_addr, NO_CLICK_UNTIL, TARGET_PID
    with _RUNTIME_STATE_LOCK:
        bot_running = bool(RUNTIME_STATE.bot_running)
        ATTACK_ACTIVE = bool(RUNTIME_STATE.attack_active)
        last_attack_time = float(RUNTIME_STATE.last_attack_time)
        last_attack_addr = RUNTIME_STATE.last_attack_addr
        NO_CLICK_UNTIL = float(RUNTIME_STATE.no_click_until)
        TARGET_PID = int(RUNTIME_STATE.target_pid) if RUNTIME_STATE.target_pid is not None else None

def _set_bot_running(active: bool):
    with _RUNTIME_STATE_LOCK:
        RUNTIME_STATE.bot_running = bool(active)
        _apply_runtime_state_to_globals()

def _as_home_pos(value: Any) -> Tuple[int, int]:
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return (int(value[0]), int(value[1]))
    return CONFIG_STATE.home_pos

def _as_optional_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    try:
        return int(value)
    except Exception:
        return None


def _as_combat_dash_key(value: Any) -> str:
    s = str(value or "f2").strip().lower()
    return s if s else "f2"


def _normalize_combat_strategy(value: Any) -> str:
    raw = str(value or "").strip().lower()
    if raw in (COMBAT_STRATEGY_CENTAUR, "centaur", "296"):
        return COMBAT_STRATEGY_CENTAUR
    return COMBAT_STRATEGY_DEFAULT


def _strategy_label_for_id(strategy_id: str) -> str:
    sid = _normalize_combat_strategy(strategy_id)
    for lbl, val in STRATEGY_PRESET_CHOICES:
        if val == sid:
            return lbl
    return STRATEGY_PRESET_CHOICES[0][0]


def _strategy_id_from_gui_label(label: str) -> str:
    for lbl, val in STRATEGY_PRESET_CHOICES:
        if lbl == label:
            return val
    return COMBAT_STRATEGY_DEFAULT


def _normalize_weapon_mode(value: Any) -> str:
    raw = str(value or "").strip().lower().replace(" ", "_").replace("-", "_")
    if raw in ("bow_lotus", "bowlotus", "lotus"):
        return WEAPON_MODE_BOW_LOTUS
    if raw == WEAPON_MODE_UNARMED:
        return WEAPON_MODE_UNARMED
    if raw == WEAPON_MODE_BOW:
        return WEAPON_MODE_BOW
    if raw == WEAPON_MODE_MELEE:
        return WEAPON_MODE_MELEE
    return WEAPON_MODE_MELEE


def _weapon_is_bow_lotus() -> bool:
    """True when the live combat preset is Bow Lotus (aliases normalized)."""
    try:
        return _normalize_weapon_mode(WEAPON_MODE) == WEAPON_MODE_BOW_LOTUS
    except Exception:
        return False


def _weapon_label_for_mode(mode: str) -> str:
    m = _normalize_weapon_mode(mode)
    for lbl, mid in WEAPON_PRESET_CHOICES:
        if mid == m:
            return lbl
    return WEAPON_PRESET_CHOICES[1][0]


def _weapon_mode_from_gui_label(label: str) -> str:
    s = str(label or "").strip()
    for lbl, mid in WEAPON_PRESET_CHOICES:
        if lbl == s:
            return mid
    return WEAPON_MODE_MELEE


def _flank_range_for_weapon(mode: str) -> int:
    m = _normalize_weapon_mode(mode)
    if m == WEAPON_MODE_BOW_LOTUS:
        return 3
    if m == WEAPON_MODE_BOW:
        return 2
    return 1


def _infer_weapon_mode_from_legacy(flank: int) -> str:
    n = int(flank)
    if n >= 3:
        return WEAPON_MODE_BOW_LOTUS
    if n == 2:
        return WEAPON_MODE_BOW
    return WEAPON_MODE_MELEE


CFG_BOSS_AGGRO_TOGGLE = "BOSS_AGGRO_TOGGLE"
CFG_SIT_TIMER_SECONDS = "SIT_TIMER_SECONDS"
CFG_LAST_MOVED_TIMER_SECONDS = "LAST_MOVED_TIMER_SECONDS"
CFG_HOME_POS = "HOME_POS"
CFG_FLANK_RANGE = "FLANK_RANGE"
CFG_WEAPON_MODE = "WEAPON_MODE"
CFG_COMBAT_STICKY_TARGET = "COMBAT_STICKY_TARGET"
CFG_COMBAT_DASH_ENABLED = "COMBAT_DASH_ENABLED"
CFG_COMBAT_DASH_MIN_TILES = "COMBAT_DASH_MIN_TILES"
CFG_COMBAT_DASH_COOLDOWN_S = "COMBAT_DASH_COOLDOWN_S"
CFG_COMBAT_DASH_KEY = "COMBAT_DASH_KEY"
CFG_COMBAT_STUCK_SECONDS = "COMBAT_STUCK_SECONDS"
CFG_COMBAT_STUCK_AGGRESSIVE_SECONDS = "COMBAT_STUCK_AGGRESSIVE_SECONDS"
CFG_RUN_HOME_AFTER_KILL = "RUN_HOME_AFTER_KILL"
CFG_CLICKING_ENABLED = "CLICKING_ENABLED"
CFG_FAST_CLICK = "FAST_CLICK"
CFG_FAST_CLICK_BURST_COUNT = "FAST_CLICK_BURST_COUNT"
CFG_FAST_CLICK_GAP_S = "FAST_CLICK_GAP_S"
CFG_HEAL_X_ENABLED = "HEAL_X_ENABLED"
CFG_IGNORE_PROTECTION = "IGNORE_PROTECTION"
CFG_F5_TAP_COUNT = "F5_TAP_COUNT"
CFG_WANDER_TIMEOUT_S = "WANDER_TIMEOUT_S"
CFG_HOME_AFTER_KILLS_N = "HOME_AFTER_KILLS_N"
CFG_AVOID_OTHER_PLAYERS = "AVOID_OTHER_PLAYERS"
CFG_HP_HOME_ENABLED = "HP_HOME_ENABLED"
CFG_HP_HOME_LOW_PCT = "HP_HOME_LOW_PCT"
CFG_HP_HOME_HIGH_PCT = "HP_HOME_HIGH_PCT"
CFG_AUTO_LOAD_MAP_BY_ID = "AUTO_LOAD_MAP_BY_ID"
CFG_START_MAP_ID = "START_MAP_ID"
CFG_COMBAT_STRATEGY = "COMBAT_STRATEGY"
CFG_NPC_PERIODIC_RELOAD_ENABLE = "NPC_PERIODIC_RELOAD_ENABLE"
CFG_NPC_PERIODIC_RELOAD_S = "NPC_PERIODIC_RELOAD_S"
CFG_NPC_RELOAD_MIN_GAP_S = "NPC_RELOAD_MIN_GAP_S"
CFG_XP_PANIC_ENABLE = "XP_PANIC_ENABLE"
CFG_XP_PANIC_NO_PROGRESS_S = "XP_PANIC_NO_PROGRESS_S"
CFG_MULTI_TARGET_QUEUE_ENABLE = "MULTI_TARGET_QUEUE_ENABLE"
CFG_MULTI_TARGET_VIEWPORT_TILES = "MULTI_TARGET_VIEWPORT_TILES"

_CONFIG_FIELD_BINDINGS: Dict[str, Tuple[str, Any]] = {
    CFG_BOSS_AGGRO_TOGGLE: ("boss_aggro_toggle", bool),
    CFG_SIT_TIMER_SECONDS: ("sit_timer_seconds", int),
    CFG_LAST_MOVED_TIMER_SECONDS: ("last_moved_timer_seconds", int),
    CFG_HOME_POS: ("home_pos", _as_home_pos),
    CFG_FLANK_RANGE: ("flank_range", int),
    CFG_WEAPON_MODE: ("weapon_mode", _normalize_weapon_mode),
    CFG_COMBAT_STICKY_TARGET: ("combat_sticky_target", bool),
    CFG_COMBAT_DASH_ENABLED: ("combat_dash_enabled", bool),
    CFG_COMBAT_DASH_MIN_TILES: ("combat_dash_min_tiles", int),
    CFG_COMBAT_DASH_COOLDOWN_S: ("combat_dash_cooldown_s", float),
    CFG_COMBAT_DASH_KEY: ("combat_dash_key", _as_combat_dash_key),
    CFG_COMBAT_STUCK_SECONDS: ("combat_stuck_seconds", float),
    CFG_COMBAT_STUCK_AGGRESSIVE_SECONDS: ("combat_stuck_aggressive_seconds", float),
    CFG_RUN_HOME_AFTER_KILL: ("run_home_after_kill", bool),
    CFG_CLICKING_ENABLED: ("clicking_enabled", bool),
    CFG_FAST_CLICK: ("fast_click", bool),
    CFG_FAST_CLICK_BURST_COUNT: ("fast_click_burst_count", int),
    CFG_FAST_CLICK_GAP_S: ("fast_click_gap_s", float),
    CFG_HEAL_X_ENABLED: ("heal_x_enabled", bool),
    CFG_IGNORE_PROTECTION: ("ignore_protection", bool),
    CFG_F5_TAP_COUNT: ("f5_tap_count", int),
    CFG_WANDER_TIMEOUT_S: ("wander_timeout_s", float),
    CFG_HOME_AFTER_KILLS_N: ("home_after_kills_n", int),
    CFG_AVOID_OTHER_PLAYERS: ("avoid_other_players", bool),
    CFG_HP_HOME_ENABLED: ("hp_home_enabled", bool),
    CFG_HP_HOME_LOW_PCT: ("hp_home_low_pct", float),
    CFG_HP_HOME_HIGH_PCT: ("hp_home_high_pct", float),
    CFG_AUTO_LOAD_MAP_BY_ID: ("auto_load_map_by_id", bool),
    CFG_START_MAP_ID: ("start_map_id", _as_optional_int),
    CFG_COMBAT_STRATEGY: ("combat_strategy", _normalize_combat_strategy),
    CFG_NPC_PERIODIC_RELOAD_ENABLE: ("npc_periodic_reload_enable", bool),
    CFG_NPC_PERIODIC_RELOAD_S: ("npc_periodic_reload_s", float),
    CFG_NPC_RELOAD_MIN_GAP_S: ("npc_reload_min_gap_s", float),
    CFG_XP_PANIC_ENABLE: ("xp_panic_enable", bool),
    CFG_XP_PANIC_NO_PROGRESS_S: ("xp_panic_no_progress_s", float),
    CFG_MULTI_TARGET_QUEUE_ENABLE: ("multi_target_queue_enable", bool),
    CFG_MULTI_TARGET_VIEWPORT_TILES: ("multi_target_viewport_tiles", int),
}

def _set_config_value(global_name: str, value: Any):
    _refresh_config_state_from_globals()
    binding = _CONFIG_FIELD_BINDINGS.get(global_name)
    if not binding:
        raise KeyError(f"Unsupported config setting: {global_name}")
    field_name, caster = binding
    setattr(CONFIG_STATE, field_name, caster(value))
    if global_name == CFG_WEAPON_MODE:
        CONFIG_STATE.weapon_mode = _normalize_weapon_mode(CONFIG_STATE.weapon_mode)
        CONFIG_STATE.flank_range = int(_flank_range_for_weapon(CONFIG_STATE.weapon_mode))
    elif global_name == CFG_FLANK_RANGE:
        CONFIG_STATE.weapon_mode = _infer_weapon_mode_from_legacy(int(CONFIG_STATE.flank_range))
        CONFIG_STATE.flank_range = int(_flank_range_for_weapon(CONFIG_STATE.weapon_mode))
    elif global_name == CFG_MULTI_TARGET_VIEWPORT_TILES:
        CONFIG_STATE.multi_target_viewport_tiles = max(
            4, min(80, int(CONFIG_STATE.multi_target_viewport_tiles))
        )
    _apply_config_state_to_globals()

def _read_setting(global_name: str, default: Any = None):
    _refresh_config_state_from_globals()
    binding = _CONFIG_FIELD_BINDINGS.get(global_name)
    if not binding:
        return default
    field_name, _ = binding
    return getattr(CONFIG_STATE, field_name, default)

def _config_sort_key(path: Path):
    name = str(path.name or "").strip().lower()
    starts_num = bool(name) and name[0].isdigit()
    return (starts_num, name)

def _config_dir_path() -> Path:
    path = CONFIG_DIR.resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path

def _normalize_config_name(name: str) -> str:
    raw = str(name or "").strip()
    if not raw:
        return DEFAULT_CONFIG_FILE_NAME
    if not raw.lower().endswith(".json"):
        raw = f"{raw}.json"
    return raw

def _set_active_config_file(path: Optional[Union[str, Path]] = None) -> Path:
    global CONFIG_FILE
    cfg_dir = _config_dir_path()

    if path is None:
        candidate = Path(CONFIG_FILE)
        if not candidate.is_absolute():
            candidate = (cfg_dir / candidate)
    else:
        raw = Path(os.path.expandvars(os.path.expanduser(str(path))))
        candidate = raw if raw.is_absolute() else (cfg_dir / raw)

    candidate = candidate.resolve()
    if candidate.suffix.lower() != ".json":
        candidate = candidate.with_suffix(".json")

    # Never persist under legacy filename; normalize to current default name.
    if candidate.name.lower() == LEGACY_CONFIG_FILE_NAME.lower():
        candidate = candidate.with_name(DEFAULT_CONFIG_FILE_NAME)
    if candidate.name.lower() == MIGRATE_FROM_CONFIG_NAME.lower():
        candidate = candidate.with_name(DEFAULT_CONFIG_FILE_NAME)

    if candidate.parent.resolve() != cfg_dir:
        candidate = (cfg_dir / candidate.name).resolve()

    candidate.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE = str(candidate)
    return candidate

def _get_active_config_file() -> Path:
    return _set_active_config_file(None)

def _list_config_files() -> List[Path]:
    cfg_dir = _config_dir_path()
    files = sorted([p for p in cfg_dir.glob("*.json") if p.is_file()], key=_config_sort_key)
    active = _get_active_config_file()
    if active.is_file():
        try:
            if all(p.resolve() != active.resolve() for p in files):
                files.append(active)
        except Exception:
            files.append(active)
    return sorted(files, key=_config_sort_key)

def _apply_config_state_snapshot(snapshot: "ConfigState"):
    for field_name, value in vars(snapshot).items():
        setattr(CONFIG_STATE, field_name, copy.deepcopy(value))
    _apply_config_state_to_globals()

def _config_payload_from_state(state: "ConfigState") -> Dict[str, Any]:
    return {
        "BOSS_AGGRO_TOGGLE": bool(state.boss_aggro_toggle),
        "SIT_TIMER_SECONDS": int(state.sit_timer_seconds),
        "LAST_MOVED_TIMER_SECONDS": int(state.last_moved_timer_seconds),
        "MOB_ID_FILTERS": sorted(_coerce_int_set(state.mob_id_filters)),
        "RESOURCE_MAP_IDS": sorted(_coerce_int_set(state.resource_map_ids)),
        "PRIORITY_TARGETS": list(_coerce_priority_list(state.priority_targets)),
        "HOME_POS": list(state.home_pos),
        "FLANK_RANGE": int(state.flank_range),
        "WEAPON_MODE": str(_normalize_weapon_mode(state.weapon_mode)),
        "COMBAT_STICKY_TARGET": bool(state.combat_sticky_target),
        "COMBAT_DASH_ENABLED": bool(state.combat_dash_enabled),
        "COMBAT_DASH_MIN_TILES": int(state.combat_dash_min_tiles),
        "COMBAT_DASH_COOLDOWN_S": float(state.combat_dash_cooldown_s),
        "COMBAT_DASH_KEY": str(state.combat_dash_key or "f2"),
        "COMBAT_STUCK_SECONDS": float(state.combat_stuck_seconds),
        "COMBAT_STUCK_AGGRESSIVE_SECONDS": float(state.combat_stuck_aggressive_seconds),
        "RUN_HOME_AFTER_KILL": bool(state.run_home_after_kill),
        "CLICKING_ENABLED": bool(state.clicking_enabled),
        "FAST_CLICK": bool(state.fast_click),
        "FAST_CLICK_BURST_COUNT": int(state.fast_click_burst_count),
        "FAST_CLICK_GAP_S": float(state.fast_click_gap_s),
        "HEAL_X_ENABLED": bool(state.heal_x_enabled),
        "IGNORE_PROTECTION": bool(state.ignore_protection),
        "F5_TAP_COUNT": int(state.f5_tap_count),
        "WANDER_TIMEOUT_S": float(state.wander_timeout_s),
        "HOME_AFTER_KILLS_N": int(state.home_after_kills_n),
        "AVOID_OTHER_PLAYERS": bool(state.avoid_other_players),
        "HP_HOME_ENABLED": bool(state.hp_home_enabled),
        "HP_HOME_LOW_PCT": float(state.hp_home_low_pct),
        "HP_HOME_HIGH_PCT": float(state.hp_home_high_pct),
        "AUTO_LOAD_MAP_BY_ID": bool(state.auto_load_map_by_id),
        "START_MAP_ID": state.start_map_id,
        "RESURRECT_POINTS": [list(p) for p in state.resurrect_points],
        "PLAYER_CLICK_POINT": list(state.player_click_point) if state.player_click_point else None,
        "DARK_MODE": bool(state.dark_mode),
        "HOTKEY_BINDINGS": dict(state.hotkey_bindings or {}),
        "HARVEST_PROFILES": _harvest_profiles_for_json_export(state.harvest_profiles),
        "COMBAT_STRATEGY": str(_normalize_combat_strategy(state.combat_strategy)),
        "NPC_PERIODIC_RELOAD_ENABLE": bool(state.npc_periodic_reload_enable),
        "NPC_PERIODIC_RELOAD_S": float(state.npc_periodic_reload_s),
        "NPC_RELOAD_MIN_GAP_S": float(state.npc_reload_min_gap_s),
        "XP_PANIC_ENABLE": bool(state.xp_panic_enable),
        "XP_PANIC_NO_PROGRESS_S": float(state.xp_panic_no_progress_s),
        "MULTI_TARGET_QUEUE_ENABLE": bool(state.multi_target_queue_enable),
        "MULTI_TARGET_VIEWPORT_TILES": max(4, min(80, int(state.multi_target_viewport_tiles))),
        "UI_MAP_REFRESH_S": float(state.ui_map_refresh_s),
        "UI_UPDATE_INTERVAL_MS": int(state.ui_update_interval_ms),
        "MAP_DATA_POLL_SLEEP_S": float(state.map_data_poll_sleep_s),
        "MAP_UI_HEAVY_NPC_THRESHOLD": int(state.map_ui_heavy_npc_threshold),
        "MAP_UI_REDRAW_INTERVAL_HEAVY_S": float(state.map_ui_redraw_interval_heavy_s),
        "MAP_UI_NPC_LOD_DETAIL_CHEB_EXTRA": int(state.map_ui_npc_lod_detail_cheb_extra),
        "UI_OTHER_PLAYERS_REFRESH_S": float(state.ui_other_players_refresh_s),
    }

def _sync_config_state():
    _refresh_config_state_from_globals()

def _set_target_pid(pid: Optional[int]):
    with _RUNTIME_STATE_LOCK:
        RUNTIME_STATE.target_pid = int(pid) if pid is not None else None
        _apply_runtime_state_to_globals()

def _set_attack_state(active: bool, target_addr: Optional[str] = None, attack_time: Optional[float] = None):
    with _RUNTIME_STATE_LOCK:
        RUNTIME_STATE.attack_active = bool(active)
        if active:
            ts = time.time() if attack_time is None else float(attack_time)
            RUNTIME_STATE.last_attack_time = ts
            if target_addr is not None:
                RUNTIME_STATE.last_attack_addr = target_addr
        _apply_runtime_state_to_globals()

def _extend_no_click(seconds: float):
    with _RUNTIME_STATE_LOCK:
        deadline = time.monotonic() + float(seconds)
        if deadline > RUNTIME_STATE.no_click_until:
            RUNTIME_STATE.no_click_until = deadline
            _apply_runtime_state_to_globals()

def _warn_throttled(key: str, message: str, interval_s: float = 5.0):
    """Best-effort warning logger with per-key rate limiting."""
    now = time.monotonic()
    last = _WARN_THROTTLE.get(key, 0.0)
    if (now - last) >= float(interval_s):
        _WARN_THROTTLE[key] = now
        _log_warn(message)

def _log_debug(*args, **kwargs):
    if LOG_VERBOSITY >= 2:
        _RAW_PRINT(*args, **kwargs)

def _log_info(*args, **kwargs):
    if LOG_VERBOSITY >= 1:
        _RAW_PRINT(*args, **kwargs)

def _log_warn(*args, **kwargs):
    _RAW_PRINT(*args, **kwargs)

def _log_error(*args, **kwargs):
    _RAW_PRINT(*args, **kwargs)

# Discord-inspired truecolor panel (Windows Terminal / modern consoles). Plain mode: NSBOT_PLAIN_TERMINAL=1 (legacy: CERABOT_*).
_DISCORD_PANEL_BG = "\033[48;2;54;57;63m"
_DISCORD_PANEL_FG = "\033[38;2;220;221;222m"
_DISCORD_MUTED = "\033[38;2;142;146;151m"
_DISCORD_GREEN = "\033[38;2;67;181;129m"
_DISCORD_BLURPLE = "\033[38;2;88;101;242m"
_DISCORD_WHITE_ON_PANEL = _DISCORD_PANEL_BG + "\033[38;2;255;255;255m"
_TTY_RESET = "\033[0m"

def _terminal_plain() -> bool:
    return str(_nsbot_env("NSBOT_PLAIN_TERMINAL", "CERABOT_PLAIN_TERMINAL", "") or "").strip().lower() in ("1", "true", "yes")

def _terminal_emit_discord_background() -> None:
    """Best-effort OSC: grey background (#36393F) in supporting terminals."""
    if _terminal_plain():
        return
    try:
        sys.stdout.write("\033]11;#36393F\033\\")
        sys.stdout.flush()
    except Exception:
        pass

def _telemetry_visible_len(text: str) -> int:
    return len(re.sub(r"\x1b\[[0-9;]*m", "", text))

def _print_healx_stat_card(rows: List[str]) -> None:
    """Boxed HP/XP telemetry with Discord-like colors."""
    if not rows:
        return
    if _terminal_plain():
        _log_info(" | ".join(re.sub(r"\x1b\[[0-9;]*m", "", r) for r in rows))
        return
    bg = _DISCORD_PANEL_BG + _DISCORD_PANEL_FG
    inner = max(_telemetry_visible_len(r) for r in rows) + 2
    top = f"{bg}╭{'─' * inner}╮{_TTY_RESET}"
    bot = f"{bg}╰{'─' * inner}╯{_TTY_RESET}"
    _RAW_PRINT(top)
    for row in rows:
        pad = inner - _telemetry_visible_len(row)
        _RAW_PRINT(f"{bg}│ {row}{' ' * max(0, pad)} │{_TTY_RESET}")
    _RAW_PRINT(bot)

def _log_healx_xp_card(delta: int, total: int) -> None:
    pid = int(TARGET_PID) if TARGET_PID is not None else None
    head = f"{_DISCORD_BLURPLE}▸ EXP GAIN{_DISCORD_PANEL_FG}"
    if pid is not None:
        head = f"{head}  {_DISCORD_MUTED}(client {pid}){_DISCORD_PANEL_FG}"
    body = (
        f"{_DISCORD_GREEN}+{delta:,}{_DISCORD_PANEL_FG}  {_DISCORD_MUTED}now{_DISCORD_PANEL_FG}  "
        f"{total:,}"
    )
    _print_healx_stat_card([head, body])

def _log_healx_hp_card(gain: int, cur: int, max_hp: int, xp_ref: int) -> None:
    pid = int(TARGET_PID) if TARGET_PID is not None else None
    head = f"{_DISCORD_BLURPLE}▸ HEALTH{_DISCORD_PANEL_FG}"
    if pid is not None:
        head = f"{head}  {_DISCORD_MUTED}(client {pid}){_DISCORD_PANEL_FG}"
    body = (
        f"{_DISCORD_GREEN}+{gain}{_DISCORD_PANEL_FG}  {_DISCORD_MUTED}now{_DISCORD_PANEL_FG}  "
        f"{cur}/{max_hp}"
    )
    tail = f"{_DISCORD_MUTED}EXP snapshot{_DISCORD_PANEL_FG}  {xp_ref:,}"
    _print_healx_stat_card([head, body, tail])

def _parse_nsbot_cli_early() -> None:
    """Parse --pid / --walkable / optional positional walkable path; env NSBOT_TARGET_PID (legacy: CERABOT_TARGET_PID)."""
    global WALKABLE_ARG, NSBOT_CLI_AOB_EXPORT
    ap = argparse.ArgumentParser(
        description=(
            "NSBOT trainer. Use --pid when multiple Endless Online clients are open "
            "(each bot instance binds to one PID)."
        ),
    )
    ap.add_argument(
        "-p",
        "--pid",
        type=int,
        default=None,
        metavar="N",
        help="Attach to this Endless.exe process id (multi-client). Also set NSBOT_TARGET_PID.",
    )
    ap.add_argument(
        "-w",
        "--walkable",
        type=str,
        default=None,
        metavar="PATH",
        help="Path to walkable JSON.",
    )
    ap.add_argument(
        "walkable_positional",
        nargs="?",
        default=None,
        help="Walkable JSON path (legacy positional).",
    )
    ap.add_argument(
        "--aob-export",
        action="store_true",
        help="Resolve AOBs against running Endless.exe, print JSON, and exit (diagnostics).",
    )
    args = ap.parse_args()
    WALKABLE_ARG = args.walkable or args.walkable_positional
    NSBOT_CLI_AOB_EXPORT = bool(getattr(args, "aob_export", False))
    env_raw = str(_nsbot_env("NSBOT_TARGET_PID", "CERABOT_TARGET_PID", "") or "").strip()
    env_pid: Optional[int] = None
    if env_raw:
        try:
            env_pid = int(env_raw)
        except ValueError:
            _log_warn(f"[BOOT] Ignored invalid NSBOT/CERABOT_TARGET_PID={env_raw!r}")
    cli_pid: Optional[int] = args.pid
    if cli_pid is not None and env_pid is not None and int(cli_pid) != int(env_pid):
        _log_warn(f"[BOOT] --pid {cli_pid} overrides env TARGET_PID {env_pid}")
    chosen = cli_pid if cli_pid is not None else env_pid
    if chosen is not None:
        _set_target_pid(chosen)

def _apply_windows_trainer_process_tweaks() -> None:
    """
    Raise this Python process priority and relax working-set caps so Windows can feed RAM/CPU freely.
    NSBOT_WIN_PRIORITY (legacy CERABOT_WIN_PRIORITY): high (default) | above | realtime  (realtime can affect system responsiveness).
    """
    if sys.platform != "win32":
        return
    try:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        HIGH_PRIORITY_CLASS = 0x00000080
        REALTIME_PRIORITY_CLASS = 0x00000100
        ABOVE_NORMAL_PRIORITY_CLASS = 0x00008000

        mode = str(_nsbot_env("NSBOT_WIN_PRIORITY", "CERABOT_WIN_PRIORITY", "high") or "high").strip().lower()
        klass = HIGH_PRIORITY_CLASS
        if mode in ("realtime", "rt", "max"):
            klass = REALTIME_PRIORITY_CLASS
        elif mode in ("above", "abovenormal"):
            klass = ABOVE_NORMAL_PRIORITY_CLASS
        elif mode in ("normal", "norm"):
            klass = 0x00000020

        h = k.GetCurrentProcess()
        if not k.SetPriorityClass(h, klass):
            _log_warn(f"[BOOT] SetPriorityClass failed (winerr={ctypes.get_last_error()})")
        else:
            _log_info(f"[BOOT] Trainer process priority: {mode}")

        k.SetProcessWorkingSetSize.argtypes = [wintypes.HANDLE, ctypes.c_size_t, ctypes.c_size_t]
        k.SetProcessWorkingSetSize.restype = wintypes.BOOL
        if k.SetProcessWorkingSetSize(h, ctypes.c_size_t(-1), ctypes.c_size_t(-1)):
            _log_info("[BOOT] Working set limits relaxed for this process")
    except Exception as e:
        _log_warn(f"[BOOT] Windows priority/RAM tweak skipped: {e}")

VK_MAPPING: Dict[str, int] = {
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "enter": 0x0D, "esc": 0x1B, "space": 0x20, "ctrl": 0x11, "alt": 0x12, "shift": 0x10,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
    "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
    "0": 0x30, "1": 0x31, "2": 0x32, "3": 0x33, "4": 0x34,
    "5": 0x35, "6": 0x36, "7": 0x37, "8": 0x38, "9": 0x39,
    "a": 0x41, "b": 0x42, "c": 0x43, "d": 0x44, "e": 0x45, "f": 0x46, "g": 0x47,
    "h": 0x48, "i": 0x49, "j": 0x4A, "k": 0x4B, "l": 0x4C, "m": 0x4D, "n": 0x4E,
    "o": 0x4F, "p": 0x50, "q": 0x51, "r": 0x52, "s": 0x53, "t": 0x54, "u": 0x55,
    "v": 0x56, "w": 0x57, "x": 0x58, "y": 0x59, "z": 0x5A,
}

_BG_INPUT_LOCK = threading.RLock()
_BG_INPUT = None
_BG_PATCHED = False
_BG_ORIG_FUNCS: Dict[str, Any] = {}
_EO_HWND_CACHE = 0

class _EmbeddedFridaInput:
    """18.6-style background input transport using input_spoofer.js."""
    def __init__(self):
        self.session = None
        self.script = None
        self.hwnd = 0
        self.attached = False
        # Match 18.6 default pacing to prevent overdriving turn/ctrl transitions.
        self.PAUSE = 0.1
        self._post_lock = threading.Lock()
        self._hb_stop = threading.Event()
        self._hb_thread = None

    def _script_path(self) -> Optional[Path]:
        base = _app_base_dir()
        candidates = [
            base / "input_spoofer.js",
            Path.cwd() / "input_spoofer.js",
            base / "bot-v18.6-eco" / "input_spoofer.js",
            Path.cwd() / "bot-v18.6-eco" / "input_spoofer.js",
        ]
        for p in candidates:
            try:
                if p.is_file():
                    return p
            except Exception:
                pass
        return None

    def _find_hwnd_by_pid(self, pid: int) -> int:
        if not (win32gui and win32process):
            return 0
        found: List[int] = []
        def _enum(hwnd, _):
            try:
                if not win32gui.IsWindowVisible(hwnd):
                    return True
                _, p = win32process.GetWindowThreadProcessId(hwnd)
                if int(p) == int(pid):
                    found.append(int(hwnd))
            except Exception:
                pass
            return True
        try:
            win32gui.EnumWindows(_enum, None)
        except Exception:
            return 0
        return int(found[0]) if found else 0

    def _screen_to_client(self, x: int, y: int) -> Tuple[int, int]:
        if not (self.hwnd and win32gui):
            return int(x), int(y)
        try:
            cx, cy = win32gui.ScreenToClient(int(self.hwnd), (int(x), int(y)))
            return int(cx), int(cy)
        except Exception:
            return int(x), int(y)

    def _on_message(self, message, _data):
        mtype = message.get("type")
        if mtype == "error":
            _log_warn(f"[INPUT] Frida script error: {message.get('description') or message.get('stack')}")
            return
        if mtype != "send":
            return
        payload = message.get("payload")
        if isinstance(payload, dict):
            msg = str(payload.get("message", ""))
            if "Found Game HWND" in msg:
                m = re.search(r"(0x[0-9A-Fa-f]+|\d+)\s*$", msg)
                if m:
                    try:
                        self.hwnd = int(m.group(1), 0)
                    except Exception:
                        pass

    def _post(self, payload: Dict[str, Any]) -> bool:
        if not self.attached or self.script is None:
            return False
        try:
            with self._post_lock:
                self.script.post(payload)
            return True
        except Exception:
            return False

    def _heartbeat_loop(self):
        while self.attached and not self._hb_stop.is_set():
            try:
                self._post({"cmd": "heartbeat"})
            except Exception:
                pass
            self._hb_stop.wait(1.0)

    def connect(self, pid: int) -> bool:
        try:
            script_path = self._script_path()
            if script_path is None:
                _log_warn("[INPUT] input_spoofer.js not found; background input disabled.")
                return False
            source = script_path.read_text(encoding="utf-8", errors="ignore")
            self.session = frida.attach(int(pid))
            self.script = self.session.create_script(source)
            self.script.on("message", self._on_message)
            self.script.load()
            self.attached = True
            self.hwnd = self._find_hwnd_by_pid(int(pid))
            if self.hwnd:
                self._post({"cmd": "set_hwnd", "hwnd": hex(int(self.hwnd))})
            self._post({"cmd": "force_focus"})
            self._post({"cmd": "set_sleep_cap", "val": 10})
            self._hb_stop.clear()
            self._hb_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
            self._hb_thread.start()
            return True
        except Exception as e:
            self.attached = False
            _log_warn(f"[INPUT] Background attach failed: {e}")
            return False

    def set_sleep_cap(self, ms):
        if self.attached:
            self._post({"cmd": "set_sleep_cap", "val": int(ms)})

    def _vk(self, key) -> int:
        if isinstance(key, int):
            return int(key)
        return int(VK_MAPPING.get(str(key).lower(), 0))

    def _maybe_pause(self):
        if self.PAUSE and self.PAUSE > 0:
            time.sleep(float(self.PAUSE))

    def keyDown(self, key, *_, **__):
        vk = self._vk(key)
        if vk:
            self._post({"cmd": "key_event", "vk": vk, "down": True})
        self._maybe_pause()

    def keyUp(self, key, *_, **__):
        vk = self._vk(key)
        if vk:
            self._post({"cmd": "key_event", "vk": vk, "down": False})
        self._maybe_pause()

    def press(self, key, presses=1, interval=0.0, *_, **__):
        vk = self._vk(key)
        if not vk:
            return
        n = max(1, int(presses))
        inter = max(0.0, float(interval))
        self._post({"cmd": "press_key", "vk": vk, "count": n, "interval": int(inter * 1000.0)})
        time.sleep((n * 0.05) + (n * inter))

    def click(self, x=None, y=None, clicks=1, interval=0.0, button="left", *_, **__):
        if x is None or y is None:
            return
        cx, cy = self._screen_to_client(int(x), int(y))
        n = max(1, int(clicks))
        inter = max(0.0, float(interval))
        self._post({"cmd": "click_mouse", "x": cx, "y": cy, "button": str(button), "count": n})
        time.sleep((n * 0.05) + (n * 0.05) + (n * inter))

    def click_client(self, x=None, y=None, clicks=1, interval=0.0, button="left"):
        """Click using client-relative coordinates directly (no coordinate conversion)."""
        if x is None or y is None:
            return
        n = max(1, int(clicks))
        inter = max(0.0, float(interval))
        self._post({"cmd": "click_mouse", "x": int(x), "y": int(y), "button": str(button), "count": n})
        time.sleep((n * 0.05) + (n * 0.05) + (n * inter))

    def move_client(self, x: int, y: int) -> None:
        """Move injected cursor to client-relative (x,y); updates Frida lastMouse for GetCursorPos spoof."""
        if win32con is None:
            return
        self._post({"cmd": "mouse_event", "msg": int(win32con.WM_MOUSEMOVE), "x": int(x), "y": int(y)})
        self._post({"cmd": "update_cursor", "x": int(x), "y": int(y)})
        self._maybe_pause()

    def moveTo(self, x, y, duration=0, *_, **__):
        if win32con is None:
            return
        cx, cy = self._screen_to_client(int(x), int(y))
        self._post({"cmd": "mouse_event", "msg": int(win32con.WM_MOUSEMOVE), "x": cx, "y": cy})
        self._maybe_pause()

    def mouseDown(self, x=None, y=None, button="left", *_, **__):
        if win32con is None or x is None or y is None:
            return
        cx, cy = self._screen_to_client(int(x), int(y))
        msg = int(win32con.WM_LBUTTONDOWN if str(button).lower() == "left" else win32con.WM_RBUTTONDOWN)
        self._post({"cmd": "mouse_event", "msg": msg, "x": cx, "y": cy})
        self._maybe_pause()

    def mouseUp(self, x=None, y=None, button="left", *_, **__):
        if win32con is None or x is None or y is None:
            return
        cx, cy = self._screen_to_client(int(x), int(y))
        msg = int(win32con.WM_LBUTTONUP if str(button).lower() == "left" else win32con.WM_RBUTTONUP)
        self._post({"cmd": "mouse_event", "msg": msg, "x": cx, "y": cy})
        self._maybe_pause()

    def cleanup(self):
        if not self.attached:
            return
        try:
            self._hb_stop.set()
            self._post({"cmd": "cleanup"})
            time.sleep(0.20)
        except Exception:
            pass
        try:
            if self.session is not None:
                self.session.detach()
        except Exception:
            pass
        self.attached = False
        self.script = None
        self.session = None
        self.hwnd = 0

def _install_background_input_hooks(backend: _EmbeddedFridaInput):
    global _BG_PATCHED
    if _BG_PATCHED:
        return
    _BG_ORIG_FUNCS["pydirectinput.keyDown"] = getattr(pydirectinput, "keyDown", None)
    _BG_ORIG_FUNCS["pydirectinput.keyUp"] = getattr(pydirectinput, "keyUp", None)
    _BG_ORIG_FUNCS["pydirectinput.press"] = getattr(pydirectinput, "press", None)
    _BG_ORIG_FUNCS["pydirectinput.click"] = getattr(pydirectinput, "click", None)
    _BG_ORIG_FUNCS["pydirectinput.moveTo"] = getattr(pydirectinput, "moveTo", None)
    _BG_ORIG_FUNCS["pydirectinput.mouseDown"] = getattr(pydirectinput, "mouseDown", None)
    _BG_ORIG_FUNCS["pydirectinput.mouseUp"] = getattr(pydirectinput, "mouseUp", None)
    _BG_ORIG_FUNCS["pyautogui.click"] = getattr(pyautogui, "click", None)
    _BG_ORIG_FUNCS["pyautogui.moveTo"] = getattr(pyautogui, "moveTo", None)
    _BG_ORIG_FUNCS["pyautogui.keyDown"] = getattr(pyautogui, "keyDown", None)
    _BG_ORIG_FUNCS["pyautogui.keyUp"] = getattr(pyautogui, "keyUp", None)
    _BG_ORIG_FUNCS["pyautogui.press"] = getattr(pyautogui, "press", None)
    _BG_ORIG_FUNCS["pyautogui.mouseDown"] = getattr(pyautogui, "mouseDown", None)
    _BG_ORIG_FUNCS["pyautogui.mouseUp"] = getattr(pyautogui, "mouseUp", None)

    pydirectinput.keyDown = backend.keyDown
    pydirectinput.keyUp = backend.keyUp
    pydirectinput.press = backend.press
    pydirectinput.click = backend.click
    pydirectinput.moveTo = backend.moveTo
    pydirectinput.mouseDown = backend.mouseDown
    pydirectinput.mouseUp = backend.mouseUp
    pyautogui.click = backend.click
    pyautogui.moveTo = backend.moveTo
    pyautogui.keyDown = backend.keyDown
    pyautogui.keyUp = backend.keyUp
    pyautogui.press = backend.press
    pyautogui.mouseDown = backend.mouseDown
    pyautogui.mouseUp = backend.mouseUp
    _BG_PATCHED = True

def _restore_background_input_hooks():
    global _BG_PATCHED
    if not _BG_PATCHED:
        return
    for name, fn in _BG_ORIG_FUNCS.items():
        if fn is None:
            continue
        obj_name, attr = name.split(".", 1)
        obj = pydirectinput if obj_name == "pydirectinput" else pyautogui
        try:
            setattr(obj, attr, fn)
        except Exception:
            pass
    _BG_PATCHED = False

def initialize_background_input(pid: Optional[int] = None) -> bool:
    global _BG_INPUT
    if pid is None:
        pid = TARGET_PID
    if not pid:
        _log_warn("[INPUT] TARGET_PID not set. Background input disabled.")
        return False
    with _BG_INPUT_LOCK:
        if _BG_INPUT is not None and _BG_INPUT.attached:
            return True
        backend = _EmbeddedFridaInput()
        if not backend.connect(int(pid)):
            _BG_INPUT = None
            return False
        _BG_INPUT = backend
        _install_background_input_hooks(backend)
    _log_info("[INPUT] Using embedded v18.6 spoofer backend (monofile mode).")
    _log_info(f"[INPUT] Background input enabled for PID {int(pid)}")
    return True

def shutdown_background_input():
    global _BG_INPUT
    with _BG_INPUT_LOCK:
        backend = _BG_INPUT
        _BG_INPUT = None
    try:
        if backend is not None:
            backend.cleanup()
    finally:
        _restore_background_input_hooks()

def _background_input_ready() -> bool:
    with _BG_INPUT_LOCK:
        return bool(_BG_PATCHED and _BG_INPUT is not None and getattr(_BG_INPUT, "attached", False))

def _require_background_input(action: str) -> bool:
    if _background_input_ready():
        return True
    _warn_throttled(
        f"input:bg_missing:{action}",
        f"[INPUT] Dropped {action}; background backend not ready.",
        interval_s=1.5,
    )
    return False

_refresh_config_state_from_globals()
_refresh_runtime_state_from_globals()
_INITIAL_CONFIG_STATE = copy.deepcopy(CONFIG_STATE)

STAT_OFFSETS = {
        'exp':      0x000,   # at exp_base itself
        'weight':  -0x008,   # 0x0293F404
        'level':    0x008,   # 0x0293F414
        'tnl':      0x010,   # 0x0293F41C
        'eon':      0x034,   # 0x0293F440
        'vit':      0x188,   # 0x0293F594
        'dex':      0x184,   # 0x0293F590
        'acc':      0x180,   # 0x0293F58C
        'def':      0x17C,   # 0x0293F588
        'pwr':      0x178,   # 0x0293F584
        'crit':     0x174,   # 0x0293F580
        'armor':    0x170,   # 0x0293F57C
        'eva':      0x16C,   # 0x0293F578
        'hit_rate': 0x168,   # 0x0293F574
        'max_dmg':  0x164,   # 0x0293F570
        'min_dmg':  0x160,   # 0x0293F56C
        'aura':     0x18C,   # 0x0293F598
        'max_hp':   0x358,   # 0x0293F764
        'max_mana': 0x4F0,   # 0x0293F8FC
    }

def save_settings(config_path: Optional[Union[str, Path]] = None):
    """Save current settings to the active config file (or provided config file)."""
    try:
        target = _set_active_config_file(config_path)
        _refresh_config_state_from_globals()
        payload = _config_payload_from_state(CONFIG_STATE)
        with target.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        _log_info(f"[CONFIG] Settings saved to {target}")
    except Exception as e:
        _log_warn(f"[CONFIG] Failed to save settings: {e}")

def load_settings(config_path: Optional[Union[str, Path]] = None):
    try:
        target = _set_active_config_file(config_path)
        load_source = target
        if not load_source.is_file():
            _mig = _config_dir_path() / MIGRATE_FROM_CONFIG_NAME
            if _mig.is_file():
                load_source = _mig.resolve()

        if load_source.is_file():
            with load_source.open("r", encoding="utf-8") as f:
                config = json.load(f)

            CONFIG_STATE.boss_aggro_toggle = bool(config.get("BOSS_AGGRO_TOGGLE", CONFIG_STATE.boss_aggro_toggle))
            CONFIG_STATE.sit_timer_seconds = int(config.get("SIT_TIMER_SECONDS", CONFIG_STATE.sit_timer_seconds))
            CONFIG_STATE.last_moved_timer_seconds = int(config.get("LAST_MOVED_TIMER_SECONDS", CONFIG_STATE.last_moved_timer_seconds))
            CONFIG_STATE.mob_id_filters = _coerce_int_set(config.get("MOB_ID_FILTERS"), fallback=CONFIG_STATE.mob_id_filters)
            CONFIG_STATE.resource_map_ids = _coerce_int_set(config.get("RESOURCE_MAP_IDS"), fallback=CONFIG_STATE.resource_map_ids)
            CONFIG_STATE.priority_targets = _coerce_priority_list(config.get("PRIORITY_TARGETS", CONFIG_STATE.priority_targets))
            CONFIG_STATE.home_pos = tuple(config.get("HOME_POS", list(CONFIG_STATE.home_pos)))
            _saved_flank = int(config.get("FLANK_RANGE", CONFIG_STATE.flank_range))
            CONFIG_STATE.flank_range = _saved_flank
            _wm_saved = config.get("WEAPON_MODE")
            if _wm_saved is not None and str(_wm_saved).strip():
                CONFIG_STATE.weapon_mode = _normalize_weapon_mode(_wm_saved)
            else:
                CONFIG_STATE.weapon_mode = _infer_weapon_mode_from_legacy(_saved_flank)
            CONFIG_STATE.flank_range = int(_flank_range_for_weapon(CONFIG_STATE.weapon_mode))
            CONFIG_STATE.combat_sticky_target = bool(
                config.get("COMBAT_STICKY_TARGET", CONFIG_STATE.combat_sticky_target)
            )
            CONFIG_STATE.combat_dash_enabled = bool(config.get("COMBAT_DASH_ENABLED", CONFIG_STATE.combat_dash_enabled))
            CONFIG_STATE.combat_dash_min_tiles = int(config.get("COMBAT_DASH_MIN_TILES", CONFIG_STATE.combat_dash_min_tiles))
            CONFIG_STATE.combat_dash_cooldown_s = float(config.get("COMBAT_DASH_COOLDOWN_S", CONFIG_STATE.combat_dash_cooldown_s))
            CONFIG_STATE.combat_dash_key = _as_combat_dash_key(config.get("COMBAT_DASH_KEY", CONFIG_STATE.combat_dash_key))
            CONFIG_STATE.combat_stuck_seconds = float(config.get("COMBAT_STUCK_SECONDS", CONFIG_STATE.combat_stuck_seconds))
            CONFIG_STATE.combat_stuck_aggressive_seconds = float(
                config.get("COMBAT_STUCK_AGGRESSIVE_SECONDS", CONFIG_STATE.combat_stuck_aggressive_seconds)
            )
            CONFIG_STATE.run_home_after_kill = bool(config.get("RUN_HOME_AFTER_KILL", CONFIG_STATE.run_home_after_kill))
            CONFIG_STATE.clicking_enabled = bool(config.get("CLICKING_ENABLED", CONFIG_STATE.clicking_enabled))
            CONFIG_STATE.fast_click = bool(config.get("FAST_CLICK", CONFIG_STATE.fast_click))
            CONFIG_STATE.fast_click_burst_count = int(config.get("FAST_CLICK_BURST_COUNT", CONFIG_STATE.fast_click_burst_count))
            CONFIG_STATE.fast_click_gap_s = float(config.get("FAST_CLICK_GAP_S", CONFIG_STATE.fast_click_gap_s))
            CONFIG_STATE.f5_tap_count = int(config.get("F5_TAP_COUNT", CONFIG_STATE.f5_tap_count))
            CONFIG_STATE.wander_timeout_s = float(config.get("WANDER_TIMEOUT_S", CONFIG_STATE.wander_timeout_s))
            CONFIG_STATE.home_after_kills_n = max(1, int(config.get("HOME_AFTER_KILLS_N", CONFIG_STATE.home_after_kills_n)))
            CONFIG_STATE.avoid_other_players = bool(config.get("AVOID_OTHER_PLAYERS", CONFIG_STATE.avoid_other_players))
            CONFIG_STATE.hp_home_enabled = bool(config.get("HP_HOME_ENABLED", CONFIG_STATE.hp_home_enabled))
            CONFIG_STATE.hp_home_low_pct = float(config.get("HP_HOME_LOW_PCT", CONFIG_STATE.hp_home_low_pct))
            CONFIG_STATE.hp_home_high_pct = float(config.get("HP_HOME_HIGH_PCT", CONFIG_STATE.hp_home_high_pct))
            CONFIG_STATE.ignore_protection = bool(config.get("IGNORE_PROTECTION", CONFIG_STATE.ignore_protection))
            if "HEAL_X_ENABLED" in config:
                CONFIG_STATE.heal_x_enabled = bool(config["HEAL_X_ENABLED"])
            elif "SELF_HEAL_F6_ENABLED" in config:
                CONFIG_STATE.heal_x_enabled = bool(config["SELF_HEAL_F6_ENABLED"])
            else:
                CONFIG_STATE.heal_x_enabled = bool(
                    config.get("HP_BUFFS_ENABLED", False) or config.get("CLICK_BUFFS_ENABLED", False)
                )
            CONFIG_STATE.auto_load_map_by_id = bool(config.get("AUTO_LOAD_MAP_BY_ID", CONFIG_STATE.auto_load_map_by_id))
            CONFIG_STATE.start_map_id = _as_optional_int(config.get("START_MAP_ID", CONFIG_STATE.start_map_id))
            if "COMBAT_STRATEGY" in config:
                CONFIG_STATE.combat_strategy = _normalize_combat_strategy(config.get("COMBAT_STRATEGY"))
            if "NPC_PERIODIC_RELOAD_ENABLE" in config:
                CONFIG_STATE.npc_periodic_reload_enable = bool(config["NPC_PERIODIC_RELOAD_ENABLE"])
            if "NPC_PERIODIC_RELOAD_S" in config:
                CONFIG_STATE.npc_periodic_reload_s = float(config["NPC_PERIODIC_RELOAD_S"])
            if "NPC_RELOAD_MIN_GAP_S" in config:
                CONFIG_STATE.npc_reload_min_gap_s = float(config["NPC_RELOAD_MIN_GAP_S"])
            if "XP_PANIC_ENABLE" in config:
                CONFIG_STATE.xp_panic_enable = bool(config["XP_PANIC_ENABLE"])
            if "XP_PANIC_NO_PROGRESS_S" in config:
                CONFIG_STATE.xp_panic_no_progress_s = float(config["XP_PANIC_NO_PROGRESS_S"])
            if "MULTI_TARGET_QUEUE_ENABLE" in config:
                CONFIG_STATE.multi_target_queue_enable = bool(config["MULTI_TARGET_QUEUE_ENABLE"])
            if "MULTI_TARGET_VIEWPORT_TILES" in config:
                CONFIG_STATE.multi_target_viewport_tiles = max(
                    4,
                    min(80, int(config["MULTI_TARGET_VIEWPORT_TILES"])),
                )
            CONFIG_STATE.ui_map_refresh_s = float(config.get("UI_MAP_REFRESH_S", 0.02))
            CONFIG_STATE.ui_update_interval_ms = int(config.get("UI_UPDATE_INTERVAL_MS", 20))
            CONFIG_STATE.map_data_poll_sleep_s = float(config.get("MAP_DATA_POLL_SLEEP_S", 0.02))
            CONFIG_STATE.map_ui_heavy_npc_threshold = int(config.get("MAP_UI_HEAVY_NPC_THRESHOLD", 10))
            CONFIG_STATE.map_ui_redraw_interval_heavy_s = float(config.get("MAP_UI_REDRAW_INTERVAL_HEAVY_S", 0.06))
            CONFIG_STATE.map_ui_npc_lod_detail_cheb_extra = int(config.get("MAP_UI_NPC_LOD_DETAIL_CHEB_EXTRA", 3))
            CONFIG_STATE.ui_other_players_refresh_s = float(config.get("UI_OTHER_PLAYERS_REFRESH_S", 0.20))

            saved_points = config.get("RESURRECT_POINTS", [])
            if isinstance(saved_points, list):
                CONFIG_STATE.resurrect_points = [tuple(p) for p in saved_points if isinstance(p, (list, tuple)) and len(p) == 2]

            saved_player_point = config.get("PLAYER_CLICK_POINT")
            CONFIG_STATE.player_click_point = tuple(saved_player_point) if isinstance(saved_player_point, (list, tuple)) and len(saved_player_point) == 2 else None
            legacy_mode = str(config.get("CLICK_POINTS_MODE", "client")).lower()
            if legacy_mode != "client":
                CONFIG_STATE.resurrect_points = []
                CONFIG_STATE.player_click_point = None
                _log_warn("[CONFIG] Legacy click-point mode detected and cleared. Re-record click points (client mode).")
            CONFIG_STATE.dark_mode = True

            loaded_hotkeys = config.get("HOTKEY_BINDINGS", {})
            if isinstance(loaded_hotkeys, dict):
                merged_hotkeys = HOTKEY_BINDINGS.copy()
                merged_hotkeys.update({str(k): str(v) for k, v in loaded_hotkeys.items()})
                merged_hotkeys.pop("hp_buff", None)
                if "buff_self" in merged_hotkeys and "heal_x_skill" not in merged_hotkeys:
                    merged_hotkeys["heal_x_skill"] = merged_hotkeys.pop("buff_self")
                CONFIG_STATE.hotkey_bindings = merged_hotkeys
            else:
                CONFIG_STATE.hotkey_bindings = HOTKEY_BINDINGS.copy()

            CONFIG_STATE.harvest_profiles = _coerce_harvest_profiles(config.get("HARVEST_PROFILES", {}))

            _apply_config_state_to_globals()
            _log_info(f"[CONFIG] Settings loaded from {load_source}")
        else:
            if _INITIAL_CONFIG_STATE is not None:
                _apply_config_state_snapshot(_INITIAL_CONFIG_STATE)
            else:
                _refresh_config_state_from_globals()
            save_settings(str(target))
            _log_info(f"[CONFIG] No config file found at {target}; created default config")
    except Exception as e:
        _log_warn(f"[CONFIG] Failed to load settings: {e}")


def _load_recent_walkable_paths_from_disk() -> List[Path]:
    """Load saved recent walkable JSON paths; only entries that still exist as files."""
    if not WALKABLE_RECENTS_FILE.is_file():
        return []
    try:
        with WALKABLE_RECENTS_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return []
    raw_list: Any = None
    if isinstance(data, list):
        raw_list = data
    elif isinstance(data, dict):
        raw_list = data.get("paths")
    if not isinstance(raw_list, list):
        return []
    out: List[Path] = []
    seen: Set[str] = set()
    for item in raw_list:
        if not isinstance(item, str) or not item.strip():
            continue
        try:
            p = Path(item).expanduser()
            if not p.is_file():
                continue
            rp = p.resolve()
        except Exception:
            continue
        key = str(rp).lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(rp)
        if len(out) >= RECENT_WALKABLE_MAPS_MAX:
            break
    return out


def _save_recent_walkable_paths_to_disk(paths: List[Path]) -> None:
    """Write recent walkable map paths to disk (atomic replace)."""
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        pruned: List[Path] = []
        seen: Set[str] = set()
        for p in paths:
            try:
                if not p.is_file():
                    continue
                rp = p.resolve()
            except Exception:
                continue
            key = str(rp).lower()
            if key in seen:
                continue
            seen.add(key)
            pruned.append(rp)
            if len(pruned) >= RECENT_WALKABLE_MAPS_MAX:
                break
        payload = {"version": 1, "paths": [str(p) for p in pruned]}
        tmp_path = WALKABLE_RECENTS_FILE.with_suffix(".json.tmp")
        with tmp_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        tmp_path.replace(WALKABLE_RECENTS_FILE)
    except Exception as e:
        _log_warn(f"[WALKABLE] Failed to save recent maps list: {e}")


def _get_foreground_pid():
    """Return PID of the currently focused (foreground) window."""
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value) if pid.value else None

def _hwnd_pid(hwnd: int) -> int:
    try:
        user32 = ctypes.windll.user32
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(int(hwnd), ctypes.byref(pid))
        return int(pid.value or 0)
    except Exception:
        return 0

def _is_hwnd_alive(hwnd: int) -> bool:
    try:
        return bool(int(ctypes.windll.user32.IsWindow(int(hwnd))))
    except Exception:
        return False

def _is_hwnd_for_target(hwnd: int) -> bool:
    if not hwnd:
        return False
    if not _is_hwnd_alive(int(hwnd)):
        return False
    if TARGET_PID:
        return _hwnd_pid(int(hwnd)) == int(TARGET_PID)
    return True

def _window_from_point(x: int, y: int) -> int:
    try:
        user32 = ctypes.windll.user32
        pt = wintypes.POINT(int(x), int(y))
        hwnd = int(user32.WindowFromPoint(pt) or 0)
        if not hwnd:
            return 0
        try:
            GA_ROOT = 2
            root = int(user32.GetAncestor(int(hwnd), GA_ROOT) or 0)
            if root:
                hwnd = root
        except Exception:
            pass
        return hwnd
    except Exception:
        return 0

def _enum_hwnds_for_pid(target_pid: int) -> List[int]:
    out: List[int] = []
    try:
        user32 = ctypes.windll.user32
        EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        pid_dw = wintypes.DWORD()

        def _cb(hwnd, _lparam):
            try:
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid_dw))
                if int(pid_dw.value or 0) == int(target_pid):
                    out.append(int(hwnd))
            except Exception:
                pass
            return True

        user32.EnumWindows(EnumProc(_cb), 0)
    except Exception:
        pass
    return out

def _score_hwnd(hwnd: int) -> Tuple[int, int]:
    """Return (score, area) for selecting best top-level candidate."""
    score = 0
    area = 0
    try:
        user32 = ctypes.windll.user32
        try:
            if int(user32.IsWindowVisible(int(hwnd))):
                score += 2
        except Exception:
            pass
        try:
            GW_OWNER = 4
            owner = int(user32.GetWindow(int(hwnd), GW_OWNER) or 0)
            if owner:
                score -= 3
        except Exception:
            pass
        try:
            rect = wintypes.RECT()
            if int(user32.GetWindowRect(int(hwnd), ctypes.byref(rect))):
                w = max(0, int(rect.right) - int(rect.left))
                h = max(0, int(rect.bottom) - int(rect.top))
                area = w * h
                if area > 0:
                    score += 2
        except Exception:
            pass
    except Exception:
        pass
    return score, area

def _get_target_hwnd() -> int:
    """Best-effort Endless window handle for coordinate conversion."""
    global _EO_HWND_CACHE

    if _is_hwnd_for_target(_EO_HWND_CACHE):
        return int(_EO_HWND_CACHE)

    try:
        with _BG_INPUT_LOCK:
            if _BG_INPUT is not None and getattr(_BG_INPUT, "attached", False):
                hwnd = int(getattr(_BG_INPUT, "hwnd", 0) or 0)
                if _is_hwnd_for_target(hwnd):
                    _EO_HWND_CACHE = int(hwnd)
                    return hwnd
    except Exception:
        pass

    # PID-based enumeration (ctypes, no pywin32 dependency).
    try:
        if TARGET_PID:
            candidates = _enum_hwnds_for_pid(int(TARGET_PID))
            if candidates:
                ranked = sorted(candidates, key=lambda h: _score_hwnd(h), reverse=True)
                if ranked:
                    _EO_HWND_CACHE = int(ranked[0])
                    return int(ranked[0])
    except Exception:
        pass

    # Foreground fallback if it belongs to selected target PID.
    try:
        user32 = ctypes.windll.user32
        fg = int(user32.GetForegroundWindow() or 0)
        if fg and TARGET_PID and _hwnd_pid(fg) == int(TARGET_PID):
            _EO_HWND_CACHE = int(fg)
            return fg
    except Exception:
        pass

    # Last fallback: pyautogui/pygetwindow handle lookup by title.
    try:
        wins = pyautogui.getWindowsWithTitle("Endless")
        for w in wins:
            for attr in ("_hWnd", "hWnd", "_hwnd", "hwnd"):
                hwnd = getattr(w, attr, None)
                if _is_hwnd_for_target(int(hwnd or 0)):
                    _EO_HWND_CACHE = int(hwnd)
                    return int(hwnd)
    except Exception:
        pass

    return 0


def _focus_endless_for_bootstrap() -> bool:
    """Bring Endless client to foreground (directional bootstrap / nudge)."""
    try:
        hwnd = int(_get_target_hwnd() or 0)
        if not hwnd:
            return False
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        cur_tid = int(kernel32.GetCurrentThreadId())
        fg = int(user32.GetForegroundWindow() or 0)
        pid_fg = wintypes.DWORD()
        fg_tid = int(user32.GetWindowThreadProcessId(fg, ctypes.byref(pid_fg)) or 0) if fg else 0
        pid_tgt = wintypes.DWORD()
        target_tid = int(user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid_tgt)) or 0)
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        attached = False
        if fg_tid and target_tid and fg_tid != cur_tid:
            user32.AttachThreadInput(cur_tid, fg_tid, True)
            user32.AttachThreadInput(cur_tid, target_tid, True)
            attached = True
        try:
            user32.SetForegroundWindow(hwnd)
            user32.BringWindowToTop(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(cur_tid, target_tid, False)
                user32.AttachThreadInput(cur_tid, fg_tid, False)
        ok = int(user32.GetForegroundWindow() or 0) == hwnd
        # region agent log
        _debug_session_log(
            "directional_bootstrap_focus",
            {"hwnd": hwnd, "foreground_ok": ok, "target_tid": target_tid},
            "H-focus",
        )
        # endregion
        return bool(ok)
    except Exception as ex:
        # region agent log
        _debug_session_log("directional_bootstrap_focus", {"error": str(ex)}, "H-focus")
        # endregion
        return False


def _screen_to_client_xy(x: int, y: int, hwnd: Optional[int] = None) -> Optional[Tuple[int, int]]:
    if not hwnd:
        hwnd = _get_target_hwnd()
    if not hwnd:
        return None
    try:
        user32 = ctypes.windll.user32
        pt = wintypes.POINT(int(x), int(y))
        ok = int(user32.ScreenToClient(int(hwnd), ctypes.byref(pt)))
        if not ok:
            return None
        return int(pt.x), int(pt.y)
    except Exception:
        return None

def _client_to_screen_xy(x: int, y: int, hwnd: Optional[int] = None) -> Optional[Tuple[int, int]]:
    if not hwnd:
        hwnd = _get_target_hwnd()
    if not hwnd:
        return None
    try:
        user32 = ctypes.windll.user32
        pt = wintypes.POINT(int(x), int(y))
        ok = int(user32.ClientToScreen(int(hwnd), ctypes.byref(pt)))
        if not ok:
            return None
        return int(pt.x), int(pt.y)
    except Exception:
        return None

def _resolve_click_xy(point: Any) -> Optional[Tuple[int, int]]:
    """Resolve client-relative click point to screen coords for backend click dispatch."""
    global _EO_HWND_CACHE
    if not (isinstance(point, (tuple, list)) and len(point) == 2):
        return None
    try:
        x, y = int(point[0]), int(point[1])
    except Exception:
        return None

    # Try cached/attached/discovered hwnd candidates until one converts successfully.
    tried: Set[int] = set()
    candidates: List[int] = []

    if _is_hwnd_for_target(_EO_HWND_CACHE):
        candidates.append(int(_EO_HWND_CACHE))

    try:
        with _BG_INPUT_LOCK:
            if _BG_INPUT is not None and getattr(_BG_INPUT, "attached", False):
                bh = int(getattr(_BG_INPUT, "hwnd", 0) or 0)
                if _is_hwnd_for_target(bh):
                    candidates.append(bh)
    except Exception:
        pass

    dh = _get_target_hwnd()
    if _is_hwnd_for_target(dh):
        candidates.append(int(dh))

    if TARGET_PID:
        try:
            candidates.extend([int(h) for h in _enum_hwnds_for_pid(int(TARGET_PID)) if _is_hwnd_for_target(int(h))])
        except Exception:
            pass

    for hwnd in candidates:
        if hwnd in tried:
            continue
        tried.add(hwnd)
        xy = _client_to_screen_xy(x, y, hwnd=hwnd)
        if xy is not None:
            _EO_HWND_CACHE = int(hwnd)
            return xy

    _warn_throttled("click:resolve:no_hwnd", "[CLICK] Cannot resolve client click point; EO window handle unavailable.", interval_s=2.0)
    return None

def _resolve_client_point(point: Any) -> Optional[Tuple[int, int]]:
    """Validate and normalize stored client-relative click point."""
    if not (isinstance(point, (tuple, list)) and len(point) == 2):
        return None
    try:
        return int(point[0]), int(point[1])
    except Exception:
        return None

def _is_target_game_executable(name: Optional[str]) -> bool:
    """Match Endless Online client executables (name varies by build)."""
    n = (name or "").lower().strip()
    return n in ("endless.exe", "endless online.exe", "endlessonline.exe")


def _enumerate_endless_processes():
    """Return list of dicts: [{'pid': int, 'name': str}, ...] for game client processes."""
    try:
        dev = frida.get_local_device()
        procs = dev.enumerate_processes()
        matches = [p for p in procs if _is_target_game_executable(p.name or "")]
        return [{"pid": int(p.pid), "name": p.name} for p in matches]
    except Exception as e:
        _log_warn(f"[BOOT] Could not enumerate processes via Frida: {e}")
        return []

def _wait_for_foreground_endless_pid(pids: Set[int], timeout_s: float = 15.0, poll_s: float = 0.05):
    """Wait until the foreground window belongs to one of `pids`."""
    start = time.time()
    last = None
    while (time.time() - start) < timeout_s:
        pid = _get_foreground_pid()
        if pid != last:
            last = pid
        if pid in pids:
            return pid
        time.sleep(poll_s)
    return None

def _wait_for_global_hotkey_pynput(hotkey=keyboard.Key.f12, timeout_s=15.0) -> bool:
    """
    Wait for a global hotkey (default F12) using pynput.
    Returns True if pressed before timeout, else False.
    """
    ev = threading.Event()

    def on_press(key):
        try:
            if key == hotkey:
                ev.set()
                return False  # stop listener
        except Exception:
            pass

    listener = keyboard.Listener(on_press=on_press)
    listener.start()
    try:
        ev.wait(timeout_s)
        return ev.is_set()
    finally:
        try:
            listener.stop()
        except Exception:
            pass


def _multiclient_instruction_dialog(parent: Optional[tk.Misc], pids: Set[int], attempt: int, max_attempts: int) -> None:
    """
    Centered instructions before foreground/F12 capture.
    Must use the existing Tk root (e.g. BootSplash.root); a second ``tk.Tk()`` breaks Tk and can make
    this window vanish immediately on some platforms.
    """
    msg_plain = (
        "Multiple Endless Online clients are running.\n\n"
        "After you click OK:\n"
        " 1) Click the Endless window to attach to (bring it to the front)\n"
        " 2) Optional: press F12\n\n"
        f"Detected Endless PIDs: {sorted(pids)}\n"
        f"(Attempt {attempt} of {max_attempts})"
    )
    if parent is None:
        _tk_messagebox.showinfo("Select Endless Client", msg_plain)
        return

    win = tk.Toplevel(parent)
    win.title(f"NSBOT {NSBOT_UI_VERSION} — select Endless client")
    win.configure(bg="#0f132a")
    win.resizable(True, True)
    _apply_tk_window_icon(win, win)
    try:
        win.attributes("-topmost", True)
    except tk.TclError:
        pass
    outer = tk.Frame(win, bg="#0f132a")
    outer.pack(fill="both", expand=True, padx=16, pady=16)

    def _close() -> None:
        try:
            win.grab_release()
        except tk.TclError:
            pass
        try:
            win.destroy()
        except tk.TclError:
            pass

    # Button row first (pack order): keeps OK visible; avoids fixed geometry clipping content.
    btn_row = tk.Frame(outer, bg="#0f132a")
    btn_row.pack(side=tk.BOTTOM, fill="x", pady=(14, 0))
    tk.Button(
        btn_row,
        text="OK  (then click the correct Endless window)",
        command=_close,
        font=("Segoe UI", 10, "bold"),
        bg="#3b82f6",
        fg="#ffffff",
        activebackground="#2563eb",
        activeforeground="#ffffff",
        padx=18,
        pady=8,
    ).pack(side=tk.RIGHT)

    tk.Label(
        outer,
        text=msg_plain,
        fg="#e8eef7",
        bg="#0f132a",
        font=("Segoe UI", 10),
        justify="left",
        wraplength=480,
    ).pack(side=tk.TOP, fill="both", expand=True, anchor="nw")

    try:
        win.update_idletasks()
        rw = int(win.winfo_reqwidth()) + 24
        rh = int(win.winfo_reqheight()) + 24
        rw = max(rw, 520)
        rh = max(rh, 260)
        _center_tk_window_on_screen(win, rw, rh)
        win.minsize(480, 260)
    except tk.TclError:
        _center_tk_window_on_screen(win, 560, 400)
    # Do not use transient(parent): with a withdrawn or splash root it can hide the dialog on some OS builds.
    try:
        win.grab_set()
    except tk.TclError:
        pass
    try:
        win.lift()
    except tk.TclError:
        pass
    try:
        win.focus_force()
    except tk.TclError:
        pass
    parent.wait_window(win)


def _ask_pid_fallback_centered(parent: Optional[tk.Misc], pids: Set[int]) -> Optional[int]:
    """Manual PID entry in a centered dialog if focus / F12 selection fails."""
    if parent is None:
        return None
    result: Dict[str, Optional[int]] = {"v": None}
    win = tk.Toplevel(parent)
    win.title(f"NSBOT {NSBOT_UI_VERSION} — enter PID")
    win.configure(bg="#0f132a")
    win.resizable(True, True)
    _apply_tk_window_icon(win, win)
    try:
        win.attributes("-topmost", True)
    except tk.TclError:
        pass
    outer = tk.Frame(win, bg="#0f132a")
    outer.pack(fill="both", expand=True, padx=16, pady=16)

    def _apply() -> None:
        raw = ent.get().strip()
        try:
            result["v"] = int(raw) if raw else None
        except ValueError:
            result["v"] = None
        try:
            win.grab_release()
        except tk.TclError:
            pass
        try:
            win.destroy()
        except tk.TclError:
            pass

    def _cancel() -> None:
        result["v"] = None
        try:
            win.grab_release()
        except tk.TclError:
            pass
        try:
            win.destroy()
        except tk.TclError:
            pass

    row = tk.Frame(outer, bg="#0f132a")
    row.pack(side=tk.BOTTOM, fill="x", pady=(14, 0))
    tk.Button(
        row,
        text="Cancel",
        command=_cancel,
        font=("Segoe UI", 10),
        bg="#475569",
        fg="#f8fafc",
        padx=12,
        pady=6,
    ).pack(side=tk.RIGHT, padx=(8, 0))
    tk.Button(
        row,
        text="Attach",
        command=_apply,
        font=("Segoe UI", 10, "bold"),
        bg="#3b82f6",
        fg="#ffffff",
        padx=14,
        pady=6,
    ).pack(side=tk.RIGHT)

    mid = tk.Frame(outer, bg="#0f132a")
    mid.pack(side=tk.TOP, fill="both", expand=True)
    tk.Label(
        mid,
        text=(
            "Automatic selection failed.\n\n"
            "Enter the process ID (PID) to attach to:\n"
            f"Detected Endless PIDs: {sorted(pids)}"
        ),
        fg="#e8eef7",
        bg="#0f132a",
        font=("Segoe UI", 10),
        justify="left",
        wraplength=440,
    ).pack(anchor="w", pady=(0, 8))
    ent = tk.Entry(mid, width=18, font=("Consolas", 12), bg="#1e293b", fg="#f8fafc", insertbackground="#f8fafc")
    ent.pack(anchor="w", pady=(0, 4))
    ent.focus_set()

    try:
        win.update_idletasks()
        rw = int(win.winfo_reqwidth()) + 24
        rh = int(win.winfo_reqheight()) + 24
        rw = max(rw, 480)
        rh = max(rh, 240)
        _center_tk_window_on_screen(win, rw, rh)
        win.minsize(440, 220)
    except tk.TclError:
        _center_tk_window_on_screen(win, 520, 280)
    try:
        win.bind("<Return>", lambda _e: _apply())
        win.bind("<Escape>", lambda _e: _cancel())
    except tk.TclError:
        pass
    try:
        win.grab_set()
    except tk.TclError:
        pass
    try:
        win.focus_force()
    except tk.TclError:
        pass
    parent.wait_window(win)
    v = result["v"]
    return int(v) if v is not None and v in pids else None


class GameProcessNotFoundError(RuntimeError):
    """Raised when no Endless Online v0.50 (Endless.exe) process is running."""


def select_target_pid_preboot(splash: Optional[Any] = None):
    """
    If more than one Endless.exe is running:
      - Ask user to click the desired Endless window
      - Press F12 to capture that window PID (avoids messagebox stealing focus)
    Sets runtime TARGET_PID.

    If TARGET_PID is already set (--pid or NSBOT_TARGET_PID / legacy CERABOT_TARGET_PID), validate against live clients.
    """
    matches = _enumerate_endless_processes()
    if len(matches) == 0:
        if splash is not None:
            try:
                splash.deiconify()
                splash.pulse()
            except Exception:
                pass
        raise GameProcessNotFoundError("No Endless Online V0.50 was found.")

    live = {int(m["pid"]) for m in matches}
    if TARGET_PID is not None:
        if int(TARGET_PID) in live:
            _log_info(f"[BOOT] Multi-client: using TARGET_PID={TARGET_PID}")
            return
        _log_warn(
            f"[BOOT] Requested TARGET_PID={TARGET_PID} not in live clients {sorted(live)}; opening picker"
        )
        _set_target_pid(None)

    if len(matches) == 1:
        only = int(matches[0]["pid"])
        _set_target_pid(only)
        _log_info(f"[BOOT] Single Endless.exe detected. TARGET_PID={TARGET_PID}")
        return

    pids = {m["pid"] for m in matches}
    _log_info(f"[BOOT] Multiple Endless.exe detected: {sorted(pids)}")

    # One Tk root only: reuse BootSplash.root. A second tk.Tk() here breaks Toplevels (dialog can vanish).
    dedicated_picker_root = False
    temp_root: Optional[tk.Misc] = None
    if splash is not None:
        temp_root = splash.root
        try:
            splash.root.attributes("-topmost", False)
            splash.deiconify()
            splash.set_status("Multiple clients — read the dialog, click OK, then activate the right Endless window.")
            splash.pulse()
        except Exception:
            pass
    else:
        try:
            temp_root = tk.Tk()
            temp_root.withdraw()
            dedicated_picker_root = True
        except Exception:
            temp_root = None

    selected = None

    for attempt in range(3):
        if splash is not None:
            try:
                splash.deiconify()
                splash.pulse()
            except Exception:
                pass
        _multiclient_instruction_dialog(temp_root, pids, attempt + 1, 3)
        if splash is not None:
            try:
                splash.withdraw()
                splash.pulse()
            except Exception:
                pass

        focused = _wait_for_foreground_endless_pid(pids, timeout_s=8.0)
        if focused:
            selected = focused
            break

        pressed = _wait_for_global_hotkey_pynput(keyboard.Key.f12, timeout_s=15.0)
        if not pressed:
            _log_warn(f"[BOOT] Timed out waiting for F12 (attempt {attempt+1}/3)")
            continue

        pid = _get_foreground_pid()
        if pid in pids:
            selected = pid
            break

        _log_info(f"[BOOT] Foreground PID {pid} is not one of Endless PIDs {sorted(pids)} (attempt {attempt+1}/3)")
    if selected is None:
        if splash is not None:
            try:
                splash.deiconify()
                splash.pulse()
            except Exception:
                pass
        pid_val = _ask_pid_fallback_centered(temp_root, pids)
        if pid_val is not None:
            selected = pid_val

    if dedicated_picker_root and temp_root is not None:
        try:
            temp_root.destroy()
        except Exception:
            pass

    if selected is None:
        if splash is not None:
            try:
                splash.deiconify()
            except Exception:
                pass
        raise RuntimeError(f"Could not select a valid Endless.exe PID. Detected: {sorted(pids)}")

    _set_target_pid(selected)
    _log_info(f"[BOOT] Selected TARGET_PID={TARGET_PID}")
    if splash is not None:
        try:
            splash.deiconify()
            splash.pulse()
        except Exception:
            pass

def frida_attach_target():
    """Attach Frida to selected PID if set, else fallback to process name."""
    if TARGET_PID:
        return frida.attach(int(TARGET_PID))
    return frida.attach("Endless.exe")

def _load_frida_script(session, script_code: str, on_message_cb, *, label: str, keepalive: bool = True):
    """Create, bind, and load a Frida script with optional keepalive tracking."""
    script = session.create_script(script_code)
    script.on("message", on_message_cb)
    script.load()
    if keepalive:
        with _FRIDA_HOOKS_LOCK:
            _FRIDA_HOOKS.append((label, session, script))
    return script

def _detach_tracked_frida_hooks():
    """Detach all tracked long-lived Frida sessions once."""
    with _FRIDA_HOOKS_LOCK:
        hooks = list(_FRIDA_HOOKS)
        _FRIDA_HOOKS.clear()

    detached = set()
    for label, session, _script in reversed(hooks):
        sid = id(session)
        if sid in detached:
            continue
        try:
            session.detach()
            _log_info(f"[FRIDA] Detached session: {label}")
        except Exception as e:
            _log_warn(f"[FRIDA] Detach failed ({label}): {e}")
        detached.add(sid)

STEP_TIMEOUT_S = 0.30   # Time per tile movement (increased to account for coordinate update lag)
STEP_POLL_S    = 0.010  # Poll faster for quicker detection (10ms, 100 Hz)

class Target(Protocol):
    def get_xy(self) -> Optional[Optional[Tuple[int, int]]]: ...
    def is_valid(self) -> bool: ...
    def on_arrival(self) -> bool: ...

def _live_xy() -> Optional[Optional[Tuple[int, int]]]:
    x, y = _get_xy_safe()
    if x is None or y is None: return None
    return (int(x), int(y))

def _path_or_none(
    start: Optional[Tuple[int, int]],
    goal: Optional[Tuple[int, int]],
    walkable: set,
    blocked: Optional[Set[Tuple[int, int]]] = None,
):
    path = astar_pathfinding(start, goal, walkable, blocked)
    if not path or len(path) < 2:
        return None
    return path

def _direction_key(from_xy: Tuple[int, int], to_xy: Tuple[int, int]) -> Optional[str]:
    """Map a single-tile cardinal step to the game movement key."""
    dx = int(to_xy[0]) - int(from_xy[0])
    dy = int(to_xy[1]) - int(from_xy[1])
    if dx == 1 and dy == 0:
        return "right"
    if dx == -1 and dy == 0:
        return "left"
    if dx == 0 and dy == 1:
        return "down"
    if dx == 0 and dy == -1:
        return "up"
    return None

def _recover_to_walkable_neighbor(
    cur: Optional[Tuple[int, int]],
    walkable: Set[Tuple[int, int]],
    *,
    timeout_s: float = 1.0,
    tag: str = "NAV",
) -> Optional[Tuple[int, int]]:
    """Try to step from a drifted tile back onto a nearby walkable tile."""
    if cur is None:
        return None

    neighbors = [
        (cur[0], cur[1] - 1),
        (cur[0] + 1, cur[1]),
        (cur[0], cur[1] + 1),
        (cur[0] - 1, cur[1]),
    ]

    for neighbor in neighbors:
        if neighbor not in walkable:
            continue
        key = _direction_key(cur, neighbor)
        if not key:
            continue

        hold_key(key)
        deadline = time.monotonic() + max(0.1, float(timeout_s))
        try:
            while time.monotonic() < deadline:
                xy = _live_xy()
                if xy and xy != cur and xy in walkable:
                    _log_debug(f"[{tag}] recovered to walkable tile {xy}")
                    return xy
                time.sleep(STEP_POLL_S)
        finally:
            release_key(key)

    return None

def _desired_facing(ply_x: int, ply_y: int, tgt_x: int, tgt_y: int) -> Optional[int]:
    """Return desired facing index (0=down,1=left,2=up,3=right) toward target tile."""
    if tgt_x > ply_x:
        return 3
    if tgt_x < ply_x:
        return 1
    if tgt_y > ply_y:
        return 0
    if tgt_y < ply_y:
        return 2
    return None

def _other_player_tiles_near(px: int, py: int, radius: int = 9) -> Set[Tuple[int, int]]:
    """Collect other-player tiles near a point using Frida-tracked snapshot data."""
    tiles: Set[Tuple[int, int]] = set()
    try:
        nearby_players = get_nearby_players(px, py, radius=radius)
    except Exception:
        return tiles

    for meta in nearby_players:
        ox = meta.get("X")
        oy = meta.get("Y")
        if ox is None or oy is None or _coords_oob(ox, oy):
            continue
        tiles.add((int(ox), int(oy)))
    return tiles

def _shortest_path_to_any(
    start: Tuple[int, int],
    candidates: List[Tuple[int, int]],
    walkable_tiles: Set[Tuple[int, int]],
) -> Optional[Tuple[List[Tuple[int, int]], Tuple[int, int]]]:
    """
    Shortest cardinal path from one start tile to any candidate in walkable_tiles.
    One BFS finds the nearest goal; output shape: (path, target_tile).
    """
    goals = {c for c in candidates if c in walkable_tiles}
    if not goals:
        return None
    if start in goals:
        return [start], start

    parent: Dict[Tuple[int, int], Optional[Tuple[int, int]]] = {start: None}
    q = deque([start])
    hit: Optional[Tuple[int, int]] = None

    while q:
        cur = q.popleft()
        if cur in goals:
            hit = cur
            break
        for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            nxt = (cur[0] + dx, cur[1] + dy)
            if nxt not in walkable_tiles:
                continue
            if nxt not in parent:
                parent[nxt] = cur
                q.append(nxt)

    if hit is None:
        return None

    rev: List[Tuple[int, int]] = []
    ptr: Optional[Tuple[int, int]] = hit
    while ptr is not None:
        rev.append(ptr)
        ptr = parent[ptr]
    rev.reverse()
    return rev, hit

def go_to_target(
    target: Target,
    *,
    near_thresh: float = 0.6,
    timeout_s: float = 20.0,
    tag: str = "NAV",
    excluded_tiles: set = None,
    exact_goal: bool = False,
    ignore_player_blockers: bool = False,
    push_through_blockers: bool = False,
    harvest_allow_dash: bool = False,
    harvest_dash_min_tiles: int = 10,
) -> bool:
    """Universal live-XY navigator shared by home/combat movement targets."""
    import time
    global _MOVEMENT_DEBUG_STATS

    base_walkable = set(get_active_walkable_tiles() or set())
    if not base_walkable:
        base_walkable = {
            (x, y)
            for x in range(1, INVALID_COORD_LIMIT + 1)
            for y in range(1, INVALID_COORD_LIMIT + 1)
        }
    no_timeout = (timeout_s is None) or (float(timeout_s) <= 0.0)
    timeout_value = 0.0 if no_timeout else float(timeout_s)
    quiet_nav = str(tag).upper() == "HOME"

    def _nav_log(msg: str):
        if not quiet_nav:
            _log_debug(msg)

    if excluded_tiles:
        base_walkable -= set(excluded_tiles)

    _nav_log(
        f"[NAV] go_to_target timeout_s={'OFF' if no_timeout else timeout_value} (near_thresh={near_thresh}, tag={tag}, "
        f"excluded={len(excluded_tiles) if excluded_tiles else 0}, exact_goal={exact_goal}, "
        f"ignore_player_blockers={ignore_player_blockers}, push_through={push_through_blockers})"
    )

    cur = _live_xy()
    if cur is None:
        _nav_log(f"[{tag}] invalid start XY {cur}; abort")
        return False
    if cur not in base_walkable:
        recovered = _recover_to_walkable_neighbor(cur, base_walkable, tag=tag)
        if recovered is not None:
            cur = recovered
        elif push_through_blockers:
            base_walkable.add(cur)
        else:
            _nav_log(f"[{tag}] invalid start XY {cur}; abort")
            return False

    goal = target.get_xy()
    if goal is None:
        _nav_log(f"[{tag}] target has no position")
        return False
    if goal not in base_walkable:
        if push_through_blockers:
            base_walkable.add(goal)
        else:
            _nav_log(f"[{tag}] goal {goal} not walkable")
            return False

    def _arrived(xy: Optional[Tuple[int, int]], dest: Tuple[int, int]) -> bool:
        if xy is None:
            return False
        if exact_goal:
            return int(xy[0]) == int(dest[0]) and int(xy[1]) == int(dest[1])
        return _distance_tiles(xy, dest) <= near_thresh

    if _arrived(cur, goal):
        return bool(target.on_arrival())

    t0 = time.time()
    blocked_tile_failures: Dict[Tuple[int, int], int] = {}
    BLOCKED_TILE_THRESHOLD = 3
    prev_path: Optional[List[Tuple[int, int]]] = None
    prev_goal: Optional[Tuple[int, int]] = None

    while True:
        if (not no_timeout) and ((time.time() - t0) >= timeout_value):
            break
        if not target.is_valid():
            _nav_log(f"[{tag}] target invalid/despawned")
            return False

        g = target.get_xy()
        if g is None:
            _nav_log(f"[{tag}] target lost")
            return False
        goal = g

        cur = _live_xy()
        if _arrived(cur, goal):
            if target.on_arrival():
                return True

        if cur is not None and cur not in base_walkable:
            _nav_log(f"[{tag}] player at {cur} is on unwalkable tile; trying to recover to nearby walkable tile...")
            recovered = _recover_to_walkable_neighbor(cur, base_walkable, tag=tag)
            if recovered is not None:
                cur = recovered

        if cur is None:
            continue

        r_blk = max(
            9,
            abs(int(cur[0]) - int(goal[0])),
            abs(int(cur[1]) - int(goal[1])),
        )
        player_tiles: Set[Tuple[int, int]] = set()
        try:
            nearby_snapshot = get_nearby_players(cur[0], cur[1], radius=r_blk)
            for meta in nearby_snapshot:
                ox = meta.get("last_x")
                oy = meta.get("last_y")
                if ox is None or oy is None:
                    ox = meta.get("X")
                    oy = meta.get("Y")
                if ox is None or oy is None or _coords_oob(int(ox), int(oy)):
                    continue
                player_tiles.add((int(ox), int(oy)))
        except Exception:
            pass

        if (not ignore_player_blockers) and goal in player_tiles:
            _nav_log(f"[{tag}] goal tile {goal} now occupied by player; aborting to try alternate stand")
            return False

        fail_blocked: Set[Tuple[int, int]] = set()
        for tile, fail_count in list(blocked_tile_failures.items()):
            if fail_count >= BLOCKED_TILE_THRESHOLD:
                fail_blocked.add(tile)

        blocked_for_astar: Set[Tuple[int, int]] = set(fail_blocked)
        if not ignore_player_blockers:
            blocked_for_astar |= player_tiles

        path: Optional[List[Tuple[int, int]]] = None
        if (
            prev_path
            and prev_goal == goal
            and cur in prev_path
        ):
            idx = prev_path.index(cur)
            suffix = prev_path[idx:]
            if (
                suffix
                and suffix[-1] == goal
                and all(t in base_walkable for t in suffix)
            ):
                if not set(suffix[1:]).intersection(blocked_for_astar):
                    path = suffix
                    if DEBUG_MOVEMENT:
                        _MOVEMENT_DEBUG_STATS["goto_path_reuses"] += 1
                        _nav_log(f"[NAV] path reuse idx={idx} len={len(suffix)}")

        if path is None:
            if DEBUG_MOVEMENT:
                _MOVEMENT_DEBUG_STATS["goto_replans"] += 1
            path = _path_or_none(cur, goal, base_walkable, blocked_for_astar)
            if path:
                prev_path = list(path)
                prev_goal = goal
            else:
                prev_path = None
                prev_goal = None
        if path is None:
            if push_through_blockers:
                dx = int(goal[0]) - int(cur[0])
                dy = int(goal[1]) - int(cur[1])
                if dx == 0 and dy == 0:
                    if target.on_arrival():
                        return True
                    return False

                if abs(dx) >= abs(dy):
                    nxt = (cur[0] + (1 if dx > 0 else -1 if dx < 0 else 0), cur[1])
                    if dx == 0:
                        nxt = (cur[0], cur[1] + (1 if dy > 0 else -1))
                else:
                    nxt = (cur[0], cur[1] + (1 if dy > 0 else -1 if dy < 0 else 0))
                    if dy == 0:
                        nxt = (cur[0] + (1 if dx > 0 else -1), cur[1])

                key = _direction_key(cur, nxt)
                if key:
                    hold_key(key)
                    push_deadline = time.monotonic() + STEP_TIMEOUT_S + 0.90
                    try:
                        while time.monotonic() < push_deadline:
                            xy = _live_xy()
                            if _arrived(xy, goal):
                                release_key(key)
                                return bool(target.on_arrival())
                            if xy and xy != cur:
                                cur = xy
                                break
                            time.sleep(STEP_POLL_S)
                    finally:
                        try:
                            release_key(key)
                        except Exception:
                            pass
                time.sleep(0.01)
                continue

            _nav_log(f"[{tag}] no path {cur}->{goal}")
            return False

        if not ignore_player_blockers:
            blocked_path_tiles = list(set(path[1:]).intersection(player_tiles))
            if blocked_path_tiles:
                _nav_log(f"[{tag}] path blocked by players at {blocked_path_tiles}; rerouting...")
                time.sleep(0.01)
                continue

        try:
            global current_path_tiles, path_fade_timestamp
            # path[1:] is "tiles ahead" for the line overlay; single-tile path still shows the goal cell
            if len(path) > 1:
                current_path_tiles = list(path[1:])
            else:
                current_path_tiles = list(path) if path else []
            path_fade_timestamp = None
        except Exception:
            pass

        if harvest_allow_dash and COMBAT_DASH_ENABLED:
            try:
                hmin = max(3, min(30, int(harvest_dash_min_tiles)))
            except Exception:
                hmin = 10
            try:
                if _try_harvest_dash_from_path(cur, goal, path, hmin):
                    time.sleep(0.02)
                    continue
            except Exception:
                pass

        progressed = False
        i = 1
        while i < len(path):
            nxt = path[i]
            if nxt not in base_walkable or nxt in blocked_for_astar:
                _nav_log(f"[{tag}] path step {nxt} not walkable or blocked")
                break

            key = _direction_key(cur, nxt)
            if not key:
                break

            hold_key(key)
            deadline = time.monotonic() + STEP_TIMEOUT_S + 0.20
            reached_next = False
            xy = cur
            try:
                while time.monotonic() < deadline:
                    xy = _live_xy()
                    if xy and xy == nxt:
                        cur = xy
                        reached_next = True
                        break
                    elif xy and xy != cur:
                        if xy not in base_walkable:
                            _nav_log(f"[NAV] ignoring drift to non-walkable tile {xy}")
                            time.sleep(STEP_POLL_S)
                            continue
                        cur = xy
                        reached_next = _distance_tiles(xy, nxt) <= 0.5
                        break

                    if xy and _distance_tiles(xy, nxt) <= 0.5:
                        cur = xy
                        reached_next = True
                        break

                    if _arrived(cur, goal):
                        break

                    time.sleep(STEP_POLL_S)
            finally:
                release_key(key)

            if reached_next:
                progressed = True
                blocked_tile_failures.pop(nxt, None)
                i += 1
                if _arrived(cur, goal):
                    if target.on_arrival():
                        return True
                    else:
                        return False
                continue

            if push_through_blockers:
                hold_key(key)
                push_deadline = time.monotonic() + STEP_TIMEOUT_S + 0.90
                moved_during_push = False
                try:
                    while time.monotonic() < push_deadline:
                        xy = _live_xy()
                        if _arrived(xy, goal):
                            release_key(key)
                            return bool(target.on_arrival())
                        if xy and xy != cur:
                            cur = xy
                            moved_during_push = True
                            break
                        time.sleep(STEP_POLL_S)
                finally:
                    try:
                        release_key(key)
                    except Exception:
                        pass

                if moved_during_push:
                    progressed = True
                    break

            blocked_tile_failures[nxt] = blocked_tile_failures.get(nxt, 0) + 1

            if cur not in base_walkable:
                _nav_log(f"[{tag}] player drifted to unwalkable tile {cur}; breaking for recovery in outer loop")
                progressed = False
                break

            _nav_log(f"[{tag}] player drifted to {cur} (not on planned path); rerouting...")
            progressed = False
            break

        if not progressed:
            cur = _live_xy()
            if _arrived(cur, goal):
                if target.on_arrival():
                    return True
                else:
                    return False
            time.sleep(0.01)

    _nav_log(f"[{tag}] timeout navigating to {goal}")
    return False


def _capture_bot_session_anchor_xy() -> Optional[Tuple[int, int]]:
    """Record player tile at Start for panic walk-back (not HOME_POS)."""
    global BOT_SESSION_ANCHOR_XY
    try:
        xy = _get_xy_safe()
        if xy is not None:
            BOT_SESSION_ANCHOR_XY = (int(xy[0]), int(xy[1]))
            return BOT_SESSION_ANCHOR_XY
    except Exception:
        pass
    try:
        pl = map_data_indexer.get_player()
        if pl and pl.get("X") is not None and pl.get("Y") is not None:
            BOT_SESSION_ANCHOR_XY = (int(pl["X"]), int(pl["Y"]))
            return BOT_SESSION_ANCHOR_XY
    except Exception:
        pass
    BOT_SESSION_ANCHOR_XY = None
    return None


def _bot_sanity_reset_progress_baseline() -> None:
    """Reset XP/HP progress tracking (call on Start and after panic)."""
    global _bot_sanity_last_progress_mono, _bot_sanity_last_exp
    global _bot_sanity_hp_track_addr, _bot_sanity_hp_last_cur, _bot_sanity_periodic_last_mono
    now_m = time.monotonic()
    _bot_sanity_last_progress_mono = now_m
    _bot_sanity_periodic_last_mono = now_m
    try:
        xe = read_stat("exp")
        _bot_sanity_last_exp = int(xe) if xe is not None else None
    except Exception:
        _bot_sanity_last_exp = None
    _bot_sanity_hp_track_addr = None
    _bot_sanity_hp_last_cur = None


def _go_to_session_anchor_blocking() -> str:
    """Walk to BOT_SESSION_ANCHOR_XY using the shared navigator."""
    if not BOT_SESSION_ANCHOR_XY or len(BOT_SESSION_ANCHOR_XY) != 2:
        return "SKIP"
    ax, ay = int(BOT_SESSION_ANCHOR_XY[0]), int(BOT_SESSION_ANCHOR_XY[1])

    class _AnchorTarget:
        def get_xy(self):
            return (ax, ay)

        def is_valid(self):
            return True

        def on_arrival(self):
            return True

    try:
        arrived = go_to_target(
            _AnchorTarget(),
            tag="PANIC_ANCHOR",
            near_thresh=0.0,
            exact_goal=True,
            ignore_player_blockers=True,
            push_through_blockers=True,
            timeout_s=HOME_TRAVEL_TIMEOUT,
        )
    except Exception:
        return "TIMEOUT"
    if arrived:
        _log_info(f"[PANIC] Arrived session anchor: {BOT_SESSION_ANCHOR_XY}")
        return "ARRIVED"
    return "TIMEOUT"


def _xp_panic_sync_ui_running(running: bool) -> None:
    try:
        gui = globals().get("BOT_GUI")
        if gui is not None:
            gui._run_on_ui_thread(lambda: gui._set_bot_ui_state(bool(running)))
    except Exception:
        pass


def _resume_bot_runtime_only() -> None:
    _set_bot_running(True)
    _log_info("[BOT] Time to Kill Shit!")


def start_bot():
    """Start all bot threads; capture session anchor tile and sanity baselines."""
    xy = _capture_bot_session_anchor_xy()
    if xy is not None:
        _log_info(f"[BOT] Session anchor tile: {xy}")
    else:
        _log_warn("[BOT] Session anchor not captured (no player XY yet)")
    _bot_sanity_reset_progress_baseline()
    _resume_bot_runtime_only()


def stop_bot(detach_hooks: bool = False):
    """Stop bot runtime. Optionally detach tracked Frida hooks."""
    global HEALX_COUNTERATTACK_UID
    HEALX_COUNTERATTACK_UID = None
    _set_bot_running(False)
    _set_attack_state(False)
    try:
        release_key('ctrl')
    except Exception:
        pass
    _log_info("[BOT] STOP Damnit!")
    if detach_hooks:
        _detach_tracked_frida_hooks()


def _xp_panic_recovery() -> None:
    """Stop bot, hard-reload NPCs, walk to session anchor, resume without recapturing anchor."""
    if not _xp_panic_recovery_lock.acquire(blocking=False):
        return
    try:
        _log_warn("[PANIC] No combat progress threshold — stop, NPC reload, walk to session anchor, resume")
        _xp_panic_sync_ui_running(False)
        stop_bot()
        _force_reload_npcs("xp_panic")
        if BOT_SESSION_ANCHOR_XY:
            _go_to_session_anchor_blocking()
        _bot_sanity_reset_progress_baseline()
        _resume_bot_runtime_only()
        _xp_panic_sync_ui_running(True)
    except Exception as e:
        _log_warn(f"[PANIC] Recovery error: {e}")
    finally:
        _xp_panic_recovery_lock.release()


def _bot_sanity_watchdog_loop() -> None:
    """Periodic NPC sanitize + XP/target-HP progress stall detector."""
    global _bot_sanity_last_progress_mono, _bot_sanity_last_exp
    global _bot_sanity_hp_track_addr, _bot_sanity_hp_last_cur, _bot_sanity_periodic_last_mono
    global current_target_npc
    import time as _t

    while not _GAME_EXIT_SHUTDOWN_STARTED.is_set():
        _t.sleep(_BOT_SANITY_WATCHDOG_POLL_S)
        if _GAME_EXIT_SHUTDOWN_STARTED.is_set():
            break
        try:
            running = bool(bot_running)
        except Exception:
            continue
        if not running:
            continue

        now_m = _t.monotonic()
        xe = None
        try:
            xe = read_stat("exp")
        except Exception:
            pass
        xe_i: Optional[int] = None
        if xe is not None:
            try:
                xe_i = int(xe)
            except (TypeError, ValueError):
                xe_i = None

        if xe_i is not None:
            if _bot_sanity_last_exp is None:
                _bot_sanity_last_exp = xe_i
                _bot_sanity_last_progress_mono = now_m
            elif xe_i > _bot_sanity_last_exp:
                _bot_sanity_last_progress_mono = now_m
                _bot_sanity_last_exp = xe_i
            elif xe_i < _bot_sanity_last_exp:
                _bot_sanity_last_progress_mono = now_m
                _bot_sanity_last_exp = xe_i
        else:
            _warn_throttled("bot_sanity:no_exp", "[SANITY] EXP unreadable; skipping XP panic check", interval_s=10.0)

        try:
            tn = current_target_npc
        except Exception:
            tn = None
        if tn:
            try:
                cur_hp, _mx = read_target_npc_hp(tn)
            except Exception:
                cur_hp = None
            if tn != _bot_sanity_hp_track_addr:
                _bot_sanity_hp_track_addr = tn
                _bot_sanity_hp_last_cur = int(cur_hp) if cur_hp is not None else None
            else:
                if cur_hp is not None and _bot_sanity_hp_last_cur is not None:
                    if int(cur_hp) < int(_bot_sanity_hp_last_cur):
                        _bot_sanity_last_progress_mono = now_m
                if cur_hp is not None:
                    _bot_sanity_hp_last_cur = int(cur_hp)
        else:
            _bot_sanity_hp_track_addr = None
            _bot_sanity_hp_last_cur = None

        if NPC_PERIODIC_RELOAD_ENABLE:
            if now_m - _bot_sanity_periodic_last_mono >= float(NPC_PERIODIC_RELOAD_S):
                _bot_sanity_periodic_last_mono = now_m
                try:
                    purge_stale_npcs()
                except Exception:
                    pass
                try:
                    if now_m - _last_force_reload_mono >= float(NPC_RELOAD_MIN_GAP_S):
                        _force_reload_npcs("periodic")
                except Exception:
                    pass

        if not XP_PANIC_ENABLE or xe_i is None:
            continue
        if (now_m - _bot_sanity_last_progress_mono) > float(XP_PANIC_NO_PROGRESS_S):
            _xp_panic_recovery()


# ---------------- HARVEST MODE (from ns-2.2: click / mine / chop) ----------------


def _harvest_walkable_set() -> Set[Tuple[int, int]]:
    return set(get_active_walkable_tiles() or set())


def _get_next_respawned_node(nodes: List[Dict[str, Any]], respawn_aware: bool = False) -> Optional[Dict[str, Any]]:
    global _harvest_first_cycle_complete
    if not nodes:
        return None
    now = time.monotonic()
    px, py = _get_xy_safe()
    if px is None or py is None:
        px, py = 0, 0
    if not respawn_aware or not _harvest_first_cycle_complete:
        return min(nodes, key=lambda n: _distance_tiles((n["x"], n["y"]), (px, py)))

    available: List[Tuple[float, Dict[str, Any]]] = []
    pending: List[Tuple[float, float, Dict[str, Any]]] = []
    for node in nodes:
        node_key = (int(node["x"]), int(node["y"]))
        last_harvest = _harvest_node_timers.get(node_key, now)
        respawn_time = float(node.get("respawn", 0) or 0)
        dist = _distance_tiles((node["x"], node["y"]), (px, py))
        if respawn_time <= 0:
            available.append((dist, node))
        else:
            time_until = (last_harvest + respawn_time) - now
            if time_until <= 0:
                available.append((dist, node))
            else:
                pending.append((time_until, dist, node))
    if available:
        available.sort(key=lambda x: x[0])
        return available[0][1]
    if pending:
        pending.sort(key=lambda x: (x[0], x[1]))
        return pending[0][2]
    return nodes[0]


def _peek_harvest_nodes_for_map() -> List[Tuple[int, int, str]]:
    """
    Harvest tiles for the map overlay only for the *current* walkable map.

    Profile nodes from other maps were still drawn as yellow/green tiles because the overlay
    ignored which walkable.json is loaded. We gate on ``harvest_nodes`` in the resolved
    walkable file: empty list means no harvest overlay on this map.
    """
    try:
        try:
            data, _wp = load_walkable_json()
        except Exception:
            return []

        walk_raw = data.get("harvest_nodes") or []
        if not isinstance(walk_raw, list) or not walk_raw:
            return []

        def _norm_type(val: Any) -> str:
            k = str(val or "click").lower()
            return k if k in ("click", "mine", "chop") else "click"

        walk_by_xy: Dict[Tuple[int, int], str] = {}
        for n in walk_raw:
            if not isinstance(n, dict):
                continue
            try:
                wx, wy = int(n["x"]), int(n["y"])
            except (KeyError, TypeError, ValueError):
                continue
            walk_by_xy[(wx, wy)] = _norm_type(n.get("type"))

        if not walk_by_xy:
            return []

        key = _harvest_profile_storage_key()
        prof = HARVEST_PROFILES.get(key) or {}
        prof_nodes = prof.get("harvest_nodes") or []

        overlay: Dict[Tuple[int, int], str] = {}
        for n in prof_nodes:
            if not isinstance(n, dict):
                continue
            try:
                x, y = int(n["x"]), int(n["y"])
            except (KeyError, TypeError, ValueError):
                continue
            if (x, y) not in walk_by_xy:
                continue
            overlay[(x, y)] = _norm_type(n.get("type"))

        for xy, wk in walk_by_xy.items():
            overlay.setdefault(xy, wk)

        return [(x, y, overlay[(x, y)]) for x, y in sorted(overlay.keys())]
    except Exception:
        return []


def _load_harvest_nodes() -> List[Dict[str, Any]]:
    try:
        _key, prof, _profiles = _harvest_active_context()
    except Exception as e:
        _log_warn(f"[HARVEST] profile load failed: {e}")
        return []
    out: List[Dict[str, Any]] = []
    for n in prof.get("harvest_nodes") or []:
        try:
            x, y = int(n["x"]), int(n["y"])
            kind = str(n.get("type", "click")).lower()
            if kind not in ("click", "mine", "chop"):
                raise ValueError("type must be click/mine/chop")
            face = (n.get("facing") or "").upper() or None
            if face == "AUTO":
                face = None
            default_hold = 4.75 if kind == "mine" else 6.0 if kind == "chop" else float(LOOT_HOLD_SECONDS)
            hold = float(n.get("hold_seconds", default_hold))
            respawn = float(n.get("respawn_seconds", 0))
            out.append({"x": x, "y": y, "type": kind, "facing": face, "hold": hold, "respawn": respawn})
        except Exception as e:
            _log_warn(f"[HARVEST] bad node {n}: {e}")
    return out


def _facing_override_to_code(override: Any) -> Optional[int]:
    if override is None:
        return None
    s = str(override).strip().upper()
    if not s or s == "AUTO":
        return None
    return FACING_NAME_TO_CODE.get(s)


def _desired_facing_for_tile(px: Optional[int], py: Optional[int], tx: int, ty: int, facing_override: Any) -> int:
    code = _facing_override_to_code(facing_override)
    if code is not None:
        return int(code)
    dx, dy = tx - (px if px is not None else tx), ty - (py if py is not None else ty)
    if abs(dy) >= abs(dx):
        return 0 if dy > 0 else 2
    return 3 if dx > 0 else 1


def _get_game_window_harvest():
    try:
        wins = pyautogui.getWindowsWithTitle("Endless")
        return wins[0] if wins else None
    except Exception:
        return None


def _click_directional_for_facing(
    game_win,
    facing: int,
    hold_seconds: float,
    tag: str = "HARVEST",
    log_context: Optional[Dict[str, Any]] = None,
    skip_window_activate: bool = False,
    skip_pause: bool = False,
) -> None:
    pts = list(globals().get("resurrect_points") or [])
    if len(pts) < 4:
        _log_warn("[HARVEST] Record directional click points first (Walkable / setup).")
        return
    facing = int(facing) % 4
    slot = DIR_TO_SLOT.get(facing, 0)
    if slot >= len(pts):
        slot = 0
    _log_info(f"[{tag}] facing={facing} slot={slot} hold={hold_seconds:.2f}s")
    if not skip_window_activate:
        try:
            if game_win:
                game_win.activate()
                time.sleep(0.04)
        except Exception:
            pass
    if CLICKING_ENABLED and DIRECTIONAL_LOOT:
        try:
            _do_directional_loot(
                game_win, pts, facing,
                hold_seconds=hold_seconds,
                tag=tag,
                log_context=log_context,
                skip_pause=skip_pause,
            )
        except Exception as e:
            _warn_throttled(f"{tag}:loot", f"[{tag}] directional loot failed: {e}", interval_s=2.0)
        return
    try:
        for _ in range(3):
            if HARVEST_CANCEL.is_set():
                break
            cxy = _resolve_client_point(pts[slot])
            if cxy:
                click_client_point(cxy[0], cxy[1])
            time.sleep(0.06)
        _sleep_cancellable(float(hold_seconds))
    except Exception as e:
        _log_warn(f"[{tag}] fallback click failed: {e}")


def _harvest_action(kind: str, facing: int, hold: float, arrival_ts: Optional[float] = None) -> None:
    want = int(facing) % 4
    current_facing = _read_facing_live()
    already = current_facing is not None and (current_facing % 4) == want
    if DEBUG_HARVEST:
        _log_info(f"[HARVEST-DEBUG] facing cur={current_facing} want={want} ok={already}")
    if not already:
        try:
            dir_key = {0: "down", 1: "left", 2: "up", 3: "right"}[want]
            for k in ("up", "down", "left", "right"):
                try:
                    release_key(k)
                except Exception:
                    pass
            hold_key(dir_key)
            time.sleep(0.003)
            release_key(dir_key)
            time.sleep(0.1)
        except Exception:
            pass
    else:
        time.sleep(0.05)

    if kind == "click":
        gw = _get_game_window_harvest()
        try:
            if gw:
                gw.activate()
                time.sleep(0.01)
        except Exception:
            pass
        _click_directional_for_facing(
            gw, facing, hold,
            tag="HARVEST/CLICK",
            log_context={"arrival": arrival_ts, "turn_done": 0},
            skip_window_activate=True,
            skip_pause=True,
        )
        _log_info("[HARVEST] Click sequence finished")
        return

    mine_k = str(HOTKEY_BINDINGS.get("mine", "f1")).lower()
    chop_k = str(HOTKEY_BINDINGS.get("chop", "f2")).lower()
    try:
        if kind == "mine":
            tap_key(mine_k, times=1)
        elif kind == "chop":
            tap_key(chop_k, times=1)
    except Exception:
        pass
    time.sleep(0.02)
    t0 = time.monotonic()
    try:
        hold_key("ctrl")
        _sleep_cancellable(float(hold))
    finally:
        try:
            release_key("ctrl")
        except Exception:
            pass
    _log_info(f"[HARVEST] {kind.upper()} done ({time.monotonic() - t0:.3f}s)")


def _neighbors_cardinal(x: int, y: int) -> List[Tuple[int, int]]:
    return [(x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)]


def _path_has_blocking_players(from_xy: Tuple[int, int], to_xy: Tuple[int, int], walkable: Set[Tuple[int, int]]) -> bool:
    try:
        path = astar_pathfinding(from_xy, to_xy, walkable)
        if not path:
            return False
        nearby = get_nearby_players(from_xy[0], from_xy[1], radius=15)
        path_set = set(path[1:])
        for meta in nearby:
            pt = (meta.get("last_x"), meta.get("last_y"))
            if pt in path_set:
                return True
        return False
    except Exception:
        return False


def _stand_tile_candidates(tx: int, ty: int, px: Optional[int], py: Optional[int]) -> List[Tuple[int, int]]:
    walkable = _harvest_walkable_set()
    candidates = [c for c in _neighbors_cardinal(tx, ty) if c in walkable]
    if not candidates:
        return []
    px_cur, py_cur = px, py
    if px_cur is None or py_cur is None:
        lx, ly = _get_xy_safe()
        if lx is not None and ly is not None:
            px_cur, py_cur = int(lx), int(ly)
        else:
            d = player_data_manager.get_data()
            px_cur = int(d.get("x", 0) or 0)
            py_cur = int(d.get("y", 0) or 0)
    else:
        px_cur, py_cur = int(px_cur), int(py_cur)

    start = (int(px_cur), int(py_cur))
    goals_set = set(candidates)
    dist_map: Dict[Tuple[int, int], int] = {start: 0}
    q_bfs = deque([start])
    found_goals: Set[Tuple[int, int]] = set()

    while q_bfs:
        cb = q_bfs.popleft()
        dcur = dist_map[cb]
        if cb in goals_set:
            found_goals.add(cb)
            if len(found_goals) == len(goals_set):
                break
        for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            n = (cb[0] + dx, cb[1] + dy)
            if n not in walkable:
                continue
            if n not in dist_map:
                dist_map[n] = dcur + 1
                q_bfs.append(n)

    def _score(c: Tuple[int, int]) -> Tuple[int, int]:
        plen = dist_map.get(c, 10**9)
        return (plen, abs(px_cur - c[0]) + abs(py_cur - c[1]))

    return sorted(candidates, key=_score)


def _harvest_once(node: Dict[str, Any]) -> None:
    try:
        md = globals().get("map_data")
        if md:
            map_data_indexer.update(md)
    except Exception:
        pass

    try:
        _hk_ctx, prof_ctx, _hp_ctx = _harvest_active_context()
        try:
            dmin = int(prof_ctx.get("harvest_dash_min_tiles", COMBAT_DASH_MIN_TILES))
        except Exception:
            dmin = int(COMBAT_DASH_MIN_TILES)
        dmin = max(3, min(30, dmin))
    except Exception:
        dmin = max(3, min(30, int(COMBAT_DASH_MIN_TILES)))
    harvest_dash_ok = bool(COMBAT_DASH_ENABLED and dmin > 0)

    tx, ty = int(node["x"]), int(node["y"])
    kind = node["type"]
    hold = float(node.get("hold", 4.75 if kind == "mine" else 6.0 if kind == "chop" else LOOT_HOLD_SECONDS))

    px, py = _get_xy_safe()
    stand_candidates = _stand_tile_candidates(tx, ty, px, py)
    if not stand_candidates:
        _log_warn(f"[HARVEST] No walkable adjacent tile for node ({tx},{ty}); skipping.")
        return
    stand_timeout = 3.0
    idx = 0
    while idx < len(stand_candidates):
        stand = stand_candidates[idx]
        if HARVEST_CANCEL.is_set():
            return
        try:
            occ = get_nearby_players(stand[0], stand[1], radius=1)
            if occ:
                _log_info(f"[HARVEST] Stand {stand} occupied; trying next.")
                idx += 1
                _sleep_cancellable(0.05)
                continue
        except Exception:
            pass
        try:
            walkable = set(_harvest_walkable_set())
            walkable.discard((tx, ty))
            cur_pos = _get_xy_safe()
            if cur_pos and _path_has_blocking_players(cur_pos, stand, walkable):
                _log_info(f"[HARVEST] Path to stand {stand} blocked; trying next.")
                idx += 1
                _sleep_cancellable(0.05)
                continue
        except Exception:
            pass
        if idx > 0:
            _log_info(f"[HARVEST] Alternate stand {stand} for node ({tx},{ty})")

        sx_inner, sy_inner = stand[0], stand[1]

        class HarvestTarget:
            def get_xy(self):
                return (sx_inner, sy_inner)

            def is_valid(self) -> bool:
                return True

            def on_arrival(self) -> bool:
                global path_fade_timestamp, _harvest_node_timers
                long_hold = False
                cx, cy = _get_xy_safe()
                if cx is None or cy is None:
                    _log_warn("[HARVEST] No coords at arrival")
                    return False
                dist_stand = abs(cx - sx_inner) + abs(cy - sy_inner)
                dist_node = abs(cx - tx) + abs(cy - ty)
                on_stand = dist_stand == 0
                adj_node = dist_node == 1
                if not on_stand:
                    if adj_node:
                        _log_warn(f"[HARVEST] Drifted from stand {(sx_inner, sy_inner)} to {(cx, cy)}; retry.")
                        return False
                    _log_warn(f"[HARVEST] Position mismatch at {(cx, cy)}; expected stand {(sx_inner, sy_inner)}.")
                    return False
                actual_stand_x, actual_stand_y = cx, cy
                facing = _desired_facing_for_tile(actual_stand_x, actual_stand_y, tx, ty, node.get("facing"))
                facing_names = {0: "DOWN", 1: "LEFT", 2: "UP", 3: "RIGHT"}
                _log_info(
                    f"[HARVEST] Face from ({actual_stand_x},{actual_stand_y}) toward ({tx},{ty}) -> "
                    f"{facing_names.get(facing, '?')}({facing})"
                )
                arrival_ts = time.monotonic()
                try:
                    path_fade_timestamp = time.time()
                    _set_clicks_busy(True)
                    long_hold = kind in ("mine", "chop") or float(hold) >= 1.2
                    if long_hold:
                        _pause_movement(settle_delay=0.005, tag="HARVEST")
                    for verify_attempt in range(3):
                        vc = _get_xy_safe()
                        if vc:
                            vx, vy = vc
                            ok = (abs(vx - sx_inner) + abs(vy - sy_inner) == 0) or (abs(vx - tx) + abs(vy - ty) == 1)
                            if ok:
                                break
                        if verify_attempt < 2:
                            time.sleep(0.05)
                    try:
                        nearby = get_nearby_players(tx, ty, radius=2)
                        adjacent_tiles = [(tx - 1, ty), (tx + 1, ty), (tx, ty - 1), (tx, ty + 1)]
                        for meta in nearby:
                            player_tile = (meta.get("last_x"), meta.get("last_y"))
                            if player_tile in adjacent_tiles and player_tile != (cx, cy):
                                _log_warn(f"[HARVEST] Player on {player_tile}; abort.")
                                return False
                    except Exception:
                        pass
                    live = _get_xy_safe()
                    if live and live[0] is not None:
                        actual_stand_x, actual_stand_y = int(live[0]), int(live[1])
                        facing = _desired_facing_for_tile(actual_stand_x, actual_stand_y, tx, ty, node.get("facing"))
                    _log_info(f"[HARVEST] Start {kind.upper()} node=({tx},{ty}) stand=({actual_stand_x},{actual_stand_y})")
                    _harvest_action(kind, facing, hold, arrival_ts=arrival_ts)
                    _harvest_node_timers[(tx, ty)] = time.monotonic()
                    return True
                finally:
                    if long_hold:
                        _resume_movement()
                    _set_clicks_busy(False)

        target = HarvestTarget()
        success = go_to_target(
            target,
            tag="HARVEST",
            near_thresh=0.6,
            timeout_s=stand_timeout,
            excluded_tiles={(tx, ty)},
            harvest_allow_dash=harvest_dash_ok,
            harvest_dash_min_tiles=dmin,
        )
        if success:
            return
        _log_info(f"[HARVEST] Stand {stand} unreachable; next.")
        idx += 1
        _sleep_cancellable(0.05)
    _log_warn(f"[HARVEST] No valid stand for ({tx},{ty}).")


def _harvest_loop() -> None:
    global _current_harvest_node, _harvest_first_cycle_complete, _harvest_node_timers
    import random as _rnd

    _log_info("[HARVEST] loop starting")
    while HARVEST_MODE and not HARVEST_CANCEL.is_set():
        all_nodes = _load_harvest_nodes()
        if not all_nodes:
            _log_warn("[HARVEST] No harvest nodes for this character profile; stopping.")
            break
        _hk, prof, _hp = _harvest_active_context()
        use_random = bool(prof.get("harvest_random_mode", False))
        use_intelligent = bool(prof.get("harvest_intelligent_mode", False))
        remaining = list(all_nodes)
        prev_node: Optional[Dict[str, Any]] = None

        if use_intelligent:
            while remaining and HARVEST_MODE and not HARVEST_CANCEL.is_set():
                for n in remaining:
                    if "respawn" not in n and "respawn_seconds" in n:
                        n["respawn"] = float(n.get("respawn_seconds", 0))
                next_node = _get_next_respawned_node(remaining, respawn_aware=True)
                if not next_node:
                    break
                _current_harvest_node = (int(next_node["x"]), int(next_node["y"]))
                _log_info(f"[HARVEST] -> ({next_node['x']},{next_node['y']}) type={next_node['type']}")
                _harvest_once(next_node)
                prev_node = next_node
                remaining = [nd for nd in remaining if nd is not next_node]
                _sleep_cancellable(_rnd.uniform(0.04, 0.10))
                nodes_with_r = [n for n in remaining if float(n.get("respawn", 0) or 0) > 0]
                if nodes_with_r and remaining and _harvest_first_cycle_complete:
                    now = time.monotonic()
                    min_wait = float("inf")
                    for n in nodes_with_r:
                        nk = (int(n["x"]), int(n["y"]))
                        last = _harvest_node_timers.get(nk, now)
                        tu = (last + float(n.get("respawn", 0))) - now
                        if 0 < tu < min_wait:
                            min_wait = tu
                    if min_wait < float("inf") and min_wait > 0:
                        _sleep_cancellable(min(min_wait, 0.5))
        else:
            # Closest-to-furthest: each step pick the unharvested node nearest the player's
            # current position (recomputed after each move). "Randomize" profile flag no longer shuffles order.
            while remaining and HARVEST_MODE and not HARVEST_CANCEL.is_set():
                px, py = _get_xy_safe()
                if px is None or py is None:
                    px, py = 0, 0
                next_n = min(
                    remaining,
                    key=lambda n: _distance_tiles((int(n["x"]), int(n["y"])), (int(px), int(py))),
                )
                nx, ny = int(next_n["x"]), int(next_n["y"])
                _current_harvest_node = (nx, ny)
                _log_info(
                    f"[HARVEST] -> ({nx},{ny}) type={next_n['type']} "
                    f"(nearest to player @ {px},{py}; random_mode={use_random})"
                )
                _harvest_once(next_n)
                prev_node = next_n
                remaining = [nd for nd in remaining if (int(nd["x"]), int(nd["y"])) != (nx, ny)]
                _sleep_cancellable(_rnd.uniform(0.04, 0.10))
        _harvest_first_cycle_complete = True

    _current_harvest_node = None
    _log_info("[HARVEST] loop stopped")


def start_harvest_mode() -> bool:
    global HARVEST_MODE, _harvest_thread
    if HARVEST_MODE:
        _log_info("[HARVEST] already running")
        return False
    if not _load_harvest_nodes():
        _log_warn("[HARVEST] No harvest nodes in config profile for this character.")
        return False
    HARVEST_CANCEL.clear()
    stop_bot()
    HARVEST_MODE = True
    _harvest_thread = threading.Thread(target=_harvest_loop, daemon=True)
    _harvest_thread.start()
    try:
        _log_info(f"[HARVEST] enabled (combat stopped). Walkable edits autosave to {_harvest_walkable_autosave_path().name}")
    except Exception:
        _log_info("[HARVEST] enabled (combat stopped).")
    return True


def stop_harvest_mode() -> None:
    global HARVEST_MODE, _harvest_thread
    HARVEST_MODE = False
    HARVEST_CANCEL.set()
    try:
        release_key("ctrl")
    except Exception:
        pass
    try:
        if _harvest_thread and _harvest_thread.is_alive():
            _harvest_thread.join(timeout=1.5)
    except Exception:
        pass
    _harvest_thread = None
    stop_bot()
    _log_info("[HARVEST] disabled.")


def _is_attached_game_process_alive() -> bool:
    """
    True if TARGET_PID still appears in the live game-client process list.

    On Frida/enumeration failure, returns True to avoid spuriously exiting the bot.
    """
    global TARGET_PID
    try:
        matches = _enumerate_endless_processes()
        pids = {int(m["pid"]) for m in matches}
    except Exception:
        return True
    if TARGET_PID is not None:
        try:
            return int(TARGET_PID) in pids
        except (TypeError, ValueError):
            return len(pids) > 0
    return len(pids) > 0


def _shutdown_bot_after_game_exit() -> None:
    """Stop bot threads' work, end weight lock, and close GUI (same path as user exit)."""
    global _weight_lock_running
    if _GAME_EXIT_SHUTDOWN_STARTED.is_set():
        return
    _GAME_EXIT_SHUTDOWN_STARTED.set()
    _log_warn("[GAME] Game client closed — shutting down bot, input, and UI.")
    try:
        stop_bot(detach_hooks=False)
    except Exception:
        pass
    try:
        release_key("ctrl")
    except Exception:
        pass
    _weight_lock_running = False

    gui = globals().get("BOT_GUI")
    if gui is not None and hasattr(gui, "_run_on_ui_thread"):
        def _close_safe():
            try:
                gui.on_closing()
            except Exception:
                try:
                    gui.root.destroy()
                except Exception:
                    pass

        if not gui._run_on_ui_thread(_close_safe):
            try:
                _close_safe()
            except Exception:
                pass
    else:
        try:
            shutdown_background_input()
        except Exception:
            pass
        try:
            _detach_tracked_frida_hooks()
        except Exception:
            pass
        sys.exit(0)


def _game_client_watchdog_loop() -> None:
    """Daemon thread: exit the app when the attached game process is gone."""
    import time as _t

    misses = 0
    while not _GAME_EXIT_SHUTDOWN_STARTED.is_set():
        _t.sleep(_GAME_WATCHDOG_POLL_S)
        if _GAME_EXIT_SHUTDOWN_STARTED.is_set():
            break
        if _is_attached_game_process_alive():
            misses = 0
            continue
        misses += 1
        if misses < _GAME_WATCHDOG_CONSECUTIVE_MISSES:
            continue
        _shutdown_bot_after_game_exit()
        break


def record_direction_points(splash: Optional[Any] = None):
    """
    Prompts user to click 5 times in this exact order:
      1) UP
      2) RIGHT
      3) DOWN
      4) LEFT
      5) PLAYER (your own character)

    Stores (strict client-relative/session-bound):
      - First 4 into global `resurrect_points` as [Up, Right, Down, Left]
      - 5th into global `player_click_point`
      - Requires a valid Endless window handle.
    """
    global resurrect_points, player_click_point

    if splash is not None:
        try:
            splash.withdraw()
            splash.pulse()
        except Exception:
            pass

    hwnd = _get_target_hwnd()

    resurrect_points.clear()
    player_click_point = None

    prompts = ["UP", "RIGHT", "DOWN", "LEFT", "PLAYER"]
    _log_info("[SETUP] Click the following in your game window when prompted.")
    from pynput import mouse

    captured = []
    bound_hwnd = int(hwnd or 0)
    if bound_hwnd:
        _log_info(f"[SETUP] Using EO handle 0x{bound_hwnd:X} for client conversion.")
    else:
        _log_warn("[SETUP] EO handle not pre-resolved; first valid click in EO window will bind it.")
    _log_info("[SETUP] Click point mode: CLIENT (session-bound)")

    def capture_one(label):
        nonlocal bound_hwnd
        _log_info(f"   -> Click the {label} spot now...")
        def on_click(x, y, button, pressed):
            nonlocal bound_hwnd
            if pressed:
                sx, sy = int(x), int(y)
                if not bound_hwnd:
                    candidate = _window_from_point(sx, sy)
                    if candidate and TARGET_PID and _hwnd_pid(candidate) != int(TARGET_PID):
                        _log_warn(f"     {label} click ignored (not EO target PID).")
                        return
                    if candidate:
                        bound_hwnd = int(candidate)
                        _log_info(f"[SETUP] Bound EO handle from click: 0x{bound_hwnd:X}")
                cxy = _screen_to_client_xy(sx, sy, hwnd=bound_hwnd if bound_hwnd else None)
                if cxy is None:
                    _log_warn(f"     {label} skipped (could not convert screen to client). Click inside EO window.")
                    return
                cx, cy = cxy
                captured.append((cx, cy))
                _log_info(f"     {label} recorded client=({cx}, {cy})")
                return False
        with mouse.Listener(on_click=on_click) as listener:
            listener.join()

    for lab in prompts:
        capture_one(lab)

    if len(captured) >= 4:
        resurrect_points[:] = captured[:4]  # [Up, Right, Down, Left]
        _log_info("[SETUP] Loot click points set (Up,Right,Down,Left):", resurrect_points)
    else:
        _log_info("[SETUP] Not enough points recorded for loot (need 4).")

    if len(captured) >= 5:
        player_click_point = captured[4]
        _log_info(f"[SETUP] Player click point set at {player_click_point}")
    else:
        _log_info("[SETUP] No player point recorded.")

    if splash is not None:
        try:
            splash.deiconify()
            splash.pulse()
        except Exception:
            pass

    try:
        save_settings()
    except Exception:
        pass

def _all_stop():
    """Release any keys that could cause movement/attacking."""
    for k in ('ctrl', 'up', 'down', 'left', 'right'):
        try:
            release_key(k)
        except Exception:
            pass
    time.sleep(0.08)

def _pause_movement(settle_delay: float = 0.01, tag: str = "ACTION"):
    """Fully pause movement & attacks during pickups/home routine."""
    try:
        movement_allowed.clear()  # gate combat_thread BEFORE we click
    except Exception:
        pass
    _all_stop()
    time.sleep(settle_delay)  # minimal settle time since loot is now async

def _resume_movement():
    """Allow combat thread to continue (after clicks/routines)."""
    _all_stop()                   # belt-and-suspenders
    try:
        movement_allowed.set()
    except Exception:
        pass


def _sleep_cancellable(seconds: float, step: float = 0.05) -> None:
    end = time.monotonic() + float(seconds)
    while time.monotonic() < end:
        if HARVEST_CANCEL.is_set():
            break
        time.sleep(step)


def block_clicks_for(seconds: float):
    _extend_no_click(seconds)
    
def _has_nearby_target(radius: int = NEARBY_THREAT_RADIUS) -> bool:
    """True if any valid target NPC is within `radius` tiles of the player.

    Used by HOME / HP-HOME safety logic so we only abort when a mob is actually
    close enough to be a real threat ("beside" the player), not just anywhere
    on the map.
    """
    try:
        if not STOP_HOME_IF_TARGET:
            return False
        _, snapshot = _get_map_snapshot()
        if not snapshot:
            return False

        px, py = _live_xy() or (None, None)
        if px is None or py is None:
            return False

        now = time.monotonic()
        for item in snapshot:
            if item.get("type") != "npc":
                continue
            uid = item.get("unique_id")
            if uid not in MOB_ID_FILTERS:
                continue
            addr_hex = item.get("address_x")
            if addr_hex and _recently_killed_within(addr_hex, now, KILL_QUARANTINE_SEC):
                continue
            
            ox = item.get("X")
            oy = item.get("Y")
            if ox is None or oy is None:
                continue
            
            if max(abs(ox - px), abs(oy - py)) <= radius:
                return True
        
        return False
    except Exception as e:
        _warn_throttled("nearby_target:error", f"[THREAT] nearby target scan error: {e}", interval_s=3.0)
        return False

def is_attacking() -> bool:
    return bool(RUNTIME_STATE.attack_active)


def _recent_removal_elapsed_s(ts: Any) -> float:
    """Elapsed seconds for RECENT_REMOVALS timestamp (wall clock or monotonic)."""
    try:
        t = float(ts)
    except (TypeError, ValueError):
        return 1.0e9
    if t > 1_000_000_000.0:
        return time.time() - t
    return time.monotonic() - t


def _addr_int(addr: Optional[Any]) -> Optional[int]:
    """Parse any hex/dec NPC pointer string to int (handles 0x, 0X, case)."""
    if addr is None:
        return None
    try:
        return int(str(addr).strip(), 0)
    except (TypeError, ValueError):
        return None


def _removal_is_entity_identity_churn(reason: str) -> bool:
    """True when drop is due to UID/SUID slot change at same pointer, not a real despawn."""
    r = (reason or "").upper()
    return "SUID" in r or "PROTECT_SUID" in r


def _recently_killed_within(addr: Optional[str], now_m: float, window_s: float) -> bool:
    """True if this pointer matches any RECENTLY_KILLED entry within window_s (any hex string form)."""
    ai = _addr_int(addr)
    if ai is None:
        return False
    w = float(window_s)
    for k, ts in RECENTLY_KILLED.items():
        ki = _addr_int(k)
        if ki is not None and ki == ai and (now_m - float(ts)) < w:
            return True
    return False


def _map_kill_hides_npc(addr: Optional[str], now_m: float) -> bool:
    return _recently_killed_within(addr, now_m, MAP_NPC_HIDE_AFTER_KILL_S)


def _map_removal_hides_npc(addr: Optional[str]) -> bool:
    ai = _addr_int(addr)
    if ai is None:
        return False
    for k, rr in RECENT_REMOVALS.items():
        ki = _addr_int(k)
        if ki is None or ki != ai:
            continue
        try:
            _r_reason, rr_ts = rr
        except (TypeError, ValueError):
            continue
        if rr_ts is not None and _recent_removal_elapsed_s(rr_ts) < float(MAP_NPC_HIDE_AFTER_REMOVAL_S):
            return True
    return False


def _map_engagement_strict_nav() -> bool:
    """Strict map sanity checks only while actively holding CTRL attack (not merely target lock)."""
    try:
        if not bot_running:
            return False
        if is_attacking():
            return True
    except Exception:
        pass
    return False


def _npc_hidden_as_map_phantom(
    n: Dict[str, Any],
    now_m: float,
    *,
    strict_walkable: Optional[Set[Tuple[int, int]]] = None,
) -> bool:
    """
    True if this NPC should not be shown or engaged: same rules as the map phantom filter.
    strict_walkable: when set (strict nav), require a pointer and tile on walkable.
    """
    try:
        addr = n.get("address_x")
        ox = n.get("X")
        oy = n.get("Y")
        if ox is None or oy is None:
            return True
        xi, yi = int(ox), int(oy)
        if _coords_oob(xi, yi):
            return True
        if addr:
            if _map_kill_hides_npc(addr, now_m):
                return True
            if _map_removal_hides_npc(addr):
                return True
        if strict_walkable is not None:
            if not addr:
                return True
            if (xi, yi) not in strict_walkable:
                return True
        return False
    except Exception:
        return True


def _centaur_arm_xp_gate() -> None:
    """After a centaur kill, block new target until EXP increases or timeout."""
    global CENTAUR_XP_GATE_ACTIVE, CENTAUR_XP_GATE_BASELINE, CENTAUR_XP_GATE_DEADLINE_MONO
    if _normalize_combat_strategy(CONFIG_STATE.combat_strategy) != COMBAT_STRATEGY_CENTAUR:
        return
    try:
        xe = read_stat("exp")
    except Exception:
        xe = None
    CENTAUR_XP_GATE_BASELINE = int(xe) if xe is not None else None
    CENTAUR_XP_GATE_ACTIVE = True
    CENTAUR_XP_GATE_DEADLINE_MONO = time.monotonic() + float(CENTAUR_XP_GATE_TIMEOUT_S)
    _log_info("[STRATEGY][centaur] Waiting for XP before engaging another target")


def _centaur_xp_gate_blocks_engagement() -> bool:
    """True while centaur mode should not pick a new NPC (post-kill XP wait)."""
    global CENTAUR_XP_GATE_ACTIVE, CENTAUR_XP_GATE_BASELINE, CENTAUR_XP_GATE_DEADLINE_MONO
    if not CENTAUR_XP_GATE_ACTIVE:
        return False
    if _normalize_combat_strategy(CONFIG_STATE.combat_strategy) != COMBAT_STRATEGY_CENTAUR:
        CENTAUR_XP_GATE_ACTIVE = False
        CENTAUR_XP_GATE_BASELINE = None
        return False
    now_m = time.monotonic()
    if now_m >= float(CENTAUR_XP_GATE_DEADLINE_MONO):
        CENTAUR_XP_GATE_ACTIVE = False
        CENTAUR_XP_GATE_BASELINE = None
        _log_info("[STRATEGY][centaur] XP gate lifted (timeout)")
        return False
    try:
        xe = read_stat("exp")
    except Exception:
        xe = None
    if (
        xe is not None
        and CENTAUR_XP_GATE_BASELINE is not None
        and int(xe) > int(CENTAUR_XP_GATE_BASELINE)
    ):
        CENTAUR_XP_GATE_ACTIVE = False
        CENTAUR_XP_GATE_BASELINE = None
        _log_info("[STRATEGY][centaur] XP gained — next target allowed")
        return False
    return True


def _filter_npcs_for_map_display(npcs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Drop phantom NPCs from map rendering: recently killed / removed pointer only.
    Optional walkable filter only while is_attacking() to avoid hiding pathing mobs.
    """
    now_m = time.monotonic()

    strict = _map_engagement_strict_nav()
    walkable: Optional[Set[Tuple[int, int]]] = None
    if strict:
        try:
            walkable = get_active_walkable_tiles()
        except Exception:
            walkable = None

    sw = walkable if strict else None
    return [n for n in npcs if not _npc_hidden_as_map_phantom(n, now_m, strict_walkable=sw)]


def recently_attacking(addr: Optional[str], window: float = ATTACK_RECENCY_S) -> bool:
    return (addr is not None
            and addr == RUNTIME_STATE.last_attack_addr
            and (time.time() - RUNTIME_STATE.last_attack_time) < window)

def read_stat(name):
    """
    Reads a single stat using STAT_OFFSETS and the global stat_base.
    Special handling for current_hp/current_mana which come from Frida hooks.
    """
    global stat_base, CURRENT_HP, CURRENT_MANA
    if stat_base is None and name not in ('current_hp', 'current_mana', 'session_kills'):
        return None
    
    if name == 'current_hp':
        try:
            return CURRENT_HP  # Atomic read, no lock needed
        except Exception:
            return None
    
    if name == 'current_mana':
        try:
            return CURRENT_MANA  # Atomic read, no lock needed
        except Exception:
            return None

    if name == 'session_kills':
        try:
            return read_session_kills()
        except Exception:
            return 0
    
    addr = stat_base + STAT_OFFSETS[name]
    try:
        return pm.read_int(addr)
    except Exception:
        return None

def read_all_stats():
    """
    Reads all stats into a dictionary.
    """
    stats = {}
    for k in STAT_OFFSETS:
        stats[k] = read_stat(k)
    stats['current_hp'] = read_current_hp()
    stats['current_mana'] = read_current_mana()
    stats['session_kills'] = read_session_kills()
    return stats

def _normalize_direction(raw_dir: Any) -> int:
    """Normalize client-facing byte to 0..3 (Down, Left, Up, Right)."""
    try:
        return int(raw_dir) & 0x03
    except Exception:
        return 0

def _read_facing_live() -> Optional[int]:
    """Return current facing 0..3 from directional_address, or None if unavailable."""
    try:
        if directional_address and pm:
            return _normalize_direction(pm.read_uchar(directional_address))
    except Exception:
        pass
    return None


def _tile_in_front_for_facing(px: int, py: int, facing: int) -> Tuple[int, int]:
    """Tile one step in front of (px, py) for facing 0=down, 1=left, 2=up, 3=right (matches _desired_facing)."""
    f = int(facing) % 4
    if f == 0:
        return (int(px), int(py) + 1)
    if f == 1:
        return (int(px) - 1, int(py))
    if f == 2:
        return (int(px), int(py) - 1)
    return (int(px) + 1, int(py))


def tap_key(key_name: str, times: int = 1, gap: float = 0.08):
    """Best-effort key tap that works with your existing press/release or keyboard lib."""
    import time
    for _ in range(times):
        try:
            press_key(key_name, presses=1, delay=0.03, interval=0.0)
        except Exception as e:
            _warn_throttled(f"tap_key:{key_name}", f"[WARN] tap_key({key_name}) failed: {e}", interval_s=2.0)
        time.sleep(gap)

def tap_key_async(key_name: str, times: int = 1, gap: float = 0.08):
    """Non-blocking key tap - executes in background thread without delay."""
    def _async_tap():
        try:
            tap_key(key_name, times=times, gap=gap)
        except Exception as e:
            _warn_throttled(f"tap_key_async:{key_name}", f"[WARN] Async tap_key({key_name}) failed: {e}", interval_s=2.0)
    
    thread = threading.Thread(target=_async_tap, daemon=True)
    thread.start()


def _maybe_client_refresh_f12(reason: str = "") -> None:
    """Throttled F12 x2 to resync client state (invisible/stuck targets after repath or dash)."""
    global _last_client_refresh_f12_mono
    mo = time.monotonic()
    if mo - float(_last_client_refresh_f12_mono) < float(CLIENT_REFRESH_F12_COOLDOWN_S):
        return
    _last_client_refresh_f12_mono = mo
    try:
        tap_key_async("f12", times=2, gap=0.12)
    except Exception:
        pass
    suffix = f" — {reason}" if reason else ""
    _log_debug(f"[COMBAT] Client refresh (F12 x2){suffix}")


def _do_loot_async(game_win, pts, facing, burst=None, gap=None, hold_seconds=None, tag="KILL"):
    """Execute loot clicking asynchronously without blocking combat."""
    def _async_loot():
        try:
            if burst is not None and gap is not None:
                _do_fast_click_burst(game_win, pts, facing, burst, gap, tag=tag)
            elif hold_seconds is not None:
                _do_directional_loot(game_win, pts, facing, hold_seconds=hold_seconds, tag=tag)
            else:
                _do_clicks(game_win, pts, tag=tag)
        except Exception as e:
            _warn_throttled("loot_async:fail", f"[WARN] Async loot failed: {e}", interval_s=2.0)
    
    thread = threading.Thread(target=_async_loot, daemon=True)
    thread.start()

def _get_xy_safe():
    """Try to read player coords if your script exposes it; otherwise return (None, None)."""
    fn = get_player_coords
    if callable(fn):
        try:
            return fn(pm)
        except Exception:
            pass
    try:
        if x_address is None or y_address is None:
            return (None, None)
        return (_pm_read_u16(pm, x_address), _pm_read_u16(pm, y_address))
    except Exception:
        return (None, None)

def _distance_tiles(a, b):
    if a[0] is None or b[0] is None:
        return None
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    return (dx*dx + dy*dy) ** 0.5

def _nearby_threat_safe() -> bool:
    """Best-effort nearby-threat check that never raises."""
    try:
        return bool(_has_nearby_target())
    except Exception:
        return False

def _start_home_routine_if_idle(*, delay_s: float = 0.0) -> bool:
    """
    Start home routine once if not already running.
    Returns True when a new thread was started.
    """
    if home_routine_running.is_set():
        return False
    threading.Thread(target=_home_routine, daemon=True).start()
    if delay_s > 0:
        time.sleep(delay_s)
    return True

def _go_to_home_blocking():
    """Walk to HOME_POS using the live navigator; abort early if targets appear
    (unless we're in strict HP-home mode)."""
    global HP_HOME_ABORT_LOCK
    if not isinstance(HOME_POS, tuple) or len(HOME_POS) != 2:
        return "SKIP"

    hp_home = bool(HP_HOME_ACTIVE)

    if (not hp_home) and _nearby_threat_safe():
        return "ABORT"

    hx, hy = int(HOME_POS[0]), int(HOME_POS[1])

    class _HomeTarget:
        def get_xy(self):
            return (hx, hy)
        def is_valid(self):
            return True
        def on_arrival(self):
            return True

    try:
        arrived = go_to_target(
            _HomeTarget(),
            tag="HOME",
            near_thresh=0.0,
            exact_goal=True,
            ignore_player_blockers=True,
            push_through_blockers=True,
            timeout_s=HOME_TRAVEL_TIMEOUT,
        )
    except Exception as e:
        return "TIMEOUT"

    if arrived:
        _log_info(f"[HOME] Arrived home: {HOME_POS}")
        return "ARRIVED"

    if not hp_home and _nearby_threat_safe():
        HP_HOME_ABORT_LOCK = True
        return "ABORT"

    return "TIMEOUT"

def _home_routine():
    global HP_HOME_ACTIVE, KILLS_SINCE_HOME, HP_HOME_ABORT_LOCK, HP_HOME_LAST_ABORT
    if home_routine_running.is_set():
        return
    home_routine_running.set()
    _log_info("[HOME] Home run started.")

    hp_home_strict  = bool(HP_HOME_ACTIVE)
    hp_home_feature = bool(HP_HOME_ENABLED)

    def _should_abort_for_nearby() -> bool:
        return (not hp_home_strict) and _nearby_threat_safe()

    def _hp_safety_check(last_hp):
        try:
            cur_hp = read_current_hp()
        except Exception:
            cur_hp = None

        if cur_hp is None:
            return last_hp, False

        target_near = _nearby_threat_safe()

        if last_hp is not None and cur_hp < last_hp and target_near:
            try:
                tap_key_async('f8', times=1) 
                tap_key('f11', times=1)   # stand up if we were sitting
            except Exception:
                pass

            try:
                import time
                HP_HOME_LAST_ABORT = time.time()
            except Exception:
                pass

            return cur_hp, True
        
        return cur_hp, False

    def _wait_for_hp_increase(prev_hp, max_hp, timeout_s: float = 1.0):
        """Wait briefly for an F5 buff to increase HP in live reading (HP-home routine)."""
        deadline = time.monotonic() + max(0.1, float(timeout_s))
        latest_hp = prev_hp

        while time.monotonic() < deadline:
            try:
                cur_hp = read_current_hp()
            except Exception:
                cur_hp = None

            if cur_hp is not None:
                latest_hp = cur_hp
                if max_hp is not None and max_hp > 0 and cur_hp >= max_hp:
                    return cur_hp, True, True
                if prev_hp is not None and cur_hp > prev_hp:
                    return cur_hp, True, False

            time.sleep(0.05)

        return latest_hp, False, False
    
    def _wait_for_clicks(label: str, timeout_s: float = 6.0):
        try:
            start = time.time()
            while clicks_in_progress.is_set():
                if timeout_s and (time.time() - start) > timeout_s:
                    break
                time.sleep(0.01)
        except NameError:
            pass

    def _finish():
        global HP_HOME_ACTIVE
        try:
            _resume_movement()
        except Exception:
            pass
        try:
            HP_HOME_ACTIVE = False
        except Exception:
            pass
        home_routine_running.clear()

    try:
        _wait_for_clicks("pre-travel")
        try:
            _pause_movement(tag="HOME")
        except Exception:
            pass
        try:
            release_key('ctrl')
        except Exception:
            pass

        if _should_abort_for_nearby():
            return

        travel_status = None
        try:
            travel_status = _go_to_home_blocking()
        except Exception as e:
            travel_status = "TIMEOUT"

        if travel_status in ("ABORT",) and not hp_home_strict:
            return
        if travel_status in ("SKIP", "TIMEOUT"):
            if _should_abort_for_nearby():
                return

        _wait_for_clicks("pre-buff")

        if _should_abort_for_nearby():
            HP_HOME_ABORT_LOCK = True
            return

        try:
            _pause_movement(tag="HOME")          # movement_allowed.clear + _all_stop + tiny sleep
        except Exception:
            for k in ('up', 'down', 'left', 'right'):
                try:
                    release_key(k)
                except Exception:
                    pass
            time.sleep(0.1)

        try:
            tap_key_async('f7', times=1)  # async - don't block
            tap_key('f11', times=1)  # proceed immediately
            block_clicks_for(3.0)
        except Exception as e:
            pass

        f5_total = int(F5_TAP_COUNT)
        f5_gap = 0.15
        f5_confirm_timeout = 0.55
        f5_successes = 0
        f5_attempts = 0
        f5_attempt_limit = max(f5_total * 3, f5_total + 4)
        try:
            max_hp_for_f5 = read_stat('max_hp')
        except Exception:
            max_hp_for_f5 = None
        try:
            last_hp_for_f5 = read_current_hp()
        except Exception:
            last_hp_for_f5 = None

        while f5_successes < f5_total and f5_attempts < f5_attempt_limit:
            if _nearby_threat_safe():
                try:
                    tap_key_async('f8', times=1, gap=0.05)  # async - don't block
                    tap_key('f11', times=1, gap=0.05)  # stand up if sitting
                except Exception:
                    pass
                return  # leave _home_routine(); finally block will clean up

            try:
                cur_hp_now = read_current_hp()
            except Exception:
                cur_hp_now = None

            if (
                cur_hp_now is not None
                and max_hp_for_f5 is not None
                and max_hp_for_f5 > 0
                and cur_hp_now >= max_hp_for_f5
            ):
                break

            prev_hp = cur_hp_now if cur_hp_now is not None else last_hp_for_f5

            try:
                tap_key('f5', times=1, gap=0.0)
            except Exception:
                pass

            f5_attempts += 1

            if prev_hp is None:
                time.sleep(f5_gap)
                try:
                    last_hp_for_f5 = read_current_hp()
                except Exception:
                    last_hp_for_f5 = None
                f5_successes += 1
                continue

            new_hp, healed, hit_max = _wait_for_hp_increase(prev_hp, max_hp_for_f5, timeout_s=f5_confirm_timeout)
            last_hp_for_f5 = new_hp

            if healed:
                f5_successes += 1
                if hit_max:
                    break
                time.sleep(0.05)
            else:
                time.sleep(f5_gap)

        if f5_successes < f5_total:
            _log_warn(f"[HOME] F5 heal confirmations: {f5_successes}/{f5_total} after {f5_attempts} attempts")

        if not hp_home_strict:
            try:
                sit_secs = int(SIT_TIMER_SECONDS)
            except NameError:
                sit_secs = 10

            _log_info(f"[HOME] Waiting up to {sit_secs}s (interruptible).")

            try:
                if BOSS_AGGRO_TOGGLE:
                    for i in range(sit_secs):
                        if _nearby_threat_safe():
                            HP_HOME_ABORT_LOCK = True
                            tap_key('f11', times=1)
                            return

                        time.sleep(1)
            except NameError:
                pass

        else:
            pass

        try:
            if hp_home_feature and hp_home_strict:
                max_hp = read_stat('max_hp')
                if max_hp and max_hp > 0:
                    high_thresh = float(HP_HOME_HIGH_PCT)

                    last_hp = read_current_hp()

                    while True:
                        try:
                            last_hp, abort = _hp_safety_check(last_hp)
                        except Exception as e:
                            break

                        if abort:
                            return

                        cur_hp = last_hp
                        if cur_hp is None:
                            break

                        hp_pct = (cur_hp / max_hp) * 100.0
                        if hp_pct >= high_thresh:
                            break

                        time.sleep(0.5)
        except Exception as e:
            pass

        try:
            tap_key('f11', times=1, gap=0.05)
        except Exception:
            pass
        
        try:
            KILLS_SINCE_HOME = 0
        except Exception:
            pass

    finally:
        _finish()

def _in_immunity(addr_hex: str) -> bool:
    """True if addr_hex is inside the 'first N seconds after attach' window."""
    try:
        import time as _t
        if not addr_hex:
            return False
        deadline = _target_immunity_until.get(addr_hex, 0.0)
        return _t.monotonic() < deadline
    except Exception:
        return False

def _fire_kill_once(addr_hex: str, reason: str) -> bool:
    """
    Run kill actions only if addr_hex matches current_target_npc (pointer-int), and at most once per debounce/quarantine window.
    """
    import time
    global current_target_npc

    ai = _addr_int(addr_hex)
    cti = _addr_int(current_target_npc)
    if ai is None or cti is None or ai != cti:
        return False
    kill_key = hex(ai)

    try:
        if home_routine_running.is_set() or clicks_in_progress.is_set():
            return False
    except Exception:
        pass

    now = time.monotonic()

    if _recently_killed_within(addr_hex, now, KILL_QUARANTINE_SEC):
        return False

    prev = _last_kill_ts.get(kill_key, 0.0)
    if (now - prev) < KILL_DEBOUNCE_SEC:
        return False

    with _kill_lock:
        prev = _last_kill_ts.get(kill_key, 0.0)
        if (now - prev) < KILL_DEBOUNCE_SEC:
            return False

        _last_kill_ts[kill_key] = now
        RECENTLY_KILLED[addr_hex] = now

        _on_kill(addr_hex, reason=reason)
        if _normalize_combat_strategy(CONFIG_STATE.combat_strategy) == COMBAT_STRATEGY_CENTAUR:
            _centaur_arm_xp_gate()
        return True

def on_message_exp(message, data):
    global stat_base
    if message['type'] == 'send':
        payload = message['payload']
        base_str = payload.get('exp_address')
        if base_str:
            try:
                stat_base = int(base_str, 16)
                start_weight_lock()
            except Exception as e:
                _log_warn(f"[frida] Failed to parse stat base: {e}")

def _on_message_scalar(message, payload_key: str, err_tag: str) -> Optional[int]:
    """Shared Frida callback helper for scalar payload updates like HP/MANA."""
    if message['type'] == 'send':
        payload = message.get('payload', {})
        if payload_key in payload:
            try:
                return int(payload[payload_key])
            except Exception:
                return None
    elif message['type'] == 'error':
        _log_info(f"[frida][{err_tag}] {message.get('stack')}")
    return None

def on_message_hp(message, data):
    """Handle HP updates from Frida hook."""
    global CURRENT_HP
    value = _on_message_scalar(message, payload_key='hp', err_tag='hp')
    if value is not None:
        CURRENT_HP = value

def on_message_mana(message, data):
    """Handle mana updates from Frida hook."""
    global CURRENT_MANA
    value = _on_message_scalar(message, payload_key='mana', err_tag='mana')
    if value is not None:
        CURRENT_MANA = value

def on_message_total_kills(message, data):
    """Lock one dynamic counter address from the hook, then monitor it directly."""
    global KILL_COUNTER_MONITOR_ADDR, KILL_COUNTER_MONITOR_PTR, KILL_COUNTER_LAST_VALUE
    if message.get('type') == 'send':
        payload = message.get('payload', {})
        addr = payload.get('kills_addr')
        if not addr:
            return

        addr_str = str(addr)
        try:
            cand_ptr = int(addr_str, 16)
        except Exception:
            return
        if cand_ptr <= 0x10000:
            return

        if KILL_COUNTER_MONITOR_PTR is None:
            KILL_COUNTER_MONITOR_ADDR = addr_str
            KILL_COUNTER_MONITOR_PTR = int(cand_ptr)
            _log_info(f"[KILLS] Monitoring dynamic counter @ {KILL_COUNTER_MONITOR_ADDR}")
            try:
                if pm is not None:
                    KILL_COUNTER_LAST_VALUE = int(pm.read_int(int(KILL_COUNTER_MONITOR_PTR)))
            except Exception:
                KILL_COUNTER_LAST_VALUE = None
    elif message.get('type') == 'error':
        return

    if KILL_COUNTER_MONITOR_PTR is None or pm is None:
        return
    try:
        cur_val = int(pm.read_int(int(KILL_COUNTER_MONITOR_PTR)))
    except Exception:
        return
    if cur_val < 0:
        return

    prev_val = KILL_COUNTER_LAST_VALUE
    KILL_COUNTER_LAST_VALUE = cur_val
    if prev_val is None:
        return
    if cur_val > int(prev_val) and current_target_npc:
        if is_attacking() or recently_attacking(current_target_npc, window=2.0):
            _fire_kill_once(current_target_npc, reason="KILLS-COUNTER")

def _on_kill(addr_hex: str, reason: str):
    global current_target_npc, KILLS_SINCE_HOME, vanish_timer  # must be declared at the very top

    def _ts():
        import time
        return time.strftime("%H:%M:%S")

    try:
        _kill_msg = f"[KILLS][{_ts()}] KILLED: {addr_hex if addr_hex else '0x0'} | {reason}"
        _log_info(_format_console_text(_kill_msg, color="red"))
        _append_recent_chat("Kills", _kill_msg, color="red")

        try:
            import time as _t
            if addr_hex:
                RECENTLY_KILLED[addr_hex] = _t.monotonic()
        except Exception:
            pass

        try:
            clicking_disabled = not CLICKING_ENABLED
            run_home = bool(RUN_HOME_AFTER_KILL)
            fast_click_enabled = bool(FAST_CLICK)
        except Exception:
            clicking_disabled, run_home, fast_click_enabled = False, False, False

        if clicking_disabled and (not fast_click_enabled) and (not run_home):
            try:
                try:
                    release_key('ctrl')
                except Exception:
                    pass
                try:
                    _set_attack_state(False)
                except Exception:
                    pass

                if manager and addr_hex:
                    manager.remove_address(addr_hex)
            except Exception:
                pass

            try:
                _prune_map_data_npcs_by_addresses([addr_hex] if addr_hex else [])
            except Exception:
                pass

            try:
                if addr_hex:
                    vanish_timer.pop(addr_hex, None)
                current_target_npc = None
            except Exception:
                pass

            _log_info(f"[KILL] Training Mode - home disabled, immediate resume (addr={addr_hex})")
            return

        try:
            _pause_movement(settle_delay=0.01, tag="KILL")  # minimal pause since loot is async
        except Exception:
            pass
        try:
            release_key('ctrl')
        except Exception:
            pass
        try:
            _set_attack_state(False)
        except Exception:
            pass

        game_win = None

        facing = 0
        try:
            facing = int(player_data_manager.get_data().get("direction", 0))
        except Exception:
            pass

        pts = list(resurrect_points)

        try:
            if FAST_CLICK and (not CLICKING_ENABLED):
                _do_loot_async(
                    game_win,
                    pts,
                    facing,
                    burst=int(FAST_CLICK_BURST_COUNT),
                    gap=float(FAST_CLICK_GAP_S),
                    tag="KILL"
                )
            elif DIRECTIONAL_LOOT:
                _do_loot_async(game_win, pts, facing, hold_seconds=LOOT_HOLD_SECONDS, tag="KILL")
            else:
                _do_loot_async(game_win, pts, facing, tag="KILL")
        except Exception:
            pass

        try:
            run_home_toggle = bool(RUN_HOME_AFTER_KILL)

            KILLS_SINCE_HOME = int(KILLS_SINCE_HOME) + 1

            should_home_now = (
                run_home_toggle
                and int(KILLS_SINCE_HOME) >= int(HOME_AFTER_KILLS_N)
            )

            if should_home_now:
                _log_info(f"[KILLS] Threshold reached: {KILLS_SINCE_HOME} / {HOME_AFTER_KILLS_N} -> going Home")
                _start_home_routine_if_idle()
            else:
                _resume_movement()
        except Exception:
            pass

        try:
            if manager and addr_hex:
                manager.remove_address(addr_hex)
        except Exception:
            pass

        try:
            _prune_map_data_npcs_by_addresses([addr_hex] if addr_hex else [])
        except Exception:
            pass

        try:
            if addr_hex:
                vanish_timer.pop(addr_hex, None)
            current_target_npc = None
        except Exception:
            pass
    finally:
        _heal_x_signal_post_kill()


def _face_in_game_best_effort(facing: int):
    """
    Turn via a very short hold_key burst (may step one tile on some clients).

    Bow Lotus combat must use `_face_lotus_tap_in_place` instead — do not call this for Lotus repositioning.
    """
    try:
        want = int(facing) % 4

        cur = _read_facing_live()
        if cur is not None and (cur % 4) == want:
            return

        dir_key = {0:'down', 1:'left', 2:'up', 3:'right'}[want]

        for k in ('up','down','left','right'):
            try:
                release_key(k)
            except Exception:
                pass

        hold_key(dir_key)
        time.sleep(0.003)
        release_key(dir_key)
    except Exception:
        pass


def _face_lotus_tap_in_place(
    ply_x: int,
    ply_y: int,
    toward_x: int,
    toward_y: int,
    *,
    max_taps: int = 3,
) -> bool:
    """
    Bow Lotus: face toward a tile using micro arrow taps (no hold_key).

    Returns False if the character left (ply_x, ply_y) after any tap — EO often treats arrows as a step;
    callers must not begin CTRL attack that tick (prevents throw-then-shoot).
    """
    ax, ay = int(ply_x), int(ply_y)
    anchor = (ax, ay)

    def _tile_still_anchored() -> bool:
        xy = _live_xy()
        if xy is None:
            return True
        return (int(xy[0]), int(xy[1])) == anchor

    want = _desired_facing(ax, ay, int(toward_x), int(toward_y))
    if want is None:
        return True
    want = int(want) % 4
    cur = _read_facing_live()
    if cur is not None and (cur % 4) == want:
        return True
    dir_key = {0: "down", 1: "left", 2: "up", 3: "right"}[want]
    for k in ("up", "down", "left", "right"):
        try:
            release_key(k)
        except Exception:
            pass
    taps = max(1, int(max_taps))
    for _ in range(taps):
        if not _tile_still_anchored():
            for k in ("up", "down", "left", "right"):
                try:
                    release_key(k)
                except Exception:
                    pass
            return False
        if not _require_background_input(f"lotus_face:{dir_key}"):
            break
        try:
            pydirectinput.keyDown(dir_key)
            time.sleep(0.008)
        except Exception:
            try:
                pydirectinput.keyDown(dir_key)
                time.sleep(0.008)
                pydirectinput.keyUp(dir_key)
            except Exception:
                pass
        else:
            try:
                pydirectinput.keyUp(dir_key)
            except Exception:
                try:
                    release_key(dir_key)
                except Exception:
                    pass
        time.sleep(0.03)
        if not _tile_still_anchored():
            for k in ("up", "down", "left", "right"):
                try:
                    release_key(k)
                except Exception:
                    pass
            return False
        cur2 = _read_facing_live()
        if cur2 is not None and (cur2 % 4) == want:
            break
    for k in ("up", "down", "left", "right"):
        try:
            release_key(k)
        except Exception:
            pass
    return True


def _resolve_walkable_path(preferred: Optional[str]) -> Optional[Path]:
    """
    Resolve walkable JSON from the bot's own directory.
    Relative paths are interpreted relative to APP_BASE_DIR.
    """
    candidates: List[Path] = []
    app_dir = APP_BASE_DIR.resolve()

    def expand(p: Union[str, Path]) -> Path:
        raw = Path(os.path.expandvars(os.path.expanduser(str(p))))
        if raw.is_absolute():
            return raw.resolve()
        return (app_dir / raw).resolve()

    def in_app_dir(p: Path) -> bool:
        try:
            resolved = p.resolve()
            return resolved == app_dir or (app_dir in resolved.parents)
        except Exception:
            return False

    if preferred:
        p = expand(preferred)
        candidate = (p / "walkable.json") if p.is_dir() else p
        if in_app_dir(candidate):
            candidates.append(candidate)

    env = os.getenv("WALKABLE_JSON")
    if env:
        q = expand(env)
        candidate = q if not q.is_dir() else q / "walkable.json"
        if in_app_dir(candidate):
            candidates.append(candidate)

    candidates.append(app_dir / "walkable.json")
    candidates.append(app_dir / "walkable.json.json")
    candidates.append(app_dir / "walkable")

    for c in candidates:
        try:
            if c.is_file():
                return c
        except Exception:
            pass

    return None


def load_walkable_json() -> Tuple[Dict[str, Any], Path]:
    """Load walkable JSON including harvest_nodes (same file as pathfinder)."""
    p = _resolve_walkable_path(WALKABLE_ARG)
    if not p:
        raise FileNotFoundError("walkable.json not found (resolve walkable path first)")
    with p.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if "harvest_nodes" not in data or not isinstance(data["harvest_nodes"], list):
        data["harvest_nodes"] = []
    return data, p


def save_walkable_json(data: Dict[str, Any], path_obj: Path) -> None:
    with path_obj.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    _log_info(f"[HARVEST] Saved walkable to {path_obj}")


def initialize_pymem():
    global pm
    if pm is not None:
        return

    pid = TARGET_PID
    if pid:
        try:
            pm = pymem.Pymem(process_id=int(pid))
        except TypeError:
            pm = pymem.Pymem(int(pid))
        _log_info(f"[BOOT] Pymem attached to PID {pid}")
    else:
        pm = pymem.Pymem("Endless.exe")
        _log_info("[BOOT] Pymem attached by name Endless.exe")

def resolve_all_aobs(timeout=5.0):
    """
    Universal Frida-based AOB resolver.
    Resolves WALK, NPC, SPEECH, DIRECTIONAL, EXP, HP, MANA, OTHER_PLAYERS, MAP_ID, KILL_COUNTER.
    Stores all as integer RVA offsets.
    Pattern lists come from built-ins plus config/aob_overrides.json (see example file).
    """

    import frida, time

    global walkAddress, npcAddress, speechAddress
    global directionalAddress, expAddress, hpAddress, manaAddress
    global otherPlayersAddress, mapIdAddress, killCounterAddress
    global _LAST_AOB_MISSING

    walkAddress = None
    npcAddress = None
    speechAddress = None
    directionalAddress = None
    expAddress = None
    hpAddress = None
    manaAddress = None
    otherPlayersAddress = None
    mapIdAddress = None
    killCounterAddress = None
    _LAST_AOB_MISSING = []

    _log_info("[AOB] Scanning Endless.exe (ia32, ptr=4)")

    wp = json.dumps(WALK_AOB_PATTERNS)
    np = json.dumps(NPC_AOB_PATTERNS)
    sp = json.dumps(SPEECH_AOB_PATTERNS)
    dp = json.dumps(DIRECTIONAL_AOB_PATTERNS)
    ep = json.dumps(EXP_AOB_PATTERNS)
    hpj = json.dumps(HP_AOB_PATTERNS)
    mp = json.dumps(MANA_AOB_PATTERNS)
    op = json.dumps(OTHER_PLAYERS_AOB_PATTERNS)
    mip = json.dumps(MAP_ID_AOB_PATTERNS)
    kp = json.dumps(KILL_COUNTER_AOB_PATTERNS)

    session = frida_attach_target()

    FRIDA_JS = f"""
    'use strict';

    const moduleName = "Endless.exe";
    const module = Process.getModuleByName(moduleName);
    const base = module.base;
    const size = module.size;

    const walkPatterns         = {wp};
    const npcPatterns          = {np};
    const speechPatterns       = {sp};
    const directionalPatterns  = {dp};
    const expPatterns          = {ep};
    const hpPatterns           = {hpj};
    const manaPatterns         = {mp};
    const otherPlayersPatterns = {op};
    const mapIdPatterns        = {mip};
    const killCounterPatterns  = {kp};

    function scan(pattern, firstOnly) {{
        return new Promise(resolve => {{
            let found = null;
            Memory.scan(base, size, pattern, {{
                onMatch(address) {{
                    if (firstOnly) {{
                        if (found === null || address.compare(found) < 0) {{
                            found = address;
                        }}
                    }} else {{
                        found = address;
                    }}
                }},
                onComplete() {{
                    resolve(found);
                }}
            }});
        }});
    }}

    async function scanFirst(patterns, firstOnly) {{
        for (let i = 0; i < patterns.length; i++) {{
            const hit = await scan(patterns[i], firstOnly);
            if (hit) return hit;
        }}
        return null;
    }}

    async function main() {{
        const walkHit         = await scanFirst(walkPatterns, false);
        const npcHit          = await scanFirst(npcPatterns, false);
        const speechHit       = await scanFirst(speechPatterns, true);
        const directionalHit  = await scanFirst(directionalPatterns, false);
        const expHit          = await scanFirst(expPatterns, false);
        const hpHit           = await scanFirst(hpPatterns, false);
        const manaHit         = await scanFirst(manaPatterns, false);
        const otherPlayersHit = await scanFirst(otherPlayersPatterns, false);
        const mapIdHit        = await scanFirst(mapIdPatterns, true);
        const killCounterHit  = await scanFirst(killCounterPatterns, true);

        send({{
            type: "aob_results",
            base: base.toString(),
            walk: walkHit ? walkHit.toString() : null,
            npc: npcHit ? npcHit.toString() : null,
            speech: speechHit ? speechHit.toString() : null,
            directional: directionalHit ? directionalHit.toString() : null,
            exp: expHit ? expHit.toString() : null,
            hp: hpHit ? hpHit.toString() : null,
            mana: manaHit ? manaHit.toString() : null,
            other_players: otherPlayersHit ? otherPlayersHit.toString() : null,
            map_id: mapIdHit ? mapIdHit.toString() : null,
            kill_counter: killCounterHit ? killCounterHit.toString() : null
        }});
    }}

    main();
    """

    resolved = {"done": False}

    def on_aob_message(message, data):
        global walkAddress, npcAddress, speechAddress
        global directionalAddress, expAddress, hpAddress, manaAddress
        global otherPlayersAddress, mapIdAddress, killCounterAddress

        if message["type"] != "send":
            return

        payload = message["payload"]
        if payload.get("type") != "aob_results":
            return

        base = int(payload["base"], 16)

        if payload.get("walk"):
            walkAddress = (int(payload["walk"], 16) + WALK_HOOK_RVA_DELTA) - base

        if payload.get("npc"):
            npcAddress = int(payload["npc"], 16) - base

        if payload.get("speech"):
            speechAddress = int(payload["speech"], 16) - base

        if payload.get("directional"):
            directionalAddress = int(payload["directional"], 16) - base

        if payload.get("exp"):
            expAddress = (int(payload["exp"], 16) + EXP_HOOK_RVA_DELTA) - base

        if payload.get("hp"):
            hpAddress = int(payload["hp"], 16) - base

        if payload.get("mana"):
            manaAddress = int(payload["mana"], 16) - base

        if payload.get("other_players"):
            otherPlayersAddress = int(payload["other_players"], 16) - base
        if payload.get("map_id"):
            mapIdAddress = int(payload["map_id"], 16) - base
        if payload.get("kill_counter"):
            killCounterAddress = (int(payload["kill_counter"], 16) + KILL_COUNTER_HOOK_RVA_DELTA) - base

        resolved["done"] = True

    _load_frida_script(session, FRIDA_JS, on_aob_message, label="aob-resolver", keepalive=False)

    start = time.time()
    while not resolved["done"]:
        if time.time() - start > timeout:
            break
        time.sleep(0.05)

    session.detach()

    required_keys = (
        ("npc", npcAddress),
        ("speech", speechAddress),
        ("directional", directionalAddress),
        ("exp", expAddress),
        ("hp", hpAddress),
        ("other_players", otherPlayersAddress),
    )
    missing = [name for name, addr in required_keys if addr is None]
    if missing:
        _LAST_AOB_MISSING = missing
        miss = ", ".join(missing)
        _log_warn(f"[AOB ERROR] Resolution failed — no match for: {miss}")
        ovp = _nsbot_aob_overrides_path()
        _log_warn(
            f"[AOB] To fix missing hooks: find new byte patterns (Ghidra/x32dbg on Endless.exe, Frida "
            f"Memory.scan, or diff disasm vs v0.49), then prepend them in {ovp} "
            f"(copy from config/aob_overrides.example.json). Optional meta: walk_hook_rva_delta, "
            f"exp_hook_rva_delta, kill_counter_hook_rva_delta, player_exp_field_offset "
            f"(EXP dword offset from character base, default 40 / 0x28). Walk is optional when directional resolves."
        )
        return False

    if walkAddress is None:
        _log_warn(
            f"[AOB] WALK not resolved — using directional-based X/Y at boot (move once to lock). "
            f'Optional: add "walk" patterns to {_nsbot_aob_overrides_path()}.'
        )

    _log_info("[AOB] WALK          ->", (hex(walkAddress) if isinstance(walkAddress, int) else "(optional, none)"))
    _log_info("[AOB] NPC           ->", hex(npcAddress))
    _log_info("[AOB] SPEECH        ->", hex(speechAddress))
    _log_info("[AOB] DIRECTIONAL   ->", hex(directionalAddress))
    _log_info("[AOB] EXP           ->", hex(expAddress))
    _log_info("[AOB] HP            ->", hex(hpAddress))
    _log_info("[AOB] MANA          ->", (hex(manaAddress) if isinstance(manaAddress, int) else "N/A"))
    _log_info("[AOB] OTHER_PLAYERS ->", hex(otherPlayersAddress))
    if isinstance(mapIdAddress, int):
        _log_info("[AOB] MAP_ID        ->", hex(mapIdAddress))
    else:
        _log_warn("[AOB] MAP_ID signature not found; auto map-id loading unavailable.")
    if isinstance(killCounterAddress, int):
        _log_info("[AOB] KILL_COUNTER  ->", hex(killCounterAddress))
    else:
        _log_warn("[AOB] KILL_COUNTER signature not found; today's kill counter unavailable.")

    return True


def _run_aob_export_cli() -> None:
    """Attach to the game, resolve AOBs, print a JSON summary (diagnostics / pattern workflow)."""
    select_target_pid_preboot(splash=None)
    initialize_pymem()
    ok = resolve_all_aobs()
    summary = {
        "aob_resolution_ok": ok,
        "missing_required": list(_LAST_AOB_MISSING),
        "overrides_file": str(_nsbot_aob_overrides_path()),
        "rv_as_hex": {
            "walk": (hex(walkAddress) if isinstance(walkAddress, int) else None),
            "npc": (hex(npcAddress) if isinstance(npcAddress, int) else None),
            "speech": (hex(speechAddress) if isinstance(speechAddress, int) else None),
            "directional": (hex(directionalAddress) if isinstance(directionalAddress, int) else None),
            "exp": (hex(expAddress) if isinstance(expAddress, int) else None),
            "hp": (hex(hpAddress) if isinstance(hpAddress, int) else None),
            "mana": (hex(manaAddress) if isinstance(manaAddress, int) else None),
            "other_players": (hex(otherPlayersAddress) if isinstance(otherPlayersAddress, int) else None),
            "map_id": (hex(mapIdAddress) if isinstance(mapIdAddress, int) else None),
            "kill_counter": (hex(killCounterAddress) if isinstance(killCounterAddress, int) else None),
        },
        "meta": {
            "player_exp_field_offset": PLAYER_EXP_FIELD_OFFSET,
            "walk_hook_rva_delta": WALK_HOOK_RVA_DELTA,
            "exp_hook_rva_delta": EXP_HOOK_RVA_DELTA,
            "kill_counter_hook_rva_delta": KILL_COUNTER_HOOK_RVA_DELTA,
            "exp_hook_base_reg": EXP_HOOK_BASE_REG,
            "exp_hook_value_reg": EXP_HOOK_VALUE_REG,
            "hp_hook_value_reg": HP_HOOK_VALUE_REG,
            "mana_hook_value_reg": MANA_HOOK_VALUE_REG,
        },
    }
    print(json.dumps(summary, indent=2))


def press_key(key, presses=1, delay=0.1, interval=0.0):
    if not _require_background_input(f"press:{key}"):
        return False
    try:
        pydirectinput.press(key, presses=max(1, int(presses)), interval=max(0.0, float(interval)))
    except Exception as e:
        _warn_throttled("input:press_fail", f"[INPUT] press failed ({key}): {e}", interval_s=1.5)
        return False
    if delay > 0:
        time.sleep(delay)
    return True

def hold_key(key):
    if not _require_background_input(f"hold:{key}"):
        return False
    try:
        pydirectinput.keyDown(key)
        return True
    except Exception as e:
        _warn_throttled("input:hold_fail", f"[INPUT] hold failed ({key}): {e}", interval_s=1.5)
        return False

def release_key(key):
    if not _require_background_input(f"release:{key}"):
        return False
    try:
        pydirectinput.keyUp(key)
        return True
    except Exception as e:
        _warn_throttled("input:release_fail", f"[INPUT] release failed ({key}): {e}", interval_s=1.5)
        return False

def click_point(x, y, *, clicks=1, interval=0.0, button="left", delay=0.0):
    if not _require_background_input("click"):
        return False
    try:
        pydirectinput.click(
            x=int(x),
            y=int(y),
            clicks=max(1, int(clicks)),
            interval=max(0.0, float(interval)),
            button=str(button),
        )
    except TypeError:
        try:
            pydirectinput.click(x=int(x), y=int(y))
        except Exception as e:
            _warn_throttled("input:click_fail", f"[INPUT] click failed ({x},{y}): {e}", interval_s=1.5)
            return False
    except Exception as e:
        _warn_throttled("input:click_fail", f"[INPUT] click failed ({x},{y}): {e}", interval_s=1.5)
        return False
    if delay > 0:
        time.sleep(delay)
    return True

def click_client_point(x, y, *, clicks=1, interval=0.0, button="left", delay=0.0):
    """Background click using client-relative coordinates."""
    if not _require_background_input("click_client"):
        return False
    try:
        with _BG_INPUT_LOCK:
            backend = _BG_INPUT
        if backend is None or not getattr(backend, "attached", False):
            _warn_throttled("input:click_client_missing", "[INPUT] click_client backend missing.", interval_s=1.5)
            return False
        if hasattr(backend, "click_client"):
            backend.click_client(
                x=int(x),
                y=int(y),
                clicks=max(1, int(clicks)),
                interval=max(0.0, float(interval)),
                button=str(button),
            )
        else:
            # Safety fallback for older backend shape.
            xy = _client_to_screen_xy(int(x), int(y))
            if not xy:
                _warn_throttled("input:click_client_no_hwnd", "[INPUT] click_client fallback failed (no hwnd).", interval_s=1.5)
                return False
            sx, sy = xy
            return click_point(sx, sy, clicks=clicks, interval=interval, button=button, delay=delay)
    except Exception as e:
        _warn_throttled("input:click_client_fail", f"[INPUT] click_client failed ({x},{y}): {e}", interval_s=1.5)
        return False
    if delay > 0:
        time.sleep(delay)
    return True


def _healx_move_cursor_client(cx: int, cy: int) -> bool:
    """Position synthetic cursor on client (cx,cy) before Heal X target click."""
    if not _require_background_input("healx_move_client"):
        return False
    try:
        with _BG_INPUT_LOCK:
            backend = _BG_INPUT
        if backend is None or not getattr(backend, "attached", False):
            return False
        if hasattr(backend, "move_client"):
            backend.move_client(int(cx), int(cy))
            time.sleep(0.02)
            return True
    except Exception:
        return False
    return False


def on_message_xy(message, data):
    global x_address, y_address, player_base

    if message["type"] != "send":
        return

    payload = message["payload"]
    if payload.get("type") != "xy_found":
        return

    if player_base is not None:
        return

    x_address = int(payload["x"], 16)
    y_address = int(payload["y"], 16)

    player_base = x_address - 0x08

    _log_info(f"[XY LOCKED] Base: {hex(player_base)} | X: {hex(x_address)} | Y: {hex(y_address)}")

def start_frida_exp():
    global expAddress

    if not isinstance(expAddress, int):
        _log_warn("[EXP] Invalid RVA type:", type(expAddress))
        return

    session = frida_attach_target()

    _log_info("[EXP] Hook installed")

    exp_off = int(PLAYER_EXP_FIELD_OFFSET)
    base_expr = _nsbot_frida_reg_ptr_expr(EXP_HOOK_BASE_REG)
    val_expr = _nsbot_frida_reg_ptr_expr(EXP_HOOK_VALUE_REG)

    script_code = f"""
    var mod = Process.getModuleByName("Endless.exe");
    var base = mod.base;

    var target = base.add(ptr("{hex(expAddress)}"));

    Interceptor.attach(target, {{
        onEnter: function(args) {{
            var baseReg = {base_expr};
            var valReg = {val_expr};
            if (!baseReg) return;

            var expAddr = baseReg.add({exp_off});
            var newExp = valReg.toInt32();

            send({{
                exp_address: expAddr.toString(),
                exp_value: newExp
            }});
        }}
    }});
    """

    _load_frida_script(session, script_code, on_message_exp, label="exp-hook")

def _start_frida_scalar_hook(
    *,
    rva: Any,
    tag: str,
    payload_key: str,
    on_message_cb,
    label: str,
    none_message: Optional[str] = None,
    value_reg: str = "esi",
):
    """Install a scalar Frida hook (HP/MANA-like) and return (session, script)."""
    if rva is None and none_message:
        _log_info(none_message)
        return None, None
    if not isinstance(rva, int):
        _log_warn(f"[{tag}] Invalid RVA type:", type(rva))
        return None, None

    reg_expr = _nsbot_frida_reg_ptr_expr(value_reg)
    session = frida_attach_target()
    script_code = f"""
    var mod = Process.getModuleByName("Endless.exe");
    var base = mod.base;
    var target = base.add(ptr("{hex(rva)}"));

    Interceptor.attach(target, {{
        onEnter: function(args) {{
            var vreg = {reg_expr};
            if (!vreg) return;

            send({{
                {payload_key}: vreg.toInt32()
            }});
        }}
    }});
    """
    script = _load_frida_script(session, script_code, on_message_cb, label=label)
    _log_info(f"[{tag}] Hook installed")
    return session, script

def start_frida_current_hp():
    global hpAddress, _HP_FRIDA_SESSION, _HP_FRIDA_SCRIPT
    _HP_FRIDA_SESSION, _HP_FRIDA_SCRIPT = _start_frida_scalar_hook(
        rva=hpAddress,
        tag="HP",
        payload_key="hp",
        on_message_cb=on_message_hp,
        label="hp-hook",
        value_reg=HP_HOOK_VALUE_REG,
    )

def start_frida_current_mana():
    global manaAddress, _MANA_FRIDA_SESSION, _MANA_FRIDA_SCRIPT
    _MANA_FRIDA_SESSION, _MANA_FRIDA_SCRIPT = _start_frida_scalar_hook(
        rva=manaAddress,
        tag="MANA",
        payload_key="mana",
        on_message_cb=on_message_mana,
        label="mana-hook",
        value_reg=MANA_HOOK_VALUE_REG,
        none_message="[MANA] No resolved RVA; hook skipped.",
    )

def start_frida_total_kills():
    global killCounterAddress, _KILL_COUNTER_FRIDA_SESSION, _KILL_COUNTER_FRIDA_SCRIPT
    global KILL_COUNTER_MONITOR_ADDR, KILL_COUNTER_MONITOR_PTR, KILL_COUNTER_LAST_VALUE

    if killCounterAddress is None:
        _log_info("[KILLS] No resolved kill counter RVA; hook skipped.")
        return
    if not isinstance(killCounterAddress, int):
        _log_warn("[KILLS] Invalid kill counter RVA type:", type(killCounterAddress))
        return

    KILL_COUNTER_MONITOR_ADDR = None
    KILL_COUNTER_MONITOR_PTR = None
    KILL_COUNTER_LAST_VALUE = None
    session = frida_attach_target()
    script_code = f"""
    var mod = Process.getModuleByName("Endless.exe");
    var base = mod.base;
    var target = base.add(ptr("{hex(killCounterAddress)}"));

    Interceptor.attach(target, {{
        onEnter: function(args) {{
            try {{
                var ebx = this.context.ebx || this.context.rbx;
                if (!ebx) return;

                this.counterAddr = ptr(ebx).add(0x10);
                send({{
                    kills_addr: this.counterAddr.toString()
                }});
            }} catch (_) {{
                // keep hook resilient in hot path
            }}
        }}
    }});
    """
    _KILL_COUNTER_FRIDA_SESSION = session
    _KILL_COUNTER_FRIDA_SCRIPT = _load_frida_script(
        session, script_code, on_message_total_kills, label="kills-total-hook"
    )
    _log_info("[KILLS] Lock hook installed")

def on_message_directional(message, data):
    global directional_address
    if message.get('type') == 'send':
        payload = message.get('payload', {})
        addr_hex = payload.get('directional_address')
        if not addr_hex:
            return
        try:
            directional_address = int(addr_hex, 16)
        except Exception:
            return
        _log_info(f"[FRIDA] directional_address={hex(directional_address)}")
        sys.stdout.flush()
    elif message.get('type') == 'error':
        _log_warn(f"[FRIDA][directional] Error: {message.get('stack')}")
        sys.stdout.flush()

def start_frida_session_directional(
    target_rva, *, splash: Optional[Any] = None, emit_xy_fallback: bool = False
) -> bool:
    if target_rva is None:
        _log_warn("[DIRECTIONAL] No resolved RVA. Aborting hook.")
        return False

    if not isinstance(target_rva, int):
        _log_warn("[DIRECTIONAL] Invalid RVA type:", type(target_rva))
        return False

    session = frida_attach_target()

    _log_info("Directional Started - Waiting for mov [ebx+56],dl to execute")

    xy_js = "true" if emit_xy_fallback else "false"

    script_code = f"""
    var mod = Process.getModuleByName("Endless.exe");
    var base = mod.base;

    var target = base.add(ptr({target_rva}));
    var emitXYFallback = {xy_js};

    Interceptor.attach(target, {{
        onEnter: function(args) {{
            var ebx = this.context.ebx || this.context.rbx;
            if (!ebx) return;

            var characterDirectionAddress = ebx.add(0x56);
            var characterDirection = characterDirectionAddress.readU8();

            send({{
                directional_address: characterDirectionAddress.toString(),
                character_direction: characterDirection
            }});
            if (emitXYFallback) {{
                send({{
                    type: "xy_found",
                    x: ebx.add(0x08).toString(),
                    y: ebx.add(0x0C).toString()
                }});
            }}
        }}
    }});
    """

    got_directional_ptr = threading.Event()
    stop_nudge = threading.Event()

    def _on_bootstrap_message(message, data):
        on_message_directional(message, data)
        on_message_xy(message, data)
        mtype = message.get("type")
        if mtype == "send":
            payload = message.get("payload", {})
            if payload.get("directional_address"):
                got_directional_ptr.set()
        elif mtype == "error":
            got_directional_ptr.set()

    def _directional_nudge_loop():
        arrows = ("up", "left", "right", "down")
        idx = 0
        attempt = 0
        interval_s = 0.2
        while not got_directional_ptr.is_set() and not stop_nudge.is_set():
            try:
                press_key(arrows[idx % len(arrows)], presses=1, delay=0.0, interval=0.0)
            except Exception:
                pass
            idx += 1
            attempt += 1
            if attempt % 8 == 0:
                _log_debug(f"[DIRECTIONAL] Auto nudge: attempt {attempt} (still waiting for pointer)…")
            if stop_nudge.wait(timeout=interval_s):
                break

    ok = False
    try:
        _load_frida_script(session, script_code, _on_bootstrap_message, label="directional-bootstrap", keepalive=False)
        if _focus_endless_for_bootstrap():
            _log_info("[DIRECTIONAL] Focused game window for movement capture.")
        else:
            _log_info("[DIRECTIONAL] Could not foreground game window; using background nudge only.")
        _log_info("[DIRECTIONAL] Auto nudge: injecting movement keys until pointer is captured…")
        threading.Thread(target=_directional_nudge_loop, daemon=True, name="directional-nudge").start()
        deadline = time.monotonic() + 15.0
        while not got_directional_ptr.is_set() and time.monotonic() < deadline:
            if splash is not None:
                splash.set_status(
                    "Critical: move your character in Endless Online (walk or arrow keys).\n"
                    "Direction lock needs real movement — auto-nudge is running (~15s)."
                )
                splash.pulse()
            time.sleep(0.2)
        ok = got_directional_ptr.is_set()
        if not ok:
            _log_warn("[DIRECTIONAL] Timed out waiting for directional pointer.")
    finally:
        stop_nudge.set()

        def _safe_detach():
            try:
                session.detach()
            except Exception:
                pass
        threading.Thread(target=_safe_detach, daemon=True).start()

    _log_info("Directional Session Completed.")
    return bool(ok)

def on_message_map_id(message, data):
    if message.get("type") != "send":
        return
    payload = message.get("payload") or {}
    raw = payload.get("map_id")
    if raw is None:
        return
    try:
        map_id = int(raw)
    except Exception:
        return
    if map_id <= 0:
        return

    prev = _get_current_map_id()
    if prev != map_id:
        _set_current_map_id(map_id)
        _log_info(f"[MAP_ID] current map -> {map_id}")

def start_frida_map_id():
    global mapIdAddress, _MAP_ID_FRIDA_SESSION, _MAP_ID_FRIDA_SCRIPT
    if not isinstance(mapIdAddress, int):
        _log_warn("[MAP_ID] Invalid or missing RVA; hook skipped.")
        return

    session = frida_attach_target()
    script_code = f"""
    var mod = Process.getModuleByName("Endless.exe");
    var base = mod.base;
    var target = base.add(ptr("{hex(mapIdAddress)}"));
    var lastMapId = -1;

    Interceptor.attach(target, {{
        onEnter: function(args) {{
            var ecx = this.context.ecx || this.context.rcx;
            if (!ecx) return;
            var mapId = ecx.toInt32();
            if (mapId <= 0 || mapId === lastMapId) return;
            lastMapId = mapId;
            send({{
                map_id: mapId
            }});
        }}
    }});
    """
    _MAP_ID_FRIDA_SESSION = session
    _MAP_ID_FRIDA_SCRIPT = _load_frida_script(session, script_code, on_message_map_id, label="map-id-hook")
    _log_info("[MAP_ID] Hook installed.")

def patch_adds_with_nops():
    """
    Resolve the two npcFinalize add instructions via AOB
    and NOP them safely using Frida.
    """

    session = frida_attach_target()

    p1 = json.dumps(NPC_ADD1_AOB_PATTERNS)
    p2 = json.dumps(NPC_ADD2_AOB_PATTERNS)

    js = f"""
    'use strict';

    const module = Process.getModuleByName("Endless.exe");
    const base = module.base;
    const size = module.size;

    const patterns1 = {p1};
    const patterns2 = {p2};

    function scanAndPatch(pattern) {{
        Memory.scan(base, size, pattern, {{
            onMatch(address) {{
                // Make 7 bytes writable
                Memory.protect(address, 7, 'rwx');

                for (let i = 0; i < 7; i++) {{
                    Memory.writeU8(address.add(i), 0x90);
                }}

                Memory.protect(address, 7, 'r-x');

                send({{
                    type: "patched",
                    addr: address.toString()
                }});
            }},
            onComplete() {{}}
        }});
    }}

    for (let p of patterns1) {{
        scanAndPatch(p);
    }}
    for (let p of patterns2) {{
        scanAndPatch(p);
    }}
    """

    def on_patch_message(message, data):
        if message["type"] == "send":
            payload = message["payload"]
            if payload.get("type") == "patched":
                _log_info(f"[AOB] Patched @ {payload['addr']}")

    _load_frida_script(session, js, on_patch_message, label="npc-nop-patch", keepalive=False)

    time.sleep(1.0)
    session.detach()

def start_frida_speech_monitor():
    """
    Frida-based speech monitor.
    Uses resolved global speechAddress.
    No kernel32 scanning.
    """

    import frida, time, re

    global speechAddress, current_target_npc

    if not speechAddress:
        _log_warn("[SPEECH] No resolved speechAddress.")
        return

    hook_rva = int(speechAddress)

    FRIDA_JS = f"""
    'use strict';

    const mod = Process.getModuleByName("Endless.exe");
    const base = mod.base;
    const size = mod.size;
    const rva = ptr("{hex(hook_rva)}");
    // speechAddress is stored as RVA in Python; resolve to absolute VA here.
    const HOOK = base.add(rva);
    if (HOOK.compare(base) < 0 || HOOK.compare(base.add(size)) >= 0) {{
        throw new Error("Speech HOOK out of module range: " + HOOK);
    }}
    const NPC_OFF = {NPC_NAME_OFFSET};
    const TXT_OFF = {TEXT_OFFSET};

    function notNull(p) {{
        return p && !p.isNull();
    }}

    function safePtr(a) {{
        try {{ return Memory.readPointer(a); }}
        catch (_) {{ return NULL; }}
    }}

    function readUtf8Safe(p) {{
        if (!notNull(p)) return "";
        try {{
            let s = Memory.readUtf8String(p);
            if (!s) return "";
            s = s.replace(/[\\x00-\\x1F]/g, "");
            return s.trim();
        }} catch (_) {{
            return "";
        }}
    }}

    function readLines(arrBase) {{
        const lines = [];
        const psz = Process.pointerSize;
        let nullStreak = 0;

        for (let i = 0; i < 16; i++) {{
            let tp;
            try {{
                tp = Memory.readPointer(arrBase.add(i * psz));
            }} catch (_) {{
                break;
            }}

            if (!notNull(tp)) {{
                nullStreak++;
                if (nullStreak >= 3) break;
                continue;
            }}

            nullStreak = 0;

            let s = readUtf8Safe(tp);

            if (!s) {{
                const q = safePtr(tp);
                if (notNull(q))
                    s = readUtf8Safe(q);
            }}

            if (s && s.length > 2 && !/^\\W+$/.test(s))
                lines.push(s);
        }}

        return lines.length ? lines.join("\\n") : null;
    }}

    Interceptor.attach(HOOK, {{
        onEnter() {{

            const ecxReg = this.context.ecx || this.context.rcx;
            if (!ecxReg) return;
            const ecx = ptr(ecxReg);
            if (ecx.isNull()) return;
            const ebxReg = this.context.ebx || this.context.rbx;
            if (!ebxReg) return;
            const npcBase = ptr(ebxReg);

            const npcPtr = safePtr(ecx.add(NPC_OFF));
            const npc = readUtf8Safe(npcPtr);

            const inlineBase = ecx.add(TXT_OFF);

            let dialog = readLines(inlineBase);

            if (!dialog) {{
                const arrPtr = safePtr(inlineBase);
                if (notNull(arrPtr))
                    dialog = readLines(arrPtr);
            }}

            if (!dialog) return;

            send({{
                type: "speech",
                npc: npc,
                text: dialog,
                npc_base: npcBase.toString(),
                x_addr: npcBase.add({NPC_VAR_OFFSET}).toString(),
                speech_addr: npcBase.add(0x28C).toString()
            }});
        }}
    }});

    send({{ type: "ready" }});
    """

    class _Deduper:
        def __init__(self, window_s=4.0):
            self.window = window_s
            self.seen = {}

        def accept(self, text, source=None):
            now = time.time()
            key = f"{str(source or '')}|{text}"
            last = self.seen.get(key)
            if last and (now - last) < self.window:
                return False
            self.seen[key] = now
            for k in list(self.seen):
                if now - self.seen[k] > self.window:
                    self.seen.pop(k, None)
            return True

    deduper = _Deduper()

    def _on_message(message, data):
        mtype = message.get("type")
        if mtype == "error":
            _log_info(f"[SPEECH][frida] {message.get('stack')}")
            return
        if mtype != "send":
            return

        payload = message.get("payload", {})

        payload_type = payload.get("type")
        payload_type_norm = str(payload_type).strip().lower() if payload_type is not None else None
        if payload_type_norm not in (None, "speech", "chat", "dialog"):
            return

        npc = (payload.get("npc") or payload.get("name") or "").strip()
        text = (payload.get("text") or payload.get("dialog") or payload.get("msg") or "").strip()
        x_addr_raw = payload.get("x_addr")
        speech_addr_raw = payload.get("speech_addr")

        dedupe_source = x_addr_raw or npc or ""
        if not text or not deduper.accept(text, source=dedupe_source):
            return

        ts = time.time()

        try:
            npc_key = None
            if x_addr_raw:
                try:
                    npc_key = hex(int(str(x_addr_raw), 16)).upper()
                except Exception:
                    npc_key = str(x_addr_raw).upper()
            elif speech_addr_raw:
                try:
                    npc_key = hex(int(str(speech_addr_raw), 16) - 0x1EC).upper()
                except Exception:
                    npc_key = None

            if npc and npc_key:
                source_label = f"{npc} [{npc_key}]"
            elif npc:
                source_label = npc
            elif npc_key:
                source_label = f"[{npc_key}]"
            else:
                source_label = "??"

            source_key = npc_key or npc or source_label
            _append_recent_chat(source_label, text)
            npc_last_speech[source_key] = {
                "text": text,
                "ts": ts,
                "npc": npc or None,
                "source_label": source_label,
            }

            if npc_key:
                try:
                    with manager._lock:
                        st = manager.addresses.get(npc_key)
                        if st is not None:
                            st["last_speech"] = text
                            st["last_speech_ts"] = ts
                            if npc:
                                st["name"] = npc
                except Exception:
                    pass
        except Exception:
            pass

        matched_trigger = next((pat for pat in TRIGGERS if re.search(pat, text, flags=re.IGNORECASE)), None)
        if matched_trigger:
            global speech_quarantine_until, speech_quarantine_reason, speech_quarantine_source, current_target_npc
            now_q = time.time()
            quarantine_s = float(SPEECH_QUARANTINE_SEC)
            source_disp = source_label if 'source_label' in locals() else (npc or "??")

            speech_quarantine_reason = text
            speech_quarantine_source = source_disp

            if now_q >= speech_quarantine_until:
                speech_quarantine_until = now_q + quarantine_s
                try:
                    release_key('ctrl')
                except Exception:
                    pass
                current_target_npc = None

    session = frida_attach_target()
    _load_frida_script(session, FRIDA_JS, _on_message, label="speech-monitor")

    try:
        while True:
            time.sleep(1.0)
    except Exception:
        pass

OTHER_PLAYER_X_OFFSET = 0x150
OTHER_PLAYER_Y_OFFSET = 0x152
FACING_OFFSET = 0x15C
LEVEL_OFFSET = 0x68
NAME_PTR_OFFSET = 0x1C

other_player_addresses = {}     # All discovered X addresses
self_player_address = None      # Identified self structure
self_player_name = None         # Stable self identity key across shifting addresses
self_player_last_seen_ts = 0.0  # Last tick we confirmed current self address
position_match_count = {}       # Track match frequency for self detection

def _player_name_key(name: Any) -> str:
    """Normalize player name for stable comparisons."""
    if not name:
        return ""
    return re.sub(r"\s+", " ", str(name)).strip().casefold()

def _read_other_player_meta(addr_hex: str) -> Dict[str, Any]:
    """Best-effort read of other-player metadata from struct base."""
    out: Dict[str, Any] = {}
    try:
        if pm is None:
            return out

        ax = int(addr_hex, 16)
        base_addr = ax - OTHER_PLAYER_X_OFFSET
        if base_addr <= 0x10000:
            return out

        try:
            facing = int(pm.read_uchar(base_addr + FACING_OFFSET))
            if 0 <= facing <= 7:
                out["facing"] = facing
        except Exception:
            pass

        try:
            level = int(pm.read_short(base_addr + LEVEL_OFFSET))
            if 0 <= level <= 999:
                out["level"] = level
        except Exception:
            pass

        try:
            name_ptr = int(pm.read_int(base_addr + NAME_PTR_OFFSET))
            if name_ptr > 0x10000:
                raw = pm.read_bytes(name_ptr, 32)
                name = raw.split(b"\x00", 1)[0].decode("utf-8", errors="ignore").strip()
                name = re.sub(r"[\x00-\x1F]+", "", name)
                if name:
                    out["name"] = name
        except Exception:
            pass

    except Exception:
        pass

    return out

def _add_other_player_address(addr_hex):
    """Store a found player X address"""

    if addr_hex not in other_player_addresses:
        other_player_addresses[addr_hex] = True
        position_match_count[addr_hex] = 0

    addr_int = int(addr_hex, 16)
    y_hex = hex(addr_int + 2).upper()

    with other_players_lock:
        if addr_hex not in other_players:
            meta = _read_other_player_meta(addr_hex)
            other_players[addr_hex] = {
                "paired_address": y_hex,
                "last_x": None,
                "last_y": None,
                "last_seen": time.time(),
                "name": meta.get("name"),
                "level": meta.get("level"),
                "facing": meta.get("facing"),
                "meta_refresh_due": 0.0,
            }

def on_message_other_players(message, data):
    """Callback for other-player hook messages"""

    if message['type'] != 'send':
        return

    payload = message.get('payload', {})
    addr_hex = payload.get('address')

    if not addr_hex:
        return

    addr_hex = addr_hex.upper()
    _add_other_player_address(addr_hex)

def start_frida_other_players():
    """
    Hooks:
        mov [ecx+150], dx

    Uses AOB-resolved RVA (otherPlayersAddress).
    Tracks ALL players including self.
    """

    global otherPlayersAddress

    if not isinstance(otherPlayersAddress, int):
        _log_warn("[OTHER_PLAYERS] Invalid RVA type:", type(otherPlayersAddress))
        return

    try:
        session = frida_attach_target()

        script_code = f"""
        var mod = Process.getModuleByName("Endless.exe");
        var base = mod.base;

        var target = base.add(ptr("{hex(otherPlayersAddress)}"));
        var seen = Object.create(null);

        function isReadable(addr) {{
            try {{
                var range = Process.findRangeByAddress(addr);
                return !!range && range.protection.indexOf('r') !== -1;
            }} catch (_) {{
                return false;
            }}
        }}

        Interceptor.attach(target, {{
            onEnter: function () {{
                try {{
                    // Hook target is: mov [ecx+150], dx
                    // Capture X-coordinate address as (ecx + 0x150).
                    var ecx = this.context.ecx || this.context.rcx;
                    if (!ecx) return;

                    var xAddr = ptr(ecx).add({OTHER_PLAYER_X_OFFSET});
                    if (xAddr.compare(ptr("0x10000")) < 0) return;
                    if (!isReadable(xAddr)) return;

                    var addrHex = xAddr.toString().toUpperCase();
                    if (seen[addrHex]) return;
                    seen[addrHex] = 1;

                    send({{ address: addrHex }});
                }} catch (_) {{
                    // swallow errors in hot hook to avoid destabilizing target
                }}
            }}
        }});
        """

        _load_frida_script(session, script_code, on_message_other_players, label="other-players")

    except Exception as e:
        _log_warn(f"[frida][other_players] Failed to start: {e}")
CURRENT_HP = None  # Updated by Frida hook
CURRENT_MANA = None  # Updated by Frida hook
KILL_COUNTER_MONITOR_ADDR = None
KILL_COUNTER_MONITOR_PTR = None
KILL_COUNTER_LAST_VALUE = None

def read_current_hp():
    """Return current HP from Frida hook."""
    global CURRENT_HP
    return CURRENT_HP

def read_current_mana():
    """Return current mana from Frida hook."""
    global CURRENT_MANA
    return CURRENT_MANA


def _normalize_manager_addr(addr: Optional[Any]) -> Optional[str]:
    if addr is None:
        return None
    try:
        return hex(int(str(addr).strip(), 16)).upper()
    except (TypeError, ValueError):
        return None


def _read_u16_pm(pm, address: int) -> int:
    v = int(pm.read_short(int(address)))
    if v < 0:
        v += 65536
    return v


def _npc_hp_pair_plausible(cur: int, mx: int) -> bool:
    """Reject tiny false positives (e.g. 0/1) and obvious sentinel/garbage."""
    if mx < 8 or mx > 200_000:
        return False
    if cur < 0 or cur > mx + 2:
        return False
    if mx <= 6 and cur == 0:
        return False
    if mx in (65535, 65534, 65533) and cur <= 1:
        return False
    if mx >= 1_000_000:
        return False
    return True


def _npc_hp_score(cur: int, mx: int) -> int:
    s = 0
    if 100 <= mx <= 60_000:
        s += 2500
    elif 20 <= mx <= 99:
        s += 1800
    elif 8 <= mx <= 19:
        s += 900
    else:
        s += 400
    ratio = float(cur) / float(mx) if mx else 0.0
    if ratio <= 0.0:
        s += 50
    elif 0.02 <= ratio <= 1.0:
        s += int(600 * min(1.0, ratio))
    return s


def _probe_npc_hp_at_xptr(x_ptr: int) -> Tuple[Optional[int], Optional[int]]:
    """
    Scan plausible cur/max pairs (x_ptr and entity-base anchors); pick best-scoring pair.
    """
    global pm
    if pm is None or x_ptr <= 0x10000:
        return None, None
    best: Optional[Tuple[int, int]] = None
    best_sc = -1
    ent = x_ptr - int(NPC_VAR_OFFSET)
    if ent <= 0x10000:
        ent = 0

    def consider(base: int, off_cur: int, off_max: int, as_short: bool) -> None:
        nonlocal best, best_sc
        try:
            if as_short:
                cur = _read_u16_pm(pm, base + off_cur)
                mx = _read_u16_pm(pm, base + off_max)
            else:
                cur = int(pm.read_int(base + off_cur))
                mx = int(pm.read_int(base + off_max))
                if cur < 0 or mx < 0:
                    return
        except Exception:
            return
        if not _npc_hp_pair_plausible(cur, mx):
            return
        if cur > mx:
            cur = mx
        sc = _npc_hp_score(cur, mx)
        if sc > best_sc:
            best_sc = sc
            best = (int(cur), int(mx))

    for a, b in NPC_HP_XPTR_INT_PAIRS:
        consider(x_ptr, a, b, False)
    for a, b in NPC_HP_XPTR_SHORT_PAIRS:
        consider(x_ptr, a, b, True)
    if ent:
        for a, b in NPC_HP_ENTITY_INT_PAIRS:
            consider(ent, a, b, False)
        for a, b in NPC_HP_ENTITY_SHORT_PAIRS:
            consider(ent, a, b, True)
    if best is None:
        return None, None
    return best[0], best[1]


def read_target_npc_hp(addr_hex: Optional[Any]) -> Tuple[Optional[int], Optional[int]]:
    """
    Target NPC HP for dashboard: prefer values cached in AddressManager (updated each
    map tick in check_player_data); fallback to live probe.
    """
    key = _normalize_manager_addr(addr_hex)
    if not key:
        return None, None
    try:
        with manager._lock:
            st = manager.addresses.get(key)
            if st:
                c = st.get("ui_hp_cur")
                m = st.get("ui_hp_max")
                if c is not None and m is not None:
                    return int(c), int(m)
    except Exception:
        pass
    try:
        return _probe_npc_hp_at_xptr(int(key, 16))
    except Exception:
        return None, None


def read_session_kills() -> int:
    global KILL_COUNTER_MONITOR_PTR, pm
    addr_ptr = KILL_COUNTER_MONITOR_PTR
    if addr_ptr is None or pm is None:
        return 0
    try:
        return int(pm.read_int(int(addr_ptr)))
    except Exception:
        return 0

class PlayerDataManager:
    def __init__(self):
        self._lock = threading.Lock()
        self.data = {
            "x": 0,
            "y": 0,
            "direction": 0
        }

    def update(self, x, y, direction):
        with self._lock:
            self.data["x"] = x
            self.data["y"] = y
            self.data["direction"] = direction

    def get_data(self):
        with self._lock:
            return dict(self.data)

def force_weight_zero():
    global stat_base, pm
    try:
        if not stat_base:
            return False

        weight_addr = stat_base + STAT_OFFSETS['weight']
        pm.write_int(weight_addr, 0)
        return True
    except Exception:
        return False

_weight_lock_running = False

def _weight_lock_loop():
    global _weight_lock_running
    while _weight_lock_running:
        if bot_running and stat_base:
            force_weight_zero()
            time.sleep(0.02)  # 50 times per second while actively running
        else:
            time.sleep(0.20)  # idle when bot is stopped/not initialized

def start_weight_lock():
    global _weight_lock_running
    if _weight_lock_running:
        return
    _weight_lock_running = True
    threading.Thread(target=_weight_lock_loop, daemon=True).start()
    _log_info("[WEIGHT] Dynamic weight lock active.")

class AddressManager:
    def __init__(self):
        self.addresses = {}
        self._protection_default = 3  # seconds
        self.ignore_protection = False
        self._lock = threading.Lock()
        self._removal_history = []
        self._history_max = 50

    def add_address(self, address):
        address1 = int(address, 16)
        address2 = address1 + 2
        address1_hex = hex(address1).upper()
        address2_hex = hex(address2).upper()
        with self._lock:
            if address1_hex not in self.addresses:
                now_ts = time.time()
                self.addresses[address1_hex] = {
                    "paired_address": address2_hex,
                    "last_x": None,
                    "last_y": None,
                    "last_moved": now_ts,
                    "last_seen": now_ts,
                    "is_dead_counter": 0,
                    "last_is_dead_value": None,
                    "first_seen_ts": now_ts,
                    "oob_strikes": 0,
                    "last_good_xy": None,
                    "last_unique_id": None,
                    "got_hit": None,
                    "protected_until": None,
                    "protected_cleared_at": None,
                }
                return True
            return False

    def set_ignore_protection(self, flag: bool):
        self.ignore_protection = bool(flag)

    def is_protected(self, addr_hex: str) -> bool:
        if IGNORE_PROTECTION:
            return False
        if self.ignore_protection:
            return False
        with self._lock:
            st = self.addresses.get(addr_hex)
        if not st:
            return False
        now = time.time()
        pu = st.get("protected_until")
        if pu and now < pu:
            return True
        with self._lock:
            if pu and now >= pu:
                st["protected_until"] = None
                st["protected_cleared_at"] = now
            pc = st.get("protected_cleared_at")
        if pc and (now - pc) < POST_PROTECT_GRACE_S:
            return True
        return False

    def mark_protected(self, addr_hex: str, seconds: Optional[int] = None, reason: str = "got_hit", meta: Optional[Dict[str, Any]] = None):

        secs = seconds if seconds is not None else self._protection_default
        with self._lock:
            st = self.addresses.get(addr_hex)
            if not st:
                return False
            st["protected_until"] = time.time() + max(1, secs)
            st["protected_cleared_at"] = None
            self._log_removal(addr_hex, f"protected:{reason}", meta or {}, dict(st))
            return True

    def protection_seconds_left(self, addr_hex: str) -> int:
        with self._lock:
            st = self.addresses.get(addr_hex)
        if not st or not st.get("protected_until"):
            return 0
        return max(0, int(st["protected_until"] - time.time()))

    def remove_address(self, address, reason: str = "unspecified", meta: Optional[Dict[str, Any]] = None):

        address1 = int(address, 16)
        address1_hex = hex(address1).upper()
        with self._lock:
            if address1_hex in self.addresses:
                last_state = dict(self.addresses[address1_hex])
                del self.addresses[address1_hex]
                self._log_removal(address1_hex, reason, meta or {}, last_state)
                return True
            return False

    def list_addresses(self):
        with self._lock:
            return [{"X": x, "Y": data["paired_address"]} for x, data in self.addresses.items()]

    def _log_removal(self, addr_hex: str, reason: str, meta: Optional[Dict[str, Any]] = None, last_state: Optional[Dict[str, Any]] = None):

        entry = {
            "ts": time.time(),
            "address": addr_hex,
            "reason": reason,
            "meta": meta or {},
            "last_state": last_state or {},
        }
        self._removal_history.append(entry)
        if len(self._removal_history) > self._history_max:
            self._removal_history = self._removal_history[-self._history_max:]

    def get_removal_history(self):
        with self._lock:
            return list(self._removal_history)
class MapDataIndexer:
    """Maintains indexed view of map_data for O(1) lookups instead of O(n) linear searches."""
    def __init__(self):
        self.all_data = []
        self._player = None
        self._npcs = []
        self._other_players = []
        self._npc_by_addr = {}
    
    def update(self, items):
        """Rebuild indices from new data. Call whenever map_data changes."""
        self.all_data = items
        self._player = None
        self._npcs = []
        self._other_players = []
        self._npc_by_addr = {}
        
        for item in items:
            item_type = item.get('type')
            if item_type == 'player':
                self._player = item
            elif item_type == 'other_player':
                self._other_players.append(item)
            elif item_type == 'npc':
                addr = item.get('address_x')
                if addr:
                    self._npc_by_addr[addr] = item
                self._npcs.append(item)
    
    def get_player(self):
        """Get player data in O(1)."""
        return self._player
    
    def get_npcs(self):
        """Get all NPCs in O(1)."""
        return self._npcs

    def get_other_players(self):
        """Get all other players in O(1)."""
        return self._other_players
    
    def get_npc_by_addr(self, addr):
        """Get NPC by address in O(1)."""
        return self._npc_by_addr.get(addr)

def _get_map_version() -> int:
    with map_data_lock:
        return int(MAP_DATA_VERSION)

def _get_map_snapshot() -> Tuple[int, List[Dict[str, Any]]]:
    with map_data_lock:
        return int(MAP_DATA_VERSION), list(map_data)

def _get_map_snapshot_if_changed(last_version: int) -> Tuple[int, Optional[List[Dict[str, Any]]]]:
    with map_data_lock:
        current = int(MAP_DATA_VERSION)
        if int(last_version) == current:
            return current, None
        return current, list(map_data)


def _invalidate_map_world_signature_cache() -> None:
    global _LAST_PUBLISHED_MAP_WORLD_SIG
    _LAST_PUBLISHED_MAP_WORLD_SIG = None


def _map_frame_world_signature(frame: List[Dict[str, Any]]) -> Tuple[Any, ...]:
    """
    Stable rows for publication deduping. Omits last_seen / speech_ts so unchanged
    world state does not re-bump MAP_DATA_VERSION every poll (saves combat + UI work).
    """
    rows: List[Tuple[Any, ...]] = []
    for it in frame:
        t = it.get("type")
        if t == "player":
            rows.append(
                (
                    "player",
                    int(it.get("X", 0)),
                    int(it.get("Y", 0)),
                    int(it.get("direction", 0)),
                )
            )
        elif t == "npc":
            uid_v: Any = it.get("unique_id")
            try:
                uid_v = int(uid_v) if uid_v is not None else None
            except (TypeError, ValueError):
                pass
            suid_v: Any = it.get("spawn_uid")
            try:
                suid_v = int(suid_v) if suid_v is not None else None
            except (TypeError, ValueError):
                pass
            rows.append(
                (
                    "npc",
                    str(it.get("address_x") or ""),
                    str(it.get("address_y") or ""),
                    int(it.get("X", 0)),
                    int(it.get("Y", 0)),
                    uid_v,
                    suid_v,
                    str(it.get("speech") or ""),
                    str(it.get("name") or ""),
                )
            )
        elif t == "other_player":
            lvl = it.get("level")
            try:
                lvl = int(lvl) if lvl is not None else None
            except (TypeError, ValueError):
                pass
            fac = it.get("facing")
            try:
                fac = int(fac) if fac is not None else None
            except (TypeError, ValueError):
                pass
            rows.append(
                (
                    "other_player",
                    str(it.get("address_x") or ""),
                    str(it.get("address_y") or ""),
                    int(it.get("X", 0)),
                    int(it.get("Y", 0)),
                    str(it.get("name") or ""),
                    lvl,
                    fac,
                )
            )
        else:
            rows.append(("other", str(t), repr(it)))
    rows.sort()
    return tuple(rows)


def _publish_map_frame(frame: List[Dict[str, Any]]) -> bool:
    global MAP_DATA_VERSION, _LAST_PUBLISHED_MAP_WORLD_SIG
    sig = _map_frame_world_signature(frame)
    with map_data_lock:
        if _LAST_PUBLISHED_MAP_WORLD_SIG == sig:
            return False
        _LAST_PUBLISHED_MAP_WORLD_SIG = sig
        map_data[:] = frame
        MAP_DATA_VERSION += 1
        return True


def _request_immediate_map_redraw() -> None:
    """Schedule minimap redraw on the Tk main thread (safe from Frida / background threads)."""
    gui = globals().get("BOT_GUI")
    if gui is None:
        return
    try:
        root = getattr(gui, "root", None)
        if root is None:
            return

        def _do() -> None:
            try:
                if hasattr(gui, "draw_map"):
                    gui.draw_map()
            except Exception:
                pass

        root.after(0, _do)
    except Exception:
        pass


def _prune_map_data_npcs_by_addresses(removed_addrs: List[str]) -> None:
    """
    Remove NPC rows from map_data as soon as those addresses despawn (Frida remove).
    Bumps MAP_DATA_VERSION so combat sees new state without waiting for check_player_data poll.
    """
    global MAP_DATA_VERSION
    if not removed_addrs:
        return
    dead_i: Set[int] = set()
    for a in removed_addrs:
        ai = _addr_int(a)
        if ai is not None:
            dead_i.add(ai)
    if not dead_i:
        return
    removed_any = False
    with map_data_lock:
        new_list: List[Dict[str, Any]] = []
        for it in map_data:
            if it.get("type") != "npc":
                new_list.append(it)
                continue
            ai = _addr_int(it.get("address_x"))
            if ai is not None and ai in dead_i:
                removed_any = True
                continue
            new_list.append(it)
        if removed_any:
            map_data[:] = new_list
            MAP_DATA_VERSION += 1
            _invalidate_map_world_signature_cache()
    if not removed_any:
        return
    try:
        with map_data_lock:
            snap = list(map_data)
        map_data_indexer.update(snap)
    except Exception:
        pass
    _request_immediate_map_redraw()


def _force_reload_npcs(reason: str = "manual") -> None:
    """
    Hard-reset NPC tracking and map NPC snapshot to recover from zombie/ghost map entries.
    Safe to call from UI button or combat watchdog paths.
    """
    global current_target_npc, MAP_DATA_VERSION, _last_force_reload_mono

    # #region agent log
    try:
        with map_data_lock:
            _pre_map_len = len(map_data)
            _pre_npc = sum(1 for it in map_data if it.get("type") == "npc")
    except Exception:
        _pre_map_len, _pre_npc = -1, -1
    try:
        _pre_mgr = len(getattr(manager, "addresses", {}) or {})
    except Exception:
        _pre_mgr = -1
    _agent_debug_ndjson(
        "H1",
        "ns-3.01.py:_force_reload_npcs",
        "start",
        {"reason": reason, "mgr_count": _pre_mgr, "map_len": _pre_map_len, "map_npc_entries": _pre_npc},
    )
    # #endregion

    _last_force_reload_mono = time.monotonic()
    removed_addrs: List[str] = []
    mgr = globals().get("manager")
    try:
        if mgr is not None and hasattr(mgr, "_lock"):
            with mgr._lock:
                removed_addrs = list(mgr.addresses.keys())
                mgr.addresses.clear()
    except Exception as e:
        _warn_throttled("reload_npcs:manager", f"[NPC-RELOAD] manager clear failed: {e}", interval_s=2.0)

    now_m = time.monotonic()
    for addr in removed_addrs:
        RECENT_REMOVALS[addr] = (f"reload:{reason}", now_m)

    try:
        release_key("ctrl")
    except Exception:
        pass
    _set_attack_state(False)

    try:
        RANGE_MODE.clear()
    except Exception:
        pass
    try:
        lotus_d1_volley_tick_count.clear()
    except Exception:
        pass
    current_target_npc = None

    try:
        with map_data_lock:
            frame = [item for item in map_data if item.get("type") != "npc"]
            map_data[:] = frame
            MAP_DATA_VERSION += 1
            _invalidate_map_world_signature_cache()
    except Exception as e:
        _warn_throttled("reload_npcs:map", f"[NPC-RELOAD] map frame clear failed: {e}", interval_s=2.0)
        frame = []

    try:
        map_data_indexer.update(frame)
    except Exception:
        pass

    # #region agent log
    _agent_debug_ndjson(
        "H1",
        "ns-3.01.py:_force_reload_npcs",
        "end",
        {"reason": reason, "removed_addrs": len(removed_addrs), "frame_non_npc_len": len(frame)},
    )
    # #endregion

    _log_info(f"[NPC-RELOAD] Forced NPC reload ({reason}); cleared {len(removed_addrs)} tracked addresses.")


def purge_stale_npcs() -> None:
    """Remove manager entries whose last_seen is older than NPC_STALE_LAST_SEEN_SEC."""
    global current_target_npc
    now = time.time()
    stale_keys: List[str] = []
    with manager._lock:
        for addr_hex, st in manager.addresses.items():
            raw_ls = st.get("last_seen")
            if raw_ls is None:
                try:
                    last = float(st.get("last_moved", st.get("first_seen_ts", now)) or 0)
                except (TypeError, ValueError):
                    last = 0.0
            else:
                try:
                    last = float(raw_ls)
                except (TypeError, ValueError):
                    last = 0.0
            if now - last > float(NPC_STALE_LAST_SEEN_SEC):
                stale_keys.append(addr_hex)
    if not stale_keys:
        return
    now_m = time.monotonic()
    target_i = _addr_int(current_target_npc)
    cleared_target = False
    for addr_hex in stale_keys:
        try:
            RECENT_REMOVALS[addr_hex] = ("stale_last_seen", now_m)
        except Exception:
            pass
        try:
            if target_i is not None and _addr_int(addr_hex) == target_i:
                cleared_target = True
        except Exception:
            pass
        try:
            manager.remove_address(addr_hex, reason="stale_last_seen")
        except Exception:
            pass
    if cleared_target:
        try:
            addr_tp = current_target_npc
            if addr_tp:
                RANGE_MODE.pop(addr_tp, None)
                bow_ranged_commit_done.pop(addr_tp, None)
                lotus_d1_volley_tick_count.pop(addr_tp, None)
        except Exception:
            pass
        current_target_npc = None
        try:
            _end_attack()
        except Exception:
            pass


def _npc_address_in_manager(addr_x: Optional[Any]) -> bool:
    if not addr_x:
        return False
    ai = _addr_int(addr_x)
    if ai is None:
        return False
    with manager._lock:
        return any(_addr_int(k) == ai for k in manager.addresses)


def _validate_combat_target(valid_npcs: List[Dict[str, Any]]) -> bool:
    """True if current_target_npc is unset, or present in manager and in valid_npcs."""
    if not current_target_npc:
        return True
    if not _npc_address_in_manager(current_target_npc):
        return False
    cti = _addr_int(current_target_npc)
    if cti is None:
        return False
    for n in valid_npcs:
        if _addr_int(n.get("address_x")) == cti:
            return True
    return False


def _combat_abort_if_target_stale_or_dead(all_npcs_live: List[Dict[str, Any]]) -> bool:
    """
    While attacking (or very recently), release CTRL and clear the lock if the target is
    not in the live map indexer rows, is hidden by the same phantom rules as the map GUI,
    or shows probed HP <= 0. Reduces shooting at mobs that no longer render on the map.
    """
    global current_target_npc, current_secondary_target_npc
    addr = current_target_npc
    if not addr:
        return False
    gate_active = is_attacking() or recently_attacking(addr, window=0.65)
    cti = _addr_int(addr)
    if cti is None:
        return False

    row = next(
        (n for n in all_npcs_live if _addr_int(n.get("address_x")) == cti),
        None,
    )
    now_m = time.monotonic()
    abort = False
    kill_reason = "MAP-STALE"

    if row is None:
        # Transient empty indexer while idle — do not clear target; phantom/HP0 always clear.
        if not gate_active:
            return False
        _warn_throttled(
            "combat:target_not_indexed",
            "[COMBAT] Target missing from live map snapshot — releasing attack",
            interval_s=1.2,
        )
        abort = True
    elif _npc_hidden_as_map_phantom(row, now_m, strict_walkable=None):
        _warn_throttled(
            "combat:target_phantom",
            "[COMBAT] Target is map-hidden (dead/removed) — releasing attack",
            interval_s=1.2,
        )
        abort = True
    else:
        try:
            nk = _normalize_manager_addr(addr) or addr
            with manager._lock:
                st = manager.addresses.get(nk)
                if st is None:
                    st = manager.addresses.get(addr)
                hc = st.get("ui_hp_cur") if st else None
                hm = st.get("ui_hp_max") if st else None
            if hc is not None and hm is not None and int(hm) > 0 and int(hc) <= 0:
                _warn_throttled(
                    "combat:target_hp0",
                    "[COMBAT] Target HP <= 0 — releasing attack",
                    interval_s=1.5,
                )
                abort = True
                kill_reason = "HP0"
        except Exception:
            pass

    if not abort:
        return False

    try:
        _end_attack()
    except Exception:
        pass
    try:
        release_key("ctrl")
    except Exception:
        pass
    try:
        if recently_attacking(addr, window=0.55):
            _fire_kill_once(addr, reason=kill_reason)
    except Exception:
        pass
    try:
        RANGE_MODE.pop(addr, None)
        bow_ranged_commit_done.pop(addr, None)
        lotus_d1_volley_tick_count.pop(addr, None)
    except Exception:
        pass
    current_target_npc = None
    current_secondary_target_npc = None
    return True


def _handle_frida_npc_remove(raw_id: Any) -> None:
    """Apply Frida action:'remove' — id is X-pointer hex (preferred) or mob unique_id."""
    global current_target_npc
    now_m = time.monotonic()
    addr_keys: List[str] = []
    if raw_id is None:
        return
    s = str(raw_id).strip()
    if not s:
        return
    ai = _addr_int(s)
    if ai is not None:
        with manager._lock:
            for k in manager.addresses:
                if _addr_int(k) == ai:
                    addr_keys.append(k)
    if not addr_keys:
        try:
            uid = int(s)
            with manager._lock:
                for k, st in manager.addresses.items():
                    lu = st.get("last_unique_id")
                    if lu is not None:
                        try:
                            if int(lu) == uid:
                                addr_keys.append(k)
                        except (TypeError, ValueError):
                            pass
        except (TypeError, ValueError):
            pass
    if not addr_keys:
        return
    target_i = _addr_int(current_target_npc)
    cleared_target = any(
        target_i is not None and _addr_int(h) == target_i for h in addr_keys
    )
    for addr_hex in addr_keys:
        try:
            RECENT_REMOVALS[addr_hex] = ("frida_despawn", now_m)
        except Exception:
            pass
        try:
            manager.remove_address(addr_hex, reason="frida_despawn")
        except Exception:
            pass
    if cleared_target:
        try:
            addr_tp = current_target_npc
            if addr_tp:
                RANGE_MODE.pop(addr_tp, None)
                bow_ranged_commit_done.pop(addr_tp, None)
                lotus_d1_volley_tick_count.pop(addr_tp, None)
        except Exception:
            pass
        current_target_npc = None
        try:
            _end_attack()
        except Exception:
            pass

    try:
        _prune_map_data_npcs_by_addresses(list(addr_keys))
    except Exception:
        pass


def _get_other_players_snapshot() -> List[Tuple[str, Dict[str, Any]]]:
    with other_players_lock:
        return [(addr, dict(meta)) for addr, meta in other_players.items()]

def _get_other_player_meta(addr_hex: str) -> Dict[str, Any]:
    key = (addr_hex or "").upper()
    with other_players_lock:
        return dict(other_players.get(key, {}))

def _update_other_player_meta(addr_hex: str, updates: Dict[str, Any]) -> bool:
    key = (addr_hex or "").upper()
    if not updates:
        return False
    with other_players_lock:
        st = other_players.get(key)
        if st is None:
            return False
        st.update(updates)
        return True

def _pop_other_player(addr_hex: str):
    key = (addr_hex or "").upper()
    with other_players_lock:
        other_players.pop(key, None)


heal_x_manager: Optional["HealXManager"] = None

# region agent log
_HEALX_DBG_PATH = APP_BASE_DIR / "debug-c340dc.log"
_HEALX_DBG_THROTTLE: Dict[str, float] = {}


def _healx_debug_ndjson(hypothesis_id: str, location: str, message: str, data: Optional[Dict[str, Any]] = None) -> None:
    try:
        payload = {
            "sessionId": "c340dc",
            "timestamp": int(time.time() * 1000),
            "hypothesisId": hypothesis_id,
            "location": location,
            "message": message,
            "data": data or {},
            "runId": "healx-debug",
        }
        with _HEALX_DBG_PATH.open("a", encoding="utf-8") as _f:
            _f.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _healx_debug_throttle(key: str, interval_s: float, hypothesis_id: str, location: str, message: str, data: Dict[str, Any]) -> None:
    now = time.monotonic()
    if now - float(_HEALX_DBG_THROTTLE.get(key, 0.0)) < float(interval_s):
        return
    _HEALX_DBG_THROTTLE[key] = now
    _healx_debug_ndjson(hypothesis_id, location, message, data)


def _healx_first_heal_blocker(manager: Optional["HealXManager"], post_kill: bool) -> Tuple[bool, str, Dict[str, Any]]:
    """Mirror HealXManager._conditions_allow_normal_heal checks; return (ok, first_reason, snapshot)."""
    snap: Dict[str, Any] = {"post_kill": post_kill}
    if manager is None:
        return False, "heal_x_manager_none", snap
    try:
        snap["HEAL_X_ENABLED"] = bool(HEAL_X_ENABLED)
        if not HEAL_X_ENABLED:
            return False, "not_enabled", snap
    except Exception as e:
        snap["enabled_err"] = str(e)
        return False, "enabled_read_err", snap
    try:
        ev = bool(manager.get_evading())
        snap["evading"] = ev
        if ev:
            return False, "evading", snap
    except Exception as e:
        snap["evade_err"] = str(e)
    try:
        hr = bool(home_routine_running.is_set())
        hpa = bool(HP_HOME_ACTIVE)
        snap["home_running"] = hr
        snap["HP_HOME_ACTIVE"] = hpa
        if hr or hpa:
            return False, "home_or_hp_home", snap
    except Exception as e:
        snap["home_err"] = str(e)
    try:
        global current_target_npc
        atk = bool(is_attacking())
        snap["is_attacking"] = atk
        snap["has_target_npc"] = bool(current_target_npc)
        if not post_kill:
            if current_target_npc:
                return False, "has_target_npc", snap
            if atk:
                return False, "attacking", snap
    except Exception as e:
        snap["combat_err"] = str(e)
    try:
        snap["motion_busy"] = bool(_heal_x_combat_motion_busy)
        if not post_kill and _heal_x_combat_motion_busy:
            return False, "motion_busy", snap
    except Exception as e:
        snap["motion_err"] = str(e)
    cur_hp = read_current_hp()
    max_hp = read_stat("max_hp")
    snap["cur_hp"] = cur_hp
    snap["max_hp"] = max_hp
    if cur_hp is None or max_hp is None or max_hp <= 0:
        return False, "hp_unavailable", snap
    if cur_hp >= max_hp:
        return False, "hp_full", snap
    return True, "", snap
# endregion


def _heal_x_blocks_new_engagement() -> bool:
    """True while Heal X must finish post-kill self-heal before picking another mob."""
    global heal_x_manager, HEAL_X_ENABLED, player_click_point, _heal_x_post_kill_mono
    if not bool(HEAL_X_ENABLED):
        return False
    hx = heal_x_manager
    if hx is None or not hx.post_kill_pending.is_set():
        return False
    if (time.monotonic() - float(_heal_x_post_kill_mono)) > 12.0:
        return False
    if not player_click_point:
        return False
    try:
        cur = read_current_hp()
        mx = read_stat("max_hp")
        if cur is None or mx is None or mx <= 0:
            return False
        if cur >= mx:
            return False
    except Exception:
        return False
    return True


def _heal_x_signal_post_kill() -> None:
    global _heal_x_post_kill_mono
    # region agent log
    try:
        hx = heal_x_manager
        _healx_debug_ndjson(
            "H2",
            "_heal_x_signal_post_kill",
            "kill_signal",
            {"hx_is_none": hx is None, "HEAL_X_ENABLED": bool(HEAL_X_ENABLED)},
        )
    except Exception:
        pass
    # endregion
    try:
        hx = heal_x_manager
        if hx is not None:
            hx.post_kill_pending.set()
            _heal_x_post_kill_mono = time.monotonic()
            _log_info("[HEALX] post_kill queued")
    except Exception as e:
        _warn_throttled("healx:post_kill", f"[HEALX] post_kill signal failed: {e}", interval_s=2.0)


def _log_healx_green(msg: str) -> None:
    try:
        _log_info(_format_console_text(msg, color="green"))
    except Exception:
        _log_info(msg)


def _healx_npc_tile_positions_for_evade() -> List[Tuple[int, int]]:
    """Tile positions of NPCs still tracked in the manager (hostiles on radar)."""
    try:
        purge_stale_npcs()
    except Exception:
        pass
    out: List[Tuple[int, int]] = []
    try:
        for n in map_data_indexer.get_npcs():
            if not _npc_address_in_manager(n.get("address_x")):
                continue
            try:
                ox = int(n["X"])
                oy = int(n["Y"])
            except (TypeError, ValueError, KeyError):
                continue
            if _coords_oob(ox, oy):
                continue
            out.append((ox, oy))
    except Exception:
        pass
    return out


def _healx_min_cheb_to_hostiles(px: int, py: int, hostile_tiles: List[Tuple[int, int]]) -> int:
    if not hostile_tiles:
        return 999
    return min(max(abs(px - tx), abs(py - ty)) for tx, ty in hostile_tiles)


def _healx_closest_pressure_uid(px: int, py: int) -> Optional[int]:
    """Mob unique_id of the nearest manager-tracked NPC (the one most likely applying pressure)."""
    best_d = 10**9
    best_uid: Optional[int] = None
    try:
        for n in map_data_indexer.get_npcs():
            if not _npc_address_in_manager(n.get("address_x")):
                continue
            uid = n.get("unique_id")
            if uid is None:
                continue
            try:
                ox = int(n["X"])
                oy = int(n["Y"])
                uid_i = int(uid)
            except (TypeError, ValueError):
                continue
            if _coords_oob(ox, oy):
                continue
            d = max(abs(px - ox), abs(py - oy))
            if d < best_d:
                best_d = d
                best_uid = uid_i
    except Exception:
        pass
    return best_uid


def _healx_flee_step_from_hostiles(
    px: int, py: int, hostile_tiles: List[Tuple[int, int]]
) -> Optional[Tuple[int, int]]:
    """
    Adjacent cardinal tile one step farther from the nearest hostile (Chebyshev),
    so a forward dash moves away from the threat.
    """
    if not hostile_tiles:
        return None
    nearest: Optional[Tuple[int, int]] = None
    best_d = 10**9
    for tx, ty in hostile_tiles:
        d = max(abs(px - tx), abs(py - ty))
        if d < best_d:
            best_d = d
            nearest = (tx, ty)
    if nearest is None:
        return None
    nx, ny = nearest
    dx = px - nx
    dy = py - ny
    if dx == 0 and dy == 0:
        return px + 1, py
    if abs(dx) >= abs(dy):
        step = 1 if dx > 0 else -1
        return px + step, py
    step = 1 if dy > 0 else -1
    return px, py + step


def _healx_dash_face_for_evade(px: int, py: int) -> None:
    """Face so the dash key travels away from NPCs, or toward HOME if the radar is clear."""
    tiles = _healx_npc_tile_positions_for_evade()
    flee = _healx_flee_step_from_hostiles(px, py, tiles)
    if flee is not None:
        want = _desired_facing(px, py, int(flee[0]), int(flee[1]))
        if want is not None:
            _face_in_game_best_effort(want)
            return
    wx = get_active_walkable_tiles()
    if not wx:
        return
    try:
        path = astar_pathfinding(
            (px, py),
            (int(HOME_POS[0]), int(HOME_POS[1])),
            wx,
        )
        if path and len(path) > 1:
            nxt = path[1]
            want = _desired_facing(px, py, int(nxt[0]), int(nxt[1]))
            if want is not None:
                _face_in_game_best_effort(want)
    except Exception:
        pass


class HealXManager(threading.Thread):
    """
    Heal X: post-kill F6+click when enabled; 500ms HP/XP gain logging; evade at <=5% HP.

    Low-HP evade: dash away until at least EVADE_MIN_SIT_CHEB from tracked hostiles, then sit (F11) for
    regen — avoids toggling sit while still face-to-face with the mob. While sitting, if the same pressure
    NPC ID closes within EVADE_COUNTERATTACK_TILES, stand and hand off to combat (HEALX_COUNTERATTACK_UID)
    until that mob type is gone.
    """

    POLL_S = 0.5
    EVADE_HP_PCT = 5.0
    EVADE_RECOVER_PCT = 15.0
    EVADE_DASH_INTERVAL_S = 50.0
    EVADE_TICK_SLEEP_S = 0.5
    F6_SUPPRESS_S = 0.4
    EVADE_MIN_SIT_CHEB = 5
    EVADE_FLEE_MAX_DASHES = 12
    EVADE_FLEE_DASH_GAP_S = 1.0
    EVADE_COUNTERATTACK_TILES = 3
    # PLAYER_CLICK_POINT is often recorded at feet; Regen Tiny targets mid-sprite (client coords, origin top-left).
    HEALX_TARGET_OFFSET_CLIENT_Y = 34
    HEALX_TARGET_OFFSET_CLIENT_X = 0
    HEALX_HOLD_BEFORE_CLICK_S = 0.40
    HEALX_DOUBLE_CLICK_GAP_S = 0.14

    def __init__(self) -> None:
        super().__init__(daemon=True, name="HealX")
        self._lock = threading.RLock()
        self.evading = False
        self._ui_status = "idle"
        self._prev_hp: Optional[int] = None
        self._prev_xp: Optional[int] = None
        self.post_kill_pending = threading.Event()
        self._heal_busy = threading.Lock()
        self._f6_last_toggle_mono = 0.0

    def get_evading(self) -> bool:
        with self._lock:
            return bool(self.evading)

    def get_ui_status(self) -> str:
        with self._lock:
            return str(self._ui_status)

    def _set_ui_status(self, s: str) -> None:
        with self._lock:
            self._ui_status = s

    def _skill_key(self) -> str:
        try:
            return str(HOTKEY_BINDINGS.get("heal_x_skill", "f6")).strip().lower() or "f6"
        except Exception:
            return "f6"

    def _suppress_f6_toggle(self) -> None:
        global heal_x_suppress_f6_toggle_until
        heal_x_suppress_f6_toggle_until = time.monotonic() + float(self.F6_SUPPRESS_S)

    def toggle_enabled_from_keyboard(self) -> None:
        mo = time.monotonic()
        if mo < float(heal_x_suppress_f6_toggle_until):
            return
        if mo - self._f6_last_toggle_mono < 0.35:
            return
        self._f6_last_toggle_mono = mo
        global HEAL_X_ENABLED
        HEAL_X_ENABLED = not bool(HEAL_X_ENABLED)
        try:
            CONFIG_STATE.heal_x_enabled = bool(HEAL_X_ENABLED)
            save_settings()
        except Exception:
            pass
        _log_info(f"[HEALX] enabled={HEAL_X_ENABLED} (F6 toggle)")

    def _conditions_allow_normal_heal(self, *, post_kill: bool = False) -> bool:
        if not HEAL_X_ENABLED:
            return False
        if self.get_evading():
            return False
        try:
            if home_routine_running.is_set() or HP_HOME_ACTIVE:
                return False
        except NameError:
            pass
        try:
            global current_target_npc
            if post_kill:
                # Post-kill: combat may still have target/path/CTRL from the same tick; sequence releases CTRL first.
                pass
            else:
                if current_target_npc:
                    return False
                if is_attacking():
                    return False
        except Exception:
            pass
        if not post_kill and _heal_x_combat_motion_busy:
            return False
        cur_hp = read_current_hp()
        max_hp = read_stat("max_hp")
        if cur_hp is None or max_hp is None or max_hp <= 0:
            return False
        if cur_hp >= max_hp:
            return False
        return True

    def _live_npc_count_filtered(self) -> int:
        try:
            purge_stale_npcs()
        except Exception:
            pass
        try:
            raw = map_data_indexer.get_npcs()
            return len([n for n in raw if _npc_address_in_manager(n.get("address_x"))])
        except Exception:
            return 0

    def _is_safe_clear(self) -> bool:
        return self._live_npc_count_filtered() <= 0

    def _healx_self_target_client_xy(self, cxy: Tuple[Any, Any]) -> Tuple[int, int]:
        """Map recorded PLAYER_CLICK client coords toward torso/waist for self-target skills."""
        cx = int(cxy[0])
        cy = int(cxy[1])
        off_y = int(getattr(self, "HEALX_TARGET_OFFSET_CLIENT_Y", 34))
        off_x = int(getattr(self, "HEALX_TARGET_OFFSET_CLIENT_X", 0))
        tcx = max(0, cx + off_x)
        tcy = max(2, cy - off_y)
        return tcx, tcy

    def _run_heal_sequence(self, reason: str, *, manage_motion: bool = True) -> None:
        _log_info(f"[HEALX] sequence start reason={reason}")
        try:
            release_key("ctrl")
            _set_attack_state(False)
        except Exception:
            pass
        self._suppress_f6_toggle()
        self._set_ui_status("heal")
        try:
            if manage_motion:
                _pause_movement(settle_delay=0.04, tag="HEALX")
            sk = self._skill_key()
            mp0 = read_current_mana()
            hp0 = read_current_hp()
            try:
                if mp0 is not None and mp0 < 60:
                    _log_info(f"[HEALX] MP={mp0} below ~60 (Regen Tiny cost); cast may do nothing or fail")
            except Exception:
                pass
            pt = player_click_point
            cxy = None
            cxy_target: Optional[Tuple[int, int]] = None
            move_ok = False
            if pt:
                try:
                    cxy = _resolve_client_point(pt)
                except Exception:
                    cxy = None
            if not cxy:
                _warn_throttled("healx:no_pt", "[HEALX] PLAYER_CLICK_POINT missing or unresolved", interval_s=5.0)
            else:
                cx_i, cy_i = self._healx_self_target_client_xy(cxy)
                cxy_target = (cx_i, cy_i)
                if int(cxy[0]) < 0 or int(cxy[1]) < 0:
                    _log_warn(f"[HEALX] Player click client=({cxy[0]},{cxy[1]}) looks off-window; re-record PLAYER on your sprite")
                move_ok = bool(_healx_move_cursor_client(cx_i, cy_i))
                _log_info(
                    f"[HEALX] cursor preflight raw=({int(cxy[0])},{int(cxy[1])}) "
                    f"heal_target=({cx_i},{cy_i}) (torso offset Y={self.HEALX_TARGET_OFFSET_CLIENT_Y}) move_ok={move_ok}"
                )
                time.sleep(0.11)
            hold_ok = False
            release_ok = False
            try:
                hold_ok = bool(hold_key(sk))
            except Exception as e:
                _warn_throttled("healx:hold", f"[HEALX] hold_key failed: {e}", interval_s=2.0)
            hold_pre = float(getattr(self, "HEALX_HOLD_BEFORE_CLICK_S", 0.40))
            time.sleep(max(0.18, hold_pre))
            click_ok = False
            if cxy_target is not None:
                try:
                    tcx, tcy = int(cxy_target[0]), int(cxy_target[1])
                    gap = max(0.08, float(getattr(self, "HEALX_DOUBLE_CLICK_GAP_S", 0.14)))
                    _healx_move_cursor_client(tcx, tcy)
                    time.sleep(0.06)
                    _log_info(f"[HEALX] (hold {sk}) double-click 1/2 client=({tcx},{tcy})")
                    ok1 = bool(click_client_point(tcx, tcy, clicks=1, interval=0.0, button="left"))
                    time.sleep(gap)
                    _healx_move_cursor_client(tcx, tcy)
                    time.sleep(0.05)
                    _log_info(f"[HEALX] (hold {sk}) double-click 2/2 client=({tcx},{tcy})")
                    ok2 = bool(click_client_point(tcx, tcy, clicks=1, interval=0.0, button="left"))
                    click_ok = bool(ok1 and ok2)
                except Exception as e:
                    _warn_throttled("healx:click", f"[HEALX] click failed: {e}", interval_s=2.0)
            # Wait briefly for MP spend (~60) or HP tick = buff applied; then release F6.
            feedback = False
            _deadline = time.monotonic() + 0.42
            while time.monotonic() < _deadline:
                mp1 = read_current_mana()
                hp1 = read_current_hp()
                try:
                    if mp0 is not None and mp1 is not None and (mp0 - mp1) >= 40:
                        feedback = True
                        break
                    if hp0 is not None and hp1 is not None and hp1 > hp0:
                        feedback = True
                        break
                except Exception:
                    pass
                time.sleep(0.028)
            try:
                release_ok = bool(release_key(sk))
            except Exception as e:
                _warn_throttled("healx:release", f"[HEALX] release_key failed: {e}", interval_s=2.0)
            if hold_ok and not feedback:
                _warn_throttled(
                    "healx:no_feedback",
                    "[HEALX skill may be on cooldown, out of MP, or keybind mismatch — no MP drop / HP tick detected",
                    interval_s=4.0,
                )
            mp_end = read_current_mana()
            hp_end = read_current_hp()
            # region agent log
            try:
                _healx_debug_ndjson(
                    "H4",
                    "HealXManager._run_heal_sequence",
                    "sequence_io",
                    {
                        "reason": reason,
                        "skill": sk,
                        "pattern": "move_hold_click_release",
                        "move_ok": move_ok,
                        "hold_ok": hold_ok,
                        "release_ok": release_ok,
                        "feedback_mp_or_hp": feedback,
                        "mp0": mp0,
                        "mp_end": mp_end,
                        "hp0": hp0,
                        "hp_end": hp_end,
                        "has_player_click_point": bool(pt),
                        "resolved_click": bool(cxy),
                        "click_ok": click_ok,
                        "bg_input_ready": bool(_background_input_ready()),
                    },
                )
                _log_info(
                    f"[HEALX][DEBUG] sequence_io reason={reason} skill={sk} hold={hold_ok} click={click_ok} "
                    f"release={release_ok} feedback={feedback} mp {mp0}->{mp_end} hp {hp0}->{hp_end}"
                )
            except Exception:
                pass
            # endregion
            time.sleep(0.2)
        finally:
            if manage_motion:
                try:
                    _resume_movement()
                except Exception:
                    try:
                        movement_allowed.set()
                    except Exception:
                        pass
            self._set_ui_status("idle")
        _log_info(f"[HEALX] sequence done reason={reason}")

    def _trigger_counterattack_from_evade(self, uid: int) -> None:
        """Stand, expose target UID to combat, stop evade, resume movement."""
        global HEALX_COUNTERATTACK_UID
        sit_key = str(HOTKEY_BINDINGS.get("stand", "f11")).strip().lower() or "f11"
        try:
            tap_key(sit_key, times=1, gap=0.08)
        except Exception as e:
            _warn_throttled("healx:stand_counter", f"[HEALX] counterattack stand failed: {e}", interval_s=2.0)
        time.sleep(0.18)
        HEALX_COUNTERATTACK_UID = int(uid)
        with self._lock:
            self.evading = False
        self._set_ui_status("counterattack")
        try:
            _resume_movement()
        except Exception:
            try:
                movement_allowed.set()
            except Exception:
                pass
        _log_info(f"[HEALX] counterattack: engaging NPC type {uid} until it vanishes")

    def _evade_loop(self) -> None:
        global COMBAT_DASH_KEY
        sit_key = str(HOTKEY_BINDINGS.get("stand", "f11")).strip().lower() or "f11"
        dash_k = str(COMBAT_DASH_KEY or "f2").strip().lower() or "f2"
        dash_iv = max(15.0, float(getattr(self, "EVADE_DASH_INTERVAL_S", 50.0)))
        tick_sleep = float(getattr(self, "EVADE_TICK_SLEEP_S", 0.5))
        min_sit = max(1, int(getattr(self, "EVADE_MIN_SIT_CHEB", 5)))
        flee_max = max(1, int(getattr(self, "EVADE_FLEE_MAX_DASHES", 12)))
        flee_gap = max(0.35, float(getattr(self, "EVADE_FLEE_DASH_GAP_S", 1.0)), float(COMBAT_DASH_COOLDOWN_S) * 0.85)
        ca_tiles = max(1, int(getattr(self, "EVADE_COUNTERATTACK_TILES", 3)))

        with self._lock:
            self.evading = True
        self._set_ui_status("evade")
        sitting_for_regen = False
        pressure_uid: Optional[int] = None
        evade_handoff = False
        try:
            _pause_movement(settle_delay=0.05, tag="HEALX_EVADE")
            try:
                release_key("ctrl")
            except Exception:
                pass
            time.sleep(0.12)

            cur_xy = _live_xy()
            if cur_xy is None:
                cur_xy = _get_xy_safe()
            if cur_xy is not None and cur_xy[0] is not None:
                try:
                    pressure_uid = _healx_closest_pressure_uid(int(cur_xy[0]), int(cur_xy[1]))
                except Exception:
                    pressure_uid = None

            flee_ct = 0
            while flee_ct < flee_max:
                hostiles0 = _healx_npc_tile_positions_for_evade()
                if not hostiles0:
                    break
                cur_xy = _live_xy() or _get_xy_safe()
                if not cur_xy or cur_xy[0] is None:
                    break
                pxo, pyo = int(cur_xy[0]), int(cur_xy[1])
                dist0 = _healx_min_cheb_to_hostiles(pxo, pyo, hostiles0)
                if dist0 >= min_sit:
                    _log_info(f"[HEALX] flee ok: nearest hostile Chebyshev={dist0} (>= {min_sit}), sitting for regen")
                    break
                try:
                    _healx_dash_face_for_evade(pxo, pyo)
                except Exception:
                    pass
                time.sleep(0.08)
                try:
                    tap_key(dash_k, times=1, gap=0.08)
                except Exception:
                    pass
                flee_ct += 1
                _log_debug(f"[HEALX] flee dash {flee_ct}/{flee_max} (dist was ~{dist0})")
                time.sleep(flee_gap)

            _host_after = _healx_npc_tile_positions_for_evade()
            cur_xy = _live_xy() or _get_xy_safe()
            if _host_after and cur_xy and cur_xy[0] is not None:
                dist_end = _healx_min_cheb_to_hostiles(int(cur_xy[0]), int(cur_xy[1]), _host_after)
                _log_info(
                    f"[HEALX] evade sit phase: ~{flee_ct} flee dash(es); "
                    f"nearest hostile Chebyshev≈{dist_end} (wanted >= {min_sit})"
                )
            else:
                _log_info(f"[HEALX] evade sit phase: no tracked hostiles after flee ({flee_ct} dash(es))")

            try:
                tap_key(sit_key, times=1, gap=0.08)
                sitting_for_regen = True
                time.sleep(0.14)
                _log_info(
                    f"[HEALX] evade sat ({sit_key}); maintenance dashing with {dash_k} every {dash_iv:.0f}s; "
                    f"pressure_uid={pressure_uid} re-engage <= {ca_tiles} tiles"
                )
            except Exception as e:
                _warn_throttled("healx:sit", f"[HEALX] evade sit tap failed: {e}", interval_s=2.0)

            last_dash_mono = time.monotonic() - dash_iv
            deadline = time.monotonic() + 120.0
            while time.monotonic() < deadline:
                cur_hp = read_current_hp()
                max_hp = read_stat("max_hp")
                if cur_hp is None or max_hp is None or max_hp <= 0:
                    time.sleep(tick_sleep)
                    continue
                pct = (float(cur_hp) / float(max_hp)) * 100.0
                safe = self._is_safe_clear()
                if pct >= float(self.EVADE_RECOVER_PCT) and safe:
                    _log_info(f"[HEALX] evade end hp~{pct:.0f}% safe={safe}")
                    break

                if sitting_for_regen and pressure_uid is not None:
                    cur_n = _live_xy() or _get_xy_safe()
                    if cur_n and cur_n[0] is not None:
                        pix, piy = int(cur_n[0]), int(cur_n[1])
                        min_d_same: Optional[int] = None
                        try:
                            for n in map_data_indexer.get_npcs():
                                if not _npc_address_in_manager(n.get("address_x")):
                                    continue
                                try:
                                    if int(n.get("unique_id")) != int(pressure_uid):
                                        continue
                                    ox = int(n["X"])
                                    oy = int(n["Y"])
                                except (TypeError, ValueError):
                                    continue
                                d = max(abs(ox - pix), abs(oy - piy))
                                if min_d_same is None or d < min_d_same:
                                    min_d_same = d
                        except Exception:
                            min_d_same = None
                        if min_d_same is not None and min_d_same <= ca_tiles:
                            sitting_for_regen = False
                            evade_handoff = True
                            self._trigger_counterattack_from_evade(int(pressure_uid))
                            return

                now = time.monotonic()
                if now - last_dash_mono >= dash_iv:
                    if sitting_for_regen:
                        try:
                            tap_key(sit_key, times=1, gap=0.08)
                            time.sleep(0.15)
                        except Exception as e:
                            _warn_throttled(
                                "healx:stand_pre_dash",
                                f"[HEALX] evade stand-before-dash failed: {e}",
                                interval_s=2.0,
                            )
                        sitting_for_regen = False
                    cur_xy2 = _live_xy()
                    if cur_xy2 is None:
                        cur_xy2 = _get_xy_safe()
                    if cur_xy2 is not None and cur_xy2[0] is not None:
                        try:
                            _healx_dash_face_for_evade(int(cur_xy2[0]), int(cur_xy2[1]))
                        except Exception:
                            pass
                        time.sleep(0.07)
                    try:
                        tap_key(dash_k, times=1, gap=0.08)
                    except Exception:
                        pass
                    last_dash_mono = now
                    host_n = len(_healx_npc_tile_positions_for_evade())
                    _log_debug(f"[HEALX] evade dash hostiles_near={host_n}")
                    try:
                        tap_key(sit_key, times=1, gap=0.08)
                        time.sleep(0.12)
                        sitting_for_regen = True
                    except Exception as e:
                        _warn_throttled(
                            "healx:sit_post_dash",
                            f"[HEALX] evade sit-after-dash failed: {e}",
                            interval_s=2.0,
                        )
                time.sleep(tick_sleep)
        finally:
            if evade_handoff:
                _log_info("[HEALX] evade thread finished (counterattack — combat active)")
                return
            if sitting_for_regen:
                try:
                    tap_key(sit_key, times=1, gap=0.08)
                    _log_info(f"[HEALX] evade stand ({sit_key}) before walk/combat (HP ok path)")
                    time.sleep(0.22)
                except Exception as e:
                    _warn_throttled("healx:stand", f"[HEALX] evade stand-on-exit failed: {e}", interval_s=2.0)
            with self._lock:
                self.evading = False
            self._set_ui_status("idle")
            try:
                _resume_movement()
            except Exception:
                try:
                    movement_allowed.set()
                except Exception:
                    pass
            _log_info("[HEALX] evade finished")

    def run(self) -> None:
        global HEAL_X_ENABLED
        while True:
            time.sleep(float(self.POLL_S))
            try:
                runtime = _get_runtime_flags()
                if not runtime.get("bot_running"):
                    if self.post_kill_pending.is_set():
                        _healx_debug_throttle(
                            "healx_bot_off",
                            2.0,
                            "H2",
                            "HealXManager.run",
                            "bot_running false, post_kill still pending",
                            {},
                        )
                    continue
            except Exception:
                continue

            cur_hp = read_current_hp()
            max_hp = read_stat("max_hp")
            xp = read_stat("exp")

            if cur_hp is not None and max_hp is not None and max_hp > 0:
                if self._prev_hp is not None and cur_hp > self._prev_hp:
                    gain = cur_hp - int(self._prev_hp)
                    xp_disp = int(xp) if xp is not None else 0
                    _log_healx_hp_card(gain, int(cur_hp), int(max_hp), xp_disp)
                self._prev_hp = int(cur_hp)
            if xp is not None:
                if self._prev_xp is not None and xp > self._prev_xp:
                    _log_healx_xp_card(int(xp) - int(self._prev_xp), int(xp))
                self._prev_xp = int(xp)

            if not HEAL_X_ENABLED:
                if self.post_kill_pending.is_set():
                    _healx_debug_throttle(
                        "healx_disabled_pending",
                        1.5,
                        "H1",
                        "HealXManager.run",
                        "HEAL_X_ENABLED false while post_kill pending",
                        {"CONFIG_STATE_heal_x": bool(getattr(CONFIG_STATE, "heal_x_enabled", False))},
                    )
                    _log_info("[HEALX][DEBUG] post_kill pending but HEAL_X_ENABLED is False (GUI/config mismatch?)")
                continue

            try:
                if HEAL_X_ENABLED and max_hp is not None and max_hp > 0 and cur_hp is not None:
                    pct = (float(cur_hp) / float(max_hp)) * 100.0
                    if pct <= float(self.EVADE_HP_PCT) and not self.get_evading():
                        if _normalize_combat_strategy(CONFIG_STATE.combat_strategy) == COMBAT_STRATEGY_CENTAUR:
                            continue
                        if self._heal_busy.acquire(blocking=False):
                            try:
                                threading.Thread(target=self._evade_loop, daemon=True).start()
                            finally:
                                self._heal_busy.release()
                        continue
            except Exception:
                pass

            if self.get_evading():
                continue

            if self.post_kill_pending.is_set():
                if time.monotonic() - float(_heal_x_post_kill_mono) > 12.0:
                    self.post_kill_pending.clear()
                    _log_warn("[HEALX] post_kill timed out (>12s); clearing so combat can resume")
                    continue
                try:
                    if (
                        cur_hp is not None
                        and max_hp is not None
                        and max_hp > 0
                        and cur_hp >= max_hp
                    ):
                        self.post_kill_pending.clear()
                        _log_info("[HEALX] post_kill cleared (HP full)")
                        continue
                except Exception:
                    pass

            if not self.post_kill_pending.is_set():
                continue
            if not self._conditions_allow_normal_heal(post_kill=True):
                _ok_snap, _reason, _snap = _healx_first_heal_blocker(self, post_kill=True)
                _healx_debug_throttle(
                    "healx_pk_block",
                    0.9,
                    "H3",
                    "HealXManager.run",
                    "post_kill conditions false",
                    {"blocker_reason": _reason, "snap": _snap, "mirror_ok": _ok_snap},
                )
                _log_info(f"[HEALX][DEBUG] post_kill blocked: {_reason} | {_snap}")
                continue
            if not self._heal_busy.acquire(blocking=False):
                _healx_debug_throttle(
                    "healx_busy",
                    1.0,
                    "H3",
                    "HealXManager.run",
                    "post_kill _heal_busy locked",
                    {},
                )
                continue
            self.post_kill_pending.clear()
            # region agent log
            _healx_debug_ndjson("H4", "HealXManager.run", "post_kill executing sequence", {"HEAL_X_ENABLED": bool(HEAL_X_ENABLED)})
            # endregion
            try:
                self._run_heal_sequence("post_kill")
            finally:
                self._heal_busy.release()


def _get_runtime_flags() -> Dict[str, Any]:
    hx_ev = False
    try:
        if heal_x_manager is not None:
            hx_ev = heal_x_manager.get_evading()
    except Exception:
        hx_ev = False
    with _RUNTIME_STATE_LOCK:
        return {
            "bot_running": bool(bot_running),
            "attack_active": bool(ATTACK_ACTIVE),
            "no_click_until": float(NO_CLICK_UNTIL),
            "target_pid": int(TARGET_PID) if TARGET_PID is not None else None,
            "movement_allowed": bool(movement_allowed.is_set()),
            "clicks_in_progress": bool(clicks_in_progress.is_set()),
            "home_running": bool(home_routine_running.is_set()),
            "heal_x_evading": bool(hx_ev),
        }

def _set_current_map_id(value: Optional[int]) -> Optional[int]:
    global CURRENT_MAP_ID, LAST_MAP_ID_TS
    out: Optional[int] = None
    try:
        if value is not None:
            out = int(value)
    except Exception:
        out = None
    with _MAP_ID_LOCK:
        CURRENT_MAP_ID = out
        LAST_MAP_ID_TS = time.time()
    return out

def _get_current_map_id() -> Optional[int]:
    with _MAP_ID_LOCK:
        return CURRENT_MAP_ID


def _harvest_walkable_autosave_path() -> Path:
    """
    While harvest mode is active, walkable grid saves go here.
    Same calendar day + map ID reuses one file (overwrites on each save).
    Pattern: walkable_maps/HRVS_<mapId>_<day>_<month>.json
    """
    WALKABLE_MAPS_DIR.mkdir(parents=True, exist_ok=True)
    mid = _get_current_map_id()
    try:
        mid_int = int(mid) if mid is not None else 0
    except Exception:
        mid_int = 0
    mid_part = str(mid_int) if mid_int > 0 else "unknown"
    t = time.localtime()
    name = f"HRVS_{mid_part}_{t.tm_mday:02d}_{t.tm_mon:02d}.json"
    return (WALKABLE_MAPS_DIR / name).resolve()


def _set_walkable_source_state(mode: str, *, message: str = "", path: Optional[Union[str, Path]] = None):
    global WALKABLE_SOURCE_MODE, WALKABLE_SOURCE_MESSAGE, WALKABLE_SOURCE_PATH
    resolved_path: Optional[str] = None
    if path is not None:
        try:
            resolved_path = str(Path(path).resolve())
        except Exception:
            resolved_path = str(path)
    with _WALKABLE_SOURCE_LOCK:
        WALKABLE_SOURCE_MODE = str(mode)
        WALKABLE_SOURCE_MESSAGE = str(message or "")
        WALKABLE_SOURCE_PATH = resolved_path

def _get_walkable_source_state() -> Tuple[str, str, Optional[str]]:
    with _WALKABLE_SOURCE_LOCK:
        return (
            str(WALKABLE_SOURCE_MODE),
            str(WALKABLE_SOURCE_MESSAGE or ""),
            WALKABLE_SOURCE_PATH,
        )

manager = AddressManager()
player_data_manager = PlayerDataManager()
map_data = []
MAP_DATA_VERSION = 0
MAP_INFO_ENTITIES = [] # Decoded entities from 0x2B packets
map_data_indexer = MapDataIndexer()  # Indexed view for fast lookups

class ScrollableFrame(ttk.Frame):

    """A vertical scrollable frame for stacking sections in a single column."""
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.canvas = tk.Canvas(self, borderwidth=0, highlightthickness=0)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.interior = ttk.Frame(self.canvas)

        self.canvas.configure(yscrollcommand=self.vbar.set)

        self._win_id = self.canvas.create_window((0, 0), window=self.interior, anchor="nw")

        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vbar.grid(row=0, column=1, sticky="ns")

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        def _on_interior_configure(event):
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self.canvas.itemconfigure(self._win_id, width=self.canvas.winfo_width())
        self.interior.bind("<Configure>", _on_interior_configure)

        def _on_canvas_configure(event):
            self.canvas.itemconfigure(self._win_id, width=event.width)
        self.canvas.bind("<Configure>", _on_canvas_configure)

        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)

    def _bind_wheel(self, _):
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind_all("<Button-4>", self._on_mousewheel_linux)
        self.canvas.bind_all("<Button-5>", self._on_mousewheel_linux)

    def _unbind_wheel(self, _):
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(-1 * (event.delta // 120 if event.delta else 1), "units")

    def _on_mousewheel_linux(self, event):
        self.canvas.yview_scroll(-1 if event.num == 4 else 1, "units")

class PlayerDataPopup:
    """
    Large single-file GUI controller.

    Section map:
    1) Lifecycle / window state
    2) Window placement + persistence helpers
    3) UI construction + hotkey tab
    4) Config mutation helpers + setting handlers
    5) Styling + refresh/render helpers
    6) Map interaction helpers
    7) Runtime bot action handlers
    """
    MAP_ZOOM_TILE_W_NORMAL = 64
    MAP_RADIUS_LABELS = ("Standard (100%)", "Wide (+65%)", "Wider (+130%)")
    NPC_NEARBY_PANEL_REFRESH_S = 0.12

    def __init__(self, player_data_manager):
        self.player_data_manager = player_data_manager
        self.root = ThemedTk(theme="black")
        self.root.title(NS_PRODUCT_WINDOW_TITLE)
        _apply_tk_window_icon(self.root, self)

        self.root.configure(bg='#0f1419')
        self.root.option_add('*Background', '#0f1419')
        # Combobox popdown list + system menus: keep light text on dark popups (Windows themes often force black).
        self.root.option_add('*TCombobox*Listbox.background', '#2d3442')
        self.root.option_add('*TCombobox*Listbox.foreground', '#e8eef7')
        self.root.option_add('*TCombobox*Listbox.selectBackground', '#4a5568')
        self.root.option_add('*TCombobox*Listbox.selectForeground', '#ffffff')
        self.root.option_add('*Menu.background', '#2d3442')
        self.root.option_add('*Menu.foreground', '#e8eef7')
        self.root.option_add('*Menu.activeBackground', '#4a5568')
        self.root.option_add('*Menu.activeForeground', '#ffffff')
        
        self.ignore_prot_var = tk.BooleanVar(value=IGNORE_PROTECTION)

        self._map_tile_w = self.MAP_ZOOM_TILE_W_NORMAL
        self._map_grid_radius = 9
        self._base_map_grid_radius = self._map_grid_radius
        self._map_zoom_level = 1
        self._map_zoom_scales = {0: 0.85, 1: 1.0, 2: 1.75}
        self._map_zoom_labels = ["Wide", "Standard", "Close"]
        self.map_zoom_slider = None
        self.map_zoom_slider_popup = None
        self.map_zoom_label = None
        self.map_zoom_label_popup = None

        if AUTO_LOAD_MAP_BY_ID:
            self._walkable_path = _resolve_walkable_path(WALKABLE_ARG)
            if self._walkable_path is None:
                self._walkable_path = APP_BASE_DIR / "walkable.json"
        else:
            self._walkable_path = (APP_BASE_DIR / "walkable.json").resolve()
        self._walkable_coords_cache = load_walkable_tiles(str(self._walkable_path))
        _boot_splash_process_events()
        self._walkable_map_paths: Dict[str, Path] = {}
        self._walkable_map_syncing = False
        self._walkable_recording = False
        self._walkable_record_tiles: Set[Tuple[int, int]] = set()
        self._walkable_record_lock = threading.Lock()
        self._walkable_record_started_at: Optional[float] = None
        self._walkable_record_last_elapsed_s = 0
        self._walkable_record_last_tile: Optional[Tuple[int, int]] = None
        self._config_paths: Dict[str, Path] = {}
        self._config_syncing = False
        self._last_seen_map_id: Optional[int] = None
        self._last_auto_loaded_map_id: Optional[int] = None
        self._recent_walkable_maps: List[Path] = _load_recent_walkable_paths_from_disk()
        self._walkable_default_warning_text = (
            "WARNING: using default grid. Please enable auto load or select JSON from Walkable Maps tab."
        )
        self._hovered_tile = None
        self._dragging = False
        self._drag_mode = None
        self._dragged_tiles = set()
        self._drag_start_tile = None
        self._last_drag_tile = None
        self._last_map_draw = 0.0
        self._last_runtime_update = 0.0
        self._last_stats_update = 0.0
        self._last_other_players_update = 0.0
        self._last_chat_update = 0.0
        self._last_chat_snapshot = []
        self._last_map_signature = None
        self._map_perf_ms_samples: deque = deque(maxlen=45)
        self._map_perf_mono_samples: deque = deque(maxlen=90)
        self._map_perf_label_last_update = 0.0
        self._map_last_npc_count = 0
        self._map_mt_qpath_cache: Optional[Tuple[Tuple[int, int], Tuple[int, int], Tuple[Tuple[int, int], ...], float]] = None
        self._last_harvest_profile_key: Optional[str] = None
        self._nearby_npc_rows_sig: Optional[Tuple[Any, ...]] = None
        self._last_nearby_npc_ui_mono: float = 0.0
        self._nearby_npc_radius: int = 3
        self._last_map_mouse_ts = 0.0
        self._map_mouse_interval_s = 1.0 / 60.0
        self._session_exp_active = False
        self._session_exp_started_at = None
        self._session_exp_total = 0
        self._session_exp_last_value = None
        self._stop_in_progress = False
        self._close_in_progress = False
        self._ui_running = True
        self._ui_cache = {}
        self._npc_target_vitals_packed = False
        self._map_popup = None
        self._map_popup_canvas = None
        self.map_radius_combo_popup = None
        self._map_edit_mode = False
        self._map_edit_baseline: Optional[Set[Tuple[int, int]]] = None
        self._nav_buttons: List[ttk.Button] = []
        self._manual_map_highlight_after_id: Optional[Any] = None

        self.root.geometry("1280x760")   # initial size (matches create_widgets)
        self.root.minsize(1040, 640)
        self.root.resizable(True, True)

        self.labels = {}
        self.stats_labels = {}
        self._last_stats_snapshot: Dict[str, Any] = {}

        self.boss_aggro_var = tk.BooleanVar(value=BOSS_AGGRO_TOGGLE)
        self.avoid_players_var = tk.BooleanVar(value=AVOID_OTHER_PLAYERS)
        self.hp_home_toggle_var = tk.BooleanVar(value=HP_HOME_ENABLED)

        if START_MAP_ID is not None:
            try:
                _set_current_map_id(int(START_MAP_ID))
            except Exception:
                pass

        # Initialize recent maps before creating widgets
        if self._walkable_path and self._walkable_path.exists():
            self._add_to_recent_walkable_maps(self._walkable_path)

        self.create_styles()
        _boot_splash_process_events()
        self.create_widgets()
        _boot_splash_process_events()
        self.update_ui()
        _boot_splash_process_events()
        self._refresh_protection_status()
        
        # Refresh walkable choices after widgets are created to show recent maps
        if hasattr(self, 'walkable_map_combo'):
            self._refresh_walkable_map_choices()
        
        self._place_left_center()
        self.root.after_idle(self._place_left_center)

        self.root.bind("<F12>", self._bring_to_front)
        self.root.after(0, self._ensure_visible)
        self.root.after(50, self._bring_to_front)
        self.root.after(250, self._show_whats_new_if_needed)

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        global BOT_GUI
        BOT_GUI = self

    def _save_walkable_tiles(self):
        """Persist current walkable cache to the active walkable JSON (or HRVS_* while harvest is on)."""
        try:
            path = _harvest_walkable_autosave_path() if globals().get("HARVEST_MODE") else self._walkable_path
            path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "safe_tiles": [
                    {"X": int(x), "Y": int(y)}
                    for (x, y) in sorted(self._walkable_coords_cache, key=lambda t: (t[0], t[1]))
                ]
            }
            with path.open("w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            _invalidate_walkable_cache()
            _set_walkable_source_state("file", path=path)
        except Exception as e:
            _log_warn(f"[WALKABLE] Failed to save walkable tiles: {e}")

    def _load_walkable_tiles_strict(self, path: Path) -> Set[Tuple[int, int]]:
        """Strict loader for GUI-selected walkable files."""
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return self._extract_walkable_tiles_payload(data)

    def _extract_walkable_tiles_payload(self, data: Any) -> Set[Tuple[int, int]]:
        if not isinstance(data, dict):
            raise ValueError("JSON root must be an object.")

        def normalize(raw_tiles: Any) -> Set[Tuple[int, int]]:
            out: Set[Tuple[int, int]] = set()
            if not isinstance(raw_tiles, list):
                return out
            for tile in raw_tiles:
                try:
                    if isinstance(tile, dict):
                        xv = tile.get("X", tile.get("x"))
                        yv = tile.get("Y", tile.get("y"))
                        if xv is None or yv is None:
                            continue
                        out.add((int(xv), int(yv)))
                    elif isinstance(tile, (list, tuple)) and len(tile) >= 2:
                        out.add((int(tile[0]), int(tile[1])))
                except Exception:
                    continue
            return out

        for key in ("safe_tiles", "walkable_tiles", "tiles"):
            if key in data:
                raw = data.get(key)
                if not isinstance(raw, list):
                    raise ValueError(f"'{key}' must be a list.")
                return normalize(raw)

        raise ValueError("Missing walkable tile list (expected safe_tiles/walkable_tiles/tiles).")

    def _is_walkable_json_file(self, path: Path) -> bool:
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            self._extract_walkable_tiles_payload(data)
            return True
        except Exception:
            return False

    def _extract_map_id_from_filename(self, path: Path) -> Optional[int]:
        stem = str(path.stem or "").strip()
        if not stem:
            return None
        m = re.match(r"^\s*(\d+)", stem)
        if m:
            try:
                return int(m.group(1))
            except Exception:
                return None
        m = re.search(r"(\d+)", stem)
        if m:
            try:
                return int(m.group(1))
            except Exception:
                return None
        return None

    def _find_walkable_map_by_map_id(self, map_id: int) -> Optional[Path]:
        try:
            target = int(map_id)
        except Exception:
            return None
        if target <= 0:
            return None

        maps_dir = WALKABLE_MAPS_DIR
        if not maps_dir.is_dir():
            return None

        candidates = sorted([p for p in maps_dir.glob("*.json") if p.is_file()], key=lambda p: p.name.lower())
        exact_prefix: List[Path] = []
        fuzzy_match: List[Path] = []

        id_txt = str(target)
        for p in candidates:
            stem = p.stem
            if re.match(rf"^\s*{re.escape(id_txt)}(\D|$)", stem):
                exact_prefix.append(p)
                continue
            parsed = self._extract_map_id_from_filename(p)
            if parsed == target:
                fuzzy_match.append(p)

        if exact_prefix:
            for p in exact_prefix:
                if self._is_walkable_json_file(p):
                    return p
            return exact_prefix[0]
        if fuzzy_match:
            for p in fuzzy_match:
                if self._is_walkable_json_file(p):
                    return p
            return fuzzy_match[0]
        return None

    def _list_walkable_json_files(self) -> List[Path]:
        out: List[Path] = []
        seen: Set[str] = set()

        def _walkable_name_sort_key(p: Path):
            name = str(p.name or "").strip().lower()
            starts_num = bool(name) and name[0].isdigit()
            if not starts_num:
                return (0, name)
            m = re.match(r"^\s*(\d+)", name)
            if m:
                return (1, int(m.group(1)), name)
            return (1, 10**12, name)

        def _append_if_new(p: Path):
            try:
                key = str(p.resolve()).lower()
            except Exception:
                key = str(p).lower()
            if key in seen:
                return
            seen.add(key)
            out.append(p)

        maps_dir = WALKABLE_MAPS_DIR
        if maps_dir.is_dir():
            for p in sorted([p for p in maps_dir.glob("*.json") if p.is_file()], key=_walkable_name_sort_key):
                if self._is_walkable_json_file(p):
                    _append_if_new(p)

        fallback = (APP_BASE_DIR / "walkable.json")
        if fallback.is_file():
            _append_if_new(fallback)

        if self._walkable_path and self._walkable_path.is_file():
            _append_if_new(self._walkable_path)

        return sorted(out, key=_walkable_name_sort_key)

    def _add_to_recent_walkable_maps(self, path: Path):
        """Add a map to the recent list (max RECENT_WALKABLE_MAPS_MAX) and persist to disk."""
        try:
            resolved = path.resolve()
            if not resolved.is_file():
                return
            self._recent_walkable_maps = [
                p for p in self._recent_walkable_maps
                if p.is_file() and p.resolve() != resolved
            ]
            self._recent_walkable_maps.insert(0, resolved)
            self._recent_walkable_maps = self._recent_walkable_maps[:RECENT_WALKABLE_MAPS_MAX]
            _save_recent_walkable_paths_to_disk(self._recent_walkable_maps)
            _log_info(f"[WALKABLE] Added to recent maps: {resolved.name}")
        except Exception as e:
            _log_warn(f"[WALKABLE] Failed to add to recent maps: {e}")

    def _refresh_walkable_map_choices(self):
        if not hasattr(self, "walkable_map_combo"):
            return

        paths = self._list_walkable_json_files()
        label_to_path: Dict[str, Path] = {}
        labels: List[str] = []
        
        # Add recent maps first with special prefix
        recent_labels = []
        for recent_path in self._recent_walkable_maps:
            if recent_path.exists() and recent_path.is_file():
                label = f"Recent: {recent_path.name}"
                recent_labels.append(label)
                label_to_path[label] = recent_path
        
        # Add separator if we have recent maps
        if recent_labels:
            labels.extend(recent_labels)
            labels.append("───")  # Separator
            
        # Add all other maps
        for p in paths:
            # Skip if already in recent maps
            if any(p.resolve() == recent.resolve() for recent in self._recent_walkable_maps):
                continue
            label = p.name
            if label in label_to_path:
                label = str(p)
            labels.append(label)
            label_to_path[label] = p
        self._walkable_map_paths = label_to_path
        self.walkable_map_combo["values"] = labels

        active_label = ""
        try:
            current = self._walkable_path.resolve()
            for lbl, path in label_to_path.items():
                if path.resolve() == current:
                    active_label = lbl
                    break
        except Exception:
            pass
        if not active_label and labels:
            active_label = labels[0]

        self._walkable_map_syncing = True
        try:
            self.walkable_map_var.set(active_label)
        finally:
            self._walkable_map_syncing = False

        if active_label and active_label in label_to_path:
            active_name = label_to_path[active_label].name
            self.walkable_active_label.config(text=f"Active: {active_name}", foreground="green")
        else:
            self.walkable_active_label.config(text="Active: (none)", foreground="red")

    def _apply_walkable_map_path(self, path: Path, *, show_errors: bool = True) -> bool:
        try:
            resolved = path.resolve()
            tiles = self._load_walkable_tiles_strict(resolved)
        except Exception as e:
            if show_errors:
                messagebox.showerror(
                    "Invalid Walkable Map",
                    f"Could not load '{path.name}' as a walkable map.\n\n{e}",
                )
            _log_warn(f"[WALKABLE] Failed to load '{path}': {e}")
            return False

        global WALKABLE_ARG
        self._walkable_path = resolved
        self._walkable_coords_cache = set(tiles)
        WALKABLE_ARG = str(resolved)
        os.environ["WALKABLE_JSON"] = str(resolved)
        _invalidate_walkable_cache()
        _set_walkable_source_state("file", path=resolved)
        self._last_map_signature = None

        if hasattr(self, "walkable_active_label"):
            self.walkable_active_label.config(text=f"Active: {resolved.name}", foreground="green")
        try:
            self.draw_map()
        except Exception:
            pass
        self._refresh_walkable_warning_label()
        
        # Add to recent maps when successfully applied, then rebuild combo so "Recent" entries appear.
        self._add_to_recent_walkable_maps(resolved)
        try:
            self._refresh_walkable_map_choices()
        except Exception:
            pass

        _log_info(f"[WALKABLE] Active map set to '{resolved.name}'")
        return True

    def _on_walkable_map_selected(self, _event=None):
        if self._walkable_map_syncing:
            return
        if self._walkable_recording:
            messagebox.showinfo("Recording Active", "Stop recording before switching maps.")
            self._refresh_walkable_map_choices()
            return
        selected = self.walkable_map_var.get().strip()
        
        # Handle separator selection
        if selected == "───":
            self._refresh_walkable_map_choices()
            return
            
        target = self._walkable_map_paths.get(selected)
        if not target:
            return
        if not self._apply_walkable_map_path(target):
            self._refresh_walkable_map_choices()
            return

    def _load_default_walkable_grid(self):
        fallback = (APP_BASE_DIR / "walkable.json").resolve()
        global WALKABLE_ARG
        self._walkable_path = fallback
        WALKABLE_ARG = str(fallback)
        os.environ["WALKABLE_JSON"] = str(fallback)
        self._walkable_coords_cache = load_walkable_tiles(str(fallback))
        _invalidate_walkable_cache()
        self._last_map_signature = None
        try:
            self.draw_map()
        except Exception:
            pass
        self._refresh_walkable_warning_label()

    def _apply_manual_walkable_fallback_mode(self):
        """When auto map-id loading is disabled, use walkable.json beside bot or default grid."""
        fallback = (APP_BASE_DIR / "walkable.json").resolve()
        if fallback.is_file():
            self._apply_walkable_map_path(fallback, show_errors=False)
        else:
            self._load_default_walkable_grid()

    def _attempt_auto_map_load(
        self,
        map_id: Optional[int],
        *,
        force: bool = False,
        ignore_toggle: bool = False,
    ):
        if self._walkable_recording:
            return
        if (not ignore_toggle) and (not AUTO_LOAD_MAP_BY_ID):
            return
        if map_id is None:
            return
        try:
            map_id_int = int(map_id)
        except Exception:
            return
        if map_id_int <= 0:
            return
        if (not force) and self._last_auto_loaded_map_id == map_id_int:
            return

        target = self._find_walkable_map_by_map_id(map_id_int)
        if target is not None:
            if self._apply_walkable_map_path(target, show_errors=False):
                self._last_auto_loaded_map_id = map_id_int
                _log_info(f"[WALKABLE] Auto-loaded map {target.name} for map ID {map_id_int}")
                return
            _log_warn(f"[WALKABLE] Map-id candidate '{target.name}' is not a valid walkable map; falling back.")

        fallback = (APP_BASE_DIR / "walkable.json").resolve()
        if fallback.is_file():
            if self._apply_walkable_map_path(fallback, show_errors=False):
                self._last_auto_loaded_map_id = map_id_int
                _log_warn(f"[WALKABLE] No map-id JSON for {map_id_int}; using walkable.json")
                return

        self._load_default_walkable_grid()
        self._last_auto_loaded_map_id = map_id_int
        _set_walkable_source_state("default_grid", message=self._walkable_default_warning_text, path=fallback)
        _log_warn(f"[WALKABLE] No map-id JSON for {map_id_int} and no walkable.json; using default grid.")

    def _refresh_map_id_ui_and_autoload(self):
        map_id = _get_current_map_id()
        if map_id != self._last_seen_map_id:
            self._last_seen_map_id = map_id
            if hasattr(self, "map_id_value_label"):
                text = str(map_id) if map_id is not None else "?"
                color = "white" if map_id is not None else "#ffcc66"
                self.map_id_value_label.config(text=text, foreground=color)

        if AUTO_LOAD_MAP_BY_ID and map_id is not None:
            self._attempt_auto_map_load(map_id, force=False)

    def _refresh_walkable_warning_label(self):
        if not hasattr(self, "walkable_warning_label"):
            return
        mode, message, _ = _get_walkable_source_state()
        if mode == "default_grid":
            text = message or self._walkable_default_warning_text
            self._set_label_cached("walkable:warn", self.walkable_warning_label, text, "#ffb347")
        else:
            self._set_label_cached("walkable:warn", self.walkable_warning_label, "", "#ffb347")

    def on_auto_map_id_toggle(self):
        enabled = bool(self.auto_mapid_var.get())
        _set_config_value(CFG_AUTO_LOAD_MAP_BY_ID, enabled)
        self._last_auto_loaded_map_id = None
        if enabled:
            self._attempt_auto_map_load(_get_current_map_id(), force=True)
            _log_info("[GUI] Auto-load by Map ID ENABLED")
        else:
            self._apply_manual_walkable_fallback_mode()
            _log_info("[GUI] Auto-load by Map ID DISABLED")
        self._refresh_walkable_warning_label()
        save_settings()

    def on_auto_load_current_map_id(self):
        map_id = _get_current_map_id()
        if map_id is None:
            messagebox.showwarning("Map ID Missing", "Map ID is not available yet.")
            return
        self._attempt_auto_map_load(map_id, force=True)

    def on_manual_load_map_id(self, event=None):
        self._clear_manual_map_set_highlight()
        raw = ""
        try:
            raw = self.manual_map_id_var.get().strip()
        except Exception:
            raw = ""
        if not raw:
            messagebox.showwarning("Map ID Required", "Enter a map ID number first.")
            return
        try:
            map_id = int(raw)
        except Exception:
            messagebox.showwarning("Invalid Map ID", "Map ID must be an integer.")
            return
        if map_id <= 0:
            messagebox.showwarning("Invalid Map ID", "Map ID must be > 0.")
            return
        _set_current_map_id(map_id)
        _set_config_value(CFG_START_MAP_ID, map_id)
        save_settings()
        self._attempt_auto_map_load(map_id, force=True, ignore_toggle=True)

    def _gui_selected_map_id(self) -> Optional[int]:
        """Map ID from the Map tab \"Set\" field, else saved START_MAP_ID."""
        try:
            raw = self.manual_map_id_var.get().strip()
            if raw:
                v = int(raw)
                if v > 0:
                    return v
        except Exception:
            pass
        try:
            sid = globals().get("START_MAP_ID")
            if sid is not None:
                v = int(sid)
                if v > 0:
                    return v
        except Exception:
            pass
        return None

    def _clear_manual_map_set_highlight(self, *_args) -> None:
        aid = getattr(self, "_manual_map_highlight_after_id", None)
        if aid is not None:
            try:
                self.root.after_cancel(aid)
            except Exception:
                pass
            self._manual_map_highlight_after_id = None
        try:
            if hasattr(self, "manual_map_id_entry"):
                self.manual_map_id_entry.configure(style="TEntry")
        except Exception:
            pass

    def _on_manual_map_id_key_clear_highlight(self, event=None) -> None:
        try:
            if hasattr(self, "manual_map_id_entry") and self.manual_map_id_entry.cget("style") == "MapSetHighlight.TEntry":
                self._clear_manual_map_set_highlight()
        except Exception:
            pass

    def _focus_map_tab_highlight_set_map(self) -> None:
        """Switch to Map tab and highlight the Set map ID field (orange) so the user can fix it."""
        self._clear_manual_map_set_highlight()
        try:
            self._apply_main_tab(self._main_tab_map)
        except Exception:
            pass
        try:
            self.manual_map_id_entry.configure(style="MapSetHighlight.TEntry")
            self.manual_map_id_entry.focus_set()
            self.manual_map_id_entry.selection_range(0, tk.END)
            self._manual_map_highlight_after_id = self.root.after(12000, self._clear_manual_map_set_highlight)
        except Exception:
            pass

    def _walkable_record_loop(self):
        while self._walkable_recording and self._ui_running:
            x, y = _get_xy_safe()
            if isinstance(x, int) and isinstance(y, int):
                if 0 < x <= MAP_COORD_MAX and 0 < y <= MAP_COORD_MAX:
                    added = False
                    count = 0
                    with self._walkable_record_lock:
                        tile = (int(x), int(y))
                        before = len(self._walkable_record_tiles)
                        self._walkable_record_tiles.add(tile)
                        count = len(self._walkable_record_tiles)
                        added = (count != before)
                        if added:
                            self._walkable_record_last_tile = tile
                    if added:
                        self._run_on_ui_thread(
                            lambda tx=int(x), ty=int(y), cnt=count: self._on_walkable_tile_captured(tx, ty, cnt)
                        )
            time.sleep(0.20)

    def _on_walkable_record_start(self):
        if self._walkable_recording:
            return

        if bot_running:
            self.on_stop_bot()

        x, y = _get_xy_safe()
        if x is None or y is None:
            messagebox.showwarning(
                "Recorder Unavailable",
                "Player coordinates are not ready yet.\nWait for startup hooks, then try again.",
            )
            return

        with self._walkable_record_lock:
            first_tile = (int(x), int(y))
            self._walkable_record_tiles = {first_tile}
            self._walkable_record_last_tile = first_tile
        self._walkable_record_started_at = time.time()
        self._walkable_record_last_elapsed_s = 0
        self._walkable_recording = True

        self.walkable_record_start_btn.config(state=tk.DISABLED)
        self.walkable_record_stop_btn.config(state=tk.NORMAL)
        self.walkable_map_combo.config(state="disabled")
        self.walkable_refresh_btn.config(state=tk.DISABLED)
        self.walkable_record_status_label.config(
            text=f"Recording safe tiles... Unique: 1 | Last: ({int(x)}, {int(y)})",
            foreground="green",
        )
        self._refresh_walkable_record_status()
        _log_info("[WALKABLE] Recording started from GUI.")
        threading.Thread(target=self._walkable_record_loop, daemon=True).start()

    def _on_walkable_tile_captured(self, x: int, y: int, count: int):
        if not self._walkable_recording:
            return
        self.walkable_record_status_label.config(
            text=f"Recording safe tiles... Unique: {count} | Last: ({x}, {y})",
            foreground="green",
        )
        self._refresh_walkable_record_status()

    def _unique_walkable_save_path(self, path: Path) -> Path:
        if not path.exists():
            return path
        stem, suffix = path.stem, path.suffix or ".json"
        i = 1
        while True:
            candidate = path.with_name(f"{stem} ({i}){suffix}")
            if not candidate.exists():
                return candidate
            i += 1

    def _on_walkable_record_stop(self):
        if not self._walkable_recording:
            return

        self._walkable_recording = False
        if self._walkable_record_started_at is not None:
            self._walkable_record_last_elapsed_s = max(
                0, int(time.time() - self._walkable_record_started_at)
            )

        self.walkable_record_start_btn.config(state=tk.NORMAL)
        self.walkable_record_stop_btn.config(state=tk.DISABLED)
        self.walkable_map_combo.config(state="readonly")
        self.walkable_refresh_btn.config(state=tk.NORMAL)

        with self._walkable_record_lock:
            tiles = sorted(self._walkable_record_tiles, key=lambda t: (t[0], t[1]))
        if not tiles:
            self.walkable_record_status_label.config(
                text="Recording stopped with 0 tiles; nothing saved.",
                foreground="orange",
            )
            _log_warn("[WALKABLE] Recording stopped with no tiles.")
            return

        default_name = f"walkable-{time.strftime('%Y%m%d-%H%M%S')}"
        entered = simpledialog.askstring(
            "Save Walkable Map",
            "Save map as (name only, .json optional):",
            initialvalue=default_name,
            parent=self.root,
        )
        if entered is None:
            self.walkable_record_status_label.config(
                text="Recording stopped. Save canceled.",
                foreground="orange",
            )
            _log_info("[WALKABLE] Recording save canceled by user.")
            return

        map_name = entered.strip() or default_name
        if not map_name.lower().endswith(".json"):
            map_name = f"{map_name}.json"
        target_dir = APP_BASE_DIR if map_name.lower() == "walkable.json" else WALKABLE_MAPS_DIR
        target_dir.mkdir(parents=True, exist_ok=True)
        save_path = (target_dir / map_name).resolve()
        if save_path.exists():
            overwrite = messagebox.askyesno(
                "Overwrite Map?",
                f"'{save_path.name}' already exists.\nOverwrite it?",
                parent=self.root,
            )
            if not overwrite:
                save_path = self._unique_walkable_save_path(save_path)

        payload = {
            "safe_tiles": [
                {"X": int(xv), "Y": int(yv)}
                for (xv, yv) in tiles
            ]
        }
        try:
            with save_path.open("w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except Exception as e:
            messagebox.showerror("Save Failed", f"Could not save map:\n{e}")
            self.walkable_record_status_label.config(text="Save failed.", foreground="red")
            _log_warn(f"[WALKABLE] Save failed for '{save_path}': {e}")
            return

        self.walkable_record_status_label.config(
            text=f"Saved {len(tiles)} unique tiles to {save_path.name}",
            foreground="green",
        )
        _log_info(f"[WALKABLE] Saved {len(tiles)} unique tiles to '{save_path}'")

        self._refresh_walkable_map_choices()
        self._apply_walkable_map_path(save_path, show_errors=False)

    def _refresh_walkable_record_status(self, now_ts: Optional[float] = None):
        if not hasattr(self, "walkable_record_counter_label"):
            return
        with self._walkable_record_lock:
            tile_count = len(self._walkable_record_tiles)

        if self._walkable_recording and self._walkable_record_started_at is not None:
            now_val = now_ts if now_ts is not None else time.time()
            elapsed = max(0, int(now_val - self._walkable_record_started_at))
            self._walkable_record_last_elapsed_s = elapsed
        else:
            elapsed = int(self._walkable_record_last_elapsed_s)

        mm, ss = divmod(elapsed, 60)
        self._set_label_cached(
            "walkable:record_counter",
            self.walkable_record_counter_label,
            f"Recorded unique tiles: {tile_count}    Elapsed: {mm:02d}:{ss:02d}",
        )

    def _create_walkable_maps_tab(self, parent):
        parent.columnconfigure(0, weight=1)

        ttk.Label(
            parent,
            text="Walkable Maps",
            font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 4))
        ttk.Label(
            parent,
            text="Select maps from walkable_maps/ or record a new map from the GUI.",
            foreground="gray",
        ).grid(row=1, column=0, sticky="w", padx=10, pady=(0, 10))

        picker = ttk.Frame(parent)
        picker.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 8))
        picker.columnconfigure(0, weight=1)

        self.walkable_map_var = tk.StringVar(value="")
        self.walkable_map_combo = ttk.Combobox(
            picker,
            textvariable=self.walkable_map_var,
            state="readonly",
        )
        self.walkable_map_combo.grid(row=0, column=0, sticky="ew")
        self.walkable_map_combo.bind("<<ComboboxSelected>>", self._on_walkable_map_selected)

        self.walkable_refresh_btn = ttk.Button(
            picker,
            text="Refresh",
            command=self._refresh_walkable_map_choices,
        )
        self.walkable_refresh_btn.grid(row=0, column=1, sticky="e", padx=(8, 0))

        self.walkable_active_label = ttk.Label(
            parent,
            text=f"Active: {self._walkable_path.name}",
            foreground="green",
        )
        self.walkable_active_label.grid(row=3, column=0, sticky="w", padx=10, pady=(0, 10))

        recorder = ttk.LabelFrame(parent, text="Map Recorder", padding=10)
        recorder.grid(row=4, column=0, sticky="ew", padx=10, pady=(0, 10))
        recorder.columnconfigure(0, weight=1)

        btn_row = ttk.Frame(recorder)
        btn_row.grid(row=0, column=0, sticky="w")
        self.walkable_record_start_btn = ttk.Button(
            btn_row,
            text="Record New Map",
            command=self._on_walkable_record_start,
        )
        self.walkable_record_start_btn.grid(row=0, column=0, padx=(0, 8))
        self.walkable_record_stop_btn = ttk.Button(
            btn_row,
            text="Stop & Save",
            command=self._on_walkable_record_stop,
            state=tk.DISABLED,
        )
        self.walkable_record_stop_btn.grid(row=0, column=1)

        self.walkable_record_status_label = ttk.Label(
            recorder,
            text="Idle. Press Record New Map to start.",
            foreground="blue",
        )
        self.walkable_record_status_label.grid(row=1, column=0, sticky="w", pady=(8, 2))

        self.walkable_record_counter_label = ttk.Label(
            recorder,
            text="Recorded unique tiles: 0    Elapsed: 00:00",
        )
        self.walkable_record_counter_label.grid(row=2, column=0, sticky="w")

        ttk.Label(
            recorder,
            text="Starting recording will stop the bot, then capture your walked safe tiles.",
            foreground="gray",
        ).grid(row=3, column=0, sticky="w", pady=(8, 0))

        self._refresh_walkable_map_choices()
        self._refresh_walkable_record_status()

    def _refresh_config_file_choices(self):
        if not hasattr(self, "config_file_combo"):
            return

        files = _list_config_files()
        label_to_path: Dict[str, Path] = {}
        labels: List[str] = []
        for p in files:
            label = p.name
            if label in label_to_path:
                label = str(p)
            labels.append(label)
            label_to_path[label] = p
        self._config_paths = label_to_path
        self.config_file_combo["values"] = labels

        active = _get_active_config_file()
        active_label = ""
        for lbl, p in label_to_path.items():
            try:
                if p.resolve() == active.resolve():
                    active_label = lbl
                    break
            except Exception:
                continue

        if not active_label and labels:
            active_label = labels[0]

        self._config_syncing = True
        try:
            self.config_file_var.set(active_label)
        finally:
            self._config_syncing = False

        if active_label and active_label in label_to_path:
            self.config_active_label.config(text=f"Active: {label_to_path[active_label].name}", foreground="green")
        else:
            self.config_active_label.config(text="Active: (none)", foreground="red")

    def _apply_config_file_path(self, path: Path) -> bool:
        try:
            resolved = path.resolve()
            load_settings(str(resolved))
        except Exception as e:
            messagebox.showerror("Config Load Failed", f"Could not load config:\n{e}")
            _log_warn(f"[CONFIG] Failed to load config '{path}': {e}")
            return False

        self._config_syncing = True
        try:
            self.config_file_var.set(resolved.name)
        finally:
            self._config_syncing = False
        self.config_active_label.config(text=f"Active: {resolved.name}", foreground="green")

        if hasattr(self, "manual_map_id_var"):
            self._set_var_cached(
                "var:manual_map_id",
                self.manual_map_id_var,
                (str(START_MAP_ID) if START_MAP_ID is not None else ""),
            )
        self._sync_ui_performance_widgets()
        self._last_auto_loaded_map_id = None
        self._last_map_signature = None
        self._refresh_walkable_map_choices()
        self._refresh_walkable_warning_label()
        _log_info(f"[CONFIG] Active config switched to {resolved}")
        return True

    def _on_config_file_selected(self, _event=None):
        if self._config_syncing:
            return
        selected = self.config_file_var.get().strip()
        target = self._config_paths.get(selected)
        if not target:
            return
        if not self._apply_config_file_path(target):
            self._refresh_config_file_choices()

    def _next_unique_config_path(self, filename: str) -> Path:
        cfg_dir = _config_dir_path()
        name = _normalize_config_name(filename)
        candidate = (cfg_dir / name).resolve()
        if not candidate.exists():
            return candidate
        stem = candidate.stem
        suffix = candidate.suffix or ".json"
        i = 1
        while True:
            attempt = (cfg_dir / f"{stem} ({i}){suffix}").resolve()
            if not attempt.exists():
                return attempt
            i += 1

    def _create_new_config_file(self):
        suggested = f"config-{time.strftime('%Y%m%d-%H%M%S')}"
        entered = simpledialog.askstring(
            "New Config",
            "Name for new config file (.json optional):",
            initialvalue=suggested,
            parent=self.root,
        )
        if entered is None:
            return

        filename = _normalize_config_name(entered)
        cfg_dir = _config_dir_path()
        path = (cfg_dir / filename).resolve()
        if path.exists():
            overwrite = messagebox.askyesno(
                "Overwrite Config?",
                f"'{path.name}' already exists.\nOverwrite it?",
                parent=self.root,
            )
            if not overwrite:
                path = self._next_unique_config_path(filename)

        base_state = copy.deepcopy(_INITIAL_CONFIG_STATE) if _INITIAL_CONFIG_STATE is not None else ConfigState()
        payload = _config_payload_from_state(base_state)
        try:
            with path.open("w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except Exception as e:
            messagebox.showerror("Create Config Failed", f"Could not create config file:\n{e}")
            _log_warn(f"[CONFIG] Failed to create config '{path}': {e}")
            return

        self._refresh_config_file_choices()
        self._apply_config_file_path(path)

    def _create_config_tab(self, parent):
        parent.columnconfigure(0, weight=1)

        ttk.Label(
            parent,
            text="Config Files",
            font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 4))
        ttk.Label(
            parent,
            text="Choose a config to auto-load for this session, or create a clean default config.",
            foreground="gray",
        ).grid(row=1, column=0, sticky="w", padx=10, pady=(0, 10))

        picker = ttk.Frame(parent)
        picker.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 8))
        picker.columnconfigure(0, weight=1)

        self.config_file_var = tk.StringVar(value="")
        self.config_file_combo = ttk.Combobox(
            picker,
            textvariable=self.config_file_var,
            state="readonly",
        )
        self.config_file_combo.grid(row=0, column=0, sticky="ew")
        self.config_file_combo.bind("<<ComboboxSelected>>", self._on_config_file_selected)

        self.config_refresh_btn = ttk.Button(
            picker,
            text="Refresh",
            command=self._refresh_config_file_choices,
        )
        self.config_refresh_btn.grid(row=0, column=1, sticky="e", padx=(8, 0))

        self.config_new_btn = ttk.Button(
            parent,
            text="Create New Config",
            command=self._create_new_config_file,
        )
        self.config_new_btn.grid(row=3, column=0, sticky="w", padx=10, pady=(0, 8))

        self.config_active_label = ttk.Label(parent, text="Active: (none)", foreground="red")
        self.config_active_label.grid(row=4, column=0, sticky="w", padx=10, pady=(0, 8))

        self._refresh_config_file_choices()

    def _bring_to_front(self, *_):
        try:
            self.root.deiconify()
        except Exception:
            pass
        self.root.lift()
        self.root.focus_force()
        self.root.attributes("-topmost", True)
        self.root.after(400, lambda: self.root.attributes("-topmost", False))

    def _ensure_visible(self):
        """If window is off-screen (OS restored weird coords), re-center it."""
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        try:
            g = self.root.geometry()  # "WxH+X+Y"
            size, _, _ = g.partition('+')
            w, _, h = size.partition('x')
            w, h = int(w), int(h)
            parts = g.split('+')
            x = int(parts[1]) if len(parts) > 1 else 100
            y = int(parts[2]) if len(parts) > 2 else 100
        except Exception:
            w, h, x, y = 1280, 760, 100, 100
        off = (x > sw - 40) or (y > sh - 40) or (x + w < 40) or (y + h < 40)
        if off:
            nx = max(0, (sw - w) // 2)
            ny = max(0, (sh - h) // 2)
            self.root.geometry(f"{w}x{h}+{nx}+{ny}")

    def _place_left_center(self):
        """Force the window near the left edge, vertically centered."""
        self.root.update_idletasks()

        w = max(self.root.winfo_width(),  1280)
        h = max(self.root.winfo_height(),  760)

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()

        x = max(0, int(sw * 0.05))
        y = max(0, (sh - h) // 2)

        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _apply_main_tab(self, idx: int) -> None:
        """Show one main panel; toolbar is the only tab navigation (no notebook tab strip)."""
        frames = getattr(self, "_main_tab_frames", None)
        if not frames:
            return
        idx = int(idx)
        for i, f in enumerate(frames):
            if i == idx:
                f.grid(row=0, column=0, sticky="nsew")
            else:
                f.grid_remove()
        self._current_main_tab = idx
        self._sync_nav_styles(idx)

    def _sync_nav_styles(self, idx: int) -> None:
        for i, btn in enumerate(getattr(self, "_nav_buttons", ())):
            try:
                btn.configure(style=("NavActive.TButton" if i == idx else "NavIdle.TButton"))
            except tk.TclError:
                pass

    def _update_vital_bar_widget(self, canvas, fill_id, txt_id, cur, mx, fill_color: str, prefix: str):
        """Draw HP/TP bar: empty/muted trough when no signal; green/blue fill when data present."""
        try:
            w = max(int(canvas.winfo_width()), 8)
            h = 28
        except tk.TclError:
            return
        if cur is None or mx is None:
            canvas.coords(fill_id, 0, 0, 0, h)
            canvas.itemconfig(fill_id, fill="#64748b", outline="")
            canvas.itemconfig(txt_id, text="no signal", fill="#ef4444", font=("Segoe UI", 10, "bold"))
            canvas.itemconfig(txt_id, anchor="center")
            canvas.coords(txt_id, w / 2, h / 2)
            return
        try:
            m_int = int(mx)
            c_int = int(cur)
        except (TypeError, ValueError):
            m_int = 0
            c_int = 0
        if m_int <= 0:
            canvas.coords(fill_id, 0, 0, 0, h)
            canvas.itemconfig(fill_id, fill="#64748b", outline="")
            canvas.itemconfig(txt_id, text="no signal", fill="#ef4444", font=("Segoe UI", 10, "bold"))
            canvas.itemconfig(txt_id, anchor="center")
            canvas.coords(txt_id, w / 2, h / 2)
            return
        pct = max(0.0, min(1.0, float(c_int) / float(m_int)))
        canvas.coords(fill_id, 0, 0, int(w * pct), h)
        canvas.itemconfig(fill_id, fill=fill_color, outline="")
        canvas.itemconfig(txt_id, text=f"{prefix}  {c_int} / {m_int}", fill="#f8fafc", font=("Segoe UI", 10, "bold"))
        canvas.itemconfig(txt_id, anchor="w")
        canvas.coords(txt_id, 12, h / 2)

    def _on_export_settings(self) -> None:
        try:
            src = _get_active_config_file()
            if not src.is_file():
                messagebox.showwarning("Export settings", "No active config file to export.", parent=self.root)
                return
            dest = filedialog.asksaveasfilename(
                parent=self.root,
                title="Export settings",
                defaultextension=".json",
                filetypes=[("JSON", "*.json"), ("All files", "*.*")],
            )
            if not dest:
                return
            shutil.copy2(src, dest)
            messagebox.showinfo("Export settings", f"Exported to:\n{dest}", parent=self.root)
        except Exception as e:
            messagebox.showerror("Export settings", str(e), parent=self.root)

    def _on_import_settings(self) -> None:
        try:
            picked = filedialog.askopenfilename(
                parent=self.root,
                title="Import settings",
                filetypes=[("JSON", "*.json"), ("All files", "*.*")],
            )
            if not picked:
                return
            path = Path(picked).resolve()
            cfg_dir = _config_dir_path().resolve()
            if path.parent != cfg_dir:
                dest = (cfg_dir / path.name).resolve()
                if dest.exists():
                    dest = self._next_unique_config_path(path.name)
                shutil.copy2(path, dest)
            else:
                dest = path
            if not self._apply_config_file_path(dest):
                return
            self._refresh_config_file_choices()
            messagebox.showinfo("Import settings", f"Loaded:\n{dest.name}", parent=self.root)
        except Exception as e:
            messagebox.showerror("Import settings", str(e), parent=self.root)

    def _show_whats_new_if_needed(self) -> None:
        if _whats_new_acknowledged():
            return
        try:
            self._open_whats_new_dialog()
        except Exception as e:
            _log_warn(f"[GUI] What's New dialog failed: {e}")

    def _open_whats_new_dialog(self) -> None:
        """First-run welcome; OK persists ack so this build's splash is not shown again."""
        win = tk.Toplevel(self.root)
        win.title(f"What's New — NSBOT {NSBOT_UI_VERSION}")
        win.configure(bg="#0f1419")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        _apply_tk_window_icon(win, win)

        outer = tk.Frame(win, bg="#0f1419", padx=22, pady=18)
        outer.pack(fill="both", expand=True)

        tk.Label(
            outer,
            text=f"Welcome to NSBOT {NSBOT_UI_VERSION}",
            fg="#f8fafc",
            bg="#0f1419",
            font=("Segoe UI", 17, "bold"),
        ).pack(anchor="w")
        tk.Label(
            outer,
            text="Endless Online 0.50 (March 2026) — what you get in this build",
            fg="#94a3b8",
            bg="#0f1419",
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(4, 12))

        bullets = (
            "Multi-client ready: attach to the correct Endless.exe with --pid / NSBOT_TARGET_PID or the picker flow.\n\n"
            "Map tab Performance panel: control main UI tick, map redraw cadence, and game poll/hook sleep (saved in config).\n\n"
            "Harvest overlay respects the active walkable map — no yellow/green nodes on maps without harvest data.\n\n"
            "Multi-target combat queue plus viewport radius (tile proxy near your character on the minimap).\n\n"
            "Combat aligned with the map: stops shooting phantom or HP-0 mobs; Frida/remove and indexer stay in sync.\n\n"
            "Agent NDJSON debug log (debug-<session>.log) with throttled bursts; turn off with NSBOT_AGENT_DEBUG=0.\n\n"
            "Refreshed flat toolbar/button styling for a cleaner control panel.\n\n"
            "Tuned for EO 0.50 — use per-map walkable JSON and map ID for best pathing and accuracy."
        )
        msg = tk.Text(
            outer,
            wrap="word",
            width=64,
            height=17,
            font=("Segoe UI", 10),
            bg="#1a1f2e",
            fg="#e2e8f0",
            relief="flat",
            highlightthickness=0,
            cursor="arrow",
            padx=10,
            pady=10,
        )
        msg.pack(fill="both", expand=True, pady=(0, 14))
        msg.insert("1.0", bullets)
        msg.config(state="disabled")

        def _ok() -> None:
            _persist_whats_new_ack()
            try:
                win.grab_release()
            except Exception:
                pass
            win.destroy()

        btn_row = tk.Frame(outer, bg="#0f1419")
        btn_row.pack(fill="x")
        ttk.Button(
            btn_row,
            text="OK — don't show this again",
            command=_ok,
            style="success.TButton",
        ).pack(side=tk.RIGHT)
        win.protocol("WM_DELETE_WINDOW", _ok)

        win.update_idletasks()
        try:
            dw = win.winfo_reqwidth()
            dh = win.winfo_reqheight()
            px = int(self.root.winfo_rootx())
            py = int(self.root.winfo_rooty())
            pw = int(self.root.winfo_width())
            ph = int(self.root.winfo_height())
            x = max(0, px + (pw - dw) // 2)
            y = max(0, py + (ph - dh) // 2)
            win.geometry(f"+{x}+{y}")
        except Exception:
            pass

    def _show_credits_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Credits")
        dlg.transient(self.root)
        _apply_tk_window_icon(dlg, self)
        dlg.resizable(True, True)
        body = ttk.Frame(dlg, padding=12)
        body.pack(fill="both", expand=True)
        txt = tk.Text(
            body,
            wrap="word",
            width=64,
            height=12,
            font=("Segoe UI", 10),
            bg="#1a1f2e",
            fg="#e2e8f0",
            insertbackground="#e2e8f0",
            relief="flat",
        )
        txt.pack(fill="both", expand=True, pady=(0, 10))
        lines = (
            f"NSBOT {NSBOT_UI_VERSION} — Endless Online 0.50 (March 2026)\n\n"
            "Cera (github) https://github.com/ceraeor/Endless-Online-Recharged-AOB-Bot\n\n"
            "Bader (github) https://github.com/imbader\n\n"
            f"UI version {NSBOT_UI_VERSION} END OF DIALOG\n"
        )
        txt.insert("1.0", lines)
        txt.config(state="disabled")
        ttk.Button(body, text="Close", command=dlg.destroy).pack(anchor="e")

    def create_widgets(self):
        self.root.geometry("1280x760")
        self.root.minsize(1040, 640)
        self.root.rowconfigure(2, weight=1)
        self.root.columnconfigure(0, weight=1)

        PADX, PADY = (8, 8), (6, 6)

        toolbar = ttk.Frame(self.root)
        toolbar.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))

        nav_wrap = ttk.Frame(toolbar, style="TFrame")
        nav_wrap.pack(side=tk.LEFT)
        self._nav_buttons = []
        nav_labels = (
            "Dashboard",
            "Botting",
            "Harvesting",
            "Healing",
            "NPCs",
            "Map",
            "Settings",
        )
        for i, lbl in enumerate(nav_labels):
            b = ttk.Button(
                nav_wrap,
                text=lbl,
                style="NavIdle.TButton",
                command=lambda j=i: self._apply_main_tab(j),
            )
            b.grid(row=0, column=i, padx=(0, 3), sticky="ns")
            self._nav_buttons.append(b)

        bot_control_bar = ttk.LabelFrame(self.root, text=f"NSBOT {NSBOT_UI_VERSION} — Session", padding=(12, 8))
        bot_control_bar.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 6))
        bot_row = ttk.Frame(bot_control_bar)
        bot_row.pack(fill="x")
        self.start_bot_button = ttk.Button(
            bot_row,
            text="Start",
            command=self.on_start_bot,
            style="success.TButton",
            width=10,
        )
        self.start_bot_button.pack(side=tk.LEFT, padx=(0, 8))
        self.stop_bot_button = ttk.Button(
            bot_row,
            text="Stop",
            command=self.on_stop_bot,
            style="danger.TButton",
            state=tk.DISABLED,
            width=10,
        )
        self.stop_bot_button.pack(side=tk.LEFT, padx=(0, 12))
        self.bot_status_label = ttk.Label(bot_row, text="Status: STOPPED", foreground="red")
        self.bot_status_label.pack(side=tk.LEFT, padx=(6, 0))

        self._main_content = ttk.Frame(self.root)
        self._main_content.grid(row=2, column=0, sticky="nsew", padx=0, pady=(0, 6))
        self._main_content.rowconfigure(0, weight=1)
        self._main_content.columnconfigure(0, weight=1)
        self._main_tab_frames = []
        self._current_main_tab = 0

        def add_section(parent, title):
            """Create a styled section with consistent padding and professional appearance."""
            outer = ttk.Frame(parent, style="TFrame")
            outer.grid(sticky="ew", padx=PADX, pady=PADY)
            outer.columnconfigure(0, weight=1)
            outer.rowconfigure(0, weight=1)

            inner = ttk.LabelFrame(outer, text=title, padding=10)
            inner.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
            inner.columnconfigure(0, weight=1)

            return inner

        dash_root = ttk.Frame(self._main_content)
        self._main_tab_frames.append(dash_root)
        dash_root.columnconfigure(0, weight=1)
        right = dash_root
        right.rowconfigure(0, weight=0)
        right.rowconfigure(1, weight=0)
        right.rowconfigure(2, weight=0)
        right.rowconfigure(3, weight=0)
        right.rowconfigure(4, weight=1)
        right.columnconfigure(0, weight=1)
        right.grid_rowconfigure(4, minsize=200)

        botting_scroll = ScrollableFrame(self._main_content)
        self._main_tab_frames.append(botting_scroll)
        botting = botting_scroll.interior
        botting.grid_columnconfigure(0, weight=1)
        botting_wrap = ttk.Frame(botting)
        botting_wrap.grid(sticky="nsew")
        botting_wrap.columnconfigure(0, weight=1)
        botting_wrap.columnconfigure(1, weight=1)
        botting_left = ttk.Frame(botting_wrap)
        botting_left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        botting_right = ttk.Frame(botting_wrap)
        botting_right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        botting_left.columnconfigure(0, weight=1)
        botting_right.columnconfigure(0, weight=1)

        harvesting_scroll = ScrollableFrame(self._main_content)
        self._main_tab_frames.append(harvesting_scroll)
        harvesting = harvesting_scroll.interior

        healing_scroll = ScrollableFrame(self._main_content)
        self._main_tab_frames.append(healing_scroll)
        healing = healing_scroll.interior

        npc_scroll = ScrollableFrame(self._main_content)
        self._main_tab_frames.append(npc_scroll)
        npc_body = npc_scroll.interior

        map_tab_root = ttk.Frame(self._main_content)
        self._main_tab_frames.append(map_tab_root)
        map_tab_root.columnconfigure(0, weight=1)
        map_tab_root.rowconfigure(0, weight=1)

        settings_scroll = ScrollableFrame(self._main_content)
        self._main_tab_frames.append(settings_scroll)
        settings_body = settings_scroll.interior
        settings_body.columnconfigure(0, weight=1)

        srow = 0
        hk_holder = ttk.Frame(settings_body)
        hk_holder.grid(row=srow, column=0, sticky="ew", padx=PADX, pady=(8, 4))
        hk_holder.columnconfigure(0, weight=1)
        self._create_hotkeys_tab(hk_holder)
        srow += 1

        wm_holder = ttk.Frame(settings_body)
        wm_holder.grid(row=srow, column=0, sticky="ew", padx=PADX, pady=(8, 4))
        wm_holder.columnconfigure(0, weight=1)
        self._create_walkable_maps_tab(wm_holder)
        srow += 1

        cfg_holder = ttk.Frame(settings_body)
        cfg_holder.grid(row=srow, column=0, sticky="ew", padx=PADX, pady=(8, 4))
        cfg_holder.columnconfigure(0, weight=1)
        self._create_config_tab(cfg_holder)
        srow += 1

        settings_actions = ttk.LabelFrame(settings_body, text="Import / Export", padding=10)
        settings_actions.grid(row=srow, column=0, sticky="ew", padx=PADX, pady=(12, 6))
        srow += 1
        act_row = ttk.Frame(settings_actions)
        act_row.pack(anchor="w")
        ttk.Button(act_row, text="Export settings…", command=self._on_export_settings).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(act_row, text="Import settings…", command=self._on_import_settings).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(act_row, text="Credits", command=self._show_credits_dialog, style="secondary.TButton").pack(side=tk.LEFT)

        self.settings_version_lbl = ttk.Label(
            settings_body,
            text=f"NSBOT {NSBOT_UI_VERSION} · EO 0.50 Mar 2026",
            style="Muted.TLabel",
        )
        self.settings_version_lbl.grid(row=srow, column=0, sticky="e", padx=PADX, pady=(8, 12))

        self._main_tab_dashboard = 0
        self._main_tab_botting = 1
        self._main_tab_harvesting = 2
        self._main_tab_healing = 3
        self._main_tab_npcs = 4
        self._main_tab_map = 5
        self._main_tab_settings = 6

        sit = add_section(botting_right, "Sit Timer Configuration")
        ttk.Label(sit, text="Sit (seconds):").grid(row=0, column=0, sticky="w")
        self.sit_timer_var = tk.StringVar(value=str(SIT_TIMER_SECONDS))
        e = ttk.Entry(sit, textvariable=self.sit_timer_var, width=8)
        e.grid(row=0, column=1, sticky="w", padx=(8,0))
        e.bind("<FocusOut>", self.on_sit_timer_change)
        e.bind("<Return>",   self.on_sit_timer_change)
        self.sit_timer_status = ttk.Label(sit, text=f"Current: {SIT_TIMER_SECONDS}s", foreground="red")
        self.sit_timer_status.grid(row=1, column=0, columnspan=2, sticky="w", pady=(5,0))

        stale = add_section(botting_left, "Stale NPC")
        ttk.Label(stale, text="NPC cleanup timer (seconds):").grid(row=0, column=0, sticky="w")
        self.last_moved_timer_var = tk.StringVar(value=str(LAST_MOVED_TIMER_SECONDS))
        e2 = ttk.Entry(stale, textvariable=self.last_moved_timer_var, width=8)
        e2.grid(row=0, column=1, sticky="w", padx=(8,0))
        e2.bind("<FocusOut>", self.on_last_moved_timer_change)
        e2.bind("<Return>",   self.on_last_moved_timer_change)
        self.last_moved_timer_status = ttk.Label(stale, text=f"Current: {LAST_MOVED_TIMER_SECONDS}s", foreground="red")
        self.last_moved_timer_status.grid(row=1, column=0, columnspan=2, sticky="w", pady=(5,0))

        sanity = add_section(botting_left, "NPC refresh and progress panic")
        self.npc_periodic_reload_var = tk.BooleanVar(value=NPC_PERIODIC_RELOAD_ENABLE)
        ttk.Checkbutton(
            sanity,
            text="Periodic NPC reload (purge stale + clear map NPCs, throttled)",
            variable=self.npc_periodic_reload_var,
            command=self.on_npc_periodic_reload_toggle,
        ).grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(sanity, text="Reload interval (s):").grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.npc_periodic_reload_s_var = tk.StringVar(value=str(NPC_PERIODIC_RELOAD_S))
        san_e1 = ttk.Entry(sanity, textvariable=self.npc_periodic_reload_s_var, width=6)
        san_e1.grid(row=1, column=1, sticky="w", padx=(6, 12), pady=(4, 0))
        san_e1.bind("<FocusOut>", self.on_npc_periodic_reload_s_change)
        san_e1.bind("<Return>", self.on_npc_periodic_reload_s_change)
        ttk.Label(sanity, text="Min gap between reloads (s):").grid(row=1, column=2, sticky="w", pady=(4, 0))
        self.npc_reload_min_gap_var = tk.StringVar(value=str(NPC_RELOAD_MIN_GAP_S))
        san_e2 = ttk.Entry(sanity, textvariable=self.npc_reload_min_gap_var, width=6)
        san_e2.grid(row=1, column=3, sticky="w", padx=(6, 0), pady=(4, 0))
        san_e2.bind("<FocusOut>", self.on_npc_reload_min_gap_change)
        san_e2.bind("<Return>", self.on_npc_reload_min_gap_change)
        self.xp_panic_enable_var = tk.BooleanVar(value=XP_PANIC_ENABLE)
        ttk.Checkbutton(
            sanity,
            text="XP/HP progress panic (reload + walk to Start tile + resume if stalled)",
            variable=self.xp_panic_enable_var,
            command=self.on_xp_panic_enable_toggle,
        ).grid(row=2, column=0, columnspan=4, sticky="w", pady=(6, 0))
        ttk.Label(sanity, text="No progress threshold (s):").grid(row=3, column=0, sticky="w", pady=(4, 0))
        self.xp_panic_no_progress_var = tk.StringVar(value=str(XP_PANIC_NO_PROGRESS_S))
        san_e3 = ttk.Entry(sanity, textvariable=self.xp_panic_no_progress_var, width=6)
        san_e3.grid(row=3, column=1, sticky="w", padx=(6, 0), pady=(4, 0))
        san_e3.bind("<FocusOut>", self.on_xp_panic_no_progress_change)
        san_e3.bind("<Return>", self.on_xp_panic_no_progress_change)
        self.sanity_status = ttk.Label(
            sanity,
            text=(
                f"Reload every {NPC_PERIODIC_RELOAD_S}s (gap >= {NPC_RELOAD_MIN_GAP_S}s); "
                f"panic after {XP_PANIC_NO_PROGRESS_S}s without XP gain or target HP drop"
            ),
            foreground="red",
            wraplength=440,
            justify="left",
        )
        self.sanity_status.grid(row=4, column=0, columnspan=4, sticky="w", pady=(6, 0))

        range_f = add_section(botting_left, "Weapon & range")
        range_f.columnconfigure(1, weight=1)
        ttk.Label(range_f, text="Weapon preset:", style="Muted.TLabel").grid(row=0, column=0, sticky="nw", pady=(2, 0))
        self.weapon_mode_combo = ttk.Combobox(
            range_f,
            state="readonly",
            style="Weapon.TCombobox",
            values=[lbl for lbl, _ in WEAPON_PRESET_CHOICES],
            width=34,
        )
        self.weapon_mode_combo.set(_weapon_label_for_mode(WEAPON_MODE))
        self.weapon_mode_combo.grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=(0, 2))
        self.weapon_mode_combo.bind("<<ComboboxSelected>>", self.on_weapon_mode_change)
        self.weapon_mode_status = ttk.Label(
            range_f,
            text="",
            foreground=("#94a3b8" if DARK_MODE else "#64748b"),
            wraplength=440,
            justify="left",
        )
        self.weapon_mode_status.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 6))

        self.combat_dash_enabled_var = tk.BooleanVar(value=COMBAT_DASH_ENABLED)
        ttk.Checkbutton(
            range_f,
            text="Dash (F2): priority mobs only; ~2-tile cardinal skip when far (bind F2 in-game)",
            variable=self.combat_dash_enabled_var,
            command=self.on_combat_dash_toggle,
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))

        dash_params = ttk.Frame(range_f)
        dash_params.grid(row=3, column=0, columnspan=2, sticky="w", pady=(2, 0))
        ttk.Label(dash_params, text="Dash min tiles:").grid(row=0, column=0, sticky="w")
        self.combat_dash_min_var = tk.StringVar(value=str(COMBAT_DASH_MIN_TILES))
        dmin_e = ttk.Entry(dash_params, textvariable=self.combat_dash_min_var, width=5)
        dmin_e.grid(row=0, column=1, sticky="w", padx=(6, 14))
        dmin_e.bind("<FocusOut>", self.on_combat_dash_min_change)
        dmin_e.bind("<Return>", self.on_combat_dash_min_change)
        ttk.Label(dash_params, text="Cooldown (s):").grid(row=0, column=2, sticky="w")
        self.combat_dash_cooldown_var = tk.StringVar(value=str(COMBAT_DASH_COOLDOWN_S))
        dcd_e = ttk.Entry(dash_params, textvariable=self.combat_dash_cooldown_var, width=6)
        dcd_e.grid(row=0, column=3, sticky="w", padx=(6, 0))
        dcd_e.bind("<FocusOut>", self.on_combat_dash_cooldown_change)
        dcd_e.bind("<Return>", self.on_combat_dash_cooldown_change)

        self.combat_dash_status = ttk.Label(
            range_f,
            text=(
                f"Dash: {'on' if COMBAT_DASH_ENABLED else 'off'}, "
                f"min {COMBAT_DASH_MIN_TILES} tiles, {COMBAT_DASH_COOLDOWN_S}s, key {COMBAT_DASH_KEY}"
            ),
            foreground="red",
        )
        self.combat_dash_status.grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))

        self.combat_sticky_target_var = tk.BooleanVar(value=COMBAT_STICKY_TARGET)
        self.combat_sticky_target_cb = ttk.Checkbutton(
            range_f,
            text="Bow / ranged: sticky standoff after first CTRL (combat always finishes current mob if still valid)",
            variable=self.combat_sticky_target_var,
            command=self.on_combat_sticky_target_toggle,
        )
        self.combat_sticky_target_cb.grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self._sync_weapon_dependent_widgets()

        players_live = add_section(botting_right, "Other Players (Live)")
        self.other_players_summary = ttk.Label(players_live, text="Active: 0", foreground="red")
        self.other_players_summary.grid(row=0, column=0, sticky="w", pady=(0,4))

        players_live_wrap = ttk.Frame(players_live)
        players_live_wrap.grid(row=1, column=0, sticky="nsew")
        players_live_wrap.columnconfigure(0, weight=1)
        players_live_wrap.rowconfigure(0, weight=1)

        self.other_players_tree = ttk.Treeview(
            players_live_wrap,
            columns=("name", "level", "facing", "x", "y"),
            show="headings",
            height=6,
        )
        self.other_players_tree.heading("name", text="Name")
        self.other_players_tree.heading("level", text="Lvl")
        self.other_players_tree.heading("facing", text="Face")
        self.other_players_tree.heading("x", text="X")
        self.other_players_tree.heading("y", text="Y")
        self.other_players_tree.column("name", width=130, anchor="w")
        self.other_players_tree.column("level", width=45, anchor="center")
        self.other_players_tree.column("facing", width=45, anchor="center")
        self.other_players_tree.column("x", width=45, anchor="center")
        self.other_players_tree.column("y", width=45, anchor="center")
        self.other_players_tree.grid(row=0, column=0, sticky="nsew")

        players_live_sb = ttk.Scrollbar(players_live_wrap, orient="vertical", command=self.other_players_tree.yview)
        players_live_sb.grid(row=0, column=1, sticky="ns")
        self.other_players_tree.configure(yscrollcommand=players_live_sb.set)
        self._other_player_row_ids = {}

        player_avoid = add_section(botting_right, "Player Avoidance")
        self.avoid_players_var = tk.BooleanVar(value=AVOID_OTHER_PLAYERS)
        ttk.Checkbutton(
            player_avoid,
            text="Avoid other players (stay 1 tile away)",
            variable=self.avoid_players_var,
            command=self.on_avoid_players_toggle
        ).grid(row=0, column=0, sticky="w")

        self.protection_status = ttk.Label(player_avoid, text="Protection: ENABLED", foreground="green")
        self.protection_status.grid(row=1, column=0, sticky="w", pady=(6,2))

        ttk.Checkbutton(
            player_avoid,
            text="Disable protected NPCs (boss mode)",
            variable=self.ignore_prot_var,
            command=self.on_protection_toggle
        ).grid(row=2, column=0, sticky="w")

        home_toggle = add_section(botting_right, "Home Routine (Run After Kill)")
        self.home_toggle_var = tk.BooleanVar(value=RUN_HOME_AFTER_KILL)
        ttk.Checkbutton(home_toggle, text="Enable (Bossing)",
                        variable=self.home_toggle_var, command=self.on_home_toggle).grid(row=0, column=0, sticky="w")

        ttk.Label(home_toggle, text="Enable early stand-up when NPCs detected:").grid(row=1, column=0, sticky="w", pady=(6,0))
        ttk.Checkbutton(home_toggle, text="Enable",
                        variable=self.boss_aggro_var,
                        command=self.on_boss_aggro_toggle).grid(row=1, column=1, sticky="w", padx=(10,0), pady=(6,0))
        self.boss_aggro_status = ttk.Label(
            home_toggle,
            text=("Status: ENABLED" if self.boss_aggro_var.get() else "Status: DISABLED"),
            foreground=("green" if self.boss_aggro_var.get() else "red")
        )
        self.boss_aggro_status.grid(row=2, column=0, columnspan=2, sticky="w", pady=(5,0))

        ttk.Label(home_toggle, text="F5 taps after F11:").grid(row=3, column=0, sticky="w", pady=(6,0))
        self.f5_taps_var = tk.StringVar(value=str(F5_TAP_COUNT))
        f5_entry = ttk.Entry(home_toggle, textvariable=self.f5_taps_var, width=8)
        f5_entry.grid(row=3, column=1, sticky="w", padx=(10,0))
        f5_entry.bind("<FocusOut>", self.on_f5_taps_change)
        f5_entry.bind("<Return>",   self.on_f5_taps_change)
        self.f5_taps_status = ttk.Label(home_toggle, text=f"Current: {F5_TAP_COUNT}", foreground="red")
        self.f5_taps_status.grid(row=4, column=0, columnspan=2, sticky="w", pady=(3,0))

        ttk.Label(home_toggle, text="Wander timeout (s) before going Home:").grid(row=5, column=0, sticky="w", pady=(6,0))
        self.wander_timeout_var = tk.StringVar(value=str(WANDER_TIMEOUT_S))
        wander_entry = ttk.Entry(home_toggle, textvariable=self.wander_timeout_var, width=8)
        wander_entry.grid(row=5, column=1, sticky="w", padx=(10,0))
        wander_entry.bind("<FocusOut>", self.on_wander_timeout_change)
        wander_entry.bind("<Return>",   self.on_wander_timeout_change)
        self.wander_timeout_status = ttk.Label(home_toggle, text=f"Current: {WANDER_TIMEOUT_S}s", foreground="red")
        self.wander_timeout_status.grid(row=6, column=0, columnspan=2, sticky="w", pady=(3,0))

        ttk.Label(home_toggle, text="Go Home after N kills:").grid(row=7, column=0, sticky="w", pady=(6,0))
        self.kills_per_home_var = tk.StringVar(value=str(HOME_AFTER_KILLS_N))
        kills_entry = ttk.Entry(home_toggle, textvariable=self.kills_per_home_var, width=8)
        kills_entry.grid(row=7, column=1, sticky="w", padx=(10,0))
        kills_entry.bind("<FocusOut>", self.on_kills_per_home_change)
        kills_entry.bind("<Return>",   self.on_kills_per_home_change)
        self.kills_per_home_status = ttk.Label(home_toggle, text=f"Current: {HOME_AFTER_KILLS_N}", foreground="red")
        self.kills_per_home_status.grid(row=8, column=0, columnspan=2, sticky="w", pady=(3,0))

        ttk.Label(home_toggle, text="HP emergency home:").grid(row=9, column=0, sticky="w", pady=(8,0))

        self.hp_home_toggle_var = tk.BooleanVar(value=HP_HOME_ENABLED)
        ttk.Checkbutton(
            home_toggle,
            text="Use HP to trigger Home",
            variable=self.hp_home_toggle_var,
            command=self.on_hp_home_toggle
        ).grid(row=9, column=1, sticky="w", padx=(10,0), pady=(8,0))

        ttk.Label(home_toggle, text="Go Home below HP (%):").grid(row=10, column=0, sticky="w", pady=(4,0))
        self.hp_home_low_var = tk.StringVar(value=str(int(HP_HOME_LOW_PCT)))
        low_entry = ttk.Entry(home_toggle, textvariable=self.hp_home_low_var, width=8)
        low_entry.grid(row=10, column=1, sticky="w", padx=(10,0))
        low_entry.bind("<FocusOut>", self.on_hp_home_thresholds_change)
        low_entry.bind("<Return>",   self.on_hp_home_thresholds_change)

        ttk.Label(home_toggle, text="Stand up above HP (%):").grid(row=11, column=0, sticky="w", pady=(4,0))
        self.hp_home_high_var = tk.StringVar(value=str(int(HP_HOME_HIGH_PCT)))
        high_entry = ttk.Entry(home_toggle, textvariable=self.hp_home_high_var, width=8)
        high_entry.grid(row=11, column=1, sticky="w", padx=(10,0))
        high_entry.bind("<FocusOut>", self.on_hp_home_thresholds_change)
        high_entry.bind("<Return>",   self.on_hp_home_thresholds_change)

        self.hp_home_status = ttk.Label(
            home_toggle,
            text=f"Trigger < {int(HP_HOME_LOW_PCT)}%, stand at >= {int(HP_HOME_HIGH_PCT)}%",
            foreground="red"
        )
        self.hp_home_status.grid(row=12, column=0, columnspan=2, sticky="w", pady=(3,0))

        ttk.Label(home_toggle, text="Home coordinates:").grid(row=13, column=0, sticky="w", pady=(8,0))
        coords_row = ttk.Frame(home_toggle)
        coords_row.grid(row=14, column=0, columnspan=2, sticky="w", pady=(2,0))
        ttk.Label(coords_row, text="X:").grid(row=0, column=0, sticky="w")
        self.home_x_var = tk.StringVar(value=str(HOME_POS[0]))
        ttk.Entry(coords_row, textvariable=self.home_x_var, width=6).grid(row=0, column=1, sticky="w", padx=(5,0))
        ttk.Label(coords_row, text="Y:").grid(row=0, column=2, sticky="w", padx=(10,0))
        self.home_y_var = tk.StringVar(value=str(HOME_POS[1]))
        ttk.Entry(coords_row, textvariable=self.home_y_var, width=6).grid(row=0, column=3, sticky="w", padx=(5,0))
        ttk.Button(coords_row, text="Apply",            command=self.on_home_change).grid(row=0, column=4, sticky="w", padx=(10,0))
        ttk.Button(coords_row, text="Set from current", command=self.set_home_from_current).grid(row=0, column=5, sticky="w", padx=(5,0))
        self.home_status = ttk.Label(home_toggle, text=f"Current: ({HOME_POS[0]}, {HOME_POS[1]})", foreground="red")
        self.home_status.grid(row=15, column=0, columnspan=2, sticky="w", pady=(5,0))

        npc = add_section(npc_body, "NPC Target Management")
        npc.rowconfigure(0, weight=1)
        npc.columnconfigure(0, weight=1)
        npc_hsplit = ttk.Frame(npc)
        npc_hsplit.grid(row=0, column=0, sticky="nsew")
        npc_hsplit.columnconfigure(0, weight=1)
        npc_hsplit.columnconfigure(1, weight=1)
        npc_hsplit.rowconfigure(0, weight=1)

        npc_left = ttk.Frame(npc_hsplit)
        npc_left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        npc_left.columnconfigure(1, weight=1)
        npc_right = ttk.Frame(npc_hsplit)
        npc_right.grid(row=0, column=1, sticky="nsew")

        ttk.Label(npc_left, text="Add NPC ID:").grid(row=0, column=0, sticky="w")
        self.add_npc_var = tk.StringVar()
        add_npc_entry = ttk.Entry(npc_left, textvariable=self.add_npc_var, width=8)
        add_npc_entry.grid(row=0, column=1, sticky="w", padx=(5, 0))
        add_npc_entry.bind("<Return>", self.add_npc_target)
        ttk.Button(npc_left, text="Add", command=self.add_npc_target).grid(row=0, column=2, sticky="w", padx=(5, 0))

        ttk.Label(npc_left, text="Remove NPC ID:").grid(row=1, column=0, sticky="w", pady=(5, 0))
        self.remove_npc_var = tk.StringVar()
        remove_npc_entry = ttk.Entry(npc_left, textvariable=self.remove_npc_var, width=8)
        remove_npc_entry.grid(row=1, column=1, sticky="w", padx=(5, 0), pady=(5, 0))
        remove_npc_entry.bind("<Return>", self.remove_npc_target)
        ttk.Button(npc_left, text="Remove", command=self.remove_npc_target).grid(row=1, column=2, sticky="w", padx=(5, 0), pady=(5, 0))
        ttk.Button(npc_left, text="Reset NPC ID", command=self.reset_npc_targets).grid(row=1, column=3, sticky="w", padx=(5, 0), pady=(5, 0))

        ttk.Label(npc_left, text="Current targets:").grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.targets_display = ttk.Label(npc_left, text="", foreground="green")
        self.targets_display.grid(row=2, column=1, columnspan=3, sticky="w", pady=(6, 0))

        priority_summary = ttk.Frame(npc_left)
        priority_summary.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(8, 0))
        priority_summary.columnconfigure(1, weight=1)
        ttk.Label(priority_summary, text="Priority order:").grid(row=0, column=0, sticky="w")
        self.priority_display = ttk.Label(priority_summary, text="No priority targets", foreground="#9ca3af")
        self.priority_display.grid(row=0, column=1, sticky="w", padx=(6, 0))
        self.priority_button = ttk.Button(priority_summary, text="Set Priorities", command=self.toggle_priority_editor)
        self.priority_button.grid(row=0, column=2, sticky="e", padx=(6, 0))

        digit_validator = self.root.register(lambda P: P.isdigit() or P == "")
        self.priority_editor = ttk.Frame(npc_left)
        self.priority_editor.grid(row=4, column=0, columnspan=4, sticky="ew", pady=(4, 0))
        self.priority_editor.columnconfigure(1, weight=1)
        self.priority_editor_visible = False
        self.priority_vars = [tk.StringVar(), tk.StringVar(), tk.StringVar()]
        prio_labels = ["1st (highest)", "2nd", "3rd"]
        for idx, label in enumerate(prio_labels):
            ttk.Label(self.priority_editor, text=f"{label}:").grid(row=idx, column=0, sticky="w", pady=(2, 0))
            entry = ttk.Entry(
                self.priority_editor,
                textvariable=self.priority_vars[idx],
                width=10,
                validate="key",
                validatecommand=(digit_validator, "%P"),
            )
            entry.grid(row=idx, column=1, sticky="w", padx=(6, 0), pady=(2, 0))
        ttk.Button(
            self.priority_editor,
            text="Save Priorities",
            command=self.save_priority_targets,
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 4))
        self.priority_editor.grid_remove()
        self._update_priority_display()

        npc_right.rowconfigure(1, weight=1)
        npc_right.columnconfigure(0, weight=1)
        prox_row = ttk.Frame(npc_right)
        prox_row.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Label(prox_row, text="Nearby NPCs — range:", font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.nearby_npc_proximity_var = tk.StringVar(value="Close — ~3 tiles")
        self.nearby_npc_proximity_combo = ttk.Combobox(
            prox_row,
            textvariable=self.nearby_npc_proximity_var,
            values=(
                "Close — ~3 tiles",
                "Far — ~6 tiles",
                "Even further — ~20 tiles",
            ),
            state="readonly",
            width=22,
        )
        self.nearby_npc_proximity_combo.pack(side=tk.LEFT, padx=(8, 0))
        self.nearby_npc_proximity_combo.bind("<<ComboboxSelected>>", self._on_nearby_npc_proximity_change)

        nearby_wrap = ttk.Frame(npc_right)
        nearby_wrap.grid(row=1, column=0, sticky="nsew")
        nearby_wrap.rowconfigure(0, weight=1)
        nearby_wrap.columnconfigure(0, weight=1)
        self.nearby_npc_canvas = tk.Canvas(
            nearby_wrap,
            height=280,
            highlightthickness=0,
            bg="#0f172a",
        )
        self.nearby_npc_canvas.grid(row=0, column=0, sticky="nsew")
        self.nearby_npc_scroll = ttk.Scrollbar(npc_right, orient="vertical", command=self.nearby_npc_canvas.yview)
        self.nearby_npc_scroll.grid(row=1, column=1, sticky="ns")
        self.nearby_npc_canvas.configure(yscrollcommand=self.nearby_npc_scroll.set)
        self.nearby_npc_inner = tk.Frame(self.nearby_npc_canvas, bg="#0f172a")
        self._nearby_npc_canvas_win = self.nearby_npc_canvas.create_window((0, 0), window=self.nearby_npc_inner, anchor="nw")

        def _nearby_inner_cfg(_event=None):
            self.nearby_npc_canvas.configure(scrollregion=self.nearby_npc_canvas.bbox("all"))
            try:
                self.nearby_npc_canvas.itemconfigure(self._nearby_npc_canvas_win, width=self.nearby_npc_canvas.winfo_width())
            except tk.TclError:
                pass

        self.nearby_npc_inner.bind("<Configure>", _nearby_inner_cfg)

        def _nearby_cv_cfg(event):
            try:
                self.nearby_npc_canvas.itemconfigure(self._nearby_npc_canvas_win, width=event.width)
            except tk.TclError:
                pass

        self.nearby_npc_canvas.bind("<Configure>", _nearby_cv_cfg)

        def _nearby_wheel(event):
            try:
                d = int(-1 * (event.delta / 120)) if event.delta else 0
            except Exception:
                d = 0
            if d:
                self.nearby_npc_canvas.yview_scroll(d, "units")

        self.nearby_npc_canvas.bind("<MouseWheel>", _nearby_wheel)
        self.nearby_npc_inner.bind("<MouseWheel>", _nearby_wheel)

        ttk.Label(
            npc_right,
            text="Hover a row for actions. Name from client when available.",
            font=("Segoe UI", 8),
            foreground="#6b7280",
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))

        harv = add_section(harvesting, "Harvest Mode (saved per character in config)")
        self.harvest_profile_label = ttk.Label(harv, text="Profile: (log in / wait for name)", foreground="#9ca3af")
        self.harvest_profile_label.grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, 4))
        harv_btns = ttk.Frame(harv)
        harv_btns.grid(row=1, column=0, columnspan=6, sticky="ew", pady=(2, 6))
        self.harv_start = ttk.Button(harv_btns, text="Start Harvest", command=self.on_harvest_start)
        self.harv_stop = ttk.Button(harv_btns, text="Stop Harvest", command=self.on_harvest_stop, state=tk.DISABLED)
        self.harv_start.grid(row=0, column=0, padx=(0, 4))
        self.harv_stop.grid(row=0, column=1, padx=(0, 12))
        self.harv_random_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            harv_btns,
            text="Randomize (unused)",
            variable=self.harv_random_var,
            command=self.on_harvest_random_toggle,
        ).grid(row=0, column=2, padx=(0, 12))
        self.harv_intelligent_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(harv_btns, text="Smart (respawn)", variable=self.harv_intelligent_var, command=self.on_harvest_intelligent_toggle).grid(
            row=0, column=3, padx=(0, 0)
        )

        self.harvest_dash_frame = ttk.Frame(harv)
        self.harvest_dash_frame.grid(row=2, column=0, columnspan=6, sticky="w", pady=(0, 4))
        ttk.Label(
            self.harvest_dash_frame,
            text="Dash (F2) min tiles to goal (Chebyshev):",
            foreground="#9ca3af",
        ).grid(row=0, column=0, sticky="w")
        self.harv_dash_min_var = tk.StringVar(value=str(COMBAT_DASH_MIN_TILES))
        self.harv_dash_min_entry = ttk.Entry(self.harvest_dash_frame, textvariable=self.harv_dash_min_var, width=5)
        self.harv_dash_min_entry.grid(row=0, column=1, sticky="w", padx=(6, 12))
        self.harv_dash_min_entry.bind("<FocusOut>", self.on_harvest_dash_min_change)
        self.harv_dash_min_entry.bind("<Return>", self.on_harvest_dash_min_change)
        ttk.Label(
            self.harvest_dash_frame,
            text="(Uses combat Dash key & cooldown; only when Dash is enabled.)",
            foreground="#6b7280",
            font=("Segoe UI", 8),
        ).grid(row=0, column=2, sticky="w")

        ttk.Label(harv, text="X:").grid(row=3, column=0, sticky="w", padx=(0, 2))
        self.harv_x_var = tk.StringVar()
        ttk.Entry(harv, textvariable=self.harv_x_var, width=6).grid(row=3, column=1, sticky="w", padx=(0, 10))
        ttk.Label(harv, text="Y:").grid(row=3, column=2, sticky="w", padx=(0, 2))
        self.harv_y_var = tk.StringVar()
        ttk.Entry(harv, textvariable=self.harv_y_var, width=6).grid(row=3, column=3, sticky="w", padx=(0, 10))
        ttk.Label(harv, text="Type:").grid(row=3, column=4, sticky="w", padx=(0, 2))
        self.harv_type_var = tk.StringVar(value="mine")
        ttk.Combobox(
            harv, textvariable=self.harv_type_var, width=8, state="readonly", values=["click", "mine", "chop"]
        ).grid(row=3, column=5, sticky="w")

        self.harv_add = ttk.Button(harv, text="Add Node", command=self.on_harvest_add)
        self.harv_add.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(6, 4), padx=(0, 4))
        self.harv_remove = ttk.Button(harv, text="Remove Selected", command=self.on_harvest_remove)
        self.harv_remove.grid(row=4, column=2, columnspan=2, sticky="ew", pady=(6, 4), padx=(0, 4))
        self.harv_fetch_front = ttk.Button(harv, text="Fetch front", command=self.on_harvest_fetch_front)
        self.harv_fetch_front.grid(row=4, column=4, columnspan=2, sticky="ew", pady=(6, 4), padx=(4, 0))

        ttk.Label(harv, text="Configured nodes:").grid(row=5, column=0, columnspan=6, sticky="w", pady=(4, 2))
        list_frame = ttk.Frame(harv)
        list_frame.grid(row=6, column=0, columnspan=6, sticky="nsew", pady=(0, 4))
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)
        self.harv_list = tk.Listbox(
            list_frame,
            height=5,
            bg="#1e293b",
            fg="#e2e8f0",
            selectbackground="#2563eb",
            selectforeground="#ffffff",
            highlightthickness=0,
            relief="flat",
            activestyle="none",
        )
        self.harv_list.grid(row=0, column=0, sticky="nsew")
        hsb = ttk.Scrollbar(list_frame, command=self.harv_list.yview)
        hsb.grid(row=0, column=1, sticky="ns", padx=(2, 2))
        self.harv_list.config(yscrollcommand=hsb.set)
        self.harv_list.bind("<<ListboxSelect>>", self.on_harvest_select)
        move_frame = ttk.Frame(list_frame)
        move_frame.grid(row=0, column=2, sticky="ns")
        ttk.Button(move_frame, text="Up", width=4, command=self.on_harvest_move_up).grid(row=0, column=0, pady=(0, 2))
        ttk.Button(move_frame, text="Dn", width=4, command=self.on_harvest_move_down).grid(row=1, column=0)
        harv.rowconfigure(6, weight=1)
        for c in range(6):
            harv.columnconfigure(c, weight=1)

        ttk.Label(harv, text="Edit selected:").grid(row=7, column=0, columnspan=6, sticky="w", pady=(4, 2))
        edit_frame = ttk.Frame(harv)
        edit_frame.grid(row=8, column=0, columnspan=6, sticky="ew", pady=(0, 2))
        ttk.Label(edit_frame, text="Hold (s):").grid(row=0, column=0, sticky="w", padx=(0, 2))
        self.harv_edit_hold_var = tk.StringVar()
        self.harv_edit_hold_entry = ttk.Entry(edit_frame, textvariable=self.harv_edit_hold_var, width=7)
        self.harv_edit_hold_entry.grid(row=0, column=1, sticky="w", padx=(0, 12))
        self.harv_edit_hold_entry.bind("<FocusIn>", lambda e: setattr(self, "_harvest_editing", True))
        self.harv_edit_hold_entry.bind("<FocusOut>", self._on_harvest_edit_focus_out)
        self.harv_edit_hold_entry.bind("<Return>", self._on_harvest_edit_focus_out)
        ttk.Label(edit_frame, text="Respawn (s):").grid(row=0, column=2, sticky="w", padx=(0, 2))
        self.harv_edit_respawn_var = tk.StringVar()
        self.harv_edit_respawn_entry = ttk.Entry(edit_frame, textvariable=self.harv_edit_respawn_var, width=7)
        self.harv_edit_respawn_entry.grid(row=0, column=3, sticky="w", padx=(0, 12))
        self.harv_edit_respawn_entry.bind("<FocusIn>", lambda e: setattr(self, "_harvest_editing", True))
        self.harv_edit_respawn_entry.bind("<FocusOut>", self._on_harvest_edit_focus_out)
        self.harv_edit_respawn_entry.bind("<Return>", self._on_harvest_edit_focus_out)
        ttk.Label(edit_frame, text="Facing:").grid(row=0, column=4, sticky="w", padx=(0, 2))
        self.harv_edit_facing_var = tk.StringVar()
        self.harv_edit_facing = ttk.Combobox(
            edit_frame, textvariable=self.harv_edit_facing_var, width=6, state="readonly",
            values=["auto", "up", "down", "left", "right"],
        )
        self.harv_edit_facing.grid(row=0, column=5, sticky="w")
        self.harv_edit_facing.bind("<FocusIn>", lambda e: setattr(self, "_harvest_editing", True))
        self.harv_edit_facing.bind("<FocusOut>", self._on_harvest_edit_focus_out)
        self.harv_edit_facing.bind("<<ComboboxSelected>>", self._on_harvest_edit_focus_out)
        ttk.Label(edit_frame, text="Type:").grid(row=1, column=0, sticky="w", padx=(0, 2), pady=(4, 0))
        self.harv_edit_type_var = tk.StringVar()
        self.harv_edit_type = ttk.Combobox(
            edit_frame, textvariable=self.harv_edit_type_var, width=8, state="readonly", values=["click", "mine", "chop"]
        )
        self.harv_edit_type.grid(row=1, column=1, sticky="w", pady=(4, 0))
        self.harv_edit_type.bind("<FocusIn>", lambda e: setattr(self, "_harvest_editing", True))
        self.harv_edit_type.bind("<FocusOut>", self._on_harvest_edit_focus_out)
        self.harv_edit_type.bind("<<ComboboxSelected>>", self._on_harvest_edit_focus_out)

        self.harv_selected_idx = None
        self._harvest_editing = False
        self.refresh_harvest_list()
        self._sync_harvest_dash_row_visibility()

        harv_res = add_section(harvesting, "Map resource IDs (ore / tree on minimap)")
        ttk.Label(harv_res, text="Map resource ID (ore/tree):").grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.add_resource_map_var = tk.StringVar()
        add_res_entry = ttk.Entry(harv_res, textvariable=self.add_resource_map_var, width=8)
        add_res_entry.grid(row=0, column=1, sticky="w", padx=(5, 0), pady=(0, 4))
        add_res_entry.bind("<Return>", self.add_resource_map_target)
        ttk.Button(harv_res, text="Add", command=self.add_resource_map_target).grid(row=0, column=2, sticky="w", padx=(5, 0), pady=(0, 4))

        ttk.Label(harv_res, text="Remove resource ID:").grid(row=1, column=0, sticky="w", pady=(4, 4))
        self.remove_resource_map_var = tk.StringVar()
        remove_res_entry = ttk.Entry(harv_res, textvariable=self.remove_resource_map_var, width=8)
        remove_res_entry.grid(row=1, column=1, sticky="w", padx=(5, 0), pady=(4, 4))
        remove_res_entry.bind("<Return>", self.remove_resource_map_target)
        ttk.Button(harv_res, text="Remove", command=self.remove_resource_map_target).grid(row=1, column=2, sticky="w", padx=(5, 0), pady=(4, 4))

        ttk.Label(harv_res, text="Resource IDs on map:").grid(row=2, column=0, sticky="w", pady=(4, 0))
        self.resource_map_display = ttk.Label(harv_res, text="", foreground="#c67f3b")
        self.resource_map_display.grid(row=2, column=1, columnspan=3, sticky="w", pady=(4, 0))
        self._update_resource_map_display()

        click = add_section(healing, "Corpse/Loot Clicking")
        self.click_toggle_var = tk.BooleanVar(value=CLICKING_ENABLED)
        ttk.Checkbutton(click, text="Enable clicking after kills",
                        variable=self.click_toggle_var, command=self.on_click_toggle).grid(row=0, column=0, sticky="w")

        self.fast_click_var = tk.BooleanVar(value=FAST_CLICK)
        ttk.Checkbutton(click, text="Fast click burst",
                        variable=self.fast_click_var, command=self.on_fast_click_toggle).grid(row=1, column=0, sticky="w", pady=(4,0))

        params = ttk.Frame(click)
        params.grid(row=2, column=0, sticky="w", pady=(2,0))
        ttk.Label(params, text="Burst:").grid(row=0, column=0, sticky="w")

        self.fast_click_burst_var = tk.StringVar(value=str(FAST_CLICK_BURST_COUNT))
        self.fast_click_burst_entry = ttk.Entry(params, textvariable=self.fast_click_burst_var, width=5)
        self.fast_click_burst_entry.grid(row=0, column=1, sticky="w", padx=(4,12))
        self.fast_click_burst_entry.bind("<FocusOut>", self.on_fast_click_params_change)
        self.fast_click_burst_entry.bind("<Return>",   self.on_fast_click_params_change)

        ttk.Label(params, text="Gap (s):").grid(row=0, column=2, sticky="w")
        self.fast_click_gap_var = tk.StringVar(value=str(FAST_CLICK_GAP_S))
        self.fast_click_gap_entry = ttk.Entry(params, textvariable=self.fast_click_gap_var, width=6)
        self.fast_click_gap_entry.grid(row=0, column=3, sticky="w", padx=(4,0))
        self.fast_click_gap_entry.bind("<FocusOut>", self.on_fast_click_params_change)
        self.fast_click_gap_entry.bind("<Return>",   self.on_fast_click_params_change)

        heal_key = HOTKEY_BINDINGS.get("heal_x_skill", "f6").upper()
        heal_x_row = ttk.Frame(click)
        heal_x_row.grid(row=3, column=0, sticky="w", pady=(4, 0))
        self.heal_x_enabled_var = tk.BooleanVar(value=bool(HEAL_X_ENABLED))
        ttk.Checkbutton(
            heal_x_row,
            text=f"Enable Heal X (skill {heal_key}; F6 toggles)",
            variable=self.heal_x_enabled_var,
            command=self.on_heal_x_toggle,
        ).pack(side=tk.LEFT)
        self.heal_x_status_lbl = ttk.Label(heal_x_row, text="Heal X: OFF | IDLE")
        self.heal_x_status_lbl.pack(side=tk.LEFT, padx=(12, 0))

        self.rerecord_points_button = ttk.Button(click, text="Record Click Points", command=self.on_rerecord_click_points, style="TButton")
        self.rerecord_points_button.grid(row=4, column=0, sticky="w", pady=(4, 0))

        map_frame = ttk.Frame(map_tab_root, padding=6)
        map_frame.grid(row=0, column=0, sticky="nsew", padx=PADX, pady=PADY)
        map_frame.columnconfigure(0, weight=1)
        map_frame.rowconfigure(1, weight=1, minsize=320)

        map_header = ttk.Frame(map_frame)
        map_header.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        map_header.columnconfigure(0, weight=1)

        hdr_r0 = ttk.Frame(map_header)
        hdr_r0.grid(row=0, column=0, sticky="ew")
        hdr_r0.columnconfigure(3, weight=1, minsize=150)

        self.map_view_button = ttk.Button(
            hdr_r0,
            text="Pop-out window",
            style="secondary.TButton",
            command=self.open_map_popup,
        )
        self.map_view_button.grid(row=0, column=0, padx=(0, 10), sticky="w")
        self.force_reload_npcs_button = ttk.Button(
            hdr_r0,
            text="Force Reload NPCs",
            style="secondary.TButton",
            command=self.on_force_reload_npcs,
        )
        self.force_reload_npcs_button.grid(row=0, column=1, padx=(0, 10), sticky="w")

        self.map_zoom_label = ttk.Label(hdr_r0, text="Zoom: Standard")
        self.map_zoom_label.grid(row=0, column=2, sticky="w", padx=(0, 8))
        self.map_zoom_slider = ttk.Scale(
            hdr_r0,
            from_=0,
            to=2,
            orient="horizontal",
            command=self.on_map_zoom_change,
            length=140,
        )
        self.map_zoom_slider.grid(row=0, column=3, sticky="ew")
        self.map_zoom_slider.set(self._map_zoom_level)

        ttk.Label(hdr_r0, text="Radius:", style="Muted.TLabel").grid(row=0, column=4, sticky="e", padx=(12, 4))
        self.map_radius_mode_var = tk.StringVar(value=self.MAP_RADIUS_LABELS[0])
        self.map_radius_combo = ttk.Combobox(
            hdr_r0,
            textvariable=self.map_radius_mode_var,
            values=list(self.MAP_RADIUS_LABELS),
            state="readonly",
            width=16,
        )
        self.map_radius_combo.grid(row=0, column=5, sticky="w")
        self.map_radius_combo.bind("<<ComboboxSelected>>", self.on_map_radius_mode_change)

        self.map_edit_toggle_btn = ttk.Button(
            hdr_r0,
            text="Edit map",
            style="secondary.TButton",
            command=self.on_map_edit_start,
        )
        self.map_edit_toggle_btn.grid(row=0, column=6, padx=(12, 0), sticky="e")
        self._update_map_zoom_label()

        self.map_edit_toolbar = ttk.Frame(map_header)
        self.map_edit_toolbar.grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Label(self.map_edit_toolbar, text="Brush:").pack(side=tk.LEFT)
        self.map_brush_var = tk.StringVar(value="Normal (1 tile)")
        self.map_brush_combo = ttk.Combobox(
            self.map_edit_toolbar,
            textvariable=self.map_brush_var,
            values=("Normal (1 tile)", "Large (3×3)"),
            state="readonly",
            width=14,
        )
        self.map_brush_combo.pack(side=tk.LEFT, padx=(4, 12))
        self.map_edit_save_btn = ttk.Button(self.map_edit_toolbar, text="Save", command=self.on_map_edit_save, style="success.TButton")
        self.map_edit_save_btn.pack(side=tk.LEFT, padx=(0, 6))
        self.map_edit_cancel_btn = ttk.Button(self.map_edit_toolbar, text="Cancel", command=self.on_map_edit_cancel, style="secondary.TButton")
        self.map_edit_cancel_btn.pack(side=tk.LEFT, padx=(0, 4))
        self.map_edit_toolbar.grid_remove()

        self.canvas = tk.Canvas(
            map_frame,
            bg="#0f132a",
            highlightthickness=0,
            bd=0,
        )
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self._map_bind_canvas_interaction(self.canvas)

        map_info_frame = tk.Frame(map_frame, bg="#2d3442", relief='flat', bd=0)
        map_info_frame.grid(row=2, column=0, sticky="ew", padx=1, pady=1)
        map_info_frame.columnconfigure(0, weight=1)  # Left side expands
        
        counts_frame = tk.Frame(map_info_frame, bg="#2d3442")
        counts_frame.grid(row=0, column=0, sticky="w", padx=0, pady=0)
        
        tk.Label(counts_frame, text="Players: ", foreground="#ff6b6b", font=("Segoe UI", 8), bg="#2d3442").pack(side=tk.LEFT)
        self.player_count_label = tk.Label(counts_frame, text="0", foreground="white", font=("Segoe UI", 8, "bold"), bg="#2d3442")
        self.player_count_label.pack(side=tk.LEFT, padx=(0, 8))
        
        tk.Label(counts_frame, text="NPCs: ", foreground="#fff9c4", font=("Segoe UI", 8), bg="#2d3442").pack(side=tk.LEFT)
        self.npc_count_label = tk.Label(counts_frame, text="0", foreground="white", font=("Segoe UI", 8, "bold"), bg="#2d3442")
        self.npc_count_label.pack(side=tk.LEFT, padx=(0, 8))
        self.walkable_warning_label = tk.Label(
            counts_frame,
            text="",
            foreground="#ffb347",
            font=("Segoe UI", 8, "bold"),
            bg="#2d3442",
        )
        self.walkable_warning_label.pack(side=tk.LEFT, padx=(2, 0))

        tk.Label(counts_frame, text="|", foreground="#475569", font=("Segoe UI", 8), bg="#2d3442").pack(
            side=tk.LEFT, padx=(6, 6)
        )
        self.map_perf_label = tk.Label(
            counts_frame,
            text="Map redraw: —",
            foreground="#94a3b8",
            font=("Segoe UI", 8),
            bg="#2d3442",
        )
        self.map_perf_label.pack(side=tk.LEFT, padx=(0, 4))

        self.show_coords_var = tk.BooleanVar(value=False)
        coords_label = tk.Label(map_info_frame, text="Show Coords", font=("Segoe UI", 8), bg="#2d3442", fg="#e8eef7")
        coords_label.grid(row=0, column=1, sticky="e", padx=0, pady=0)
        coords_toggle = ttk.Checkbutton(map_info_frame, variable=self.show_coords_var, command=self.draw_map)
        coords_toggle.grid(row=0, column=2, sticky="e", padx=0, pady=0)

        self.auto_mapid_var = tk.BooleanVar(value=AUTO_LOAD_MAP_BY_ID)
        self.auto_mapid_toggle = ttk.Checkbutton(
            map_info_frame,
            text="Auto MapID",
            variable=self.auto_mapid_var,
            command=self.on_auto_map_id_toggle,
        )
        self.auto_mapid_toggle.grid(row=0, column=3, sticky="e", padx=(8, 0), pady=0)

        mapid_lbl = tk.Label(map_info_frame, text="MapID:", font=("Segoe UI", 8), bg="#2d3442", fg="#e8eef7")
        mapid_lbl.grid(row=0, column=4, sticky="e", padx=(8, 0), pady=0)
        self.map_id_value_label = tk.Label(map_info_frame, text="?", foreground="#ffcc66", font=("Segoe UI", 8, "bold"), bg="#2d3442")
        self.map_id_value_label.grid(row=0, column=5, sticky="e", padx=(2, 0), pady=0)

        manual_mapid_lbl = tk.Label(map_info_frame, text="Set:", font=("Segoe UI", 8), bg="#2d3442", fg="#e8eef7")
        manual_mapid_lbl.grid(row=0, column=6, sticky="e", padx=(8, 0), pady=0)
        self.manual_map_id_var = tk.StringVar(value=(str(START_MAP_ID) if START_MAP_ID is not None else ""))
        self.manual_map_id_entry = ttk.Entry(map_info_frame, textvariable=self.manual_map_id_var, width=7)
        self.manual_map_id_entry.grid(row=0, column=7, sticky="e", padx=(4, 0), pady=0)
        self.manual_map_id_entry.bind("<Return>", self.on_manual_load_map_id)
        self.manual_map_id_entry.bind("<KeyRelease>", self._on_manual_map_id_key_clear_highlight, add="+")

        self.map_zoom_cycle_btn = ttk.Button(
            map_info_frame,
            text="Zoom: Standard",
            style="secondary.TButton",
            command=self._cycle_map_zoom,
        )
        self.map_zoom_cycle_btn.grid(row=0, column=8, sticky="e", padx=(8, 4), pady=0)

        perf_box = ttk.LabelFrame(map_frame, text="Performance (map, UI tick, game poll — saved to config)", padding=8)
        perf_box.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        ttk.Label(
            perf_box,
            text="Lower intervals = snappier map/NPC data, higher CPU. Use Low CPU if the UI stutters.",
            style="Muted.TLabel",
            wraplength=720,
            justify="left",
        ).pack(anchor="w", pady=(0, 6))
        perf_hdr = ttk.Frame(perf_box)
        perf_hdr.pack(fill="x", pady=(0, 4))
        ttk.Label(perf_hdr, text="Preset:", style="Muted.TLabel").pack(side=tk.LEFT)
        self.ui_perf_preset_var = tk.StringVar(value="Balanced")
        self.ui_perf_preset_combo = ttk.Combobox(
            perf_hdr,
            textvariable=self.ui_perf_preset_var,
            values=("Smooth", "Balanced", "Low CPU"),
            state="readonly",
            width=11,
        )
        self.ui_perf_preset_combo.pack(side=tk.LEFT, padx=(6, 8))
        self.ui_perf_preset_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_ui_perf_preset_apply())
        ttk.Button(
            perf_hdr,
            text="Apply preset",
            command=self._on_ui_perf_preset_apply,
            style="secondary.TButton",
        ).pack(side=tk.LEFT)

        self.ui_perf_map_refresh_var = tk.StringVar(value=str(CONFIG_STATE.ui_map_refresh_s))
        self.ui_perf_ui_tick_var = tk.StringVar(value=str(CONFIG_STATE.ui_update_interval_ms))
        self.ui_perf_poll_var = tk.StringVar(value=str(CONFIG_STATE.map_data_poll_sleep_s))
        self.ui_perf_heavy_n_var = tk.StringVar(value=str(CONFIG_STATE.map_ui_heavy_npc_threshold))
        self.ui_perf_heavy_iv_var = tk.StringVar(value=str(CONFIG_STATE.map_ui_redraw_interval_heavy_s))
        self.ui_perf_lod_var = tk.StringVar(value=str(CONFIG_STATE.map_ui_npc_lod_detail_cheb_extra))
        self.ui_perf_others_var = tk.StringVar(value=str(CONFIG_STATE.ui_other_players_refresh_s))

        def _perf_row(parent, label_pairs):
            row = ttk.Frame(parent)
            row.pack(fill="x", pady=2)
            for lab, var, w in label_pairs:
                ttk.Label(row, text=lab, style="Muted.TLabel").pack(side=tk.LEFT)
                ent = ttk.Entry(row, textvariable=var, width=w)
                ent.pack(side=tk.LEFT, padx=(4, 18))
                ent.bind("<FocusOut>", self._commit_ui_performance_from_widgets)
                ent.bind("<Return>", self._commit_ui_performance_from_widgets)

        _perf_row(
            perf_box,
            [
                ("Map min redraw (s):", self.ui_perf_map_refresh_var, 7),
                ("Main UI tick (ms):", self.ui_perf_ui_tick_var, 5),
                ("Game poll / hook sleep (s):", self.ui_perf_poll_var, 7),
            ],
        )
        _perf_row(
            perf_box,
            [
                ("Heavy NPC threshold (count):", self.ui_perf_heavy_n_var, 4),
                ("Heavy map redraw min (s):", self.ui_perf_heavy_iv_var, 6),
                ("NPC LOD extra tiles:", self.ui_perf_lod_var, 3),
                ("Other players panel (s):", self.ui_perf_others_var, 5),
            ],
        )

        hero_bar = tk.Frame(right, bg="#1a1f2e", highlightthickness=1, highlightbackground="#334155")
        hero_bar.grid(row=0, column=0, sticky="ew", padx=PADX, pady=(PADY[0], 4))
        hero_inner = tk.Frame(hero_bar, bg="#1a1f2e")
        hero_inner.pack(fill="x", padx=12, pady=10)
        self.player_hero_name_lbl = tk.Label(
            hero_inner,
            text="Waiting for character…",
            font=("Segoe UI", 20, "bold"),
            bg="#1a1f2e",
            fg="#f8fafc",
            anchor="w",
        )
        self.player_hero_name_lbl.pack(anchor="w")
        self.player_hero_level_lbl = tk.Label(
            hero_inner,
            text="Level —",
            font=("Segoe UI", 15),
            bg="#1a1f2e",
            fg="#94a3b8",
            anchor="w",
        )
        self.player_hero_level_lbl.pack(anchor="w", pady=(4, 0))

        vitals_frame = ttk.LabelFrame(right, text="Vitals", padding=8)
        vitals_frame.grid(row=1, column=0, sticky="ew", padx=PADX, pady=(4, 6))

        hp_row = ttk.Frame(vitals_frame)
        hp_row.pack(fill="x", pady=(0, 8))
        ttk.Label(hp_row, text="HP").pack(anchor="w")
        self._hp_vital_canvas = tk.Canvas(
            hp_row,
            height=28,
            bg="#0f172a",
            highlightthickness=1,
            highlightbackground="#475569",
        )
        self._hp_vital_canvas.pack(fill="x", expand=True, pady=(2, 0))
        self._hp_vital_bg = self._hp_vital_canvas.create_rectangle(0, 0, 400, 28, fill="#334155", outline="", tags="trough")
        self._hp_vital_fill = self._hp_vital_canvas.create_rectangle(0, 0, 0, 28, fill="#64748b", outline="", tags="fill")
        self._hp_vital_txt = self._hp_vital_canvas.create_text(
            12, 14, anchor="w", text="no signal", fill="#ef4444", font=("Segoe UI", 10, "bold")
        )

        def _on_hp_vital_cfg(e):
            try:
                self._hp_vital_canvas.coords(self._hp_vital_bg, 0, 0, max(e.width, 4), 28)
            except tk.TclError:
                pass

        self._hp_vital_canvas.bind("<Configure>", _on_hp_vital_cfg)

        tp_row = ttk.Frame(vitals_frame)
        tp_row.pack(fill="x", pady=(0, 0))
        ttk.Label(tp_row, text="TP").pack(anchor="w")
        self._tp_vital_canvas = tk.Canvas(
            tp_row,
            height=28,
            bg="#0f172a",
            highlightthickness=1,
            highlightbackground="#475569",
        )
        self._tp_vital_canvas.pack(fill="x", expand=True, pady=(2, 0))
        self._tp_vital_bg = self._tp_vital_canvas.create_rectangle(0, 0, 400, 28, fill="#334155", outline="", tags="trough")
        self._tp_vital_fill = self._tp_vital_canvas.create_rectangle(0, 0, 0, 28, fill="#64748b", outline="", tags="fill")
        self._tp_vital_txt = self._tp_vital_canvas.create_text(
            12, 14, anchor="w", text="no signal", fill="#ef4444", font=("Segoe UI", 10, "bold")
        )

        def _on_tp_vital_cfg(e):
            try:
                self._tp_vital_canvas.coords(self._tp_vital_bg, 0, 0, max(e.width, 4), 28)
            except tk.TclError:
                pass

        self._tp_vital_canvas.bind("<Configure>", _on_tp_vital_cfg)

        self._npc_target_vitals_frame = ttk.Frame(vitals_frame)
        npc_hp_row = ttk.Frame(self._npc_target_vitals_frame)
        npc_hp_row.pack(fill="x")
        ttk.Label(npc_hp_row, text="Target NPC HP").pack(anchor="w")
        self._npc_hp_vital_canvas = tk.Canvas(
            npc_hp_row,
            height=28,
            bg="#0f172a",
            highlightthickness=1,
            highlightbackground="#475569",
        )
        self._npc_hp_vital_canvas.pack(fill="x", expand=True, pady=(2, 0))
        self._npc_hp_vital_bg = self._npc_hp_vital_canvas.create_rectangle(0, 0, 400, 28, fill="#334155", outline="", tags="trough")
        self._npc_hp_vital_fill = self._npc_hp_vital_canvas.create_rectangle(0, 0, 0, 28, fill="#64748b", outline="", tags="fill")
        self._npc_hp_vital_txt = self._npc_hp_vital_canvas.create_text(
            12, 14, anchor="w", text="—", fill="#94a3b8", font=("Segoe UI", 10, "bold")
        )

        def _on_npc_hp_vital_cfg(e):
            try:
                self._npc_hp_vital_canvas.coords(self._npc_hp_vital_bg, 0, 0, max(e.width, 4), 28)
            except tk.TclError:
                pass

        self._npc_hp_vital_canvas.bind("<Configure>", _on_npc_hp_vital_cfg)

        behavior_row = ttk.Frame(right)
        behavior_row.grid(row=2, column=0, sticky="ew", padx=PADX, pady=(0, 6))
        ttk.Label(behavior_row, text="Bot Behavior:", font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(behavior_row, text="(Coming Soon)", foreground="#94a3b8", font=("Segoe UI", 10)).pack(side=tk.LEFT)

        info_row = ttk.Frame(right)
        info_row.grid(row=3, column=0, sticky="nsew", padx=PADX, pady=PADY)
        info_row.columnconfigure(0, weight=0)
        info_row.columnconfigure(1, weight=0)
        info_row.columnconfigure(2, weight=1)

        player_frame = ttk.LabelFrame(info_row, text="Player Data", padding=6)
        player_frame.grid(row=0, column=0, sticky="nw", padx=(0, 10))
        for i, text in enumerate(["X", "Y", "Direction"]):
            ttk.Label(player_frame, text=f"{text}:").grid(row=i, column=0, sticky="w")
            v = ttk.Label(player_frame, text="0")
            v.grid(row=i, column=1, sticky="e", padx=(8,0))
            self.labels[text] = v

        ttk.Label(player_frame, text="HP:").grid(row=3, column=0, sticky="w", pady=(8, 2))
        hp_lbl = ttk.Label(player_frame, text="")
        hp_lbl.grid(row=3, column=1, sticky="e", padx=(8,0), pady=(8, 2))
        self.hp_mp_label = hp_lbl
        
        ttk.Label(player_frame, text="MP:").grid(row=4, column=0, sticky="w", pady=2)
        mp_lbl = ttk.Label(player_frame, text="")
        mp_lbl.grid(row=4, column=1, sticky="e", padx=(8,0), pady=2)
        self.mp_label = mp_lbl

        ttk.Label(player_frame, text="Session EXP:").grid(row=5, column=0, sticky="w", pady=(8, 2))
        session_exp_lbl = ttk.Label(player_frame, text="0")
        session_exp_lbl.grid(row=5, column=1, sticky="e", padx=(8,0), pady=(8, 2))
        self.session_exp_label = session_exp_lbl

        ttk.Label(player_frame, text="EXP/hr:").grid(row=6, column=0, sticky="w", pady=2)
        session_exp_hr_lbl = ttk.Label(player_frame, text="0")
        session_exp_hr_lbl.grid(row=6, column=1, sticky="e", padx=(8,0), pady=2)
        self.session_exp_hour_label = session_exp_hr_lbl

        stats_frame = ttk.LabelFrame(info_row, text="Player Stats", padding=6)
        stats_frame.grid(row=0, column=1, sticky="nw", padx=(0, 10))

        stats = [
            "exp","level","tnl","weight","vit","dex","acc","def","pwr","crit",
            "armor","eva","hit_rate","max_dmg","min_dmg","aura","max_hp","max_mana","eon","session_kills"
        ]
        stat_labels = {"session_kills": "SESSION KILLS"}

        STAT_COLS = 3
        rows_per_col = (len(stats) + STAT_COLS - 1) // STAT_COLS

        self.stats_labels = {}
        for idx, stat in enumerate(stats):
            r = idx % rows_per_col
            c = (idx // rows_per_col) * 2

            label_text = stat_labels.get(stat, stat.upper())
            ttk.Label(stats_frame, text=f"{label_text}:").grid(
                row=r, column=c, sticky="w", padx=(0, 4), pady=(1, 0)
            )
            lbl = ttk.Label(stats_frame, text="N/A", anchor="w", width=5)
            lbl.grid(row=r, column=c + 1, sticky="w", padx=(0, 6), pady=(1, 0))
            self.stats_labels[stat] = lbl

        strategy_card = ttk.LabelFrame(info_row, text="Strategy", padding=10)
        strategy_card.grid(row=0, column=2, sticky="nsew", padx=(0, 0))
        strategy_card.columnconfigure(1, weight=1)
        ttk.Label(strategy_card, text="Set strategy to:", style="Muted.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )
        self.combat_strategy_combo = ttk.Combobox(
            strategy_card,
            state="readonly",
            values=[lbl for lbl, _ in STRATEGY_PRESET_CHOICES],
            width=28,
        )
        self.combat_strategy_combo.set(_strategy_label_for_id(CONFIG_STATE.combat_strategy))
        self.combat_strategy_combo.grid(row=0, column=1, sticky="ew", padx=(8, 0), pady=(0, 6))
        self.combat_strategy_combo.bind("<<ComboboxSelected>>", self.on_combat_strategy_change)

        mt_row = ttk.Frame(strategy_card)
        mt_row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 2))
        self.multi_target_queue_var = tk.BooleanVar(value=bool(CONFIG_STATE.multi_target_queue_enable))
        self.multi_target_queue_cb = ttk.Checkbutton(
            mt_row,
            text="Multi-target queue",
            variable=self.multi_target_queue_var,
            command=self.on_multi_target_queue_toggle,
        )
        self.multi_target_queue_cb.pack(side=tk.LEFT)
        ttk.Label(mt_row, text="Viewport tiles:", style="Muted.TLabel").pack(side=tk.LEFT, padx=(10, 4))
        self.multi_target_viewport_var = tk.StringVar(
            value=str(int(CONFIG_STATE.multi_target_viewport_tiles))
        )
        self.multi_target_viewport_spin = tk.Spinbox(
            mt_row,
            from_=4,
            to=80,
            width=4,
            textvariable=self.multi_target_viewport_var,
            command=self._on_multi_target_viewport_commit,
        )
        self.multi_target_viewport_spin.pack(side=tk.LEFT)
        self.multi_target_viewport_spin.bind("<FocusOut>", self._on_multi_target_viewport_commit)

        self.combat_strategy_status = ttk.Label(
            strategy_card,
            text="",
            foreground="#94a3b8" if DARK_MODE else "#64748b",
            wraplength=420,
            justify="left",
        )
        self.combat_strategy_status.grid(row=2, column=0, columnspan=2, sticky="ew")
        self._refresh_combat_strategy_status()

        chat_frame = ttk.LabelFrame(right, text="Latest Activity", padding=6)
        chat_frame.grid(row=4, column=0, sticky="nsew", padx=PADX, pady=PADY)

        self.dash_version_lbl = ttk.Label(
            right,
            text=f"NSBOT {NSBOT_UI_VERSION} · EO 0.50 Mar 2026",
            style="Muted.TLabel",
        )
        self.dash_version_lbl.grid(row=5, column=0, sticky="e", padx=PADX, pady=(4, 10))

        chat_frame.rowconfigure(0, weight=1)
        chat_frame.columnconfigure(0, weight=1)

        chat_wrap = ttk.Frame(chat_frame)
        chat_wrap.grid(row=0, column=0, sticky="nsew")
        chat_wrap.rowconfigure(0, weight=1)
        chat_wrap.columnconfigure(0, weight=1)

        self.chat_list = tk.Listbox(
            chat_wrap,
            height=9,  # ensure visible at first paint
            bg="#0f132a",
            fg="#f5f7ff",
            selectbackground="#2563eb",
            selectforeground="#ffffff",
            highlightthickness=0,
            relief="flat",
        )
        self.chat_list.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(chat_wrap, orient="vertical", command=self.chat_list.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.chat_list.configure(yscrollcommand=sb.set)

        self.last_speech_lbl = ttk.Label(chat_frame, text="Last Activity:")
        self.last_speech_lbl.grid(row=1, column=0, sticky="w", pady=(6,0))

        self.speech_quarantine_lbl = ttk.Label(chat_frame, text="Quarantine: OFF", foreground="#7CFC00")
        self.speech_quarantine_lbl.grid(row=2, column=0, sticky="w", pady=(2,0))

        self._apply_main_tab(0)

    def _create_hotkeys_tab(self, parent):
        """Create the Hotkeys configuration tab with bind/delete controls."""
        parent.columnconfigure(0, weight=1)
        
        title_lbl = ttk.Label(parent, text="Hotkey Bindings (Function Keys 1-8)", font=("Segoe UI", 11, "bold"))
        title_lbl.grid(row=0, column=0, sticky="w", padx=10, pady=(10, 5))
        
        info_lbl = ttk.Label(parent, text="Customize which F-key is bound to each function", foreground="gray")
        info_lbl.grid(row=1, column=0, sticky="w", padx=10, pady=(0, 10))
        
        container = ttk.Frame(parent)
        container.grid(row=2, column=0, sticky="nsew", padx=10, pady=5)
        container.columnconfigure(0, weight=1)
        parent.rowconfigure(2, weight=1)
        
        self.hotkey_controls = {}
        hotkey_list = [
            ("mine", "Mining Tool", "F1"),
            ("chop", "Chopping Tool", "F2"),
            ("buff", "Buff", "F5"),
            ("heal_x_skill", "Heal X skill", "F6"),
            ("sit_cancel", "Switch To Sit Item", "F7"),
            ("weapon", "Switch To Combat Item", "F8"),
            ("stand", "Sit Down/Stand Up", "F11"),
        ]

        row = 0
        for key, label, default_f_key in hotkey_list:
            lbl = ttk.Label(container, text=f"{label}:", width=25)
            lbl.grid(row=row, column=0, sticky="w", pady=5)
            
            current_key = HOTKEY_BINDINGS.get(key, default_f_key)
            current_lbl = ttk.Label(container, text=current_key.upper(), foreground="red", width=6)
            current_lbl.grid(row=row, column=1, sticky="w", padx=(5, 5))
            
            change_btn = ttk.Button(container, text="Change", width=8,
                                   command=lambda k=key, l=current_lbl: self._open_hotkey_dialog(k, l))
            change_btn.grid(row=row, column=2, padx=(2, 2))
            
            reset_btn = ttk.Button(container, text="Reset", width=8,
                                  command=lambda k=key, d=default_f_key, l=current_lbl: self._reset_hotkey(k, d, l))
            reset_btn.grid(row=row, column=3, padx=(2, 2))
            
            self.hotkey_controls[key] = {
                'label': current_lbl,
                'default': default_f_key,
                'key': key
            }
            
            row += 1
        
        button_frame = ttk.Frame(container)
        button_frame.grid(row=row, column=0, columnspan=4, sticky="ew", pady=(15, 5))
        
        ttk.Button(button_frame, text="Save All Changes", 
                  command=self._save_all_hotkeys).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Reset All to Default",
                  command=self._reset_all_hotkeys).pack(side="left", padx=5)
        
    def _open_hotkey_dialog(self, hotkey_key, label_widget):
        """Open dialog to set a new hotkey for the given function."""
        dialog = tk.Toplevel(self.root)
        dialog.title(f"Set Hotkey for {hotkey_key.replace('_', ' ').title()}")
        dialog.geometry("400x200")
        dialog.resizable(False, False)
        
        dialog.transient(self.root)
        dialog.grab_set()
        
        frame = ttk.Frame(dialog, padding=20)
        frame.pack(fill="both", expand=True)
        
        ttk.Label(frame, text="Press the F-key you want to bind to this function:", 
                 wraplength=350).pack(pady=(0, 20))
        
        current_key = HOTKEY_BINDINGS.get(hotkey_key, "Unknown")
        ttk.Label(frame, text=f"Current: {current_key.upper()}", 
                 foreground="red", font=("Segoe UI", 10, "bold")).pack(pady=(0, 20))
        
        status_lbl = ttk.Label(frame, text="Waiting for key press...", foreground="orange")
        status_lbl.pack(pady=10)
        
        entry = ttk.Entry(frame, width=20, justify="center")
        entry.pack(pady=10)
        entry.focus()
        
        def on_key_press(event):
            """Capture the key pressed and validate it's an F-key."""
            key_name = event.keysym.lower()
            
            if key_name.startswith('f') and key_name[1:].isdigit():
                f_num = int(key_name[1:])
                if 1 <= f_num <= 12:
                    entry.delete(0, tk.END)
                    entry.insert(0, key_name)
                    status_lbl.config(text=f"OK: {key_name.upper()} selected", foreground="green")
                    return
            
            status_lbl.config(text="Invalid! Press an F-key (F1-F12)", foreground="red")
        
        entry.bind("<KeyPress>", on_key_press)
        
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=(20, 0))
        
        def apply_hotkey():
            """Apply the selected hotkey."""
            key_val = entry.get().lower()
            if key_val.startswith('f') and key_val[1:].isdigit():
                HOTKEY_BINDINGS[hotkey_key] = key_val
                label_widget.config(text=key_val.upper(), foreground="green")
                status_lbl.config(text=f"OK: Hotkey set to {key_val.upper()}", foreground="green")
                dialog.after(500, dialog.destroy)
            else:
                status_lbl.config(text="Please press a valid F-key", foreground="red")
        
        ttk.Button(btn_frame, text="Apply", command=apply_hotkey).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(side="left", padx=5)
    
    def _reset_hotkey(self, hotkey_key, default_key, label_widget):
        """Reset a single hotkey to its default."""
        HOTKEY_BINDINGS[hotkey_key] = default_key
        label_widget.config(text=default_key.upper(), foreground="red")
        _log_info(f"[GUI] Reset hotkey '{hotkey_key}' to {default_key.upper()}")
    
    def _save_all_hotkeys(self):
        """Save all hotkey changes to the config file."""
        try:
            save_settings()
            
            _log_info("[GUI] Hotkey bindings saved to active nsbot config")
            for control in self.hotkey_controls.values():
                control['label'].config(foreground="green")
                self.root.after(1500, lambda: control['label'].config(foreground="red"))
        except Exception as e:
            _log_warn(f"[GUI] Error saving hotkeys: {e}")
    
    def _reset_all_hotkeys(self):
        """Reset all hotkeys to their default values."""
        defaults = {
            "mine": "f1",
            "chop": "f2",
            "buff": "f5",
            "heal_x_skill": "f6",
            "sit_cancel": "f7",
            "weapon": "f8",
            "stand": "f11",
        }

        HOTKEY_BINDINGS.clear()
        HOTKEY_BINDINGS.update(defaults)
        
        for key, control in self.hotkey_controls.items():
            control['label'].config(text=defaults[key].upper(), foreground="red")
        
        _log_info("[GUI] All hotkeys reset to defaults")
        self._save_all_hotkeys()

    def _set_global_bool(self, global_name: str, value: bool, log_message: Optional[str] = None, *, status_label=None, on_text: str = "Status: ENABLED", off_text: str = "Status: DISABLED", state_on: str = "ENABLED", state_off: str = "DISABLED", post_apply=None):
        value = bool(value)
        _set_config_value(global_name, value)
        if status_label is not None:
            self._set_bool_status(status_label, value, on_text, off_text)
        if post_apply is not None:
            try:
                post_apply(value)
            except Exception:
                pass
        if log_message:
            _log_info(log_message.format(value=value, state=state_on if value else state_off))
        save_settings()

    def _apply_capped_seconds_setting(
        self,
        *,
        tk_var,
        global_name: str,
        status_label,
        label_name: str,
        cap: int = 300,
    ):
        """Shared GUI handler for positive integer second settings with upper cap."""
        current_value = int(_read_setting(global_name, 0))
        try:
            new_value = int(tk_var.get())
            if 0 < new_value <= cap:
                _set_config_value(global_name, new_value)
                status_label.config(text=f"Current: {new_value}s", foreground="green")
                _log_info(f"[GUI] {label_name} set to {new_value}s")
                save_settings()
                return

            tk_var.set(str(current_value))
            if new_value > cap:
                status_label.config(text=f"Max {cap}s allowed. Reset to {current_value}s", foreground="red")
                _log_info(f"[GUI] {label_name} too high (max {cap}s). Reset to {current_value}s")
            else:
                status_label.config(text=f"Must be positive. Reset to {current_value}s", foreground="red")
                _log_info(f"[GUI] {label_name} must be positive. Reset to {current_value}s")
        except ValueError:
            tk_var.set(str(current_value))
            status_label.config(text=f"Must be integer. Reset to {current_value}s", foreground="red")
            _log_info(f"[GUI] {label_name} must be an integer. Reset to {current_value}s")

    def _apply_bounded_int_setting(
        self,
        *,
        tk_var,
        global_name: str,
        min_value: int,
        max_value: int,
        status_label=None,
        status_fmt: str = "Current: {value}",
        clamp: bool = True,
    ):
        current_value = int(_read_setting(global_name, min_value))
        try:
            new_value = int(tk_var.get())
            if clamp:
                new_value = max(min_value, min(max_value, new_value))
            elif not (min_value <= new_value <= max_value):
                tk_var.set(str(current_value))
                if status_label:
                    status_label.config(text=f"Must be {min_value}-{max_value}. Kept: {current_value}", foreground="red")
                return False

            _set_config_value(global_name, new_value)
            if status_label:
                status_label.config(text=status_fmt.format(value=new_value), foreground="green")
            return True
        except ValueError:
            tk_var.set(str(current_value))
            if status_label:
                status_label.config(text=f"Must be integer. Kept: {current_value}", foreground="red")
            return False

    def _apply_bounded_float_setting(
        self,
        *,
        tk_var,
        global_name: str,
        min_value: float,
        max_value: float,
        status_label=None,
        status_fmt: str = "Current: {value}",
    ):
        current_value = float(_read_setting(global_name, min_value))
        try:
            new_value = float(tk_var.get())
            new_value = max(min_value, min(max_value, new_value))
            _set_config_value(global_name, new_value)
            if status_label:
                status_label.config(text=status_fmt.format(value=new_value), foreground="green")
            return True
        except ValueError:
            tk_var.set(str(current_value))
            if status_label:
                status_label.config(text=f"Must be number. Kept: {int(current_value)}s", foreground="red")
            return False

    def _finalize_setting_change(
        self,
        ok: bool,
        *,
        success_message: Optional[str] = None,
        failure_message: Optional[str] = None,
    ) -> bool:
        if ok:
            save_settings()
            if success_message:
                _log_info(success_message)
            return True
        if failure_message:
            _log_warn(failure_message)
        return False

    def _apply_simple_float_setting(self, *, tk_var, global_name: str, fallback_value: float, min_value: float, max_value: float, invalid_message: str, success_message: str, validator=None) -> bool:
        try:
            value = float(tk_var.get())
            if value < min_value or value > max_value:
                raise ValueError
            if validator and not validator(value):
                raise ValueError
        except ValueError:
            tk_var.set(str(fallback_value))
            _log_warn(invalid_message.format(value=fallback_value))
            return False

        _set_config_value(global_name, value)
        _log_info(success_message.format(value=value))
        save_settings()
        return True

    def _update_targets_display(self):
        if not hasattr(self, "targets_display"):
            return
        if MOB_ID_FILTERS:
            count = len(MOB_ID_FILTERS)
            if count <= 3:
                # Show all if 3 or fewer
                self.targets_display.config(text=", ".join(map(str, sorted(MOB_ID_FILTERS))), foreground="green")
            else:
                # Show first 2 and count for more than 3
                first_two = sorted(MOB_ID_FILTERS)[:2]
                self.targets_display.config(text=f", ".join(map(str, first_two)) + f" ... (+{count-2} more)", foreground="green")
        else:
            self.targets_display.config(text="No targets set", foreground="red")
        self._update_priority_display()

    def _update_resource_map_display(self):
        if not hasattr(self, "resource_map_display"):
            return
        if RESOURCE_MAP_IDS:
            count = len(RESOURCE_MAP_IDS)
            if count <= 5:
                self.resource_map_display.config(
                    text=", ".join(map(str, sorted(RESOURCE_MAP_IDS))),
                    foreground="#c67f3b",
                )
            else:
                head = sorted(RESOURCE_MAP_IDS)[:3]
                self.resource_map_display.config(
                    text=", ".join(map(str, head)) + f" ... (+{count - 3} more)",
                    foreground="#c67f3b",
                )
        else:
            self.resource_map_display.config(text="(none — enable Show Coords on map to read IDs)", foreground="#9ca3af")

    def _update_priority_display(self):
        if not hasattr(self, "priority_display"):
            return
        if PRIORITY_TARGETS:
            labels = []
            order_names = ["1st", "2nd", "3rd"]
            for idx, npc_id in enumerate(PRIORITY_TARGETS):
                label = order_names[idx] if idx < len(order_names) else f"#{idx+1}"
                labels.append(f"{label}: {npc_id}")
            self.priority_display.config(text=" | ".join(labels), foreground="#c084fc")
        else:
            self.priority_display.config(text="No priority targets", foreground="#9ca3af")

    def _populate_priority_entries(self):
        if not hasattr(self, "priority_vars"):
            return
        values = list(PRIORITY_TARGETS)
        for idx, var in enumerate(self.priority_vars):
            var.set(str(values[idx]) if idx < len(values) else "")

    def toggle_priority_editor(self):
        if not hasattr(self, "priority_editor"):
            return
        if not self.priority_editor_visible:
            self._populate_priority_entries()
            self.priority_editor.grid()
            self.priority_button.config(text="Hide Priorities")
            self.priority_editor_visible = True
        else:
            self.priority_editor.grid_remove()
            self.priority_button.config(text="Set Priorities")
            self.priority_editor_visible = False

    def _update_map_zoom_label(self):
        label_text = self._map_zoom_labels[self._map_zoom_level] if 0 <= self._map_zoom_level < len(self._map_zoom_labels) else f"Level {self._map_zoom_level}"
        for attr in ("map_zoom_label", "map_zoom_label_popup"):
            widget = getattr(self, attr, None)
            if widget and widget.winfo_exists():
                widget.config(text=f"Zoom: {label_text}")
        btn = getattr(self, "map_zoom_cycle_btn", None)
        if btn is not None:
            try:
                if btn.winfo_exists():
                    btn.config(text=f"Zoom: {label_text}")
            except tk.TclError:
                pass

    def on_map_zoom_change(self, raw_value):
        try:
            lvl = int(round(float(raw_value)))
        except (TypeError, ValueError):
            return
        lvl = max(0, min(2, lvl))
        sliders = [getattr(self, "map_zoom_slider", None), getattr(self, "map_zoom_slider_popup", None)]
        for slider in sliders:
            if slider and slider.winfo_exists():
                try:
                    if abs(slider.get() - lvl) > 0.01:
                        slider.set(lvl)
                except Exception:
                    pass
        if lvl == self._map_zoom_level:
            return
        self._map_zoom_level = lvl
        self._update_map_zoom_label()
        self.draw_map()

    def _sync_ui_performance_widgets(self) -> None:
        """Fill Performance entries from CONFIG_STATE (after load or clamp)."""
        if not hasattr(self, "ui_perf_map_refresh_var"):
            return
        try:
            self.ui_perf_map_refresh_var.set(str(CONFIG_STATE.ui_map_refresh_s))
            self.ui_perf_ui_tick_var.set(str(CONFIG_STATE.ui_update_interval_ms))
            self.ui_perf_poll_var.set(str(CONFIG_STATE.map_data_poll_sleep_s))
            self.ui_perf_heavy_n_var.set(str(CONFIG_STATE.map_ui_heavy_npc_threshold))
            self.ui_perf_heavy_iv_var.set(str(CONFIG_STATE.map_ui_redraw_interval_heavy_s))
            self.ui_perf_lod_var.set(str(CONFIG_STATE.map_ui_npc_lod_detail_cheb_extra))
            self.ui_perf_others_var.set(str(CONFIG_STATE.ui_other_players_refresh_s))
        except (tk.TclError, AttributeError):
            pass

    def _commit_ui_performance_from_widgets(self, _event=None) -> None:
        """Read Map tab Performance entries, clamp, apply globals, persist."""
        if not hasattr(self, "ui_perf_map_refresh_var"):
            return
        try:
            CONFIG_STATE.ui_map_refresh_s = float(str(self.ui_perf_map_refresh_var.get()).strip())
            CONFIG_STATE.ui_update_interval_ms = int(str(self.ui_perf_ui_tick_var.get()).strip())
            CONFIG_STATE.map_data_poll_sleep_s = float(str(self.ui_perf_poll_var.get()).strip())
            CONFIG_STATE.map_ui_heavy_npc_threshold = int(str(self.ui_perf_heavy_n_var.get()).strip())
            CONFIG_STATE.map_ui_redraw_interval_heavy_s = float(str(self.ui_perf_heavy_iv_var.get()).strip())
            CONFIG_STATE.map_ui_npc_lod_detail_cheb_extra = int(str(self.ui_perf_lod_var.get()).strip())
            CONFIG_STATE.ui_other_players_refresh_s = float(str(self.ui_perf_others_var.get()).strip())
        except (TypeError, ValueError):
            self._sync_ui_performance_widgets()
            return
        _apply_config_state_to_globals()
        self._sync_ui_performance_widgets()
        save_settings()

    def _on_ui_perf_preset_apply(self) -> None:
        label = str(self.ui_perf_preset_var.get()).strip()
        key = {"Smooth": "smooth", "Balanced": "balanced", "Low CPU": "low_cpu"}.get(label)
        if not key:
            return
        preset = _UI_PERF_PRESETS.get(key)
        if not preset:
            return
        self.ui_perf_map_refresh_var.set(str(preset["ui_map_refresh_s"]))
        self.ui_perf_ui_tick_var.set(str(int(preset["ui_update_interval_ms"])))
        self.ui_perf_poll_var.set(str(preset["map_data_poll_sleep_s"]))
        self.ui_perf_heavy_n_var.set(str(int(preset["map_ui_heavy_npc_threshold"])))
        self.ui_perf_heavy_iv_var.set(str(preset["map_ui_redraw_interval_heavy_s"]))
        self.ui_perf_lod_var.set(str(int(preset["map_ui_npc_lod_detail_cheb_extra"])))
        self.ui_perf_others_var.set(str(preset["ui_other_players_refresh_s"]))
        self._commit_ui_performance_from_widgets()

    def _cycle_map_zoom(self) -> None:
        """Cycle map zoom in sync with the header slider (Wide -> Standard -> Close)."""
        self._map_tile_w = self.MAP_ZOOM_TILE_W_NORMAL
        next_lvl = (int(self._map_zoom_level) + 1) % 3
        self.on_map_zoom_change(float(next_lvl))

    def _map_radius_factor_from_label(self, label: str) -> float:
        if label == self.MAP_RADIUS_LABELS[2]:
            return 2.30
        if label == self.MAP_RADIUS_LABELS[1]:
            return 1.65
        return 1.0

    def _map_entity_render_radius(self, grid_r: int) -> int:
        """Chebyshev radius (tiles) for drawing NPCs/players beyond the walkable tile ring."""
        try:
            g = int(grid_r)
        except Exception:
            g = 1
        raw = int(round(g * MAP_ENTITY_RENDER_RADIUS_SCALE + MAP_ENTITY_RENDER_RADIUS_EXTRA))
        return max(g + 1, min(MAP_ENTITY_RENDER_RADIUS_CAP, raw))

    def on_map_radius_mode_change(self, _event=None):
        try:
            label = self.map_radius_mode_var.get()
        except Exception:
            label = self.MAP_RADIUS_LABELS[0]
        factor = self._map_radius_factor_from_label(label)
        new_radius = max(4, int(round(self._base_map_grid_radius * factor)))
        if new_radius == self._map_grid_radius:
            return
        self._map_grid_radius = new_radius
        self.draw_map()

    def _map_bind_canvas_interaction(self, canvas: tk.Canvas) -> None:
        if canvas is None:
            return
        canvas.bind("<Motion>", self._on_map_mouse_move)
        canvas.bind("<Leave>", self._on_map_mouse_leave)
        canvas.bind("<ButtonPress-1>", self._on_map_mouse_drag_start)
        canvas.bind("<B1-Motion>", self._on_map_mouse_drag_motion)
        canvas.bind("<ButtonRelease-1>", self._on_map_mouse_drag_end)

    def _map_canvas_render_scale(self, canvas) -> float:
        try:
            popup_c = getattr(self, "_map_popup_canvas", None)
            if popup_c is not None and canvas is popup_c:
                return 1.5
        except Exception:
            pass
        return 1.0

    def _map_geometry_for_canvas(self, canvas, *, scale: Optional[float] = None):
        if scale is None:
            try:
                scale = self._map_canvas_render_scale(canvas)
            except Exception:
                scale = 1.0
        try:
            canvas_w = max(int(canvas.winfo_width()), 1)
            canvas_h = max(int(canvas.winfo_height()), 1)
        except Exception:
            canvas_w, canvas_h = 1, 1
        zoom_scale = self._map_zoom_scales.get(self._map_zoom_level, 1.0)
        base_tile_w = self._map_tile_w * zoom_scale * float(scale)
        tile_w = max(16, base_tile_w)
        tile_h = tile_w / 2
        cx = (canvas_w - tile_w) / 2
        cy = (canvas_h - tile_h) / 2
        return tile_w, tile_h, cx, cy, self._map_grid_radius

    def _map_brush_expand(self, coord: Tuple[int, int]) -> Set[Tuple[int, int]]:
        tx, ty = int(coord[0]), int(coord[1])
        try:
            large = str(self.map_brush_var.get()).startswith("Large")
        except Exception:
            large = False
        if large:
            return {(tx + dx, ty + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        return {(tx, ty)}

    def on_map_edit_start(self):
        if globals().get("HARVEST_MODE"):
            try:
                messagebox.showinfo(
                    "Harvest active",
                    "Stop harvest mode before editing the walkable map.",
                    parent=self.root,
                )
            except Exception:
                pass
            return
        self._map_edit_mode = True
        self._map_edit_baseline = set(self._walkable_coords_cache)
        try:
            self.map_edit_toolbar.grid()
            self.map_edit_toggle_btn.config(state=tk.DISABLED, text="Editing…")
        except Exception:
            pass
        self.draw_map()

    def on_map_edit_cancel(self):
        if self._map_edit_baseline is not None:
            self._walkable_coords_cache = set(self._map_edit_baseline)
        self._map_edit_mode = False
        self._map_edit_baseline = None
        try:
            self.map_edit_toolbar.grid_remove()
            self.map_edit_toggle_btn.config(state=tk.NORMAL, text="Edit map")
        except Exception:
            pass
        self.draw_map()

    def on_map_edit_save(self):
        self._save_walkable_tiles()
        try:
            if self._walkable_path:
                self._add_to_recent_walkable_maps(self._walkable_path)
        except Exception:
            pass
        try:
            self._refresh_walkable_map_choices()
        except Exception:
            pass
        self._map_edit_mode = False
        self._map_edit_baseline = None
        try:
            self.map_edit_toolbar.grid_remove()
            self.map_edit_toggle_btn.config(state=tk.NORMAL, text="Edit map")
        except Exception:
            pass
        self.draw_map()

    @staticmethod
    def _player_teardrop_polygon(mx: float, my: float, rw: float, rh: float) -> List[float]:
        """Flat canvas coordinates for a simple water-drop silhouette (tip up)."""
        pts: List[float] = [
            mx,
            my - rh,
            mx + rw * 0.82,
            my - rh * 0.12,
            mx + rw * 0.68,
            my + rh * 0.48,
            mx,
            my + rh * 0.78,
            mx - rw * 0.68,
            my + rh * 0.48,
            mx - rw * 0.82,
            my - rh * 0.12,
        ]
        return pts

    def on_force_reload_npcs(self):
        _force_reload_npcs("map button")
        self._last_map_signature = None
        self.draw_map()

    def save_priority_targets(self):
        if not hasattr(self, "priority_vars"):
            return
        global PRIORITY_TARGETS, MOB_ID_FILTERS
        new_priorities: List[int] = []
        for var in self.priority_vars:
            raw = var.get().strip()
            if not raw:
                continue
            try:
                npc_id = int(raw)
            except ValueError:
                _log_warn(f"[GUI] Invalid priority NPC ID: {raw}")
                var.set("")
                continue
            if npc_id not in new_priorities:
                new_priorities.append(npc_id)
            if len(new_priorities) >= 3:
                break
        PRIORITY_TARGETS = new_priorities
        for pid in PRIORITY_TARGETS:
            MOB_ID_FILTERS.add(pid)
        _sync_config_state()
        save_settings()
        self._update_priority_display()
        self._update_targets_display()
        self._mark_nearby_npc_panel_stale()
        _log_info(f"[GUI] Priority targets saved: {PRIORITY_TARGETS if PRIORITY_TARGETS else 'none'}")
        if self.priority_editor_visible:
            self.priority_editor.grid_remove()
            self.priority_button.config(text="Set Priorities")
            self.priority_editor_visible = False

    def on_home_toggle(self):
        self._set_global_bool(
            CFG_RUN_HOME_AFTER_KILL,
            self.home_toggle_var.get(),
            log_message="[TOGGLE] RUN_HOME_AFTER_KILL = {value}",
        )

    def _refresh_protection_status(self):
        if self.ignore_prot_var.get():
            self.protection_status.config(text="Protection: DISABLED (boss mode)", foreground="red")
        else:
            self.protection_status.config(text="Protection: ENABLED", foreground="green")

    def on_f5_taps_change(self, event=None):
        ok = self._apply_bounded_int_setting(
            tk_var=self.f5_taps_var,
            global_name=CFG_F5_TAP_COUNT,
            min_value=0,
            max_value=50,
            status_label=self.f5_taps_status,
            status_fmt="Current: {value}",
            clamp=True,
        )
        self._finalize_setting_change(
            ok,
            success_message=f"[GUI] F5 tap count set to {F5_TAP_COUNT}",
            failure_message="[GUI] F5 tap count must be an integer",
        )

    def on_kills_per_home_change(self, event=None):
        ok = self._apply_bounded_int_setting(
            tk_var=self.kills_per_home_var,
            global_name=CFG_HOME_AFTER_KILLS_N,
            min_value=1,
            max_value=999,
            status_label=self.kills_per_home_status,
            status_fmt="Current: {value}",
            clamp=True,
        )
        self._finalize_setting_change(
            ok,
            success_message=f"[GUI] Home after N kills set to {HOME_AFTER_KILLS_N}",
            failure_message="[GUI] Home-after-kills must be an integer",
        )

    def on_hp_home_toggle(self):
        self._set_global_bool(
            CFG_HP_HOME_ENABLED,
            self.hp_home_toggle_var.get(),
            log_message="[TOGGLE] HP_HOME_ENABLED = {value}",
        )

    def on_hp_home_thresholds_change(self, event=None):
        try:
            low = max(1.0, min(float(self.hp_home_low_var.get()), 99.0))
            high = max(low + 1.0, min(float(self.hp_home_high_var.get()), 99.0))
            _set_config_value(CFG_HP_HOME_LOW_PCT, low)
            _set_config_value(CFG_HP_HOME_HIGH_PCT, high)
            self.hp_home_low_var.set(str(int(low)))
            self.hp_home_high_var.set(str(int(high)))
            self.hp_home_status.config(text=f"Trigger < {int(low)}%, stand at >= {int(high)}%", foreground="green")
            _log_info(f"[GUI] HP home thresholds set to low={low}%, high={high}%")
            save_settings()
        except ValueError:
            self.hp_home_low_var.set(str(int(HP_HOME_LOW_PCT)))
            self.hp_home_high_var.set(str(int(HP_HOME_HIGH_PCT)))
            self.hp_home_status.config(text=f"Trigger < {int(HP_HOME_LOW_PCT)}%, stand at >= {int(HP_HOME_HIGH_PCT)}% (invalid input)", foreground="red")
            _log_warn("[GUI] Invalid HP home thresholds; reverting.")

    def on_wander_timeout_change(self, event=None):
        ok = self._apply_bounded_float_setting(
            tk_var=self.wander_timeout_var,
            global_name=CFG_WANDER_TIMEOUT_S,
            min_value=2.0,
            max_value=300.0,
            status_label=self.wander_timeout_status,
            status_fmt="Current: {value:.0f}s",
        )
        self._finalize_setting_change(
            ok,
            success_message=f"[GUI] Wander timeout set to {WANDER_TIMEOUT_S:.0f}s",
            failure_message="[GUI] Wander timeout must be a number",
        )

    def on_protection_toggle(self):
        self._set_global_bool(
            CFG_IGNORE_PROTECTION,
            self.ignore_prot_var.get(),
            log_message="[GUI] Protection: {state}",
            state_on="DISABLED (boss mode)",
            state_off="ENABLED",
            post_apply=lambda value: manager.set_ignore_protection(value),
        )
        self._refresh_protection_status()

    def create_styles(self):
        style = ttk.Style(self.root)
        style.theme_use('clam')
        if DARK_MODE:
            colors = {
                'bg_primary': '#0f1419',
                'bg_secondary': '#1a1f2e',
                'bg_tertiary': '#2d3442',
                'fg_primary': '#f8fafc',
                'fg_secondary': '#e2e8f0',
                'fg_muted': '#94a3b8',
                'accent_success': '#10b981',
                'accent_danger': '#ef4444',
                'accent_warning': '#f59e0b',
                'accent_info': '#3b82f6',
                'accent_hover': '#334155',
                'border': '#334155',
                'border_light': '#475569',
                'shadow': '#00000060',
                'shadow_light': '#00000030',
                'hover': '#1e293b',
                'focus': '#3b82f6',
                'disabled_fg': '#64748b',
                'disabled_bg': '#1e293b',
            }
        else:
            colors = {
                'bg_primary': '#f8f9fa',
                'bg_secondary': '#ffffff',
                'bg_tertiary': '#f1f3f5',
                'fg_primary': '#1a202c',
                'fg_secondary': '#4a5568',
                'fg_muted': '#a0aec0',
                'accent_success': '#10b981',
                'accent_danger': '#ef4444',
                'accent_warning': '#f59e0b',
                'accent_info': '#3b82f6',
                'accent_hover': '#060e27',
                'border': '#e2e8f0',
                'border_light': '#f1f5f9',
                'shadow': '#00000015',
                'shadow_light': '#0000000a',
                'hover': '#f0f4f8',
                'focus': '#3b82f6',
                'disabled_fg': '#cbd5e0',
                'disabled_bg': '#edf2f7',
            }

        self.root.configure(bg=colors['bg_primary'])
        def _cfg(style_name: str, **kwargs):
            style.configure(style_name, **kwargs)

        def _map(style_name: str, **kwargs):
            style.map(style_name, **kwargs)

        def _button_style(
            style_name: str,
            bg: str,
            active: str,
            pressed: str,
            *,
            fg: str = "white",
            font=("Segoe UI", 10, "normal"),
            padding_x: int = 14,
            padding_y: int = 8,
        ):
            """Flat, modern ttk buttons (clam theme)."""
            _cfg(
                style_name,
                background=bg,
                foreground=fg,
                font=font,
                borderwidth=0,
                relief="flat",
                focusthickness=3,
                focuscolor=colors["focus"],
                padding=(padding_x, padding_y),
                anchor="center",
            )
            _map(
                style_name,
                background=[("!disabled", bg), ("active", active), ("pressed", pressed), ("disabled", colors["disabled_bg"])],
                foreground=[("!disabled", fg), ("disabled", colors["disabled_fg"])],
                relief=[("pressed", "flat"), ("!disabled", "flat")],
            )

        _cfg('TLabel', background=colors['bg_secondary'], foreground=colors['fg_primary'], font=('Segoe UI', 10))
        _cfg('Heading.TLabel', background=colors['bg_secondary'], foreground=colors['fg_primary'], font=('Segoe UI', 11, 'bold'))
        _cfg('Muted.TLabel', background=colors['bg_secondary'], foreground=colors['fg_muted'], font=('Segoe UI', 9))
        _cfg('TFrame', background=colors['bg_secondary'])
        _cfg('Card.TFrame', background=colors['bg_secondary'], relief='flat', borderwidth=0)
        _cfg(
            'TLabelframe',
            background=colors['bg_secondary'],
            foreground=colors['fg_primary'],
            font=('Segoe UI', 11, 'bold'),
            borderwidth=1,
            relief='solid',
            lightcolor='#f5f7fa',
            darkcolor='#d0d8e0',
        )
        _cfg('TLabelframe.Label', background=colors['bg_secondary'], foreground=colors['fg_primary'], font=('Segoe UI', 11, 'bold'), padding=4)
        _map(
            'TLabelframe',
            background=[('!disabled', colors['bg_secondary']), ('disabled', colors['disabled_bg'])],
            foreground=[('!disabled', colors['fg_primary']), ('disabled', colors['disabled_fg'])],
        )

        _btn_font_bold = ("Segoe UI", 10, "bold")
        _btn_font_reg = ("Segoe UI", 10, "normal")

        _button_style(
            "success.TButton",
            colors["accent_success"],
            "#34d399",
            "#059669",
            font=_btn_font_bold,
            padding_x=16,
            padding_y=9,
        )
        _button_style(
            "danger.TButton",
            colors["accent_danger"],
            "#f87171",
            "#dc2626",
            font=_btn_font_bold,
            padding_x=16,
            padding_y=9,
        )
        # Primary accent: indigo-violet for default actions
        _button_style(
            "TButton",
            "#4f46e5",
            "#6366f1",
            "#4338ca",
            font=_btn_font_reg,
            padding_x=16,
            padding_y=9,
        )
        _button_style(
            "secondary.TButton",
            colors["bg_tertiary"],
            colors["hover"],
            colors["border_light"],
            fg=colors["fg_primary"],
            font=_btn_font_reg,
            padding_x=14,
            padding_y=8,
        )

        # Main toolbar: muted idle + solid accent for active tab.
        nav_font = ("Segoe UI", 10, "bold")
        _button_style(
            "NavIdle.TButton",
            colors["bg_tertiary"],
            colors["hover"],
            colors["border_light"],
            fg=colors["fg_muted"],
            font=nav_font,
            padding_x=14,
            padding_y=10,
        )
        _button_style(
            "NavActive.TButton",
            "#4f46e5",
            "#6366f1",
            "#4338ca",
            fg="#ffffff",
            font=nav_font,
            padding_x=14,
            padding_y=10,
        )

        _cfg(
            'TEntry',
            font=('Segoe UI', 10),
            fieldbackground=colors['bg_secondary'],
            background=colors['bg_secondary'],
            foreground=colors['fg_primary'],
            borderwidth=1,
            relief='groove',
            padding=3,
            insertcolor=colors['fg_primary'],
        )
        _map(
            'TEntry',
            fieldbackground=[('focus', colors['bg_secondary']), ('!disabled', colors['bg_secondary']), ('disabled', colors['disabled_bg'])],
            background=[('focus', colors['bg_secondary']), ('!disabled', colors['bg_secondary']), ('disabled', colors['disabled_bg'])],
            foreground=[('!disabled', colors['fg_primary']), ('disabled', colors['disabled_fg'])],
            bordercolor=[('focus', colors['accent_info']), ('!focus', colors['border'])],
        )
        _cfg(
            'MapSetHighlight.TEntry',
            font=('Segoe UI', 10),
            fieldbackground='#ff9f43',
            background='#ff9f43',
            foreground='#1a1a1a',
            borderwidth=2,
            relief='solid',
            padding=3,
            insertcolor='#1a1a1a',
        )
        _map(
            'MapSetHighlight.TEntry',
            fieldbackground=[('!disabled', '#ff9f43'), ('disabled', colors['disabled_bg'])],
            background=[('!disabled', '#ff9f43'), ('disabled', colors['disabled_bg'])],
            foreground=[('!disabled', '#1a1a1a'), ('disabled', colors['disabled_fg'])],
            bordercolor=[('focus', '#ea580c'), ('!focus', '#c2410c')],
        )
        _cfg(
            'TCombobox',
            font=('Segoe UI', 10),
            fieldbackground=colors['bg_secondary'],
            background=colors['accent_info'],
            foreground=colors['fg_primary'],
            borderwidth=2,
            relief='solid',
            padding=5,
            selectbackground=colors['accent_info'],
            selectforeground=colors['fg_primary'],
        )
        _map(
            'TCombobox',
            fieldbackground=[('focus', colors['bg_tertiary']), ('!disabled', colors['bg_secondary']), ('disabled', colors['disabled_bg'])],
            background=[('focus', colors['accent_info']), ('disabled', colors['disabled_bg'])],
            foreground=[('!disabled', colors['fg_primary']), ('disabled', colors['disabled_fg'])],
            bordercolor=[('focus', colors['accent_info']), ('!focus', colors['border_light'])],
        )

        _cfg(
            'Weapon.TCombobox',
            font=('Segoe UI', 10),
            fieldbackground=colors['bg_tertiary'],
            background=colors['accent_info'],
            foreground=colors['fg_primary'],
            borderwidth=2,
            relief='solid',
            padding=(8, 6),
            selectbackground=colors['accent_info'],
            selectforeground=colors['fg_primary'],
        )
        _map(
            'Weapon.TCombobox',
            fieldbackground=[('focus', colors['bg_tertiary']), ('!disabled', colors['bg_tertiary']), ('disabled', colors['disabled_bg'])],
            background=[('focus', colors['accent_info']), ('disabled', colors['disabled_bg'])],
            foreground=[('!disabled', colors['fg_primary']), ('disabled', colors['disabled_fg'])],
            bordercolor=[('focus', colors['accent_info']), ('!focus', colors['border_light'])],
        )

        for toggle_style in ('TCheckbutton', 'TRadiobutton'):
            _cfg(
                toggle_style,
                background=colors['bg_secondary'],
                foreground=colors['fg_primary'],
                font=('Segoe UI', 11),
                focuscolor='none',
                padding=(8, 5),
                relief='ridge',
                borderwidth=1,
            )
            try:
                _cfg(toggle_style, indicatorsize=22)
            except tk.TclError:
                pass
            _map(
                toggle_style,
                background=[('active', colors['bg_secondary']), ('disabled', colors['disabled_bg']), ('!disabled', colors['bg_secondary'])],
                foreground=[('disabled', colors['disabled_fg']), ('!disabled', colors['fg_primary'])],
            )

        _cfg(
            'TProgressbar',
            background=colors['accent_info'],
            troughcolor=colors['border_light'],
            bordercolor=colors['border'],
            lightcolor=colors['accent_info'],
            darkcolor=colors['shadow'],
            borderwidth=2,
            relief='groove',
        )
        for pb_style, pb_color in (
            ('success.Horizontal.TProgressbar', colors['accent_success']),
            ('warning.Horizontal.TProgressbar', colors['accent_warning']),
        ):
            _cfg(pb_style, background=pb_color, troughcolor=colors['border_light'], bordercolor=colors['border'], borderwidth=2, relief='groove')

        _cfg('TScale', background=colors['bg_secondary'], troughcolor=colors['border_light'], borderwidth=2, relief='solid', lightcolor=colors['accent_info'], darkcolor=colors['shadow'])
        _cfg('TPanedwindow', background=colors['bg_primary'], relief='flat', borderwidth=0, sashwidth=8)
        _cfg('TScrollbar', background=colors['bg_tertiary'], troughcolor=colors['border_light'], borderwidth=1, relief='solid', lightcolor=colors['bg_tertiary'], darkcolor=colors['border'])
        _map('TScrollbar', background=[('active', colors['accent_info']), ('!disabled', colors['bg_tertiary'])])
        _cfg(
            'Treeview',
            background=colors['bg_secondary'],
            foreground=colors['fg_primary'],
            fieldbackground=colors['bg_secondary'],
            font=('Segoe UI', 10),
            rowheight=24,
            borderwidth=1,
            relief='groove',
        )
        _cfg('Treeview.Heading', background=colors['bg_tertiary'], foreground=colors['fg_primary'], font=('Segoe UI', 10, 'bold'), borderwidth=1, relief='ridge')
        _map('Treeview', background=[('selected', colors['accent_info']), ('!disabled', colors['bg_secondary'])], foreground=[('selected', 'white'), ('!disabled', colors['fg_primary'])])
        _map('Treeview.Heading', background=[('active', colors['hover']), ('!disabled', colors['bg_tertiary'])])

    def on_click_toggle(self):
        self._set_global_bool(
            CFG_CLICKING_ENABLED,
            self.click_toggle_var.get(),
            log_message="[TOGGLE] CLICKING_ENABLED = {value}",
        )

    def on_fast_click_toggle(self):
        self._set_global_bool(
            CFG_FAST_CLICK,
            self.fast_click_var.get(),
            log_message="[TOGGLE] FAST_CLICK = {value}",
        )

    def on_heal_x_toggle(self):
        self._set_global_bool(
            CFG_HEAL_X_ENABLED,
            self.heal_x_enabled_var.get(),
            log_message="[TOGGLE] HEAL_X_ENABLED = {value}",
        )
        self._refresh_heal_x_status_label()
        # region agent log
        try:
            _healx_debug_ndjson(
                "H1",
                "BotGUI.on_heal_x_toggle",
                "gui_toggle",
                {
                    "heal_x_enabled_var": bool(self.heal_x_enabled_var.get()),
                    "HEAL_X_ENABLED_global": bool(HEAL_X_ENABLED),
                    "CONFIG_STATE": bool(getattr(CONFIG_STATE, "heal_x_enabled", False)),
                },
            )
            _log_info(
                f"[HEALX][DEBUG] GUI toggle applied: var={bool(self.heal_x_enabled_var.get())} "
                f"HEAL_X_ENABLED={bool(HEAL_X_ENABLED)} cfg={bool(getattr(CONFIG_STATE, 'heal_x_enabled', False))}"
            )
        except Exception:
            pass
        # endregion

    def _refresh_heal_x_status_label(self):
        if not hasattr(self, "heal_x_status_lbl"):
            return
        try:
            on = bool(HEAL_X_ENABLED)
            hx = heal_x_manager
            activity = (hx.get_ui_status() if hx is not None else "idle").upper()
            mode = "ON" if on else "OFF"
            fg = "#7CFC00" if on else "gray"
            self._set_label_cached(
                "heal_x:gui_status",
                self.heal_x_status_lbl,
                f"Heal X: {mode} | {activity}",
                fg,
            )
        except Exception:
            pass

    def on_avoid_players_toggle(self):
        self._set_global_bool(
            CFG_AVOID_OTHER_PLAYERS,
            self.avoid_players_var.get(),
            log_message="[GUI] Avoid other players: {state}",
        )

    def on_combat_sticky_target_toggle(self):
        self._set_global_bool(
            CFG_COMBAT_STICKY_TARGET,
            self.combat_sticky_target_var.get(),
            log_message="[GUI] Combat sticky target (bow lock): {state}",
        )

    def _sync_weapon_dependent_widgets(self):
        if not hasattr(self, "combat_sticky_target_cb"):
            return
        unarmed = _normalize_weapon_mode(WEAPON_MODE) == WEAPON_MODE_UNARMED
        try:
            self.combat_sticky_target_cb.config(state=(tk.DISABLED if unarmed else tk.NORMAL))
        except Exception:
            pass

    def _sync_multi_target_queue_widgets(self):
        if not hasattr(self, "multi_target_viewport_spin"):
            return
        try:
            cen = _normalize_combat_strategy(CONFIG_STATE.combat_strategy) == COMBAT_STRATEGY_CENTAUR
            st = tk.DISABLED if cen else tk.NORMAL
            self.multi_target_viewport_spin.config(state=st)
            self.multi_target_queue_cb.config(state=st)
        except (tk.TclError, AttributeError):
            pass

    def _refresh_combat_strategy_status(self):
        if not hasattr(self, "combat_strategy_status"):
            return
        sid = _normalize_combat_strategy(CONFIG_STATE.combat_strategy)
        if sid == COMBAT_STRATEGY_CENTAUR:
            parts = [
                "Centaur: only NPC 296; ~4 swings then 1-tile standoff; attack toward NPC until they reel in; no Heal-X evade; one kill until XP; map shows 296 only.",
            ]
            if MOB_ID_FILTERS and CENTAUR_NPC_UID not in MOB_ID_FILTERS:
                parts.append(
                    f"NPC {CENTAUR_NPC_UID} is not in your saved mob filter; it is still pulled in while this strategy is active."
                )
            txt = " ".join(parts)
            fg = "#94a3b8" if DARK_MODE else "#64748b"
        else:
            txt = "Standard combat: priority list, weapon preset, and distance retreat apply."
            if bool(CONFIG_STATE.multi_target_queue_enable):
                _r = _effective_mt_viewport_tile_radius()
                if globals().get("HEALX_COUNTERATTACK_UID") is not None:
                    txt += (
                        " Multi-target queue is ON but inactive while Heal-X counterattack handoff is active."
                    )
                else:
                    txt += (
                        f" Multi-target queue ON: picks use tile-radius ~viewport ({_r} tiles, not true screen pixels);"
                        f" env NSBOT_MT_VIEWPORT_TILES overrides. Primary stays locked; queued mob promotes on kill."
                    )
            fg = "#94a3b8" if DARK_MODE else "#64748b"
        self._set_label_cached("status:combat_strategy", self.combat_strategy_status, txt, fg)
        self._sync_multi_target_queue_widgets()

    def on_multi_target_queue_toggle(self, _event=None):
        try:
            _set_config_value(CFG_MULTI_TARGET_QUEUE_ENABLE, bool(self.multi_target_queue_var.get()))
            save_settings()
            self._refresh_combat_strategy_status()
        except Exception as e:
            _log_warn(f"[GUI] Multi-target queue: {e}")

    def _on_multi_target_viewport_commit(self, _event=None):
        try:
            v = int(str(self.multi_target_viewport_var.get()).strip())
        except ValueError:
            self.multi_target_viewport_var.set(str(max(4, min(80, int(CONFIG_STATE.multi_target_viewport_tiles)))))
            return
        v = max(4, min(80, v))
        self.multi_target_viewport_var.set(str(v))
        try:
            if v != int(CONFIG_STATE.multi_target_viewport_tiles):
                _set_config_value(CFG_MULTI_TARGET_VIEWPORT_TILES, v)
                save_settings()
        except Exception as e:
            _log_warn(f"[GUI] Multi-target viewport tiles: {e}")
        self._refresh_combat_strategy_status()

    def _show_strategy_apply_overlay(self) -> None:
        if getattr(self, "_strategy_busy_cover", None) is not None:
            return
        try:
            cover = tk.Frame(self.root, bg="#0c1222", highlightthickness=0)
            cover.place(relx=0, rely=0, relwidth=1, relheight=1)
            cover.lift()
            box = tk.Frame(cover, bg="#1e293b", highlightbackground="#475569", highlightthickness=1)
            box.place(relx=0.5, rely=0.5, anchor="center")
            tk.Label(
                box,
                text="Applying strategy…",
                bg="#1e293b",
                fg="#f1f5f9",
                font=("Segoe UI", 11, "bold"),
            ).pack(padx=28, pady=(20, 8))
            pb = ttk.Progressbar(box, mode="indeterminate", length=220)
            pb.pack(padx=28, pady=(0, 20))
            pb.start(14)
            self._strategy_busy_cover = cover
            self._strategy_busy_pb = pb
            self.root.update_idletasks()
        except Exception:
            self._hide_strategy_apply_overlay()

    def _hide_strategy_apply_overlay(self) -> None:
        try:
            pb = getattr(self, "_strategy_busy_pb", None)
            if pb is not None:
                pb.stop()
        except tk.TclError:
            pass
        except Exception:
            pass
        self._strategy_busy_pb = None
        try:
            c = getattr(self, "_strategy_busy_cover", None)
            if c is not None:
                c.destroy()
        except tk.TclError:
            pass
        except Exception:
            pass
        self._strategy_busy_cover = None

    def on_combat_strategy_change(self, event=None):
        self._show_strategy_apply_overlay()
        try:
            self.root.update_idletasks()
            try:
                sid = _strategy_id_from_gui_label(self.combat_strategy_combo.get())
                _set_config_value(CFG_COMBAT_STRATEGY, sid)
            except Exception as e:
                _log_warn(f"[GUI] Combat strategy failed: {e}")
                return
            if _normalize_combat_strategy(CONFIG_STATE.combat_strategy) == COMBAT_STRATEGY_CENTAUR:
                try:
                    _set_config_value(CFG_WEAPON_MODE, WEAPON_MODE_MELEE)
                    if hasattr(self, "weapon_mode_combo"):
                        self.weapon_mode_combo.set(_weapon_label_for_mode(WEAPON_MODE))
                        self._sync_weapon_dependent_widgets()
                except Exception as ex:
                    _log_warn(f"[GUI] Centaur strategy could not force melee: {ex}")
            lbl = _strategy_label_for_id(CONFIG_STATE.combat_strategy)
            try:
                if self.combat_strategy_combo.get() != lbl:
                    self.combat_strategy_combo.set(lbl)
            except Exception:
                pass
            self._refresh_combat_strategy_status()
            save_settings()
            _log_info(f"[GUI] Combat strategy: {lbl}")
            if _normalize_combat_strategy(CONFIG_STATE.combat_strategy) != COMBAT_STRATEGY_CENTAUR:
                global CENTAUR_XP_GATE_ACTIVE, CENTAUR_XP_GATE_BASELINE, CENTAUR_XP_GATE_DEADLINE_MONO
                CENTAUR_XP_GATE_ACTIVE = False
                CENTAUR_XP_GATE_BASELINE = None
                CENTAUR_XP_GATE_DEADLINE_MONO = 0.0
            _append_recent_chat("Strategy", f"Strategy set to: {lbl}", color="strategy")
            try:
                self._refresh_chat_panel()
            except Exception:
                pass
        finally:
            self._hide_strategy_apply_overlay()

    def on_weapon_mode_change(self, event=None):
        try:
            mode = _weapon_mode_from_gui_label(self.weapon_mode_combo.get())
            _set_config_value(CFG_WEAPON_MODE, mode)
        except Exception as e:
            _log_warn(f"[GUI] Weapon preset failed: {e}")
            return
        lbl = _weapon_label_for_mode(WEAPON_MODE)
        try:
            if self.weapon_mode_combo.get() != lbl:
                self.weapon_mode_combo.set(lbl)
        except Exception:
            pass
        self._sync_weapon_dependent_widgets()
        self._refresh_combat_strategy_status()
        save_settings()
        _log_info(f"[GUI] Weapon preset: {lbl} (tiles {FLANK_RANGE})")

    def _refresh_weapon_mode_status_label(self):
        if not hasattr(self, "weapon_mode_status"):
            return
        mode = _normalize_weapon_mode(WEAPON_MODE)
        if mode == WEAPON_MODE_UNARMED:
            hint = "Melee reach · directional client clicks (no Ctrl). Record four click points on the Bot tab."
        elif mode == WEAPON_MODE_MELEE:
            hint = "1 tile · face the NPC, then Ctrl hold attacks."
        elif mode == WEAPON_MODE_BOW:
            hint = "2 tiles · ranged standoff; sticky option applies after first Ctrl."
        else:
            hint = "Lotus · engage from up to 3 tiles, then commit to 2-tile standoff."
        muted = "#94a3b8" if DARK_MODE else "#64748b"
        self._set_label_cached("status:weapon_mode", self.weapon_mode_status, hint, muted)

    def on_combat_dash_toggle(self):
        self._set_global_bool(
            CFG_COMBAT_DASH_ENABLED,
            self.combat_dash_enabled_var.get(),
            log_message="[GUI] Combat dash (F2): {state}",
        )
        self._refresh_combat_dash_status_label()
        self._sync_harvest_dash_row_visibility()

    def on_combat_dash_min_change(self, event=None):
        ok = self._apply_bounded_int_setting(
            tk_var=self.combat_dash_min_var,
            global_name=CFG_COMBAT_DASH_MIN_TILES,
            min_value=3,
            max_value=30,
            status_label=None,
            clamp=True,
        )
        if ok:
            save_settings()
        self._refresh_combat_dash_status_label()

    def on_combat_dash_cooldown_change(self, event=None):
        ok = self._apply_simple_float_setting(
            tk_var=self.combat_dash_cooldown_var,
            global_name=CFG_COMBAT_DASH_COOLDOWN_S,
            fallback_value=COMBAT_DASH_COOLDOWN_S,
            min_value=0.5,
            max_value=120.0,
            invalid_message="[GUI] Invalid dash cooldown; keeping {value}",
            success_message="[GUI] COMBAT_DASH_COOLDOWN_S = {value}",
        )
        if ok:
            save_settings()
        self._refresh_combat_dash_status_label()

    def _refresh_combat_dash_status_label(self):
        if not hasattr(self, "combat_dash_status"):
            return
        try:
            self.combat_dash_status.config(
                text=(
                    f"Dash: {'on' if COMBAT_DASH_ENABLED else 'off'}, "
                    f"min {COMBAT_DASH_MIN_TILES} tiles, {COMBAT_DASH_COOLDOWN_S}s, key {COMBAT_DASH_KEY}"
                )
            )
        except Exception:
            pass

    def _refresh_other_players_panel(self):
        """Refresh live other-player list, keyed by player name to avoid duplicate rows."""
        if not hasattr(self, "other_players_tree"):
            return

        try:
            _, map_snapshot = _get_map_snapshot()
            snapshot = [item for item in map_snapshot if item.get("type") == "other_player"]
        except Exception:
            snapshot = []

        try:
            self_addr = (self_player_address or "").upper()
            self_name = (self_player_name or "").strip()
            self_meta = {}
            if self_addr:
                self_meta = _get_other_player_meta(self_addr)

            self_xy = self.player_data_manager.get_data() or {}
            snapshot.append({
                "type": "other_player",
                "name": self_name or self_meta.get("name") or "ME",
                "level": self_meta.get("level"),
                "facing": self_meta.get("facing") if isinstance(self_meta.get("facing"), int) else self_xy.get("direction"),
                "X": self_xy.get("x"),
                "Y": self_xy.get("y"),
                "address_x": self_addr or "",
                "_is_self": True,
            })
        except Exception:
            pass

        def _fmt_addr(addr_hex: str) -> str:
            if not addr_hex:
                return "0x?"
            try:
                return f"0x{int(str(addr_hex), 16):X}"
            except Exception:
                return str(addr_hex)

        merged: Dict[str, Dict[str, Any]] = {}
        for item in snapshot:
            try:
                name = (item.get("name") or "").strip()
                level = item.get("level")
                facing = item.get("facing")
                x = item.get("X")
                y = item.get("Y")
                addr = (item.get("address_x") or "").upper()
                is_self = bool(item.get("_is_self", False))

                name_key = _player_name_key(name)
                key = f"name:{name_key}" if name_key else f"addr:{addr or id(item)}"

                row = merged.get(key)
                if row is None:
                    merged[key] = {
                        "name": name or "?",
                        "addr": addr,
                        "level": level if isinstance(level, int) else None,
                        "facing": facing if isinstance(facing, int) else None,
                        "x": x,
                        "y": y,
                        "is_self": is_self,
                    }
                else:
                    if name and row.get("name") == "?":
                        row["name"] = name
                    if addr and not row.get("addr"):
                        row["addr"] = addr
                    if isinstance(level, int):
                        row["level"] = level
                    if isinstance(facing, int):
                        row["facing"] = facing
                    if x is not None and y is not None:
                        row["x"] = x
                        row["y"] = y
                    if is_self:
                        row["is_self"] = True
            except Exception:
                continue

        active_keys = set(merged.keys())
        existing_keys = set(self._other_player_row_ids.keys())
        tree = self.other_players_tree

        for key in (existing_keys - active_keys):
            iid = self._other_player_row_ids.pop(key, None)
            if iid:
                try:
                    tree.delete(iid)
                except Exception:
                    pass

        sorted_keys = sorted(active_keys, key=lambda k: (
            0 if merged[k].get("is_self") else 1,
            str(merged[k].get("name") or "").casefold(),
            str(k),
        ))

        for idx, key in enumerate(sorted_keys):
            row = merged[key]
            name_display = f"{row.get('name') or '?'}({_fmt_addr(row.get('addr') or '')})"
            values = (
                name_display,
                row.get("level") if isinstance(row.get("level"), int) else "?",
                row.get("facing") if isinstance(row.get("facing"), int) else "?",
                row.get("x") if row.get("x") is not None else "?",
                row.get("y") if row.get("y") is not None else "?",
            )
            iid = self._other_player_row_ids.get(key)
            if iid:
                try:
                    tree.item(iid, values=values)
                except Exception:
                    iid = None
            if not iid:
                iid = tree.insert("", "end", values=values)
                self._other_player_row_ids[key] = iid
            try:
                tree.move(iid, "", idx)
            except Exception:
                pass

        self._set_label_cached("other_players:summary", self.other_players_summary, f"Active: {len(sorted_keys)}")

    def on_fast_click_params_change(self, event=None):
        ok_burst = self._apply_bounded_int_setting(
            tk_var=self.fast_click_burst_var,
            global_name=CFG_FAST_CLICK_BURST_COUNT,
            min_value=1,
            max_value=10,
            clamp=True,
        )
        ok_gap = self._apply_bounded_float_setting(
            tk_var=self.fast_click_gap_var,
            global_name=CFG_FAST_CLICK_GAP_S,
            min_value=0.02,
            max_value=1.0,
        )
        if ok_burst or ok_gap:
            _log_info(f"[FAST_CLICK] burst={FAST_CLICK_BURST_COUNT} gap={FAST_CLICK_GAP_S:.3f}s")
            save_settings()
        else:
            _log_warn("[FAST_CLICK] Invalid burst/gap; keeping current values.")

    def _update_session_exp_metrics(self, stats: Optional[Dict[str, Any]], now_ts: float):
        """Update session EXP and EXP/hr labels while session tracking is active."""
        if not self._session_exp_active or not stats:
            return

        exp_raw = stats.get("exp")
        try:
            exp_now = int(exp_raw)
        except Exception:
            return

        if self._session_exp_last_value is None:
            self._session_exp_last_value = exp_now
        else:
            if exp_now >= self._session_exp_last_value:
                self._session_exp_total += (exp_now - self._session_exp_last_value)
            self._session_exp_last_value = exp_now

        started_ts = self._session_exp_started_at if self._session_exp_started_at is not None else now_ts
        elapsed_s = max(1.0, float(now_ts - started_ts))
        exp_per_hour = int((self._session_exp_total * 3600.0) / elapsed_s)

        try:
            self.session_exp_label.config(text=f"{self._session_exp_total:,}")
            self.session_exp_hour_label.config(text=f"{exp_per_hour:,}")
        except Exception:
            pass

    def _set_bool_status(self, label_widget, enabled: bool, on_text: str, off_text: str):
        self._set_label_cached(
            key=f"label:{id(label_widget)}",
            label_widget=label_widget,
            text=(on_text if enabled else off_text),
            foreground=("green" if enabled else "red"),
        )

    def _set_var_if_unfocused(self, focused_widget, entry_attr: str, tk_var, value: Any):
        entry_widget = getattr(self, entry_attr, None)
        if entry_widget is None or focused_widget is not entry_widget:
            self._set_var_cached(f"var:{id(tk_var)}", tk_var, str(value))

    def _set_var_cached(self, key: str, tk_var, value: Any):
        if self._ui_cache.get(key) != value:
            tk_var.set(value)
            self._ui_cache[key] = value

    def _set_label_cached(self, key: str, label_widget, text: str, foreground: Optional[str] = None):
        target = (text, foreground)
        if self._ui_cache.get(key) == target:
            return
        kwargs = {"text": text}
        if foreground is not None:
            kwargs["foreground"] = foreground
        label_widget.config(**kwargs)
        self._ui_cache[key] = target

    def _set_button_state_cached(self, key: str, button_widget, state: str):
        if self._ui_cache.get(key) != state:
            button_widget.config(state=state)
            self._ui_cache[key] = state

    def _refresh_runtime_status_labels(self):
        self._refresh_weapon_mode_status_label()
        self._set_bool_status(self.boss_aggro_status, bool(BOSS_AGGRO_TOGGLE), "Status: ENABLED", "Status: DISABLED")
        self._set_label_cached("status:sit_timer", self.sit_timer_status, f"Current: {SIT_TIMER_SECONDS}s")
        self._set_label_cached("status:last_moved", self.last_moved_timer_status, f"Current: {LAST_MOVED_TIMER_SECONDS}s")
        self._set_label_cached("status:f5_taps", self.f5_taps_status, f"Current: {F5_TAP_COUNT}")
        self._set_label_cached("status:wander_timeout", self.wander_timeout_status, f"Current: {int(WANDER_TIMEOUT_S)}s")
        self._set_label_cached("status:kills_home", self.kills_per_home_status, f"Current: {HOME_AFTER_KILLS_N}")
        self._set_label_cached("status:home_pos", self.home_status, f"Current: ({HOME_POS[0]}, {HOME_POS[1]})")
        self._refresh_sanity_status_label()
        if bot_running:
            self._set_label_cached("status:bot", self.bot_status_label, "Status: RUNNING", "green")
            self._set_button_state_cached("state:start_btn", self.start_bot_button, tk.DISABLED)
            self._set_button_state_cached("state:stop_btn", self.stop_bot_button, tk.NORMAL)
        else:
            self._set_label_cached("status:bot", self.bot_status_label, "Status: STOPPED", "red")
            self._set_button_state_cached("state:start_btn", self.start_bot_button, tk.NORMAL)
            self._set_button_state_cached("state:stop_btn", self.stop_bot_button, tk.DISABLED)

    def _refresh_quarantine_label(self, now_ts: float):
        try:
            remaining_quarantine = float(speech_quarantine_until) - now_ts
            if remaining_quarantine > 0:
                src = (speech_quarantine_source or "??").strip()
                reason = (speech_quarantine_reason or "").strip()
                reason_short = reason[:56]
                secs_left = int(remaining_quarantine) if remaining_quarantine.is_integer() else int(remaining_quarantine) + 1
                text = f"Quarantine: ACTIVE ({secs_left}s) from {src}"
                if reason_short:
                    text = f"{text} | {reason_short}"
                self._set_label_cached("speech:quarantine", self.speech_quarantine_lbl, text, "#ff5f5f")
            else:
                self._set_label_cached("speech:quarantine", self.speech_quarantine_lbl, "Quarantine: OFF", "#7CFC00")
        except Exception:
            pass

    def _refresh_chat_panel(self):
        try:
            current_chat = list(recent_speech_log)[-30:]
            if current_chat == self._last_chat_snapshot:
                return
            self.chat_list.delete(0, tk.END)
            for entry in current_chat:
                if len(entry) >= 4:
                    ts, who, text, color = entry[0], entry[1], entry[2], entry[3]
                else:
                    ts, who, text = entry[:3]
                    color = None
                hh = time.strftime("%H:%M:%S", time.localtime(ts))
                who_label = str(who).strip() if who else "??"
                line = f"{hh} {who_label}: {text[:70]}"
                self.chat_list.insert(tk.END, line)
                if color:
                    fg = CHAT_COLOR_MAP.get(color, color)
                    try:
                        row_index = self.chat_list.size() - 1
                        self.chat_list.itemconfig(row_index, fg=fg)
                    except Exception:
                        pass

            if recent_speech_log:
                last_entry = recent_speech_log[-1]
                if len(last_entry) >= 4:
                    ts, who, text, color = last_entry[0], last_entry[1], last_entry[2], last_entry[3]
                else:
                    ts, who, text = last_entry[:3]
                    color = None
                fg = CHAT_COLOR_MAP.get(color, color) if color else None
                self._set_label_cached("speech:last", self.last_speech_lbl, f"Last: {text[:80]}", foreground=fg)
            else:
                self._set_label_cached("speech:last", self.last_speech_lbl, "Last: ")
            self._last_chat_snapshot = current_chat
        except Exception:
            pass

    def _map_render_signature(self, player_data: Dict[str, Any]):
        """Lightweight signature used to skip redundant map redraws."""
        map_ver = _get_map_version()
        path_len = len(current_path_tiles)
        path_head = current_path_tiles[0] if path_len else None
        path_tail = current_path_tiles[-1] if path_len else None
        lock_flash = (int(time.time() * 6) % 2) if current_target_npc else 0
        try:
            canvas = getattr(self, "canvas", None)
            if canvas is not None and canvas.winfo_exists():
                cw = int(canvas.winfo_width())
                ch = int(canvas.winfo_height())
            else:
                cw, ch = 0, 0
        except tk.TclError:
            cw, ch = 0, 0
        attack_on = bool(globals().get("ATTACK_ACTIVE"))
        try:
            wc = len(self._walkable_coords_cache)
        except Exception:
            wc = 0
        return (
            map_ver,
            int(player_data.get("x", 0)),
            int(player_data.get("y", 0)),
            int(player_data.get("direction", 0)),
            self.show_coords_var.get() if hasattr(self, "show_coords_var") else False,
            self._hovered_tile,
            path_len,
            path_head,
            path_tail,
            cw,
            ch,
            int(self._map_tile_w),
            int(self._map_zoom_level),
            int(self._map_grid_radius),
            attack_on,
            bool(getattr(self, "_map_edit_mode", False)),
            wc,
            current_target_npc,
            globals().get("current_secondary_target_npc"),
            _mt_queue_preview_endpoint_signature(),
            lock_flash,
        )

    def update_ui(self):
        """
        Event-driven UI updates for efficiency:
        - Map/NPCs: up to ~50 Hz (MAP_DATA_POLL + UI_MAP_REFRESH; redraw when map version changes)
        - Stats: 2 Hz (500ms)
        - Chat: only when new messages
        - Player position: follows UI_UPDATE_INTERVAL_MS
        """
        if not getattr(self, "_ui_running", True):
            return
        try:
            if not self.root.winfo_exists():
                return
        except tk.TclError:
            return

        now = time.time()
        
        data = self.player_data_manager.get_data()
        self._set_label_cached("player:x", self.labels["X"], str(data["x"]))
        self._set_label_cached("player:y", self.labels["Y"], str(data["y"]))
        self._set_label_cached("player:dir", self.labels["Direction"], str(data["direction"]))
        if hasattr(self, "player_hero_name_lbl"):
            pname = (globals().get("self_player_name") or "").strip()
            hero_disp = pname if pname else "Waiting for character…"
            self._set_label_cached("player:hero_name", self.player_hero_name_lbl, hero_disp)
        if hasattr(self, "_hp_vital_canvas"):
            try:
                stats_snap = getattr(self, "_last_stats_snapshot", {}) or {}
                max_hp = stats_snap.get("max_hp") or 0
                max_mp = stats_snap.get("max_mana") or 0
                ch = read_current_hp()
                cm = read_current_mana()
                self._update_vital_bar_widget(
                    self._hp_vital_canvas, self._hp_vital_fill, self._hp_vital_txt,
                    ch, max_hp, "#22c55e", "HP",
                )
                self._update_vital_bar_widget(
                    self._tp_vital_canvas, self._tp_vital_fill, self._tp_vital_txt,
                    cm, max_mp, "#38bdf8", "TP",
                )
            except Exception:
                pass
        if hasattr(self, "_npc_hp_vital_canvas"):
            try:
                tgt = globals().get("current_target_npc")
                engaging = bool(
                    tgt
                    and (
                        is_attacking()
                        or recently_attacking(tgt, window=2.0)
                    )
                )
                if engaging:
                    if not self._npc_target_vitals_packed:
                        self._npc_target_vitals_frame.pack(fill="x", pady=(8, 0))
                        self._npc_target_vitals_packed = True
                    nc, nm = read_target_npc_hp(tgt)
                    self._update_vital_bar_widget(
                        self._npc_hp_vital_canvas,
                        self._npc_hp_vital_fill,
                        self._npc_hp_vital_txt,
                        nc,
                        nm,
                        "#f97316",
                        "NPC",
                    )
                else:
                    if self._npc_target_vitals_packed:
                        self._npc_target_vitals_frame.pack_forget()
                        self._npc_target_vitals_packed = False
            except Exception:
                pass
        self._refresh_walkable_record_status(now)
        self._refresh_map_id_ui_and_autoload()

        if hasattr(self, "harv_list"):
            try:
                hk = _harvest_profile_storage_key()
                if self._last_harvest_profile_key != hk and not getattr(self, "_harvest_editing", False):
                    self._last_harvest_profile_key = hk
                    self.refresh_harvest_list()
            except Exception:
                pass

        if now - self._last_runtime_update > UI_RUNTIME_REFRESH_S:
            self._set_var_cached("var:click_toggle", self.click_toggle_var, bool(CLICKING_ENABLED))
            self._set_var_cached("var:fast_click", self.fast_click_var, bool(FAST_CLICK))
            if hasattr(self, "heal_x_enabled_var"):
                self._set_var_cached("var:heal_x_enabled", self.heal_x_enabled_var, bool(HEAL_X_ENABLED))
            if hasattr(self, "auto_mapid_var"):
                self._set_var_cached("var:auto_mapid", self.auto_mapid_var, bool(AUTO_LOAD_MAP_BY_ID))
            if hasattr(self, "combat_sticky_target_var"):
                self._set_var_cached("var:combat_sticky", self.combat_sticky_target_var, bool(COMBAT_STICKY_TARGET))
            if hasattr(self, "weapon_mode_combo"):
                try:
                    _fc = self.root.focus_get()
                except Exception:
                    _fc = None
                if _fc != self.weapon_mode_combo:
                    _wl = _weapon_label_for_mode(WEAPON_MODE)
                    if self.weapon_mode_combo.get() != _wl:
                        self.weapon_mode_combo.set(_wl)
                self._sync_weapon_dependent_widgets()
            if hasattr(self, "combat_dash_enabled_var"):
                self._set_var_cached("var:combat_dash", self.combat_dash_enabled_var, bool(COMBAT_DASH_ENABLED))
            if hasattr(self, "combat_dash_min_var"):
                self._set_var_cached("var:combat_dash_min", self.combat_dash_min_var, str(COMBAT_DASH_MIN_TILES))
            if hasattr(self, "combat_dash_cooldown_var"):
                self._set_var_cached("var:combat_dash_cd", self.combat_dash_cooldown_var, str(COMBAT_DASH_COOLDOWN_S))
            self._refresh_combat_dash_status_label()
            self._sync_harvest_dash_row_visibility()
            self._refresh_runtime_status_labels()
            self._refresh_walkable_warning_label()

            try:
                focused = self.root.focus_get()
            except Exception:
                focused = None
            self._set_var_if_unfocused(focused, "fast_click_burst_entry", self.fast_click_burst_var, FAST_CLICK_BURST_COUNT)
            self._set_var_if_unfocused(focused, "fast_click_gap_entry", self.fast_click_gap_var, FAST_CLICK_GAP_S)
            self._refresh_quarantine_label(now)
            self._last_runtime_update = now

        map_iv = float(UI_MAP_REFRESH_S)
        if self._should_process_minimap_updates():
            try:
                if int(getattr(self, "_map_last_npc_count", 0)) >= int(MAP_UI_HEAVY_NPC_THRESHOLD):
                    map_iv = max(map_iv, float(MAP_UI_REDRAW_INTERVAL_HEAVY_S))
            except Exception:
                pass
        if now - self._last_map_draw > map_iv:
            if self._should_process_minimap_updates():
                try:
                    sig = self._map_render_signature(data)
                    if sig != self._last_map_signature:
                        self.draw_map()
                        self._last_map_signature = sig
                    if hasattr(self, "harv_list") and self._is_map_tab_active():
                        self._update_harvest_node_highlight()
                except tk.TclError:
                    pass
                except Exception:
                    pass
            self._last_map_draw = now
        if now - self._last_other_players_update > UI_OTHER_PLAYERS_REFRESH_S:
            if self._is_botting_tab_active():
                self._refresh_other_players_panel()
            self._last_other_players_update = now
        if self._is_npcs_tab_active():
            mo = time.monotonic()
            if mo - float(getattr(self, "_last_nearby_npc_ui_mono", 0.0)) >= float(
                getattr(self, "NPC_NEARBY_PANEL_REFRESH_S", 0.12)
            ):
                self._last_nearby_npc_ui_mono = mo
                try:
                    self._refresh_nearby_npc_panel()
                except Exception:
                    pass
        if now - self._last_stats_update > UI_STATS_REFRESH_S:
            stats = read_all_stats()
            if stats:
                self._last_stats_snapshot = dict(stats)
                for key, val in stats.items():
                    if key in self.stats_labels:
                        self._set_label_cached(f"stats:{key}", self.stats_labels[key], str(val if val is not None else "N/A"))
                self._update_session_exp_metrics(stats, now)
                if hasattr(self, "player_hero_level_lbl"):
                    lvl = stats.get("level")
                    if lvl is not None and str(lvl).strip() not in ("", "None", "N/A"):
                        self._set_label_cached(
                            "player:hero_level",
                            self.player_hero_level_lbl,
                            f"Level {lvl}",
                        )
                    else:
                        self._set_label_cached("player:hero_level", self.player_hero_level_lbl, "Level —")
            
            try:
                curr_hp = read_current_hp()  # Get HP from Frida hook
                curr_mp = read_current_mana()  # Get mana from Frida hook
                max_hp = stats.get('max_hp', 0) if stats else 0
                max_mp = stats.get('max_mana', 0) if stats else 0
                
                if curr_hp is not None and max_hp:
                    hp_text = f"{curr_hp}/{max_hp}"
                else:
                    hp_text = "N/A"
                self._set_label_cached("player:hp_text", self.hp_mp_label, hp_text)
                
                if curr_mp is not None and max_mp:
                    mp_text = f"{curr_mp}/{max_mp}"
                else:
                    mp_text = "N/A"
                self._set_label_cached("player:mp_text", self.mp_label, mp_text)
            except Exception as e:
                _warn_throttled("ui:hpmp", f"[UI] HP/MP panel refresh error: {e}", interval_s=5.0)
            
            self._last_stats_update = now
        if now - self._last_chat_update > UI_CHAT_REFRESH_S:
            self._refresh_chat_panel()
            self._last_chat_update = now

        try:
            self._refresh_heal_x_status_label()
        except Exception:
            pass

        try:
            if self._ui_running and self.root.winfo_exists():
                self.root.after(UI_UPDATE_INTERVAL_MS, self.update_ui)
        except tk.TclError:
            self._ui_running = False
        except Exception as e:
            _warn_throttled("ui:schedule", f"[UI] update scheduling error: {e}", interval_s=5.0)

    def _collect_map_snapshots(self):
        """Capture map snapshots once per frame for consistent render/counts."""
        try:
            _, map_snapshot = _get_map_snapshot()
            npc_snapshot = []
            other_players_snapshot = []
            for item in map_snapshot:
                item_type = item.get("type")
                if item_type == "npc":
                    npc_snapshot.append(item)
                elif item_type == "other_player":
                    other_players_snapshot.append(item)
            npc_snapshot = _filter_npcs_for_map_display(npc_snapshot)
            if _normalize_combat_strategy(CONFIG_STATE.combat_strategy) == COMBAT_STRATEGY_CENTAUR:
                npc_snapshot = [
                    n
                    for n in npc_snapshot
                    if _npc_unique_id_matches_slot(n.get("unique_id"), CENTAUR_NPC_UID)
                ]
        except Exception:
            npc_snapshot = []
            other_players_snapshot = []

        try:
            map_info_snapshot = list(MAP_INFO_ENTITIES or [])
        except Exception:
            map_info_snapshot = []
        return npc_snapshot, other_players_snapshot, map_info_snapshot

    def _update_entity_counts(self, npc_snapshot=None, other_players_snapshot=None):
        """Update the player and NPC count labels."""
        try:
            if npc_snapshot is None or other_players_snapshot is None:
                npc_snapshot, other_players_snapshot, _ = self._collect_map_snapshots()
            npc_count = len(npc_snapshot)
            player_count = 1 + len(other_players_snapshot)  # include self
            self._set_label_cached("map:player_count", self.player_count_label, str(player_count))
            self._set_label_cached("map:npc_count", self.npc_count_label, str(npc_count))
        except Exception:
            pass

    def _map_popup_canvas_valid(self) -> bool:
        try:
            c = getattr(self, "_map_popup_canvas", None)
            return c is not None and bool(c.winfo_exists())
        except tk.TclError:
            return False

    def _is_dashboard_tab_active(self) -> bool:
        return int(getattr(self, "_current_main_tab", 0)) == int(getattr(self, "_main_tab_dashboard", 0))

    def _is_botting_tab_active(self) -> bool:
        return int(getattr(self, "_current_main_tab", -1)) == int(getattr(self, "_main_tab_botting", 1))

    def _is_map_tab_active(self) -> bool:
        return int(getattr(self, "_current_main_tab", -1)) == int(getattr(self, "_main_tab_map", 5))

    def _is_npcs_tab_active(self) -> bool:
        return int(getattr(self, "_current_main_tab", -1)) == int(getattr(self, "_main_tab_npcs", 4))

    def _should_process_minimap_updates(self) -> bool:
        return self._is_map_tab_active() or self._map_popup_canvas_valid()

    def draw_map(self):
        if not self._should_process_minimap_updates():
            return
        t0 = time.perf_counter()
        try:
            npc_snapshot, other_players_snapshot, map_info_snapshot = self._collect_map_snapshots()
            self._map_last_npc_count = len(npc_snapshot)
            if self._is_map_tab_active():
                self._update_entity_counts(npc_snapshot, other_players_snapshot)
                self._render_map(self.canvas, npc_snapshot, other_players_snapshot, map_info_snapshot)
            if self._map_popup_canvas_valid():
                self._render_map(self._map_popup_canvas, npc_snapshot, other_players_snapshot, map_info_snapshot, scale=1.5)
        finally:
            self._record_map_perf(time.perf_counter() - t0)

    def _record_map_perf(self, elapsed_s: float) -> None:
        """Update footer with map redraw FPS (sliding window) and frame time (last + avg)."""
        try:
            now_m = time.monotonic()
            self._map_perf_ms_samples.append(max(0.0, float(elapsed_s) * 1000.0))
            self._map_perf_mono_samples.append(now_m)
            if len(self._map_perf_mono_samples) >= 2:
                window_s = self._map_perf_mono_samples[-1] - self._map_perf_mono_samples[0]
                n_frames = len(self._map_perf_mono_samples) - 1
                fps = n_frames / window_s if window_s > 1e-6 else 0.0
            else:
                fps = 0.0
            avg_ms = sum(self._map_perf_ms_samples) / max(1, len(self._map_perf_ms_samples))
            last_ms = self._map_perf_ms_samples[-1] if self._map_perf_ms_samples else 0.0
            if now_m - float(getattr(self, "_map_perf_label_last_update", 0.0)) < 0.18:
                return
            self._map_perf_label_last_update = now_m
            txt = f"Map {fps:.0f} fps · {last_ms:.1f} ms · {avg_ms:.1f} ms avg"
            fg = "#94a3b8"
            if last_ms > 50.0:
                fg = "#fb923c"
            elif last_ms > 33.0:
                fg = "#facc15"
            lbl = getattr(self, "map_perf_label", None)
            if lbl is not None and lbl.winfo_exists():
                lbl.config(text=txt, fg=fg)
        except tk.TclError:
            pass
        except Exception:
            pass

    def _render_map(self, canvas, npc_snapshot, other_players_snapshot, map_info_snapshot, *, scale: float = 1.0):
        if canvas is None or not canvas.winfo_exists():
            return

        canvas.delete("all")
        canvas_w = max(int(canvas.winfo_width()), 1)
        canvas_h = max(int(canvas.winfo_height()), 1)
        tile_w, tile_h, cx, cy, grid_radius = self._map_geometry_for_canvas(canvas, scale=scale)
        px, py = self._player_coords()
        show_coords = bool(self.show_coords_var.get())

        create_rectangle = canvas.create_rectangle
        create_polygon = canvas.create_polygon
        create_text = canvas.create_text
        create_oval = canvas.create_oval
        create_line = canvas.create_line
        create_rectangle(0, 0, canvas_w, canvas_h, fill="#0f132a", outline="")

        safe_coords = self._walkable_coords_cache
        hovered = self._hovered_tile
        mob_filters = MOB_ID_FILTERS
        resource_map_ids = RESOURCE_MAP_IDS
        priority_lookup = {pid: idx for idx, pid in enumerate(PRIORITY_TARGETS)}

        def _in_view(tx, ty):
            return abs(tx - px) <= grid_radius + 1 and abs(ty - py) <= grid_radius + 1

        ent_r = self._map_entity_render_radius(grid_radius)
        try:
            _lod_detail_r = int(grid_radius) + int(MAP_UI_NPC_LOD_DETAIL_CHEB_EXTRA)
        except Exception:
            _lod_detail_r = int(grid_radius) + 3

        def _in_view_entity(tx, ty):
            """Larger window so distant NPCs/players still render when radius preset is wide."""
            try:
                tx_i, ty_i = int(tx), int(ty)
            except Exception:
                return False
            return abs(tx_i - px) <= ent_r and abs(ty_i - py) <= ent_r

        def _poly(tx, ty):
            return self._tile_polygon(px, py, tx, ty, tile_w, tile_h, cx, cy)

        def _center(tx, ty):
            return self._tile_center(px, py, tx, ty, tile_w, tile_h, cx, cy)

        def _center_ok(center):
            if not center:
                return False
            cx0, cy0 = center
            if cx0 is None or cy0 is None:
                return False
            if isinstance(cx0, float) and (cx0 != cx0 or abs(cx0) > 10000):
                return False
            return True

        for entity in map_info_snapshot:
            try:
                ex, ey = entity['x'], entity['y']
                if not _in_view_entity(ex, ey):
                    continue
                cheb_e = max(abs(int(ex) - px), abs(int(ey) - py))
                if cheb_e <= _lod_detail_r:
                    create_polygon(_poly(ex, ey), fill="", outline="#00FFFF", width=2, dash=(2, 2))
                    center = _center(ex, ey)
                    if _center_ok(center):
                        direction = entity.get('direction', '?')
                        create_text(
                            center[0],
                            center[1] - 10,
                            text=f"ID:{entity['id']}\nD:{direction}",
                            fill="#00FFFF",
                            font=("Segoe UI", 7, "bold"),
                        )
                else:
                    center = _center(int(ex), int(ey))
                    if _center_ok(center):
                        create_oval(
                            center[0] - 2,
                            center[1] - 2,
                            center[0] + 2,
                            center[1] + 2,
                            fill="",
                            outline="#00FFFF",
                            width=1,
                            dash=(2, 3),
                        )
            except Exception:
                pass

        for dx in range(-grid_radius, grid_radius + 1):
            for dy in range(-grid_radius, grid_radius + 1):
                tx = px + dx
                ty = py + dy
                try:
                    fill = "#30405c" if (tx, ty) in safe_coords else "#1a1f2a"
                    if (
                        self._map_edit_mode
                        and self._map_edit_baseline is not None
                        and (tx, ty) in safe_coords
                        and (tx, ty) not in self._map_edit_baseline
                    ):
                        fill = "#f472b6"
                    if hovered == (tx, ty):
                        fill = "#fff4a0"
                    create_polygon(_poly(tx, ty), fill=fill, outline="#2b3348", width=1)
                    if show_coords:
                        center = _center(tx, ty)
                        if _center_ok(center):
                            text_color = "#000" if (tx, ty) in safe_coords else "#fff"
                            create_text(center[0], center[1], text=f"{tx},{ty}", fill=text_color, font=("Segoe UI", 8, "bold"))
                except Exception:
                    pass

        queue_preview_color = "#6b7280"
        queue_preview_dot_outline = "#4b5563"
        if _mt_queue_effective():
            p_addr = globals().get("current_target_npc")
            s_addr = globals().get("current_secondary_target_npc")
            if p_addr and s_addr:
                t_pri = _mt_npc_tile_from_snapshot(p_addr, npc_snapshot)
                t_sec = _mt_npc_tile_from_snapshot(s_addr, npc_snapshot)
                if t_pri and t_sec and t_pri != t_sec:
                    q_tiles: List[Tuple[int, int]] = []
                    try:
                        if safe_coords and t_pri in safe_coords and t_sec in safe_coords:
                            now_m_q = time.monotonic()
                            _qc = getattr(self, "_map_mt_qpath_cache", None)
                            if (
                                _qc is not None
                                and _qc[0] == t_pri
                                and _qc[1] == t_sec
                                and (now_m_q - _qc[3]) < float(MAP_UI_MT_QPATH_CACHE_TTL_S)
                            ):
                                q_tiles = list(_qc[2])
                            else:
                                _qp = astar_pathfinding(t_pri, t_sec, safe_coords, set())
                                if _qp and len(_qp) >= 2:
                                    q_tiles = list(_qp)
                                if len(q_tiles) < 2:
                                    q_tiles = [t_pri, t_sec]
                                try:
                                    self._map_mt_qpath_cache = (t_pri, t_sec, tuple(q_tiles), now_m_q)
                                except Exception:
                                    pass
                    except Exception:
                        q_tiles = []
                    if len(q_tiles) < 2:
                        q_tiles = [t_pri, t_sec]
                    q_points: List[Tuple[float, float]] = []
                    for qx, qy in q_tiles:
                        qc = _center(qx, qy)
                        if _center_ok(qc):
                            q_points.append((float(qc[0]), float(qc[1])))
                            create_oval(
                                qc[0] - 2,
                                qc[1] - 2,
                                qc[0] + 2,
                                qc[1] + 2,
                                fill=queue_preview_color,
                                outline=queue_preview_dot_outline,
                                width=1,
                            )
                    if len(q_points) > 1:
                        q_flat: List[float] = []
                        for pxq, pyq in q_points:
                            q_flat.extend((pxq, pyq))
                        create_line(
                            *q_flat,
                            fill=queue_preview_color,
                            width=3,
                            capstyle="round",
                            joinstyle="round",
                            dash=(5, 4),
                        )

        path_color = '#ffb347'
        path_fade_time = 1.0
        now = time.time()
        show_path = current_path_tiles and (path_fade_timestamp is None or (now - path_fade_timestamp < path_fade_time))
        if show_path:
            path_points = []
            for pt in current_path_tiles:
                center = _center(pt[0], pt[1])
                path_points.append(center)
                create_oval(center[0]-3, center[1]-3, center[0]+3, center[1]+3, fill=path_color, outline='#999', width=1)
            if len(path_points) > 1:
                flattened = [coord for point in path_points for coord in point]
                create_line(*flattened, fill=path_color, width=5, capstyle='round', joinstyle='round')

        try:
            center = _center(px, py)
            if _center_ok(center):
                mx, my = float(center[0]), float(center[1])
                rw = float(tile_w) * 0.24
                rh = float(tile_h) * 0.92
                attack_on = bool(globals().get("ATTACK_ACTIVE"))
                drop_fill = "#facc15" if attack_on else "#34d399"
                drop_outline = "#a16207" if attack_on else "#047857"
                pts = self._player_teardrop_polygon(mx, my - rh * 0.08, rw, rh)
                create_polygon(pts, fill=drop_fill, outline=drop_outline, width=2)
                label_text = f"{px},{py}" if show_coords else "me"
                create_text(
                    mx,
                    my + rh * 0.62,
                    text=label_text,
                    fill=("#e2e8f0" if show_coords else "#0f172a"),
                    font=("Segoe UI", 8, "bold"),
                )
        except Exception:
            pass

        try:
            hn = globals().get("_current_harvest_node")
            if hn and globals().get("HARVEST_MODE"):
                hx, hy = int(hn[0]), int(hn[1])
                if _in_view(hx, hy):
                    hcenter = _center(hx, hy)
                    if _center_ok(hcenter):
                        create_text(
                            hcenter[0],
                            hcenter[1] - 14,
                            text="ACTIVE",
                            fill="#fef08a",
                            font=("Segoe UI", 7, "bold"),
                        )
        except Exception:
            pass

        attack_lock_addr = current_target_npc
        attack_lock_i = _addr_int(attack_lock_addr)
        npc_flash_on = (int(time.time() * 6) % 2) == 0

        for item in npc_snapshot:
            try:
                nx = int(item.get("X", px))
                ny = int(item.get("Y", py))
                mob_id = item.get("unique_id")
                cheb_n = max(abs(nx - px), abs(ny - py))
                if cheb_n > ent_r:
                    continue
                tracked = mob_id in mob_filters
                is_resource_node = mob_id is not None and mob_id in resource_map_ids
                priority_idx = priority_lookup.get(mob_id)
                row_ai = _addr_int(item.get("address_x"))
                is_attack_lock = bool(
                    attack_lock_i is not None
                    and row_ai is not None
                    and attack_lock_i == row_ai
                )
                if is_resource_node:
                    fill_color = "#c67f3b"
                    outline_color = "#ffe4b5"
                    outline_w = 2
                elif is_attack_lock:
                    flash_on = npc_flash_on
                    fill_color = "#ff0000" if flash_on else "#ff3333"
                    outline_color = "#ffffff" if flash_on else "#ff6666"
                    outline_w = 4 if flash_on else 3
                elif priority_idx == 0:
                    fill_color = "#c084fc"
                    outline_color = "#555"
                    outline_w = 1
                elif priority_idx == 1:
                    fill_color = "#a855f7"
                    outline_color = "#555"
                    outline_w = 1
                elif priority_idx == 2:
                    fill_color = "#7c3aed"
                    outline_color = "#555"
                    outline_w = 1
                else:
                    fill_color = "#ff2222" if tracked else "#fff9c4"
                    outline_color = "#555"
                    outline_w = 1
                center = _center(nx, ny)
                if cheb_n <= _lod_detail_r:
                    create_polygon(_poly(nx, ny), fill=fill_color, outline=outline_color, width=outline_w)
                    if _center_ok(center):
                        text_color = (
                            "#fff"
                            if (is_resource_node or is_attack_lock or tracked or priority_idx is not None)
                            else "#000"
                        )
                        id_text = str(mob_id) if mob_id is not None else "?"
                        if is_resource_node:
                            label_text = f"{nx},{ny}\nORE:{id_text}" if show_coords else f"ORE:{id_text}"
                        elif show_coords:
                            label_text = f"{nx},{ny}\nID:{id_text}"
                        elif tracked:
                            label_text = f"T:{id_text}"
                        else:
                            label_text = f"ID:{id_text}"
                        create_text(center[0], center[1], text=label_text, fill=text_color, font=("Segoe UI", 7, "bold"))
                elif _center_ok(center):
                    rr = 3.0
                    create_oval(
                        center[0] - rr,
                        center[1] - rr,
                        center[0] + rr,
                        center[1] + rr,
                        fill=fill_color,
                        outline=outline_color,
                        width=1,
                    )
            except Exception:
                pass

        try:
            hn_current = globals().get("_current_harvest_node")
            for hx, hy, hkind in _peek_harvest_nodes_for_map():
                if not _in_view(hx, hy):
                    continue
                is_active = (
                    bool(globals().get("HARVEST_MODE"))
                    and hn_current is not None
                    and int(hn_current[0]) == int(hx)
                    and int(hn_current[1]) == int(hy)
                )
                if hkind == "mine":
                    fill_idle, outline_idle = "#fbbf24", "#b45309"
                    fill_act, outline_act = "#fcd34d", "#92400e"
                    tag = "M"
                elif hkind == "chop":
                    fill_idle, outline_idle = "#15803d", "#14532d"
                    fill_act, outline_act = "#22c55e", "#166534"
                    tag = "C"
                else:
                    fill_idle, outline_idle = "#34d399", "#047857"
                    fill_act, outline_act = "#6ee7b7", "#065f46"
                    tag = "P"
                fill_h = fill_act if is_active else fill_idle
                outline_h = outline_act if is_active else outline_idle
                w_h = 3 if is_active else 2
                create_polygon(_poly(hx, hy), fill=fill_h, outline=outline_h, width=w_h)
                hcent = _center(hx, hy)
                if _center_ok(hcent) and show_coords:
                    create_text(
                        hcent[0],
                        hcent[1],
                        text=f"{tag}:{hx},{hy}",
                        fill="#052e16",
                        font=("Segoe UI", 7, "bold"),
                    )
        except Exception:
            pass

        for item in other_players_snapshot:
            try:
                player_x = int(item.get("X", px))
                player_y = int(item.get("Y", py))
                player_name = (item.get("name") or "").strip()
                player_level = item.get("level")
                cheb_p = max(abs(player_x - px), abs(player_y - py))
                if cheb_p > ent_r:
                    continue
                center = _center(player_x, player_y)
                if cheb_p <= _lod_detail_r:
                    create_polygon(_poly(player_x, player_y), fill="#87CEEB", outline="#1E90FF", width=2)
                    if _center_ok(center):
                        if player_name:
                            core = f"{player_name}\nL{player_level}" if isinstance(player_level, int) else player_name
                        else:
                            core = f"L{player_level}" if isinstance(player_level, int) else "PLAYER"
                        label_text = f"{player_x},{player_y}\n{core}" if show_coords else core
                        create_text(
                            center[0],
                            center[1],
                            text=label_text,
                            fill="#fff",
                            font=("Segoe UI", 7, "bold"),
                            justify="center",
                            anchor="center",
                            width=max(36, int(tile_w * 0.9)),
                        )
                elif _center_ok(center):
                    create_oval(
                        center[0] - 3,
                        center[1] - 3,
                        center[0] + 3,
                        center[1] + 3,
                        fill="#87CEEB",
                        outline="#1E90FF",
                        width=1,
                    )
            except Exception:
                pass

    def open_map_popup(self):
        try:
            if self._map_popup and self._map_popup.winfo_exists():
                self._map_popup.deiconify()
                self._map_popup.lift()
                self._map_popup.focus_force()
                return
        except Exception:
            pass

        popup = tk.Toplevel(self.root)
        popup.title("Map View – Enlarged")
        popup.geometry("900x680")
        popup.transient(self.root)
        popup.grab_set()
        popup.configure(bg="#0f1419")
        _apply_tk_window_icon(popup, self)

        controls = ttk.Frame(popup, padding=(16, 16, 16, 0))
        controls.pack(fill="x", side="top")
        controls.columnconfigure(1, weight=1, minsize=200)

        self.map_zoom_label_popup = ttk.Label(controls, text="Zoom: Standard")
        self.map_zoom_label_popup.grid(row=0, column=0, sticky="w", padx=(0, 12))
        self.map_zoom_slider_popup = ttk.Scale(
            controls,
            from_=0,
            to=2,
            orient="horizontal",
            command=self.on_map_zoom_change,
            length=220,
        )
        self.map_zoom_slider_popup.grid(row=0, column=1, sticky="ew")
        self.map_zoom_slider_popup.set(self._map_zoom_level)

        ttk.Label(controls, text="Radius:", style="Muted.TLabel").grid(row=0, column=2, sticky="e", padx=(12, 4))
        self.map_radius_combo_popup = ttk.Combobox(
            controls,
            textvariable=self.map_radius_mode_var,
            values=list(self.MAP_RADIUS_LABELS),
            state="readonly",
            width=16,
        )
        self.map_radius_combo_popup.grid(row=0, column=3, sticky="e")
        self.map_radius_combo_popup.bind("<<ComboboxSelected>>", self.on_map_radius_mode_change)

        canvas = tk.Canvas(popup, bg="#0f132a", highlightthickness=0)
        canvas.pack(fill="both", expand=True, padx=16, pady=(12, 8))

        btn = ttk.Button(popup, text="Return", style="secondary.TButton", command=self._close_map_popup)
        btn.pack(pady=(0, 16))

        popup.protocol("WM_DELETE_WINDOW", self._close_map_popup)
        popup.bind("<Escape>", lambda _=None: self._close_map_popup())

        self._map_popup = popup
        self._map_popup_canvas = canvas
        self._map_bind_canvas_interaction(canvas)
        self._update_map_zoom_label()
        self.draw_map()

    def _close_map_popup(self):
        popup = self._map_popup
        self._map_popup = None
        self._map_popup_canvas = None
        self.map_zoom_slider_popup = None
        self.map_zoom_label_popup = None
        self.map_radius_combo_popup = None
        if popup is None:
            return
        try:
            popup.grab_release()
        except Exception:
            pass
        try:
            popup.destroy()
        except Exception:
            pass

    def _player_coords(self):
        try:
            data = self.player_data_manager.get_data() or {}
            x = int(round(float(data.get("x", 0))))
            y = int(round(float(data.get("y", 0))))
            return x, y
        except Exception:
            return 0, 0

    def _tile_polygon(self, px, py, tx, ty, tile_w, tile_h, cx, cy):
        dx = tx - px
        dy = ty - py
        iso_x = cx + (dx - dy) * (tile_w / 2)
        iso_y = cy + (dx + dy) * (tile_h / 2)
        half_w = tile_w / 2
        half_h = tile_h / 2
        return [
            (iso_x, iso_y + half_h),
            (iso_x + half_w, iso_y),
            (iso_x + tile_w, iso_y + half_h),
            (iso_x + half_w, iso_y + tile_h),
        ]

    def _tile_center(self, px, py, tx, ty, tile_w, tile_h, cx, cy):
        dx = tx - px
        dy = ty - py
        iso_x = cx + (dx - dy) * (tile_w / 2)
        iso_y = cy + (dx + dy) * (tile_h / 2)
        return iso_x + tile_w / 2, iso_y + tile_h / 2

    def _point_in_poly(self, x, y, poly):
        inside = False
        n = len(poly)
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1):
                inside = not inside
        return inside

    def _allow_map_mouse_update(self) -> bool:
        now = time.perf_counter()
        if (now - self._last_map_mouse_ts) < self._map_mouse_interval_s:
            return False
        self._last_map_mouse_ts = now
        return True

    def _tile_from_event(self, event, canvas: Optional[tk.Canvas] = None):
        canvas = canvas or getattr(event, "widget", None)
        if canvas is None:
            return None
        scale = None
        try:
            popup_c = getattr(self, "_map_popup_canvas", None)
            if popup_c is not None and canvas is popup_c:
                scale = 1.5
        except Exception:
            scale = 1.5
        px, py = self._player_coords()
        tile_w, tile_h, cx, cy, grid_radius = self._map_geometry_for_canvas(canvas, scale=scale)
        for dx in range(-grid_radius, grid_radius + 1):
            for dy in range(-grid_radius, grid_radius + 1):
                tx = px + dx
                ty = py + dy
                poly = self._tile_polygon(px, py, tx, ty, tile_w, tile_h, cx, cy)
                if self._point_in_poly(event.x, event.y, poly):
                    return (tx, ty)
        return None

    def _line_between(self, start, end):
        if not start or not end:
            return []
        return list(bresenham.bresenham(start[0], start[1], end[0], end[1]))

    def _handle_simple_click(self, coord):
        if not self._map_edit_mode or coord is None:
            return
        mode_add = coord not in self._walkable_coords_cache
        for t in self._map_brush_expand(coord):
            if mode_add:
                self._walkable_coords_cache.add(t)
            else:
                self._walkable_coords_cache.discard(t)
        self.draw_map()

    def _on_map_mouse_drag_start(self, event):
        self._last_map_mouse_ts = 0.0
        tile = self._tile_from_event(event)
        if not self._map_edit_mode:
            self._drag_mode = None
            self._drag_start_tile = None
            self._last_drag_tile = None
            self._dragged_tiles.clear()
            self._dragging = bool(tile is not None)
            self._hovered_tile = tile
            self.draw_map()
            return
        if tile:
            self._drag_mode = "remove" if tile in self._walkable_coords_cache else "add"
            self._drag_start_tile = tile
            self._last_drag_tile = tile
        else:
            self._drag_mode = None
            self._drag_start_tile = None
            self._last_drag_tile = None
        self._dragged_tiles.clear()
        self._dragging = True
        self._hovered_tile = tile
        self.draw_map()

    def _on_map_mouse_drag_motion(self, event):
        if not self._allow_map_mouse_update():
            return
        if not self._dragging:
            return
        tile = self._tile_from_event(event)
        if not self._map_edit_mode:
            if tile != self._hovered_tile:
                self._hovered_tile = tile
                self.draw_map()
            return
        if tile and tile != self._last_drag_tile:
            segment = self._line_between(self._last_drag_tile or tile, tile)
            self._dragged_tiles.update(segment)
            self._last_drag_tile = tile
            self._hovered_tile = tile
            self.draw_map()

    def _on_map_mouse_drag_end(self, event):
        if not self._dragging:
            return
        self._dragging = False
        if not self._map_edit_mode:
            self._drag_mode = None
            self._dragged_tiles.clear()
            self._drag_start_tile = None
            self._last_drag_tile = None
            self.draw_map()
            self.root.after(50, self._bring_to_front)
            return
        end_tile = self._tile_from_event(event)
        if end_tile and self._drag_start_tile:
            segment = self._line_between(self._drag_start_tile, end_tile)
            self._dragged_tiles.update(segment)
        if self._dragged_tiles and self._drag_mode:
            expanded: Set[Tuple[int, int]] = set()
            for c in self._dragged_tiles:
                expanded |= self._map_brush_expand(c)
            for coord in expanded:
                if self._drag_mode == "add":
                    self._walkable_coords_cache.add(coord)
                else:
                    self._walkable_coords_cache.discard(coord)
            self.draw_map()
        else:
            self._handle_simple_click(end_tile or self._hovered_tile)
        self._drag_mode = None
        self._dragged_tiles.clear()
        self._drag_start_tile = None
        self._last_drag_tile = None
        self.draw_map()
        self.root.after(50, self._bring_to_front)

    def _on_map_mouse_move(self, event):
        if not self._allow_map_mouse_update():
            return
        tile = self._tile_from_event(event)
        if tile != self._hovered_tile:
            self._hovered_tile = tile
            self.draw_map()

    def _on_map_mouse_leave(self, event):
        if self._hovered_tile is not None:
            self._hovered_tile = None
            self.draw_map()

    def run(self):
        self.root.mainloop()

    def _run_on_ui_thread(self, callback) -> bool:
        try:
            if not self._ui_running or not self.root.winfo_exists():
                return False
            self.root.after(0, callback)
            return True
        except Exception:
            return False

    def _set_bot_ui_state(self, running: bool):
        self.start_bot_button.config(state=(tk.DISABLED if running else tk.NORMAL))
        self.stop_bot_button.config(state=(tk.NORMAL if running else tk.DISABLED))
        self.bot_status_label.config(
            text=("Status: RUNNING" if running else "Status: STOPPED"),
            foreground=("green" if running else "red"),
        )

    def on_boss_aggro_toggle(self):
        self._set_global_bool(
            CFG_BOSS_AGGRO_TOGGLE,
            self.boss_aggro_var.get(),
            log_message="[GUI] Is Boss aggro?: {state}",
            status_label=self.boss_aggro_status,
        )

    def on_start_bot(self):
        if globals().get("HARVEST_MODE"):
            try:
                stop_harvest_mode()
            except Exception:
                pass
            try:
                self.harv_start.config(state=tk.NORMAL)
                self.harv_stop.config(state=tk.DISABLED)
            except Exception:
                pass
        self._session_exp_active = True
        self._session_exp_started_at = time.time()
        self._session_exp_total = 0
        self._session_exp_last_value = None
        self._stop_in_progress = False
        try:
            self.session_exp_label.config(text="0")
            self.session_exp_hour_label.config(text="0")
        except Exception:
            pass
        start_bot()
        self._set_bot_ui_state(True)
        _log_info("[GUI] Bot started")

    def on_stop_bot(self):
        if self._stop_in_progress:
            return
        self._stop_in_progress = True
        self.stop_bot_button.config(state=tk.DISABLED)

        def _apply_stopped_ui():
            try:
                self._set_bot_ui_state(False)
            except Exception:
                pass
            self._stop_in_progress = False
            _log_info("[GUI] Bot stopped")

        def _stop_in_bg():
            self._session_exp_active = False
            try:
                stop_bot()
            except Exception as e:
                _log_warn(f"[GUI] Stop error: {e}")
            if not self._run_on_ui_thread(_apply_stopped_ui):
                self._stop_in_progress = False
        threading.Thread(target=_stop_in_bg, daemon=True).start()

    def on_rerecord_click_points(self):
        try:
            def record_in_bg():
                try:
                    record_direction_points()
                except Exception as e:
                    _log_warn(f"[GUI] Error recording click points: {e}")
            
            threading.Thread(target=record_in_bg, daemon=True).start()
            _log_info("[GUI] Click point recording started...")
        except Exception as e:
            _log_warn(f"[GUI] Error: {e}")

    def on_last_moved_timer_change(self, event):
        self._apply_capped_seconds_setting(
            tk_var=self.last_moved_timer_var,
            global_name=CFG_LAST_MOVED_TIMER_SECONDS,
            status_label=self.last_moved_timer_status,
            label_name="Last moved timer",
        )

    def _refresh_sanity_status_label(self):
        if not hasattr(self, "sanity_status"):
            return
        try:
            self.sanity_status.config(
                text=(
                    f"Reload every {NPC_PERIODIC_RELOAD_S}s (gap >= {NPC_RELOAD_MIN_GAP_S}s); "
                    f"panic after {XP_PANIC_NO_PROGRESS_S}s without XP gain or target HP drop"
                ),
                foreground="green",
            )
        except Exception:
            pass

    def on_npc_periodic_reload_toggle(self):
        self._set_global_bool(
            CFG_NPC_PERIODIC_RELOAD_ENABLE,
            self.npc_periodic_reload_var.get(),
            log_message="[GUI] Periodic NPC reload: {state}",
        )

    def on_npc_periodic_reload_s_change(self, event=None):
        ok = self._apply_bounded_float_setting(
            tk_var=self.npc_periodic_reload_s_var,
            global_name=CFG_NPC_PERIODIC_RELOAD_S,
            min_value=10.0,
            max_value=3600.0,
            status_label=None,
        )
        self._finalize_setting_change(ok, success_message="[GUI] NPC periodic reload interval updated")
        if ok:
            self._refresh_sanity_status_label()

    def on_npc_reload_min_gap_change(self, event=None):
        ok = self._apply_bounded_float_setting(
            tk_var=self.npc_reload_min_gap_var,
            global_name=CFG_NPC_RELOAD_MIN_GAP_S,
            min_value=5.0,
            max_value=600.0,
            status_label=None,
        )
        self._finalize_setting_change(ok, success_message="[GUI] NPC reload min gap updated")
        if ok:
            self._refresh_sanity_status_label()

    def on_xp_panic_enable_toggle(self):
        self._set_global_bool(
            CFG_XP_PANIC_ENABLE,
            self.xp_panic_enable_var.get(),
            log_message="[GUI] XP/HP progress panic: {state}",
        )

    def on_xp_panic_no_progress_change(self, event=None):
        ok = self._apply_bounded_float_setting(
            tk_var=self.xp_panic_no_progress_var,
            global_name=CFG_XP_PANIC_NO_PROGRESS_S,
            min_value=10.0,
            max_value=600.0,
            status_label=None,
        )
        self._finalize_setting_change(ok, success_message="[GUI] No-progress panic threshold updated")
        if ok:
            self._refresh_sanity_status_label()

    def on_sit_timer_change(self, event):
        self._apply_capped_seconds_setting(
            tk_var=self.sit_timer_var,
            global_name=CFG_SIT_TIMER_SECONDS,
            status_label=self.sit_timer_status,
            label_name="Sit timer",
        )

    def _change_npc_target(self, tk_var, *, add: bool):
        npc_id = tk_var.get().strip()
        if not npc_id:
            return
        try:
            npc_id_int = int(npc_id)
        except ValueError:
            _log_warn(f"[GUI] Invalid NPC ID format: {npc_id}")
            return
        finally:
            tk_var.set("")

        in_targets = npc_id_int in MOB_ID_FILTERS
        if add and not in_targets:
            MOB_ID_FILTERS.add(npc_id_int)
            action = "Added"
        elif (not add) and in_targets:
            MOB_ID_FILTERS.remove(npc_id_int)
            action = "Removed"
        else:
            _log_info(
                f"[GUI] NPC ID {npc_id_int} "
                + ("is already in the target list." if add else "not found in the target list.")
            )
            return

        _sync_config_state()
        self._update_targets_display()
        self._mark_nearby_npc_panel_stale()
        _log_info(f"[GUI] {action} NPC ID {npc_id_int} {'to' if add else 'from'} targets.")
        save_settings()

    def add_npc_target(self, event=None):
        self._change_npc_target(self.add_npc_var, add=True)

    def remove_npc_target(self, event=None):
        self._change_npc_target(self.remove_npc_var, add=False)

    def _change_resource_map_id(self, tk_var, *, add: bool):
        global RESOURCE_MAP_IDS
        raw_id = tk_var.get().strip()
        if not raw_id:
            return
        try:
            rid = int(raw_id)
        except ValueError:
            _log_warn(f"[GUI] Invalid resource map ID: {raw_id}")
            return
        finally:
            tk_var.set("")

        if add and rid not in RESOURCE_MAP_IDS:
            RESOURCE_MAP_IDS.add(rid)
            _sync_config_state()
            save_settings()
            self._update_resource_map_display()
            self.draw_map()
            _log_info(f"[GUI] Added resource map ID {rid} (ore/tree highlight).")
        elif (not add) and rid in RESOURCE_MAP_IDS:
            RESOURCE_MAP_IDS.discard(rid)
            _sync_config_state()
            save_settings()
            self._update_resource_map_display()
            self.draw_map()
            _log_info(f"[GUI] Removed resource map ID {rid}.")
        else:
            _log_info(
                f"[GUI] Resource map ID {rid} "
                + ("already listed." if add else "was not listed.")
            )

    def add_resource_map_target(self, event=None):
        self._change_resource_map_id(self.add_resource_map_var, add=True)

    def remove_resource_map_target(self, event=None):
        self._change_resource_map_id(self.remove_resource_map_var, add=False)

    def reset_npc_targets(self):
        """Clear all saved NPC targets."""
        global MOB_ID_FILTERS, PRIORITY_TARGETS
        MOB_ID_FILTERS.clear()
        PRIORITY_TARGETS.clear()
        
        _sync_config_state()
        self._update_targets_display()
        _log_info("[GUI] Reset all NPC targets - cleared all saved NPCs.")
        save_settings()
        
        # Clear the input fields
        if hasattr(self, 'add_npc_var'):
            self.add_npc_var.set("")
        if hasattr(self, 'remove_npc_var'):
            self.remove_npc_var.set("")
        self._populate_priority_entries()
        self._mark_nearby_npc_panel_stale()

    def _mark_nearby_npc_panel_stale(self) -> None:
        self._nearby_npc_rows_sig = None

    def _on_nearby_npc_proximity_change(self, _event=None) -> None:
        v = self.nearby_npc_proximity_var.get()
        if "20" in str(v):
            self._nearby_npc_radius = 20
        elif "6" in str(v):
            self._nearby_npc_radius = 6
        else:
            self._nearby_npc_radius = 3
        self._mark_nearby_npc_panel_stale()

    def _npc_snapshot_unfiltered_for_ui(self) -> List[Dict[str, Any]]:
        """NPC rows for management UI (not filtered to Centaur-only mode)."""
        try:
            _, map_snapshot = _get_map_snapshot()
            npcs = [item for item in map_snapshot if item.get("type") == "npc"]
            return _filter_npcs_for_map_display(npcs)
        except Exception:
            return []

    def _nearby_npc_row_colors(self, uid: int) -> Tuple[str, str]:
        u = int(uid)
        in_mob = u in MOB_ID_FILTERS
        in_prio = u in PRIORITY_TARGETS
        if in_prio:
            return ("#422006", "#fcd34d")
        if in_mob:
            return ("#142c1f", "#86efac")
        return ("#1e293b", "#e2e8f0")

    def _nearby_npc_quick_add(self, uid: int) -> None:
        global MOB_ID_FILTERS
        MOB_ID_FILTERS.add(int(uid))
        _sync_config_state()
        save_settings()
        self._update_targets_display()
        self._mark_nearby_npc_panel_stale()

    def _nearby_npc_quick_remove(self, uid: int) -> None:
        global MOB_ID_FILTERS, PRIORITY_TARGETS
        u = int(uid)
        MOB_ID_FILTERS.discard(u)
        PRIORITY_TARGETS[:] = [p for p in PRIORITY_TARGETS if int(p) != u]
        _sync_config_state()
        save_settings()
        self._update_targets_display()
        self._update_priority_display()
        self._populate_priority_entries()
        self._mark_nearby_npc_panel_stale()

    def _nearby_npc_quick_add_priority(self, uid: int) -> None:
        global PRIORITY_TARGETS, MOB_ID_FILTERS
        u = int(uid)
        MOB_ID_FILTERS.add(u)
        if u not in PRIORITY_TARGETS:
            if len(PRIORITY_TARGETS) >= 3:
                _log_warn("[GUI] Nearby NPC: priority list full (3 slots).")
                return
            PRIORITY_TARGETS.append(u)
        _sync_config_state()
        save_settings()
        self._update_targets_display()
        self._update_priority_display()
        self._populate_priority_entries()
        self._mark_nearby_npc_panel_stale()

    def _nearby_npc_quick_demote(self, uid: int) -> None:
        global PRIORITY_TARGETS
        u = int(uid)
        PRIORITY_TARGETS[:] = [p for p in PRIORITY_TARGETS if int(p) != u]
        _sync_config_state()
        save_settings()
        self._update_targets_display()
        self._update_priority_display()
        self._populate_priority_entries()
        self._mark_nearby_npc_panel_stale()

    def _create_nearby_npc_row(self, d: int, uid: int, nx: int, ny: int, name: str) -> None:
        bg, fg = self._nearby_npc_row_colors(uid)
        in_mob = int(uid) in MOB_ID_FILTERS
        in_prio = int(uid) in PRIORITY_TARGETS

        row = tk.Frame(self.nearby_npc_inner, bg=bg, highlightthickness=1, highlightbackground="#334155")
        row.pack(fill=tk.X, pady=(0, 4))
        disp_name = (name or "").strip() or "?"
        lbl = tk.Label(
            row,
            text=f"{disp_name}  ·  ID {uid}  ·  ~{d} tile(s)  ·  ({nx},{ny})",
            bg=bg,
            fg=fg,
            anchor="w",
            font=("Segoe UI", 9),
            wraplength=300,
            justify="left",
        )
        lbl.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6, pady=5)

        btn_fr = tk.Frame(row, bg=bg)
        pending: List[Any] = [None]

        def show_btns() -> None:
            if not btn_fr.winfo_ismapped():
                btn_fr.pack(side=tk.RIGHT, padx=4, pady=3)

        def hide_btns() -> None:
            btn_fr.pack_forget()

        def on_enter(_event=None) -> None:
            if pending[0] is not None:
                try:
                    row.after_cancel(pending[0])
                except Exception:
                    pass
                pending[0] = None
            row.config(highlightbackground="#60a5fa")
            show_btns()

        def schedule_leave(_event=None) -> None:
            def do_hide() -> None:
                pending[0] = None
                row.config(highlightbackground="#334155")
                hide_btns()

            if pending[0] is not None:
                try:
                    row.after_cancel(pending[0])
                except Exception:
                    pass
            pending[0] = row.after(90, do_hide)

        for w in list(btn_fr.winfo_children()):
            w.destroy()
        btn_kw = {"font": ("Segoe UI", 8), "padx": 5, "pady": 1, "bg": bg, "fg": fg, "highlightthickness": 0, "bd": 0}
        u = int(uid)
        if not in_mob:
            tk.Button(btn_fr, text="Add", command=lambda j=u: self._nearby_npc_quick_add(j), **btn_kw).pack(side=tk.LEFT, padx=2)
        else:
            tk.Button(btn_fr, text="Remove", command=lambda j=u: self._nearby_npc_quick_remove(j), **btn_kw).pack(side=tk.LEFT, padx=2)
            if not in_prio:
                tk.Button(btn_fr, text="Add priority", command=lambda j=u: self._nearby_npc_quick_add_priority(j), **btn_kw).pack(
                    side=tk.LEFT, padx=2
                )
            else:
                tk.Button(btn_fr, text="Demote priority", command=lambda j=u: self._nearby_npc_quick_demote(j), **btn_kw).pack(
                    side=tk.LEFT, padx=2
                )

        for w in (row, lbl, btn_fr):
            w.bind("<Enter>", on_enter)
            w.bind("<Leave>", schedule_leave)
        for child in btn_fr.winfo_children():
            child.bind("<Enter>", on_enter)
            child.bind("<Leave>", schedule_leave)

    def _refresh_nearby_npc_panel(self) -> None:
        if not hasattr(self, "nearby_npc_inner"):
            return
        r = max(1, min(50, int(getattr(self, "_nearby_npc_radius", 3))))
        try:
            px = int(self.player_data_manager.get_data().get("x", 0))
            py = int(self.player_data_manager.get_data().get("y", 0))
        except Exception:
            px, py = 0, 0
        pos_ok = 0 < px <= MAP_COORD_MAX and 0 < py <= MAP_COORD_MAX

        by_uid: Dict[int, Tuple[int, int, int, int, str]] = {}
        if pos_ok:
            for n in self._npc_snapshot_unfiltered_for_ui():
                try:
                    nx = int(n.get("X"))
                    ny = int(n.get("Y"))
                except Exception:
                    continue
                d = max(abs(nx - px), abs(ny - py))
                if d > r:
                    continue
                uid_raw = n.get("unique_id")
                if uid_raw is None:
                    continue
                try:
                    uid_i = int(uid_raw)
                except Exception:
                    continue
                nm = str(n.get("name") or "").strip()
                prev = by_uid.get(uid_i)
                if prev is None or d < prev[0]:
                    by_uid[uid_i] = (d, uid_i, nx, ny, nm)

        ordered = sorted(by_uid.values(), key=lambda t: (t[0], t[1]))
        sig = (
            r,
            px if pos_ok else -1,
            py if pos_ok else -1,
            tuple(ordered),
            tuple(sorted(MOB_ID_FILTERS)),
            tuple(PRIORITY_TARGETS),
        )
        if self._nearby_npc_rows_sig == sig:
            return
        self._nearby_npc_rows_sig = sig

        for w in self.nearby_npc_inner.winfo_children():
            w.destroy()

        if not pos_ok:
            tk.Label(
                self.nearby_npc_inner,
                text="Player position not ready — wait for X/Y on Dashboard.",
                bg="#0f172a",
                fg="#94a3b8",
                font=("Segoe UI", 9),
                anchor="w",
            ).pack(fill=tk.X, padx=6, pady=8)
        elif not ordered:
            tk.Label(
                self.nearby_npc_inner,
                text=f"No NPCs within {r} tiles (Chebyshev).",
                bg="#0f172a",
                fg="#94a3b8",
                font=("Segoe UI", 9),
                anchor="w",
            ).pack(fill=tk.X, padx=6, pady=8)
        else:
            for d_i, uid_i, nx_i, ny_i, nm_i in ordered:
                self._create_nearby_npc_row(d_i, uid_i, nx_i, ny_i, nm_i)

        try:
            self.nearby_npc_canvas.configure(scrollregion=self.nearby_npc_canvas.bbox("all"))
        except Exception:
            pass

    def on_closing(self):
        if self._close_in_progress:
            return
        self._close_in_progress = True
        self._ui_running = False
        self._walkable_recording = False
        try:
            if globals().get("HARVEST_MODE"):
                stop_harvest_mode()
        except Exception:
            pass

        try:
            self.root.protocol("WM_DELETE_WINDOW", lambda: None)
        except Exception:
            pass
        try:
            self.root.withdraw()
        except Exception:
            pass

        try:
            stop_bot(detach_hooks=False)
        except Exception:
            pass
        try:
            if hasattr(self, "_recent_walkable_maps"):
                _save_recent_walkable_paths_to_disk(self._recent_walkable_maps)
        except Exception:
            pass
        try:
            save_settings()
        except Exception:
            pass

        def _detach_in_bg():
            try:
                _detach_tracked_frida_hooks()
            except Exception:
                pass
        threading.Thread(target=_detach_in_bg, daemon=True).start()

        try:
            self.root.after(0, self.root.destroy)
        except Exception:
            try:
                self.root.destroy()
            except Exception:
                pass

    def _apply_home_position(self, new_x: int, new_y: int, log_message: str):
        _set_config_value(CFG_HOME_POS, (new_x, new_y))
        self.home_x_var.set(str(new_x))
        self.home_y_var.set(str(new_y))
        self.home_status.config(text=f"Current: ({HOME_POS[0]}, {HOME_POS[1]})", foreground="green")
        _log_info(log_message.format(pos=HOME_POS))
        save_settings()

    def on_home_change(self, event=None):
        try:
            self._apply_home_position(
                int(self.home_x_var.get().strip()),
                int(self.home_y_var.get().strip()),
                "[GUI] Home location set to {pos}",
            )
        except ValueError:
            self.home_x_var.set(str(HOME_POS[0]))
            self.home_y_var.set(str(HOME_POS[1]))
            self.home_status.config(text=f"Invalid input. Current: ({HOME_POS[0]}, {HOME_POS[1]})", foreground="red")
            _log_warn("[GUI] Invalid home location; must be integers.")

    def set_home_from_current(self):
        try:
            data = self.player_data_manager.get_data()
            self._apply_home_position(
                int(data.get("x", HOME_POS[0])),
                int(data.get("y", HOME_POS[1])),
                "[GUI] Home location set from current position: {pos}",
            )
        except Exception as e:
            self.home_status.config(text=f"Failed to set from current pos. Current: ({HOME_POS[0]}, {HOME_POS[1]})", foreground="red")
            _log_warn(f"[GUI] Failed to set home from current pos: {e}")

    def refresh_harvest_list(self):
        try:
            key, prof, _profiles = _harvest_active_context()
            nodes = prof.get("harvest_nodes") or []
            self.harv_random_var.set(bool(prof.get("harvest_random_mode", False)))
            self.harv_intelligent_var.set(bool(prof.get("harvest_intelligent_mode", False)))
            if hasattr(self, "harvest_profile_label"):
                dn = prof.get("display_name") or globals().get("self_player_name") or key
                self.harvest_profile_label.config(
                    text=f"Profile: {dn}   (config key: {key})",
                    foreground="#e8eef7",
                )
            if hasattr(self, "harv_dash_min_var"):
                try:
                    dm = int(prof.get("harvest_dash_min_tiles", COMBAT_DASH_MIN_TILES))
                except Exception:
                    dm = int(COMBAT_DASH_MIN_TILES)
                dm = max(3, min(30, dm))
                self.harv_dash_min_var.set(str(dm))
        except Exception as e:
            nodes = []
            _log_warn(f"[HARVEST][GUI] load failed: {e}")
        self.harv_list.delete(0, tk.END)
        for i, n in enumerate(nodes):
            x, y = n.get("x"), n.get("y")
            t = n.get("type", "click")
            face = n.get("facing", "auto")
            hold = n.get(
                "hold_seconds",
                (4.75 if t == "mine" else 6.0 if t == "chop" else LOOT_HOLD_SECONDS),
            )
            respawn = n.get("respawn_seconds", 0)
            rs = f" respawn={respawn}" if respawn else ""
            self.harv_list.insert(tk.END, f"{i + 1}. ({x},{y})  {t}  face={face}  hold={hold}{rs}")
        self._sync_harvest_dash_row_visibility()

    def _sync_harvest_dash_row_visibility(self):
        if not hasattr(self, "harvest_dash_frame"):
            return
        try:
            if COMBAT_DASH_ENABLED:
                self.harvest_dash_frame.grid()
            else:
                self.harvest_dash_frame.grid_remove()
        except Exception:
            pass

    def on_harvest_dash_min_change(self, event=None):
        try:
            raw = self.harv_dash_min_var.get().strip()
            v = int(raw)
            v = max(3, min(30, v))
        except Exception:
            v = max(3, min(30, int(COMBAT_DASH_MIN_TILES)))
            self.harv_dash_min_var.set(str(v))
        try:
            key, prof, profiles = _harvest_active_context()
            prof["harvest_dash_min_tiles"] = v
            _harvest_profiles_write_and_save(profiles, active_key=key)
            _log_info(f"[HARVEST][GUI] harvest_dash_min_tiles = {v} (profile {key})")
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] dash min save failed: {e}")

    def on_harvest_add(self, *_):
        try:
            x = int(self.harv_x_var.get().strip())
            y = int(self.harv_y_var.get().strip())
            t = self.harv_type_var.get().strip().lower()
            if t not in ("click", "mine", "chop"):
                raise ValueError("type")
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] invalid input: {e}")
            return
        try:
            key, prof, profiles = _harvest_active_context()
            prof.setdefault("harvest_nodes", [])
            prof["harvest_nodes"].append({"x": x, "y": y, "type": t})
            _harvest_profiles_write_and_save(profiles, active_key=key)
            self.refresh_harvest_list()
            _log_info(f"[HARVEST][GUI] Added ({x},{y}) type={t} -> profile {key}")
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] add failed: {e}")

    def on_harvest_fetch_front(self, *_):
        """Add a harvest node on the tile in front of the character (same coords as current map / walkable)."""
        mid = self._gui_selected_map_id()
        if mid is None:
            messagebox.showwarning(
                "Map ID required",
                "Set a map ID first (Map tab: \"Set\" next to MapID), then try again.",
                parent=self.root,
            )
            self._focus_map_tab_highlight_set_map()
            return
        msg = (
            f"Confirm you're on map {mid}?\n\n"
            "This should match the map selected in the bot (Set field on the Map tab). "
            "If your character is elsewhere in-game, click No and update that field."
        )
        if not messagebox.askyesno("Confirm map", msg, parent=self.root):
            self._focus_map_tab_highlight_set_map()
            return
        px, py = -1, -1
        try:
            data = player_data_manager.get_data()
            px = int(data.get("x", -1))
            py = int(data.get("y", -1))
        except Exception:
            pass
        if not (0 < px <= MAP_COORD_MAX and 0 < py <= MAP_COORD_MAX):
            x2, y2 = _get_xy_safe()
            if x2 is not None and y2 is not None:
                try:
                    px, py = int(x2), int(y2)
                except Exception:
                    px, py = -1, -1
        if not (0 < px <= MAP_COORD_MAX and 0 < py <= MAP_COORD_MAX):
            messagebox.showwarning(
                "Position unavailable",
                "Player X/Y are not ready yet. Wait for coordinates in the UI, face the node, then try again.",
                parent=self.root,
            )
            return
        facing_live = _read_facing_live()
        try:
            facing_fallback = int(player_data_manager.get_data().get("direction", 0))
        except Exception:
            facing_fallback = 0
        facing = facing_live if facing_live is not None else (facing_fallback % 4)
        fx, fy = _tile_in_front_for_facing(px, py, facing)
        t = self.harv_type_var.get().strip().lower()
        if t not in ("click", "mine", "chop"):
            _log_warn("[HARVEST][GUI] fetch front: invalid type")
            return
        try:
            key, prof, profiles = _harvest_active_context()
            prof.setdefault("harvest_nodes", [])
            prof["harvest_nodes"].append({"x": int(fx), "y": int(fy), "type": t})
            _harvest_profiles_write_and_save(profiles, active_key=key)
            self.harv_x_var.set(str(int(fx)))
            self.harv_y_var.set(str(int(fy)))
            self.refresh_harvest_list()
            _log_info(f"[HARVEST][GUI] Fetch front -> ({fx},{fy}) type={t} face={facing} player=({px},{py}) profile={key}")
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] fetch front failed: {e}")

    def on_harvest_remove(self, *_):
        sel = self.harv_list.curselection()
        if not sel:
            return
        idx = sel[0]
        try:
            key, prof, profiles = _harvest_active_context()
            nodes = prof.get("harvest_nodes") or []
            if 0 <= idx < len(nodes):
                nodes.pop(idx)
                prof["harvest_nodes"] = nodes
                _harvest_profiles_write_and_save(profiles, active_key=key)
                self.refresh_harvest_list()
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] remove failed: {e}")

    def on_harvest_start(self, *_):
        try:
            ok = start_harvest_mode()
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] start failed: {e}")
            ok = False
        if ok:
            try:
                self._save_walkable_tiles()
                _log_info(f"[HARVEST] Initial walkable snapshot -> {_harvest_walkable_autosave_path().name}")
            except Exception as e:
                _log_warn(f"[HARVEST][GUI] initial walkable autosave failed: {e}")
            self.harv_start.configure(state=tk.DISABLED)
            self.harv_stop.configure(state=tk.NORMAL)
            self._set_bot_ui_state(False)

    def on_harvest_stop(self, *_):
        try:
            if globals().get("HARVEST_MODE"):
                self._save_walkable_tiles()
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] final walkable autosave failed: {e}")
        try:
            stop_harvest_mode()
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] stop failed: {e}")
        finally:
            self.harv_start.configure(state=tk.NORMAL)
            self.harv_stop.configure(state=tk.DISABLED)

    def on_harvest_random_toggle(self, *_):
        try:
            key, prof, profiles = _harvest_active_context()
            prof["harvest_random_mode"] = bool(self.harv_random_var.get())
            _harvest_profiles_write_and_save(profiles, active_key=key)
        except Exception as e:
            _log_warn(f"[HARVEST] random toggle save failed: {e}")

    def on_harvest_intelligent_toggle(self, *_):
        try:
            key, prof, profiles = _harvest_active_context()
            prof["harvest_intelligent_mode"] = bool(self.harv_intelligent_var.get())
            _harvest_profiles_write_and_save(profiles, active_key=key)
        except Exception as e:
            _log_warn(f"[HARVEST] intelligent toggle save failed: {e}")

    def on_harvest_select(self, event=None):
        if self._harvest_editing:
            return
        sel = self.harv_list.curselection()
        if not sel:
            self.harv_selected_idx = None
            self.harv_edit_hold_var.set("")
            self.harv_edit_respawn_var.set("")
            self.harv_edit_facing_var.set("")
            self.harv_edit_type_var.set("")
            return
        idx = sel[0]
        self.harv_selected_idx = idx
        try:
            _key, prof, _profiles = _harvest_active_context()
            nodes = prof.get("harvest_nodes") or []
            if 0 <= idx < len(nodes):
                node = nodes[idx]
                nt = node.get("type", "click")
                hold = node.get("hold_seconds", (4.75 if nt == "mine" else 6.0 if nt == "chop" else LOOT_HOLD_SECONDS))
                respawn = node.get("respawn_seconds", 0)
                facing = node.get("facing", "auto")
                if not facing:
                    facing = "auto"
                self.harv_edit_hold_var.set(str(hold))
                self.harv_edit_respawn_var.set(str(respawn) if respawn else "")
                self.harv_edit_facing_var.set(str(facing).lower() if str(facing).lower() in ("auto", "up", "down", "left", "right") else "auto")
                self.harv_edit_type_var.set(nt)
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] select failed: {e}")

    def _on_harvest_edit_focus_out(self, event=None):
        try:
            w = event.widget if event else None
            if w == self.harv_edit_hold_entry:
                self._harvest_save_hold()
            elif w == self.harv_edit_respawn_entry:
                self._harvest_save_respawn()
            elif w == self.harv_edit_facing:
                self._harvest_save_facing()
            elif w == self.harv_edit_type:
                self._harvest_save_type()
        finally:
            self._harvest_editing = False

    def _harvest_save_hold(self):
        if self.harv_selected_idx is None:
            return
        try:
            hold = float(self.harv_edit_hold_var.get())
            key, prof, profiles = _harvest_active_context()
            nodes = prof.get("harvest_nodes") or []
            if 0 <= self.harv_selected_idx < len(nodes):
                nodes[self.harv_selected_idx]["hold_seconds"] = hold
                _harvest_profiles_write_and_save(profiles, active_key=key)
                self._update_harvest_list_row(self.harv_selected_idx)
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] hold save: {e}")

    def _harvest_save_respawn(self):
        if self.harv_selected_idx is None:
            return
        try:
            rs = self.harv_edit_respawn_var.get().strip()
            respawn = float(rs) if rs else 0.0
            key, prof, profiles = _harvest_active_context()
            nodes = prof.get("harvest_nodes") or []
            if 0 <= self.harv_selected_idx < len(nodes):
                if respawn > 0:
                    nodes[self.harv_selected_idx]["respawn_seconds"] = respawn
                else:
                    nodes[self.harv_selected_idx].pop("respawn_seconds", None)
                _harvest_profiles_write_and_save(profiles, active_key=key)
                self._update_harvest_list_row(self.harv_selected_idx)
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] respawn save: {e}")

    def _harvest_save_facing(self):
        if self.harv_selected_idx is None:
            return
        try:
            facing = self.harv_edit_facing_var.get()
            key, prof, profiles = _harvest_active_context()
            nodes = prof.get("harvest_nodes") or []
            if 0 <= self.harv_selected_idx < len(nodes):
                nodes[self.harv_selected_idx]["facing"] = facing
                _harvest_profiles_write_and_save(profiles, active_key=key)
                self._update_harvest_list_row(self.harv_selected_idx)
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] facing save: {e}")

    def _harvest_save_type(self):
        if self.harv_selected_idx is None:
            return
        try:
            ntype = self.harv_edit_type_var.get()
            key, prof, profiles = _harvest_active_context()
            nodes = prof.get("harvest_nodes") or []
            if 0 <= self.harv_selected_idx < len(nodes):
                nodes[self.harv_selected_idx]["type"] = ntype
                _harvest_profiles_write_and_save(profiles, active_key=key)
                self._update_harvest_list_row(self.harv_selected_idx)
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] type save: {e}")

    def _update_harvest_list_row(self, idx: int):
        try:
            _key, prof, _profiles = _harvest_active_context()
            nodes = prof.get("harvest_nodes") or []
            if 0 <= idx < len(nodes) and idx < self.harv_list.size():
                node = nodes[idx]
                nt = node.get("type", "click")
                hold = node.get("hold_seconds", (4.75 if nt == "mine" else 6.0 if nt == "chop" else LOOT_HOLD_SECONDS))
                respawn = node.get("respawn_seconds", "")
                facing = node.get("facing", "auto")
                x, y = node.get("x"), node.get("y")
                label = f"{idx + 1}. ({x},{y})  {nt}  face={facing}  hold={hold}"
                if respawn:
                    label += f"  respawn={respawn}"
                old = self.harv_list.curselection()
                self.harv_list.delete(idx)
                self.harv_list.insert(idx, label)
                if old:
                    self.harv_list.selection_set(old[0])
        except Exception:
            pass

    def on_harvest_move_up(self, *_):
        if self.harv_selected_idx is None or self.harv_selected_idx == 0:
            return
        try:
            key, prof, profiles = _harvest_active_context()
            nodes = prof.get("harvest_nodes") or []
            i = self.harv_selected_idx
            if 1 <= i < len(nodes):
                nodes[i - 1], nodes[i] = nodes[i], nodes[i - 1]
                _harvest_profiles_write_and_save(profiles, active_key=key)
                self.harv_selected_idx = i - 1
                self.refresh_harvest_list()
                self.harv_list.selection_set(self.harv_selected_idx)
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] move up: {e}")

    def on_harvest_move_down(self, *_):
        if self.harv_selected_idx is None:
            return
        try:
            key, prof, profiles = _harvest_active_context()
            nodes = prof.get("harvest_nodes") or []
            i = self.harv_selected_idx
            if 0 <= i < len(nodes) - 1:
                nodes[i + 1], nodes[i] = nodes[i], nodes[i + 1]
                _harvest_profiles_write_and_save(profiles, active_key=key)
                self.harv_selected_idx = i + 1
                self.refresh_harvest_list()
                self.harv_list.selection_set(self.harv_selected_idx)
        except Exception as e:
            _log_warn(f"[HARVEST][GUI] move down: {e}")

    def _update_harvest_node_highlight(self):
        global HARVEST_MODE, _current_harvest_node
        if not HARVEST_MODE or _current_harvest_node is None:
            return
        try:
            _key, prof, _profiles = _harvest_active_context()
            nodes = prof.get("harvest_nodes") or []
            cx, cy = _current_harvest_node
            for i, n in enumerate(nodes):
                if int(n.get("x", -1)) == int(cx) and int(n.get("y", -1)) == int(cy):
                    self.harv_list.selection_clear(0, tk.END)
                    self.harv_list.selection_set(i)
                    self.harv_list.see(i)
                    break
        except Exception:
            pass

def check_player_data(x_address, y_address):
    import time
    global directional_address, self_player_address, self_player_name, self_player_last_seen_ts, RECENT_REMOVALS
    global current_target_npc

    FUNC = "check_player_data"

    def _log(msg):
        _log_info(f"[{FUNC}][{time.strftime('%H:%M:%S')}] {msg}")

    def _ids_look_valid(uid: int, suid: int) -> bool:
        u = int(uid) & 0xFFFF
        s = int(suid) & 0xFFFF
        return u not in (0, 0xFFFF) and s not in (0, 0xFFFF)

    def _instant_not_in_live_remove(addr_hex: str, now: float, reason: str = "not in live"):
        RECENT_REMOVALS[addr_hex] = (reason, now)

        try:
            mo = time.monotonic()
            if (
                not _removal_is_entity_identity_churn(reason)
                and _addr_int(addr_hex) == _addr_int(current_target_npc)
                and not _recently_killed_within(addr_hex, mo, KILL_QUARANTINE_SEC)
                and not _in_immunity(addr_hex)
            ):
                _fire_kill_once(addr_hex, reason=reason.upper())
        except Exception:
            pass

        try:
            manager.remove_address(addr_hex)
        except Exception as e:
            _log(f"REMOVE_ERR({reason}): {addr_hex} | {e}")

    def _build_live_info():
        live_info = {}
        with manager._lock:
            addr_snapshot = [
                (addr_hex, meta.get("paired_address"))
                for addr_hex, meta in manager.addresses.items()
            ]
        for addr_hex, paired_hex in addr_snapshot:
            try:
                ax = int(addr_hex, 16)
                if not paired_hex:
                    continue
                ay = int(paired_hex, 16)

                x = _pm_read_u16(pm, ax)
                y = _pm_read_u16(pm, ay)
                if _coords_oob(x, y):
                    continue

                cached: Optional[Tuple[int, int]] = None
                with manager._lock:
                    snap = manager.addresses.get(addr_hex)
                    if snap:
                        raw_pair = snap.get("mob_probe_pair")
                        if isinstance(raw_pair, (list, tuple)) and len(raw_pair) == 2:
                            try:
                                cached = (int(raw_pair[0]), int(raw_pair[1]))
                            except (TypeError, ValueError):
                                cached = None

                uid = -1
                suid = -1
                pair_used: Optional[Tuple[int, int]] = None

                if cached is not None:
                    uid = _pm_read_u16(pm, ax - cached[0])
                    suid = _pm_read_u16(pm, ax - cached[1])

                if not _ids_look_valid(uid, suid):
                    uid = -1
                    suid = -1
                    for mob_off, sp_off in MOB_PROBE_PAIRS:
                        try:
                            u = _pm_read_u16(pm, ax - mob_off)
                            s = _pm_read_u16(pm, ax - sp_off)
                        except Exception:
                            continue
                        if _ids_look_valid(u, s):
                            uid, suid = u, s
                            pair_used = (mob_off, sp_off)
                            break
                    if pair_used is None:
                        continue
                    with manager._lock:
                        st2 = manager.addresses.get(addr_hex)
                        if st2 is not None:
                            st2["mob_probe_pair"] = pair_used

                live_info[addr_hex] = (x, y, uid, suid)
            except Exception:
                continue
        if not live_info and addr_snapshot:
            _warn_throttled(
                "map:mob_probe_empty",
                "[MAP] Frida sees NPC pointer(s) but uid/suid reads failed — "
                "set \"mob_probe_pairs\" in config/aob_overrides.json meta if layout changed.",
                interval_s=15.0,
            )
        return live_info

    global pm
    initialize_pymem()

    try:
        while True:
            try:
                dir_addr = int(directional_address, 16) if isinstance(directional_address, str) else directional_address
                px = _pm_read_u16(pm, x_address)
                py = _pm_read_u16(pm, y_address)

                raw_dir = 0
                try:
                    raw_dir = pm.read_bytes(dir_addr, 1)[0]
                except Exception:
                    raw_dir = 0

                direction = _normalize_direction(raw_dir)

                player_data_manager.update(px, py, direction)

                live_info = _build_live_info()
                live_addrs = set(live_info.keys())

                next_frame = [{
                    "type": "player",
                    "X": px,
                    "Y": py,
                    "direction": direction,
                }]

                now = time.time()

                for addr_hex in sorted(live_addrs):
                    with manager._lock:
                        meta = manager.addresses.get(addr_hex)
                    if meta is None:
                        continue

                    x, y, uid, suid = live_info[addr_hex]

                    should_remove = False
                    remove_reason = ""
                    with manager._lock:
                        meta_live = manager.addresses.get(addr_hex)
                        if meta_live is None:
                            continue
                        last_uid = meta_live.get("last_unique_id")
                        last_suid = meta_live.get("last_spawn_uid")

                        if last_uid is None and last_suid is None:
                            meta_live["last_unique_id"] = uid
                            meta_live["last_spawn_uid"] = suid
                        elif uid != last_uid or suid != last_suid:
                            should_remove = True
                            remove_reason = f"| suid {last_suid}"
                        else:
                            meta_live["last_unique_id"] = uid
                            meta_live["last_spawn_uid"] = suid

                        pc = meta_live.get("protected_cleared_at")
                        snap_suid = meta_live.get("suid_at_protect")
                        if (not should_remove) and pc and (snap_suid is not None) and (suid != snap_suid):
                            should_remove = True
                            remove_reason = "protect_suid_shift"

                        meta_live.setdefault("first_seen_ts", now)
                        prev_got_hit = meta_live.get("got_hit")

                    if should_remove:
                        _instant_not_in_live_remove(addr_hex, now, reason=remove_reason)
                        continue

                    use_x, use_y = x, y

                    try:
                        got_hit = pm.read_int(int(addr_hex, 16) + 0x1D0)  # same offset as 5.3
                    except Exception:
                        got_hit = prev_got_hit  # keep prior if unreadable

                    should_mark_protect = False
                    with manager._lock:
                        meta_live = manager.addresses.get(addr_hex)
                        if meta_live is None:
                            continue

                        meta_live["got_hit"] = got_hit

                        if (
                            isinstance(got_hit, int) and isinstance(prev_got_hit, int) and got_hit > prev_got_hit
                            and not manager.ignore_protection
                        ):
                            me_recent = recently_attacking(addr_hex, window=0.40)  # a hair longer than 0.30
                            should_mark_protect = not me_recent

                        lx, ly = meta_live.get("last_x"), meta_live.get("last_y")
                        if (lx != use_x) or (ly != use_y):
                            meta_live["last_x"] = use_x
                            meta_live["last_y"] = use_y
                            meta_live["last_moved"] = now
                        else:
                            meta_live.setdefault("last_moved", now)

                        paired_address = meta_live["paired_address"]
                        speech_text = meta_live.get("last_speech")
                        speech_ts = meta_live.get("last_speech_ts")
                        npc_name = meta_live.get("name")
                        meta_live["last_seen"] = now

                        try:
                            tgt_k = _normalize_manager_addr(current_target_npc)
                            tgt_i = _addr_int(tgt_k) if tgt_k else None
                            here_i = _addr_int(addr_hex)
                            if tgt_i is not None and here_i is not None and tgt_i == here_i:
                                _ax_hp = int(addr_hex, 16)
                                _hc, _hm = _probe_npc_hp_at_xptr(_ax_hp)
                                if _hc is not None and _hm is not None:
                                    meta_live["ui_hp_cur"] = _hc
                                    meta_live["ui_hp_max"] = _hm
                                else:
                                    meta_live.pop("ui_hp_cur", None)
                                    meta_live.pop("ui_hp_max", None)
                            else:
                                meta_live.pop("ui_hp_cur", None)
                                meta_live.pop("ui_hp_max", None)
                        except Exception:
                            meta_live.pop("ui_hp_cur", None)
                            meta_live.pop("ui_hp_max", None)

                    if should_mark_protect:
                        manager.mark_protected(
                            addr_hex,
                            seconds=3,
                            reason="got_hit",
                            meta={"delta": got_hit - prev_got_hit, "uid_at_protect": uid, "suid_at_protect": suid},
                        )
                        with manager._lock:
                            meta_live = manager.addresses.get(addr_hex)
                            if meta_live is not None:
                                meta_live["uid_at_protect"] = uid
                                meta_live["suid_at_protect"] = suid

                    npc_row = {
                        "type": "npc",
                        "X": use_x,
                        "Y": use_y,
                        "unique_id": uid,
                        "spawn_uid": suid,
                        "address_x": addr_hex,
                        "address_y": paired_address,
                        "speech": speech_text,
                        "speech_ts": speech_ts,
                        "name": npc_name,
                        "last_seen": now,
                    }
                    _mono_map = time.monotonic()
                    if _npc_hidden_as_map_phantom(npc_row, _mono_map, strict_walkable=None):
                        try:
                            if addr_hex and _map_kill_hides_npc(addr_hex, _mono_map):
                                manager.remove_address(addr_hex, reason="phantom_after_kill")
                        except Exception:
                            pass
                        continue
                    try:
                        with manager._lock:
                            st_hp = manager.addresses.get(addr_hex)
                            u_cur = st_hp.get("ui_hp_cur") if st_hp else None
                            u_max = st_hp.get("ui_hp_max") if st_hp else None
                        if (
                            u_cur is not None
                            and u_max is not None
                            and int(u_max) > 0
                            and int(u_cur) <= 0
                        ):
                            nk = _normalize_manager_addr(addr_hex) or addr_hex
                            RECENTLY_KILLED[nk] = _mono_map
                            try:
                                if _addr_int(current_target_npc) == _addr_int(nk):
                                    current_target_npc = None
                            except Exception:
                                pass
                            try:
                                manager.remove_address(addr_hex, reason="ui_hp_zero")
                            except Exception:
                                pass
                            # #region agent log
                            _agent_debug_ndjson(
                                "H8",
                                "ns-3.01.py:check_player_data",
                                "skip_publish_dead_hp0",
                                {"addr": str(nk), "hp_cur": u_cur, "hp_max": u_max},
                            )
                            # #endregion
                            continue
                    except Exception:
                        pass
                    next_frame.append(npc_row)
                others_snapshot = _get_other_players_snapshot()

                for addr_hex, meta2 in others_snapshot:
                    meta_updates: Dict[str, Any] = {}
                    paired_address = meta2.get("paired_address")
                    display_name = meta2.get("name")
                    display_level = meta2.get("level")
                    display_facing = meta2.get("facing")

                    def _flush_meta_updates():
                        if meta_updates:
                            _update_other_player_meta(addr_hex, meta_updates)

                    try:
                        ax = int(addr_hex, 16)
                        if not paired_address:
                            continue
                        ay = int(paired_address, 16)
                        ox = _pm_read_u16(pm, ax)
                        oy = _pm_read_u16(pm, ay)
                    except Exception:
                        continue

                    if now >= float(meta2.get("meta_refresh_due", 0.0)):
                        fresh = _read_other_player_meta(addr_hex)
                        if fresh.get("name"):
                            display_name = fresh["name"]
                            meta_updates["name"] = display_name
                        if fresh.get("level") is not None:
                            display_level = fresh["level"]
                            meta_updates["level"] = display_level
                        if fresh.get("facing") is not None:
                            display_facing = fresh["facing"]
                            meta_updates["facing"] = display_facing
                        meta_updates["meta_refresh_due"] = now + 1.5

                    if _coords_oob(ox, oy):
                        _flush_meta_updates()
                        continue

                    name_key = _player_name_key(display_name)
                    self_name_key = _player_name_key(self_player_name)

                    if self_name_key and name_key and name_key == self_name_key and ox == px and oy == py:
                        if addr_hex == self_player_address:
                            self_player_last_seen_ts = now
                        else:
                            can_switch = (
                                self_player_address is None
                                or (now - float(self_player_last_seen_ts)) > 1.5
                            )
                            if can_switch:
                                old_self = self_player_address
                                self_player_address = addr_hex
                                self_player_last_seen_ts = now
                                if old_self and old_self != addr_hex:
                                    _pop_other_player(old_self)
                                    position_match_count.pop(old_self, None)
                        _flush_meta_updates()
                        continue

                    if not self_name_key and ox == px and oy == py:
                        position_match_count[addr_hex] = position_match_count.get(addr_hex, 0) + 1

                        if position_match_count[addr_hex] >= 5:
                            if self_player_address != addr_hex:
                                self_player_address = addr_hex
                                self_player_last_seen_ts = now
                                if name_key:
                                    self_player_name = (display_name or "").strip() or self_player_name
                            _flush_meta_updates()
                            continue
                    else:
                        position_match_count[addr_hex] = 0

                    if self_player_address and addr_hex == self_player_address:
                        _flush_meta_updates()
                        continue

                    if max(abs(ox - px), abs(oy - py)) > 9:
                        _flush_meta_updates()
                        continue

                    meta_updates["last_x"] = ox
                    meta_updates["last_y"] = oy
                    meta_updates["last_seen"] = now
                    _update_other_player_meta(addr_hex, meta_updates)

                    next_frame.append({
                        "type": "other_player",
                        "X": ox,
                        "Y": oy,
                        "address_x": addr_hex,
                        "address_y": paired_address,
                        "name": display_name,
                        "level": display_level,
                        "facing": display_facing,
                    })

                _publish_map_frame(next_frame)

                # #region agent log
                _npc_n = sum(1 for it in next_frame if it.get("type") == "npc")
                if (
                    len(live_addrs) == 0
                    and _npc_n == 0
                    and (time.monotonic() - _last_force_reload_mono) < 3.0
                ):
                    _agent_debug_ndjson_throttled(
                        f"H5:{round(_last_force_reload_mono, 4)}",
                        0.28,
                        "H5",
                        "ns-3.01.py:check_player_data",
                        "empty_live_after_nuclear_reload_window",
                        {
                            "frame_npc": _npc_n,
                            "frame_total": len(next_frame),
                            "dt_since_reload": round(time.monotonic() - _last_force_reload_mono, 3),
                        },
                    )
                # #endregion

            except Exception as e:
                _warn_throttled("check_player_data:tick", f"[{FUNC}] tick error: {e}", interval_s=2.0)

            time.sleep(float(MAP_DATA_POLL_SLEEP_S))

    except Exception as e:
        _log_error(f"[{FUNC}] failed to initialize: {e}")

def on_message_npc(message, data):
    if message.get("type") != "send":
        return
    payload = message.get("payload") or {}
    if payload.get("type") == "entity_extra_done":
        _log_info(f"[ENTITY+] Extra mov [reg+0xA0] hooks: {int(payload.get('hooked', 0))} site(s)")
        return
    if payload.get("type") == "entity_clear_done":
        _log_info(f"[ENTITY-] NPC slot-clear hooks: {int(payload.get('hooked', 0))} site(s)")
        return
    action = payload.get("action")
    address = payload.get("address")
    if action == "add" and address is not None:
        manager.add_address(address)
        return
    if action == "remove":
        rid = payload.get("id")
        if rid is None:
            rid = payload.get("address")
        try:
            _handle_frida_npc_remove(rid)
        except Exception as e:
            _warn_throttled("on_message_npc:remove", f"[NPC-REMOVE] handler error: {e}", interval_s=2.0)

def start_frida_session_xy(walk_rva):
    if not isinstance(walk_rva, int):
        _log_warn("[XY] Invalid RVA type:", type(walk_rva))
        return

    session = frida_attach_target()

    script_code = f"""
    var mod = Process.getModuleByName("Endless.exe");
    var base = mod.base;
    var target = base.add(ptr({walk_rva}));

    Interceptor.attach(target, {{
        onEnter: function (args) {{
            var ecx = this.context.ecx || this.context.rcx;
            if (!ecx) return;

            var xPtr = ecx.add(0x08);
            var yPtr = ecx.add(0x0C);

            send({{
                type: "xy_found",
                x: xPtr.toString(),
                y: yPtr.toString()
            }});
        }}
    }});
    """

    _load_frida_script(session, script_code, on_message_xy, label="xy-session")

    _log_info("XY hook installed.")

def start_frida(npc_address):
    _log_info("Npc Started")
    frida_script = f"""
Interceptor.attach(Module.findBaseAddress("Endless.exe").add({npc_address}), {{
    onEnter: function(args) {{
        var eax = this.context.eax.toInt32();
        var offset = {NPC_VAR_OFFSET};
        var address = eax + offset;
        var addressHex = '0x' + address.toString(16).toUpperCase();
        send({{action: 'add', address: addressHex}});
    }}
}});
"""
    session = frida_attach_target()

    _load_frida_script(session, frida_script, on_message_npc, label="npc-monitor")


def start_frida_entity_mov_extras(npc_rva: int):
    """
    Hook other `mov word ptr [reg+0xA0], dx` sites (ecx, edx, …) so objects that
    are not updated via the primary eax path still flow through manager.add_address.
    """
    if not isinstance(npc_rva, int):
        _log_warn("[ENTITY+] Invalid npc_rva for extra mov hooks")
        return

    max_hooks = int(ENTITY_EXTRA_MOV_MAX_HOOKS)
    frida_script = f"""
    'use strict';
    var mod = Process.getModuleByName("Endless.exe");
    var base = mod.base;
    var mainNpc = base.add({npc_rva});
    var maxHooks = {max_hooks};
    var hooked = 0;

    function regForModrm(m) {{
        switch (m) {{
            case 0x90: return 'eax';
            case 0x91: return 'ecx';
            case 0x92: return 'edx';
            case 0x93: return 'ebx';
            case 0x95: return 'ebp';
            case 0x96: return 'esi';
            case 0x97: return 'edi';
            default: return null;
        }}
    }}

    Memory.scan(mod.base, mod.size, "66 89 ?? A0 00 00 00", {{
        onMatch: function (address, size) {{
            if (hooked >= maxHooks) return;
            if (address.equals(mainNpc)) return;
            var modrm = Memory.readU8(address.add(2));
            if (modrm === 0x94) return;
            var reg = regForModrm(modrm);
            if (!reg) return;
            try {{
                Interceptor.attach(address, {{
                    onEnter: function (args) {{
                        var basePtr = this.context[reg];
                        if (!basePtr || basePtr.isNull()) return;
                        var xy = basePtr.add({NPC_VAR_OFFSET});
                        send({{ action: 'add', address: '0x' + xy.toString(16).toUpperCase() }});
                    }}
                }});
                hooked++;
            }} catch (e) {{}}
        }},
        onComplete: function () {{
            send({{ type: 'entity_extra_done', hooked: hooked }});
        }}
    }});
    """
    session = frida_attach_target()
    _load_frida_script(session, frida_script, on_message_npc, label="entity-mov-extras")
    _log_info("[ENTITY+] Scanning for extra entity XY mov instructions…")


def start_frida_entity_mov_clears(npc_rva: int):
    """
    Hook `mov word ptr [reg+0xA0], 0` sites to detect approximate NPC slot clears / despawns.
    Sends action:'remove', id: X-pointer hex (same basis as add hooks).
    """
    if not isinstance(npc_rva, int):
        _warn_throttled("entity_clear:rva", "[ENTITY-] Invalid npc_rva for clear hooks")
        return

    max_hooks = int(ENTITY_EXTRA_CLEAR_MAX_HOOKS)
    frida_pattern = NPC_CLEAR_WORD_AOB
    frida_script = f"""
    'use strict';
    var mod = Process.getModuleByName("Endless.exe");
    var base = mod.base;
    var mainNpc = base.add({npc_rva});
    var maxHooks = {max_hooks};
    var hooked = 0;

    function basePtrRegFromModrm(modrm) {{
        switch (modrm & 7) {{
            case 0: return 'eax';
            case 1: return 'ecx';
            case 2: return 'edx';
            case 3: return 'ebx';
            case 5: return 'ebp';
            case 6: return 'esi';
            case 7: return 'edi';
            default: return null;
        }}
    }}

    Memory.scan(mod.base, mod.size, "{frida_pattern}", {{
        onMatch: function (address, size) {{
            if (hooked >= maxHooks) return;
            if (address.equals(mainNpc)) return;
            var modrm = Memory.readU8(address.add(2));
            if ((modrm & 7) === 4) return;
            var reg = basePtrRegFromModrm(modrm);
            if (!reg) return;
            try {{
                Interceptor.attach(address, {{
                    onEnter: function (args) {{
                        var basePtr = this.context[reg];
                        if (!basePtr || basePtr.isNull()) return;
                        var xy = basePtr.add({NPC_VAR_OFFSET});
                        var idHex = '0x' + xy.toString(16).toUpperCase();
                        send({{ action: 'remove', id: idHex }});
                    }}
                }});
                hooked++;
            }} catch (e) {{}}
        }},
        onComplete: function () {{
            send({{ type: 'entity_clear_done', hooked: hooked }});
        }}
    }});
    """
    session = frida_attach_target()
    _load_frida_script(session, frida_script, on_message_npc, label="entity-mov-clears")
    _log_info("[ENTITY-] Scanning for entity XY slot-clear (mov [reg+0xA0], 0) instructions…")


def _clicking_enabled() -> bool:
    if not CLICKING_ENABLED:
        return False
    try:
        runtime_flags = _get_runtime_flags()
        return time.monotonic() >= float(runtime_flags["no_click_until"])
    except Exception:
        return True

def _ensure_clicks_event():
    """Return a shared clicks-in-progress event, creating it if missing."""
    global clicks_in_progress
    ev = clicks_in_progress
    if ev is None:
        clicks_in_progress = threading.Event()
        ev = clicks_in_progress
    return ev

def _set_clicks_busy(active: bool):
    ev = _ensure_clicks_event()
    if active:
        ev.set()
    else:
        ev.clear()

def _safe_pause_for_clicks(*, skip_pause: bool, settle_delay: float):
    if not skip_pause:
        try:
            _pause_movement(settle_delay=settle_delay)
        except Exception:
            try:
                movement_allowed.clear()
            except Exception:
                pass
    try:
        release_key('ctrl')
    except Exception:
        pass

def _safe_resume_after_clicks(*, skip_pause: bool):
    if skip_pause:
        return
    try:
        _resume_movement()
    except Exception:
        try:
            movement_allowed.set()
        except Exception:
            pass

def _activate_game_window(game_win, delay_s: float = 0.05):
    # Background-only mode: never force foreground activation.
    return

def _pick_directional_point(
    points,
    facing: int,
    *,
    require_full_set: bool = True,
    warn_if_missing: bool = True,
):
    """
    Returns one (x, y) point based on facing.
    Expected full set order: [Up, Right, Down, Left].
    """
    pts = list(points)[:4] if require_full_set else list(points)
    min_needed = 4 if require_full_set else 1
    if len(pts) < min_needed:
        if warn_if_missing:
            _log_info("[LOOT] Need 4 resurrect points (Up,Right,Down,Left).")
        return None
    try:
        slot = DIR_TO_SLOT.get(int(facing) % 4, 0)
    except Exception:
        slot = 0
    if slot < 0 or slot >= len(pts):
        slot = 0
    return pts[slot]

def _pick_point_from_direction(points, facing: int):
    return _pick_directional_point(points, facing, require_full_set=True, warn_if_missing=True)

def _do_clicks(game_win, points, tag="CLICK"):
    """
    Perform exactly 4 corpse/loot clicks in background.

    IMPORTANT:
    - If CLICKING_ENABLED is False, do NOTHING (no flags, no sleep, no prints).
    - Only gate other threads (clicks_in_progress) when we are actually clicking.
    """
    if not _clicking_enabled():
        return

    pts = list(points)[:4]
    if len(pts) < 4:
        _log_warn(f"[WARN] only {len(pts)} saved points - skipping {tag} clicks")
        return

    _set_clicks_busy(True)
    try:
        _safe_pause_for_clicks(skip_pause=False, settle_delay=0.01)

        total = len(pts)  # should be 4
        for idx, pt in enumerate(pts, start=1):
            cxy = _resolve_client_point(pt)
            if not cxy:
                continue
            cx, cy = cxy
            _log_debug(f"[{tag}] clicking point {idx}/{total} at client=({cx},{cy})")
            try:
                for i in range(3):
                    click_client_point(cx, cy)
                    if i < 2:
                        time.sleep(0.10)
            except Exception as e:
                _warn_throttled(f"{tag}:click_fail:{idx}", f"[{tag}] click {idx} failed: {e}", interval_s=2.0)
            time.sleep(0.20)

        time.sleep(0.08)

    finally:
        _safe_resume_after_clicks(skip_pause=False)
        _set_clicks_busy(False)

def _do_directional_loot(game_win, points, facing, hold_seconds=4.75, tag="D-LOOT", log_context: Optional[dict] = None, skip_pause: bool = False):
    """
    If CLICKING_ENABLED is False: return immediately (no flags, no sleeps, no prints).

    If CLICKING_ENABLED is True:
      - When FAST_CLICK is True: perform a fast 3x burst on the directional point and return.
      - Otherwise: hold-click the point for `hold_seconds` like before.
    """
    if not _clicking_enabled():
        return

    target = _pick_point_from_direction(points, facing)
    if not target:
        return
    cxy = _resolve_client_point(target)
    if not cxy:
        return
    cx, cy = cxy

    _set_clicks_busy(True)
    try:
        _safe_pause_for_clicks(skip_pause=skip_pause, settle_delay=0.02)
        if FAST_CLICK:
            _log_debug(f"[{tag}] FAST_CLICK enabled: burst {FAST_CLICK_BURST_COUNT} at client=({cx},{cy})")
            for _ in range(int(FAST_CLICK_BURST_COUNT)):
                try:
                    click_client_point(cx, cy)
                except Exception as e:
                    _warn_throttled(f"{tag}:burst_err", f"[{tag}] burst click err: {e}", interval_s=2.0)
                time.sleep(float(FAST_CLICK_GAP_S))
            time.sleep(0.03)
            return
        t0 = time.monotonic()
        _log_debug(f"[{tag}] directional loot hold started @ client=({cx},{cy})")
        while (time.monotonic() - t0) < float(hold_seconds):
            try:
                click_client_point(cx, cy)
            except Exception as e:
                _warn_throttled(f"{tag}:hold_err", f"[{tag}] click err: {e}", interval_s=2.0)
            time.sleep(0.08)

        time.sleep(0.03)

    finally:
        _safe_resume_after_clicks(skip_pause=skip_pause)
        _set_clicks_busy(False)

def _do_fast_click_burst(game_win, pts, facing, burst, gap, tag="KILL"):
    """
    Clicks the directional loot point 'burst' times with 'gap' seconds between clicks.
    Uses clicks_in_progress to gate other routines similar to the hold-click logic.
    """
    _set_clicks_busy(True)

    try:
        target = _pick_directional_point(
            pts,
            facing,
            require_full_set=False,
            warn_if_missing=False,
        )
        if not target:
            return

        cxy = _resolve_client_point(target)
        if not cxy:
            return
        cx, cy = cxy

        for _ in range(int(burst)):
            try:
                click_client_point(cx, cy)
            except Exception:
                pass
            time.sleep(float(gap))

    finally:
        _set_clicks_busy(False)

def load_walkable_tiles(file_path: Optional[str] = None):
    """
    Loads walkable tiles from JSON, robust across platforms and launch methods.
    - Accepts optional file_path (absolute or relative).
    - If relative, or not given, we resolve via _resolve_walkable_path.
    - Falls back to a 101x101 grid if not found or invalid.
    """
    path: Path | None
    if file_path:
        p = Path(os.path.expandvars(os.path.expanduser(file_path)))
        path = p if p.is_absolute() else (APP_BASE_DIR / p)
        path = path.resolve()
    else:
        path = _resolve_walkable_path(WALKABLE_ARG)

    try:
        if path is None:
            raise FileNotFoundError("walkable.json not found by resolver")

        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        tiles = data.get("safe_tiles") or []
        if tiles:
            out = {(int(t["X"]), int(t["Y"])) for t in tiles}
            _set_walkable_source_state("file", path=path)
            return out

        _log_info(f"[WALKABLE] No tiles in {path}; using default grid.")
        _set_walkable_source_state(
            "default_grid",
            message="WARNING: using default grid. Please enable auto load or select JSON from Walkable Maps tab.",
            path=path,
        )
    except Exception as e:
        msg = f"{e.__class__.__name__}: {e}"
        _log_warn(f"[WALKABLE] Error loading tiles ({msg}). Using default grid.")
        _set_walkable_source_state(
            "default_grid",
            message="WARNING: using default grid. Please enable auto load or select JSON from Walkable Maps tab.",
            path=path,
        )

    return {
        (x, y)
        for x in range(1, INVALID_COORD_LIMIT + 1)
        for y in range(1, INVALID_COORD_LIMIT + 1)
    }

def _invalidate_walkable_cache():
    global _WALKABLE_CACHE_TILES, _WALKABLE_CACHE_PATH, _WALKABLE_CACHE_MTIME
    with _WALKABLE_CACHE_LOCK:
        _WALKABLE_CACHE_TILES = None
        _WALKABLE_CACHE_PATH = None
        _WALKABLE_CACHE_MTIME = None

def get_walkable_tiles_cached() -> Set[Tuple[int, int]]:
    """
    Cached walkable-tile loader keyed by resolved path + file mtime.
    Returns a copy for callers that mutate the set.
    """
    global _WALKABLE_CACHE_TILES, _WALKABLE_CACHE_PATH, _WALKABLE_CACHE_MTIME

    path = _resolve_walkable_path(WALKABLE_ARG)
    mtime: Optional[float] = None
    if path is not None:
        try:
            mtime = float(path.stat().st_mtime)
        except Exception:
            mtime = None

    with _WALKABLE_CACHE_LOCK:
        if (
            _WALKABLE_CACHE_TILES is not None
            and _WALKABLE_CACHE_PATH == path
            and _WALKABLE_CACHE_MTIME == mtime
        ):
            return set(_WALKABLE_CACHE_TILES)

    tiles = load_walkable_tiles(str(path) if path is not None else None)
    tiles = set(tiles or set())

    with _WALKABLE_CACHE_LOCK:
        _WALKABLE_CACHE_TILES = set(tiles)
        _WALKABLE_CACHE_PATH = path
        _WALKABLE_CACHE_MTIME = mtime

    return set(tiles)

def get_active_walkable_tiles() -> Set[Tuple[int, int]]:
    """
    Return the walkable tiles currently active for runtime movement.
    Prefer the GUI cache because it reflects live map auto-load/selection.
    """
    try:
        gui = globals().get("BOT_GUI")
        if gui is not None:
            coords = getattr(gui, "_walkable_coords_cache", None)
            if coords is not None:
                return set(coords)
    except Exception:
        pass

    try:
        return set(get_walkable_tiles_cached() or set())
    except Exception:
        return set()

def _coords_oob(xv: int, yv: int) -> bool:
    """Invalid map tile coordinates for live reads and map_data (uses MAP_COORD_MAX, not INVALID_COORD_LIMIT)."""
    try:
        xi = int(xv)
        yi = int(yv)
    except Exception:
        return True
    return xi <= 0 or yi <= 0 or xi > MAP_COORD_MAX or yi > MAP_COORD_MAX


def _pm_read_u16(pm: Any, addr: int) -> int:
    """Unsigned 16-bit (EO / newer clients may use 0x8000+ values; signed read looks bogus)."""
    try:
        return int.from_bytes(pm.read_bytes(int(addr), 2), "little", signed=False)
    except Exception:
        return 0

def get_nearby_players(px: int, py: int, radius: int = 9, include_self: bool = False):
    """
    Snapshot of valid other players within <radius> tiles of (px, py).
    Uses last_x/last_y from the Frida-fed tracking table.
    """
    results: List[Dict[str, Any]] = []
    snapshot = _get_other_players_snapshot()

    for addr_hex, meta in snapshot:
        meta_name = meta.get("name")
        if not include_self and addr_hex == self_player_address:
            continue
        ox = meta.get("last_x")
        oy = meta.get("last_y")
        if ox is None or oy is None:
            continue
        if _coords_oob(ox, oy):
            continue
        if (
            not include_self
            and _player_name_key(self_player_name)
            and _player_name_key(meta_name) == _player_name_key(self_player_name)
            and int(ox) == int(px) and int(oy) == int(py)
        ):
            continue
        if max(abs(ox - px), abs(oy - py)) > radius:
            continue

        results.append({
            "type": "other_player",
            "X": int(ox),
            "Y": int(oy),
            "last_x": int(ox),
            "last_y": int(oy),
            "address_x": addr_hex,
            "address_y": meta.get("paired_address"),
            "name": meta_name,
            "level": meta.get("level"),
            "facing": meta.get("facing"),
        })

    return results

def heuristic(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])

def astar_pathfinding(
    start: Optional[Tuple[int, int]],
    goal: Optional[Tuple[int, int]],
    walkable_tiles: Set[Tuple[int, int]],
    blocked_tiles: Optional[Set[Tuple[int, int]]] = None,
):
    """A* over cardinal movement with optional temporary blockers.

    If ``blocked_tiles`` is ``None``, ``AVOID_OTHER_PLAYERS`` may add dynamic blockers; a failed
    search retries without those avoided tiles. If ``blocked_tiles`` is any set (including empty),
    the caller owns blocking exactly—no implicit avoid and no unblock retry.
    ``walkable_tiles`` is never copied; do not mutate it during this call.
    """
    global _MOVEMENT_DEBUG_STATS
    if start is None or goal is None:
        return None
    if _coords_oob(start[0], start[1]) or _coords_oob(goal[0], goal[1]):
        return None

    w: Set[Tuple[int, int]] = walkable_tiles or set()
    if goal not in w:
        return None
    if start == goal:
        return [start]

    if blocked_tiles is None:
        dynamic_blocked: Set[Tuple[int, int]] = set()
        if AVOID_OTHER_PLAYERS:
            dynamic_blocked.update(_other_player_tiles_near(start[0], start[1], radius=15))
    else:
        dynamic_blocked = set(blocked_tiles)
    dynamic_blocked.discard(start)
    dynamic_blocked.discard(goal)

    last_expanded = 0

    def _run_astar(blocked_now: Set[Tuple[int, int]]):
        nonlocal last_expanded
        open_heap: List[Tuple[int, int, Tuple[int, int]]] = []
        heapq.heappush(open_heap, (heuristic(start, goal), 0, start))

        came_from: Dict[Tuple[int, int], Tuple[int, int]] = {}
        g_score: Dict[Tuple[int, int], int] = {start: 0}
        closed: Set[Tuple[int, int]] = set()

        while open_heap:
            _, cur_g, current = heapq.heappop(open_heap)
            if current in closed:
                continue
            closed.add(current)

            if current == goal:
                last_expanded = len(closed)
                path = [current]
                while current in came_from:
                    current = came_from[current]
                    path.append(current)
                path.reverse()
                return path

            for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                neighbor = (current[0] + dx, current[1] + dy)
                if neighbor not in w or neighbor in blocked_now:
                    continue

                tentative_g = cur_g + 1
                if tentative_g >= g_score.get(neighbor, 10**9):
                    continue

                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                heapq.heappush(open_heap, (tentative_g + heuristic(neighbor, goal), tentative_g, neighbor))

        return None

    path = _run_astar(dynamic_blocked)
    if path:
        if DEBUG_MOVEMENT:
            _MOVEMENT_DEBUG_STATS["astar_calls"] += 1
            _MOVEMENT_DEBUG_STATS["astar_expanded_total"] += last_expanded
            _log_debug(
                f"[PATH] astar ok len={len(path)} expanded={last_expanded} start={start} goal={goal}"
            )
        return path
    if blocked_tiles is None and dynamic_blocked:
        path_retry = _run_astar(set())
        if path_retry and DEBUG_MOVEMENT:
            _MOVEMENT_DEBUG_STATS["astar_calls"] += 1
            _MOVEMENT_DEBUG_STATS["astar_expanded_total"] += last_expanded
            _log_debug(
                f"[PATH] astar retry without avoid len={len(path_retry)} expanded={last_expanded}"
            )
        return path_retry
    return None

def find_closest_npc(player_x, player_y, npcs):
    def _dist_key(npc):
        nx = int(npc["X"])
        ny = int(npc["Y"])
        cheb = max(abs(player_x - nx), abs(player_y - ny))
        manh = abs(player_x - nx) + abs(player_y - ny)
        ai = _addr_int(npc.get("address_x"))
        addr_key = ai if ai is not None else (1 << 62)
        return (cheb, manh, addr_key, nx, ny)

    if not npcs:
        return None
    return min(npcs, key=_dist_key)


def _effective_mt_viewport_tile_radius() -> int:
    """Tile Euclidean radius approximating on-screen mobs; env NSBOT_MT_VIEWPORT_TILES overrides JSON (legacy: CERABOT_*)."""
    raw = str(_nsbot_env("NSBOT_MT_VIEWPORT_TILES", "CERABOT_MT_VIEWPORT_TILES", "") or "").strip()
    if raw:
        try:
            return max(4, min(80, int(raw)))
        except ValueError:
            pass
    try:
        r = int(CONFIG_STATE.multi_target_viewport_tiles)
    except Exception:
        r = 15
    return max(4, min(80, r))


def _mt_queue_effective() -> bool:
    """True when multi-target queue rules apply (not Centaur, not Heal-X counterattack handoff)."""
    if not bool(CONFIG_STATE.multi_target_queue_enable):
        return False
    if _normalize_combat_strategy(CONFIG_STATE.combat_strategy) != COMBAT_STRATEGY_DEFAULT:
        return False
    if globals().get("HEALX_COUNTERATTACK_UID") is not None:
        return False
    return True


def _mt_viewport_subset(
    npcs: List[Dict[str, Any]],
    player_x: int,
    player_y: int,
) -> List[Dict[str, Any]]:
    """NPCs within Euclidean tile distance R of the player (viewport proxy)."""
    r = _effective_mt_viewport_tile_radius()
    r2 = r * r
    out: List[Dict[str, Any]] = []
    px, py = int(player_x), int(player_y)
    for n in npcs:
        try:
            nx = int(n["X"])
            ny = int(n["Y"])
        except (TypeError, ValueError, KeyError):
            continue
        dx = nx - px
        dy = ny - py
        if dx * dx + dy * dy <= r2:
            out.append(n)
    return out


def _mt_pick_secondary(
    primary_addr: Any,
    candidates: List[Dict[str, Any]],
    player_x: int,
    player_y: int,
) -> Optional[Dict[str, Any]]:
    """Nearest other NPC by squared Euclidean tile distance; deterministic addr tie-break."""
    if not candidates or not primary_addr:
        return None
    pi = _addr_int(primary_addr)
    if pi is None:
        return None
    px, py = int(player_x), int(player_y)
    best: Optional[Dict[str, Any]] = None
    best_d2: Optional[int] = None
    best_ai: Optional[int] = None
    for n in candidates:
        ai = _addr_int(n.get("address_x"))
        if ai is None or ai == pi:
            continue
        try:
            nx = int(n["X"])
            ny = int(n["Y"])
        except (TypeError, ValueError, KeyError):
            continue
        d2 = (nx - px) * (nx - px) + (ny - py) * (ny - py)
        if best is None or best_d2 is None:
            best = n
            best_d2 = d2
            best_ai = ai
        elif d2 < best_d2 or (d2 == best_d2 and best_ai is not None and ai < best_ai):
            best = n
            best_d2 = d2
            best_ai = ai
    return best


def _mt_npc_tile_from_snapshot(addr: Any, npcs: List[Dict[str, Any]]) -> Optional[Tuple[int, int]]:
    """Resolve mob (X,Y) from a map NPC snapshot row by pointer address."""
    ai = _addr_int(addr)
    if ai is None:
        return None
    for n in npcs:
        if _addr_int(n.get("address_x")) != ai:
            continue
        try:
            return int(n["X"]), int(n["Y"])
        except (TypeError, ValueError, KeyError):
            return None
    return None


def _mt_queue_preview_endpoint_signature() -> Tuple[int, int, int, int]:
    """Primary/secondary mob tiles so the minimap redraws when the queue preview path moves."""
    if not _mt_queue_effective():
        return (0, 0, 0, 0)
    p = globals().get("current_target_npc")
    s = globals().get("current_secondary_target_npc")
    if not p or not s:
        return (0, 0, 0, 0)
    pi, si = _addr_int(p), _addr_int(s)
    if pi is None or si is None:
        return (0, 0, 0, 0)
    try:
        mxs = map_data_indexer.get_npcs()
    except Exception:
        mxs = []
    tp: Optional[Tuple[int, int]] = None
    ts: Optional[Tuple[int, int]] = None
    for n in mxs:
        ai = _addr_int(n.get("address_x"))
        if ai is None:
            continue
        try:
            tx, ty = int(n["X"]), int(n["Y"])
        except (TypeError, ValueError, KeyError):
            continue
        if ai == pi:
            tp = (tx, ty)
        elif ai == si:
            ts = (tx, ty)
        if tp is not None and ts is not None:
            break
    if tp is None or ts is None:
        return (0, 0, 0, 0)
    return (tp[0], tp[1], ts[0], ts[1])


def _npc_unique_id_matches_slot(npc_uid: Any, slot_id: int) -> bool:
    """True if npc unique_id matches a priority slot id (coerce int; avoids str/int mismatches)."""
    if npc_uid is None:
        return False
    try:
        return int(npc_uid) == int(slot_id)
    except (TypeError, ValueError):
        return False


def _npc_is_priority_target(npc: Optional[dict]) -> bool:
    """True if npc unique_id is in PRIORITY_TARGETS (any slot)."""
    if not npc or not PRIORITY_TARGETS:
        return False
    uid = npc.get("unique_id")
    for pid in PRIORITY_TARGETS:
        if _npc_unique_id_matches_slot(uid, pid):
            return True
    return False


def _path_first_cardinal_run_edges(path: List[Tuple[int, int]]) -> int:
    """Count edges in the first straight cardinal run (repeated same step vector)."""
    if len(path) < 2:
        return 0
    n = 1
    dx = int(path[1][0]) - int(path[0][0])
    dy = int(path[1][1]) - int(path[0][1])
    if abs(dx) + abs(dy) != 1:
        return 0
    for i in range(2, len(path)):
        ox = int(path[i][0]) - int(path[i - 1][0])
        oy = int(path[i][1]) - int(path[i - 1][1])
        if (ox, oy) != (dx, dy):
            break
        n += 1
    return n


def _try_harvest_dash_from_path(
    cur: Tuple[int, int],
    goal: Tuple[int, int],
    path: List[Tuple[int, int]],
    min_tiles: int,
) -> bool:
    """
    Fire combat dash key (e.g. F2) along the first cardinal run of the path when far enough.
    Uses COMBAT_DASH_* settings; min_tiles is harvest-specific Chebyshev distance to goal.
    """
    global _last_harvest_dash_mono
    if not COMBAT_DASH_ENABLED or not globals().get("HARVEST_MODE", False):
        return False
    if HARVEST_CANCEL.is_set():
        return False
    try:
        min_t = max(3, min(30, int(min_tiles)))
    except Exception:
        min_t = 10
    dist_cheb = max(abs(int(cur[0]) - int(goal[0])), abs(int(cur[1]) - int(goal[1])))
    if dist_cheb < min_t:
        return False
    mo = time.monotonic()
    if mo - float(_last_harvest_dash_mono) < float(COMBAT_DASH_COOLDOWN_S):
        return False
    if not path or len(path) < 2:
        return False
    edges = _path_first_cardinal_run_edges(path)
    if edges < int(COMBAT_DASH_SKIP_TILES):
        return False
    face_toward = path[2] if len(path) > 2 else path[1]
    want = _desired_facing(int(cur[0]), int(cur[1]), int(face_toward[0]), int(face_toward[1]))
    if want is None:
        return False
    _face_in_game_best_effort(want)
    time.sleep(0.05)
    tap_key(str(COMBAT_DASH_KEY or "f2"), times=1, gap=0.08)
    time.sleep(0.2)
    _last_harvest_dash_mono = time.monotonic()
    _log_debug(f"[HARVEST] Dash ({COMBAT_DASH_KEY}) toward stand, cardinal run={edges} edges, dist={dist_cheb}")
    return True


def _select_priority_target(valid_npcs, player_x: int, player_y: int):
    """
    Pick next combat target by priority list order (1st, 2nd, 3rd), then fallback to closest filtered NPC.

    Default combat strategy: always the **closest** NPC among interest-filtered spawns (Chebyshev, then
    Manhattan tie-break); PRIORITY_TARGETS tiers are ignored so kiting does not stick to a far priority mob.

    Non-default strategies (e.g. Centaur): 1st priority among all spawns of that mob id, choose the one
    **closest in combat tiles** (same distance keys), tier order preserved.
    """
    if not valid_npcs:
        return None
    def _dist_key(n):
        nx = int(n["X"])
        ny = int(n["Y"])
        cheb = max(abs(player_x - nx), abs(player_y - ny))
        manh = abs(player_x - nx) + abs(player_y - ny)
        ai = _addr_int(n.get("address_x"))
        addr_key = ai if ai is not None else (1 << 62)
        return (cheb, manh, addr_key, nx, ny)

    if _normalize_combat_strategy(CONFIG_STATE.combat_strategy) == COMBAT_STRATEGY_DEFAULT:
        return find_closest_npc(player_x, player_y, valid_npcs)

    if PRIORITY_TARGETS:
        for tier_idx, target_id in enumerate(PRIORITY_TARGETS):
            candidates = [n for n in valid_npcs if _npc_unique_id_matches_slot(n.get("unique_id"), target_id)]
            if not candidates:
                continue
            # Always nearest-in-tier with deterministic tie-break.
            candidates.sort(key=_dist_key)
            return candidates[0]
    return find_closest_npc(player_x, player_y, valid_npcs)

def key_listener():
    kb = None
    warned_missing = False
    warned_runtime = False
    f6_down = False
    while True:
        runtime_flags = _get_runtime_flags()
        if not runtime_flags["bot_running"]:
            time.sleep(0.1)
            continue

        if kb is None:
            try:
                import keyboard as kb_mod
                kb = kb_mod
            except Exception as e:
                if not warned_missing:
                    _log_info(f"[HOTKEY] keyboard module unavailable ({e}). Pause hotkey disabled.")
                    warned_missing = True
                time.sleep(1.0)
                continue

        try:
            if kb.is_pressed(","):
                _log_info("Pausing for 1 minute...")
                time.sleep(60)
                _log_info("Resuming combat...")
            try:
                f6_pressed = kb.is_pressed("f6")
                if f6_pressed and not f6_down:
                    f6_down = True
                    hx = heal_x_manager
                    if hx is not None and time.monotonic() >= float(heal_x_suppress_f6_toggle_until):
                        hx.toggle_enabled_from_keyboard()
                elif not f6_pressed:
                    f6_down = False
            except Exception:
                pass
        except Exception as e:
            if not warned_runtime:
                _log_warn(f"[HOTKEY] keyboard runtime error ({e}). Pause hotkey disabled.")
                warned_runtime = True
            kb = None
        time.sleep(0.1)

last_combat_time = time.time()
sitting = False


class CentaurKiteFSM:
    """Swing-estimate + one-tile retreat for Centaur (NPC 296) strategy."""

    __slots__ = ("_last_addr", "_swing_count", "_last_swing_mono", "_commit_until_dead", "_kite_fails")

    def __init__(self) -> None:
        self._last_addr: Optional[str] = None
        self._swing_count: int = 0
        self._last_swing_mono: float = 0.0
        self._commit_until_dead: bool = False
        self._kite_fails: int = 0

    def on_target_change(self, addr: Optional[str]) -> None:
        if addr != self._last_addr:
            self._last_addr = addr
            self._swing_count = 0
            self._last_swing_mono = 0.0
            self._commit_until_dead = False
            self._kite_fails = 0

    def accumulate_estimate(self, *, ctrl_on: bool, burst_eligible: bool, now_mono: float) -> None:
        if not burst_eligible or not ctrl_on:
            return
        if self._last_swing_mono <= 0:
            self._last_swing_mono = now_mono
            return
        if now_mono - self._last_swing_mono >= float(CENTAUR_SWING_ESTIMATE_S):
            self._swing_count += 1
            self._last_swing_mono = now_mono
            if LOG_VERBOSITY >= 2:
                _log_debug(f"[STRATEGY][centaur] swing_est {self._swing_count}/{CENTAUR_SWING_BUDGET}")

    def should_kite(self) -> bool:
        if CENTAUR_KITE_ONCE_THEN_BURN and self._commit_until_dead:
            return False
        return self._swing_count >= int(CENTAUR_SWING_BUDGET)

    def mark_kite_done(self) -> None:
        self._swing_count = 0
        self._last_swing_mono = 0.0
        if CENTAUR_KITE_ONCE_THEN_BURN:
            self._commit_until_dead = True


def combat_thread():
    """
    EXP-less combat loop:
      - Picks the closest valid NPC (filtered by MOB_ID_FILTERS and walkable tiles).
      - If adjacent with clear LOS -> face + hold CTRL to attack.
      - Otherwise path toward an adjacent flank tile next to the NPC.
      - If target disappears, immediately yield so loot/home can run (no stepping first).
      - Smart wandering when no valid NPCs are present.
    """
    import time, random
    from collections import deque
    global last_combat_time, sitting, current_target_npc, current_secondary_target_npc, movement_allowed, _wander_damage_abort, HP_HOME_ACTIVE
    global _heal_x_combat_motion_busy, current_path_tiles, HEALX_COUNTERATTACK_UID
    global _target_immunity_until, IMMUNITY_SEC, speech_quarantine_until, last_attack_time, last_attack_addr

    try:
        _ = _target_immunity_until
    except NameError:
        _target_immunity_until = {}
    try:
        _ = IMMUNITY_SEC
    except NameError:
        IMMUNITY_SEC = 5.0

    base_walkable = get_active_walkable_tiles()
    if not base_walkable:
        base_walkable = {
            (x, y)
            for x in range(1, INVALID_COORD_LIMIT + 1)
            for y in range(1, INVALID_COORD_LIMIT + 1)
        }
    
    wandering_target = None
    stuck_timer_start = None
    last_position = None
    ctrl_pressed = False
    ctrl_pressed_since = 0.0 
    CTRL_MISALIGN_TIMEOUT = 0.35
    CTRL_MISALIGN_TIMEOUT_RANGED_OPENING = 0.30  # aggressive DPS: reduce false release jitter during ranged opening
    blocked_tiles = {}         # (x, y) -> expiry_time
    movement_start_time = None
    target_tile = None
    _wander_since = None
    target_move_info = {}
    _pending_log_ts = 0.0
    opening_los_miss_count = 0
    last_combat_dash_ts = 0.0
    last_combat_player_tile = None
    COMBAT_TELEPORT_CLEAR_TILES = 16
    combat_stuck_since_ts = None
    combat_stuck_stage = 0
    combat_aggressive_until = 0.0
    combat_stuck_track_addr = None
    last_prog_ply = None
    last_prog_dist = None
    # Ranged tiles>1: mark after first CTRL (ends strict LOS / short misalign window for that addr).
    bow_ranged_commit_done = {}
    pickup_attempt_ts: Dict[str, float] = {}
    last_seen_map_version = -1
    _was_home_routine_running = False  # Track home routine state transition
    _just_returned_from_home = False  # Flag to ensure F8 is pressed once after home
    engaged_target_ai: Optional[int] = None
    engaged_target_since_mono = 0.0
    last_engaged_reload_mono = 0.0
    centaur_fsm = CentaurKiteFSM()
    lotus_no_default_path_until = 0.0

    def _lotus_mark_post_kite_no_flank() -> None:
        """After a Lotus step-back/sidestep, block generic flank path briefly (prevents step-toward-NPC)."""
        nonlocal lotus_no_default_path_until
        if _weapon_is_bow_lotus():
            lotus_no_default_path_until = time.monotonic() + float(LOTUS_NO_DEFAULT_PATH_S)

    def _begin_attack(target_addr):
        """
        Start attacking: hold CTRL, tell manager to ignore protection,
        and stamp last_attack_* for 'my hit' detection elsewhere.
        """
        nonlocal ctrl_pressed, ctrl_pressed_since
        try:
            manager.set_ignore_protection(True)
        except Exception:
            pass
        if _weapon_is_bow_lotus():
            for _lk in ("up", "down", "left", "right"):
                try:
                    release_key(_lk)
                except Exception:
                    pass
            time.sleep(0.045)
        hold_key('ctrl')
        ctrl_pressed = True
        ctrl_pressed_since = time.time()
        _set_attack_state(True, target_addr=target_addr, attack_time=ctrl_pressed_since)
        # Lotus keeps 3-tile engage until NPC closes to <=2 or stuck-timer commits (see main loop).
        if target_addr and (COMBAT_STICKY_TARGET or FLANK_RANGE > 1):
            if not _weapon_is_bow_lotus():
                bow_ranged_commit_done[target_addr] = True

    def _end_attack():
        """
        Stop attacking: release CTRL if needed and restore protection handling.
        Safe to call even if we aren't currently holding CTRL.
        """
        nonlocal ctrl_pressed, ctrl_pressed_since
        if ctrl_pressed:
            try:
                release_key('ctrl')
            except Exception:
                pass
            ctrl_pressed = False
            ctrl_pressed_since = 0.0
        _set_attack_state(False)
        try:
            manager.set_ignore_protection(False)
        except Exception:
            pass

    def _adjacent_and_facing(ply_x, ply_y, npc_x, npc_y, live_dir):
        want = _desired_facing(ply_x, ply_y, npc_x, npc_y)
        if want is None:
            return False  # same tile / ambiguous
        dx = abs(ply_x - npc_x)
        dy = abs(ply_y - npc_y)
        dist = max(dx, dy)
        on_line = (ply_x == npc_x) or (ply_y == npc_y)
        return (live_dir == want) and on_line and (dist == 1)

    def _aligned_for_ctrl_watchdog(
        ply_x: int, ply_y: int, npc_x: int, npc_y: int, live_dir: int, engage_range: int
    ) -> bool:
        """True when facing/LOS matches the main attack branch for the current engage range (melee or ranged)."""
        want = _desired_facing(ply_x, ply_y, npc_x, npc_y)
        if want is None or live_dir != want:
            return False
        on_line = (ply_x == npc_x) or (ply_y == npc_y)
        dist = max(abs(ply_x - npc_x), abs(ply_y - npc_y))
        if not (on_line and 1 <= dist <= int(engage_range)):
            return False
        los_ok = _has_los(ply_x, ply_y, npc_x, npc_y, los_walkable)
        pinned = _combat_is_pinned(ply_x, ply_y, npc_x, npc_y, adjusted_walkable)
        return bool(los_ok or pinned)

    def _move_one_step_continuous(
        move_dir, from_pos, to_pos, *, max_hold_s: Optional[float] = None
    ):
        """Move one tile using continuous hold (matching go_to_target flow).
        Returns immediately once we detect movement, or after timeout.
        Returns True if we reached the target, False otherwise.

        Bow Lotus passes `max_hold_s=LOTUS_MOVE_HOLD_S`: long holds often advance **two** tiles in EO.
        """
        if not move_dir:
            return False

        try:
            cap = float(max_hold_s) if max_hold_s is not None else 0.12
        except (TypeError, ValueError):
            cap = 0.12
        cap = max(0.025, min(0.18, cap))

        hold_key(move_dir)
        deadline = time.monotonic() + cap
        reached = False
        try:
            start_xy = _live_xy()
            while time.monotonic() < deadline:
                xy = _live_xy()
                if xy and xy == to_pos:
                    reached = True
                    break
                elif xy and xy != start_xy:
                    break
                time.sleep(STEP_POLL_S)
        finally:
            release_key(move_dir)
        return reached

    def _try_priority_pickup(target_obj, ply_x: int, ply_y: int, npc_x: int, npc_y: int) -> bool:
        """Pick up a priority target by directional click (never hold CTRL attack)."""
        global current_target_npc
        if not target_obj or not current_target_npc:
            return False
        addr = str(current_target_npc)
        now_m = time.monotonic()
        if (now_m - float(pickup_attempt_ts.get(addr, 0.0))) < float(PICKUP_ATTEMPT_COOLDOWN_S):
            return False
        pickup_attempt_ts[addr] = now_m

        target_dir_idx = _desired_facing(ply_x, ply_y, npc_x, npc_y)
        if target_dir_idx is None:
            return False

        _end_attack()
        if _weapon_is_bow_lotus():
            if not _face_lotus_tap_in_place(ply_x, ply_y, npc_x, npc_y):
                return False
        else:
            _face_in_game_best_effort(target_dir_idx)
        time.sleep(0.04)
        facing = _live_direction(target_dir_idx)
        pts = list(resurrect_points)
        pick_pt = _pick_directional_point(pts, facing, require_full_set=True, warn_if_missing=False)
        if not pick_pt:
            _warn_throttled("pickup:points_missing", "[PICKUP] Need click points (Record Click Points).", interval_s=2.0)
            return False
        cxy = _resolve_client_point(pick_pt)
        if not cxy:
            _warn_throttled("pickup:client_missing", "[PICKUP] Could not resolve directional click point.", interval_s=2.0)
            return False

        _pause_movement(settle_delay=0.02, tag="PICKUP")
        try:
            for _ in range(int(PICKUP_CLICK_BURST)):
                click_client_point(cxy[0], cxy[1])
                time.sleep(float(PICKUP_CLICK_GAP_S))
        finally:
            _resume_movement()

        RECENT_REMOVALS[addr] = ("pickup", time.monotonic())
        try:
            if manager:
                manager.remove_address(addr, reason="pickup")
        except Exception:
            pass
        bow_ranged_commit_done.pop(addr, None)
        lotus_d1_volley_tick_count.pop(addr, None)
        RANGE_MODE.pop(addr, None)
        current_target_npc = None
        _clear_motion_intent(reset_wander=True)
        _log_info(f"[PICKUP] Picked priority target uid={target_obj.get('unique_id')} addr={addr}")
        return True

    last_unarmed_action_mono = 0.0

    def _unarmed_directional_click_burst(
        ply_x: int,
        ply_y: int,
        npc_x: int,
        npc_y: int,
        target_addr: Optional[str],
    ) -> bool:
        """Adjacency attack without Ctrl: face NPC, burst-click recorded directional client point."""
        nonlocal last_unarmed_action_mono
        global last_attack_time, last_attack_addr
        now_m = time.monotonic()
        if now_m - float(last_unarmed_action_mono) < float(UNARMED_ACTION_COOLDOWN_S):
            return False
        want_dir = _desired_facing(ply_x, ply_y, npc_x, npc_y)
        if want_dir is None:
            return False
        _end_attack()
        _face_in_game_best_effort(want_dir)
        time.sleep(0.04)
        facing = _live_direction(want_dir)
        pts = list(resurrect_points)
        pick_pt = _pick_directional_point(pts, facing, require_full_set=True, warn_if_missing=False)
        if not pick_pt:
            _warn_throttled(
                "unarmed:points_missing",
                "[UNARMED] Need four recorded click points for directional attacks.",
                interval_s=2.0,
            )
            return False
        cxy = _resolve_client_point(pick_pt)
        if not cxy:
            _warn_throttled("unarmed:client_missing", "[UNARMED] Could not resolve directional click point.", interval_s=2.0)
            return False
        t_hit = time.time()
        try:
            manager.set_ignore_protection(True)
        except Exception:
            pass
        _set_attack_state(True, target_addr=target_addr, attack_time=t_hit)
        try:
            _pause_movement(settle_delay=0.02, tag="UNARMED_ATK")
            try:
                for _ in range(int(UNARMED_CLICK_BURST)):
                    click_client_point(cxy[0], cxy[1])
                    time.sleep(float(UNARMED_CLICK_GAP_S))
            finally:
                _resume_movement()
        finally:
            _set_attack_state(False)
            try:
                manager.set_ignore_protection(False)
            except Exception:
                pass
        last_attack_time = t_hit
        last_attack_addr = target_addr
        last_unarmed_action_mono = time.monotonic()
        return True

    def _flank_candidates(npc_x, npc_y, radius):
        return [
            (npc_x - radius, npc_y), (npc_x + radius, npc_y),
            (npc_x, npc_y - radius), (npc_x, npc_y + radius),
        ]

    def _has_los(ax, ay, bx, by, walkable):
        los = list(bresenham.bresenham(ax, ay, bx, by))
        return all((x, y) in walkable for x, y in los)

    def _combat_back_tile(ply_x: int, ply_y: int, npc_x: int, npc_y: int):
        """
        Single tile behind the player, away from the NPC, when they share a row or column
        and are cardinally adjacent (same rule as on_line LOS). None otherwise.
        """
        dx = int(npc_x) - int(ply_x)
        dy = int(npc_y) - int(ply_y)
        if dx != 0 and dy != 0:
            return None
        if abs(dx) + abs(dy) != 1:
            return None
        step_x = -1 if dx > 0 else (1 if dx < 0 else 0)
        step_y = -1 if dy > 0 else (1 if dy < 0 else 0)
        return (ply_x + step_x, ply_y + step_y)

    def _combat_is_pinned(ply_x: int, ply_y: int, npc_x: int, npc_y: int, walkable) -> bool:
        """True if the back tile is not walkable (wall / blocked); only set for cardinal adjacency."""
        back = _combat_back_tile(ply_x, ply_y, npc_x, npc_y)
        if back is None:
            return False
        return back not in walkable

    def _lotus_perpendicular_step_tiles(
        ply_x: int, ply_y: int, npc_x: int, npc_y: int
    ) -> List[Tuple[int, int]]:
        """Cardinal-adjacent only: lateral tiles relative to axis toward NPC."""
        dx = int(npc_x) - int(ply_x)
        dy = int(npc_y) - int(ply_y)
        if dx != 0 and dy != 0:
            return []
        if abs(dx) + abs(dy) != 1:
            return []
        if dx != 0:
            return [(ply_x, ply_y - 1), (ply_x, ply_y + 1)]
        return [(ply_x - 1, ply_y), (ply_x + 1, ply_y)]

    def _lotus_try_sidestep_escape(
        ply_x: int, ply_y: int, npc_x: int, npc_y: int, walkable_adj
    ) -> bool:
        """One lateral step away from a wall-backed tile if walkable; keeps or increases NPC distance."""
        if not _weapon_is_bow_lotus():
            return False
        if not _combat_is_pinned(ply_x, ply_y, npc_x, npc_y, walkable_adj):
            return False
        dist0 = max(abs(ply_x - npc_x), abs(ply_y - npc_y))
        if dist0 != 1:
            return False
        cands = _lotus_perpendicular_step_tiles(ply_x, ply_y, npc_x, npc_y)
        if not cands:
            return False
        ranked: List[Tuple[int, Tuple[int, int]]] = []
        for t in cands:
            if t not in walkable_adj:
                continue
            d1 = max(abs(t[0] - npc_x), abs(t[1] - npc_y))
            if d1 < dist0:
                continue
            ranked.append((d1, t))
        ranked.sort(key=lambda x: -x[0])
        for _, dest in ranked:
            mdir = _direction_key((ply_x, ply_y), dest)
            if not mdir:
                continue
            _end_attack()
            time.sleep(0.03)
            if _move_one_step_continuous(
                mdir, (ply_x, ply_y), dest, max_hold_s=float(LOTUS_MOVE_HOLD_S)
            ):
                _log_debug(f"[COMBAT][lotus] Sidestep escape from pinned tile -> {dest}")
                return True
        return False

    def _centaur_attempt_micro_kite(
        ply_x: int,
        ply_y: int,
        npc_x: int,
        npc_y: int,
        walkable_adj,
        valid_npcs_list,
    ) -> bool:
        nonlocal centaur_fsm
        global current_target_npc
        if not centaur_fsm.should_kite():
            return False
        back_bt = _combat_back_tile(ply_x, ply_y, npc_x, npc_y)
        if back_bt is None or back_bt not in walkable_adj:
            _warn_throttled(
                "centaur:kite_blocked",
                "[STRATEGY][centaur] Micro-kite skipped (no back tile / pinned)",
                interval_s=2.5,
            )
            centaur_fsm.mark_kite_done()
            return False
        mdir_bt = _direction_key((ply_x, ply_y), back_bt)
        if not mdir_bt:
            return False
        _log_info("[STRATEGY][centaur] Micro-kite after ~4 swing estimates — step back to 1-tile gap, then floor-attack until NPC reels in")
        _end_attack()
        time.sleep(0.03)
        ok_move = _move_one_step_continuous(mdir_bt, (ply_x, ply_y), back_bt)
        if not ok_move:
            centaur_fsm._kite_fails += 1
            if centaur_fsm._kite_fails >= 3:
                _warn_throttled(
                    "centaur:kite_fail",
                    "[STRATEGY][centaur] Kite step failed repeatedly — resetting swing estimate",
                    interval_s=4.0,
                )
                centaur_fsm._kite_fails = 0
                centaur_fsm.mark_kite_done()
            time.sleep(0.02)
            return True
        centaur_fsm._kite_fails = 0
        time.sleep(0.06)

        def _standoff_distance_ok(fx_: int, fy_: int, nx_: int, ny_: int) -> bool:
            d_ = max(abs(fx_ - nx_), abs(fy_ - ny_))
            card_ = (fx_ == nx_) or (fy_ == ny_)
            return card_ and d_ >= 2

        for _extra in range(2):
            fresh = _live_xy()
            if fresh is not None:
                fx, fy = int(fresh[0]), int(fresh[1])
            else:
                fx, fy = ply_x, ply_y
            hit_npc = _npc_xy_from_valid(valid_npcs_list, current_target_npc)
            if hit_npc:
                nx2, ny2 = hit_npc
            else:
                nx2, ny2 = npc_x, npc_y
            if _standoff_distance_ok(fx, fy, nx2, ny2):
                break
            if _extra == 0:
                bt2 = _combat_back_tile(fx, fy, nx2, ny2)
                if bt2 is not None and bt2 in walkable_adj:
                    md2 = _direction_key((fx, fy), bt2)
                    if md2:
                        _move_one_step_continuous(md2, (fx, fy), bt2)
                        time.sleep(0.05)

        fresh = _live_xy()
        if fresh is not None:
            fx, fy = int(fresh[0]), int(fresh[1])
        else:
            fx, fy = ply_x, ply_y
        hit_npc = _npc_xy_from_valid(valid_npcs_list, current_target_npc)
        if hit_npc:
            nx2, ny2 = hit_npc
        else:
            nx2, ny2 = npc_x, npc_y
        if not _standoff_distance_ok(fx, fy, nx2, ny2):
            _warn_throttled(
                "centaur:standoff_verify",
                f"[STRATEGY][centaur] Expected 1-tile gap (dist>=2 cardinal); got d={max(abs(fx-nx2), abs(fy-ny2))}",
                interval_s=2.0,
            )
        wantd = _desired_facing(fx, fy, nx2, ny2)
        if wantd is not None:
            _face_in_game_best_effort(wantd)
        centaur_fsm.mark_kite_done()
        time.sleep(0.04)
        return True

    def _best_flank_path(ply_xy, npc_xy, radius, preferred_tiles, path_tiles, prefer_farther=False):
        candidates = _flank_candidates(npc_xy[0], npc_xy[1], radius)
        if prefer_farther:
            nx, ny = npc_xy
            candidates.sort(key=lambda p: -max(abs(p[0] - nx), abs(p[1] - ny)))
        primary = [pos for pos in candidates if pos in preferred_tiles]
        fallback = [pos for pos in candidates if pos in path_tiles]
        return _shortest_path_to_any(ply_xy, primary, path_tiles) or _shortest_path_to_any(ply_xy, fallback, path_tiles)

    def _best_los_vantage_path(
        ply_xy: Tuple[int, int],
        npc_xy: Tuple[int, int],
        engage_range: int,
        los_tiles: Set[Tuple[int, int]],
        preferred_tiles: Set[Tuple[int, int]],
        path_tiles: Set[Tuple[int, int]],
    ):
        """
        Find a shortest path to any tile that can attack this NPC:
        - same row/column as NPC
        - within engage range
        - line of sight through map-walkable tiles
        """
        nx, ny = int(npc_xy[0]), int(npc_xy[1])
        rng = max(1, int(engage_range))
        candidates: List[Tuple[int, int]] = []

        for d in range(1, rng + 1):
            candidates.extend([
                (nx - d, ny),
                (nx + d, ny),
                (nx, ny - d),
                (nx, ny + d),
            ])

        filtered = []
        for pos in candidates:
            if pos not in path_tiles:
                continue
            if _has_los(pos[0], pos[1], nx, ny, los_tiles):
                filtered.append(pos)

        if not filtered:
            return None

        primary = [pos for pos in filtered if pos in preferred_tiles]
        return _shortest_path_to_any(ply_xy, primary, path_tiles) or _shortest_path_to_any(ply_xy, filtered, path_tiles)

    def _apply_path_step(best, now_ts, from_xy, debug_label=None):
        """Apply one A* step. Bow Lotus in standoff band: never step onto a strictly closer Chebyshev tile."""
        nonlocal movement_start_time, target_tile
        global current_path_tiles, path_fade_timestamp

        if not best or not best[0] or len(best[0]) < 2:
            movement_start_time = None
            return False

        best_path, _ = best
        step_xy = best_path[1]
        move_dir = _direction_key(from_xy, step_xy)
        if move_dir:
            try:
                d0 = max(abs(from_xy[0] - npc_x), abs(from_xy[1] - npc_y))
                d1 = max(abs(step_xy[0] - npc_x), abs(step_xy[1] - npc_y))
            except Exception:
                d0 = d1 = None
            # Lotus: while already within weapon band, forbid flank/default/los/align/retreat steps that decrease
            # Chebyshev distance (stops "throw" toward NPC). Approach from dist>band still closes normally
            # because then d0>ENGAGE_RANGE and this check does not apply.
            if (
                d0 is not None
                and d1 is not None
                and _weapon_is_bow_lotus()
                and debug_label in ("default", "los_blocked", "approach", "lotus_align", "retreat")
                and d0 <= int(ENGAGE_RANGE)
                and d1 < d0
            ):
                if debug_label:
                    _debug_session_log(
                        "combat_path_step",
                        {
                            "label": debug_label,
                            "rejected": "lotus_non_closing",
                            "from_xy": [from_xy[0], from_xy[1]],
                            "step_xy": [step_xy[0], step_xy[1]],
                            "move_dir": move_dir,
                            "dist_npc_before": d0,
                            "dist_npc_after_tile": d1,
                            "ENGAGE_RANGE": ENGAGE_RANGE,
                            "runId": "dbg-extra-step",
                        },
                        "H5",
                    )
                return False
            if debug_label:
                _debug_session_log(
                    "combat_path_step",
                    {
                        "label": debug_label,
                        "from_xy": [from_xy[0], from_xy[1]],
                        "step_xy": [step_xy[0], step_xy[1]],
                        "move_dir": move_dir,
                        "dist_npc_before": d0,
                        "dist_npc_after_tile": d1,
                        "runId": "dbg-extra-step",
                    },
                    "H5",
                )

        if step_xy != target_tile:
            movement_start_time = now_ts
            target_tile = step_xy
            try:
                # Lotus: do not keep A* tail — encourages phantom 2nd steps + confused motion state next tick.
                if _weapon_is_bow_lotus():
                    current_path_tiles = []
                else:
                    current_path_tiles = best_path[1:]
                path_fade_timestamp = None
            except Exception:
                pass

        if move_dir:
            _step_hold = float(LOTUS_MOVE_HOLD_S) if _weapon_is_bow_lotus() else None
            _move_one_step_continuous(move_dir, from_xy, step_xy, max_hold_s=_step_hold)
            if _weapon_is_bow_lotus():
                movement_start_time = None
                target_tile = None
                try:
                    current_path_tiles = []
                    path_fade_timestamp = time.time()
                except Exception:
                    pass

        if movement_start_time and (now_ts - movement_start_time) > 2.0:
            live_player_xy = _live_xy() or (from_xy[0], from_xy[1])
            if tuple(live_player_xy) != step_xy:
                blocked_tiles[step_xy] = now_ts + 3.0
            movement_start_time = None

        return bool(move_dir)

    def _clear_motion_intent(reset_wander: bool = False):
        nonlocal movement_start_time, target_tile, wandering_target
        global current_path_tiles, path_fade_timestamp
        movement_start_time = None
        target_tile = None
        try:
            if current_path_tiles:
                current_path_tiles = []
                path_fade_timestamp = time.time()
        except Exception:
            pass
        if reset_wander:
            wandering_target = None

    def _end_attack_wait(delay: float = 0.02):
        _end_attack()
        if delay > 0:
            time.sleep(delay)

    def _step_if_found(best, now_ts, from_xy, debug_label=None):
        if best:
            _apply_path_step(best, now_ts, from_xy, debug_label)
            return True
        return False

    def _step_retreat_path(ply_xy, npc_xy, engage_range, now_ts, extended_tiles, path_tiles):
        best = _best_flank_path(
            ply_xy,
            npc_xy,
            engage_range,
            extended_tiles,
            path_tiles,
            prefer_farther=True,
        )
        return _step_if_found(best, now_ts, ply_xy, "retreat")

    def _step_los_blocked_path(ply_xy, npc_xy, engage_range, now_ts, los_tiles, extended_tiles, path_tiles):
        best = _best_los_vantage_path(
            ply_xy,
            npc_xy,
            engage_range,
            los_tiles,
            extended_tiles,
            path_tiles,
        )
        if not best:
            best = _best_flank_path(
                ply_xy,
                npc_xy,
                max(int(engage_range) + 1, 2),
                extended_tiles,
                path_tiles,
            )
        return _step_if_found(best, now_ts, ply_xy, "los_blocked")

    def _step_approach_path(ply_xy, npc_xy, engage_range, now_ts, los_tiles, extended_tiles, path_tiles):
        best = _best_flank_path(
            ply_xy,
            npc_xy,
            engage_range,
            extended_tiles,
            path_tiles,
        )
        if not best:
            best = _best_los_vantage_path(
                ply_xy,
                npc_xy,
                engage_range,
                los_tiles,
                extended_tiles,
                path_tiles,
            )
        return _step_if_found(best, now_ts, ply_xy, "approach")

    def _step_default_path(ply_xy, npc_xy, engage_range, now_ts, los_tiles, extended_tiles, path_tiles):
        best = _best_flank_path(
            ply_xy,
            npc_xy,
            engage_range,
            extended_tiles,
            path_tiles,
        )
        if not best:
            best = _best_los_vantage_path(
                ply_xy,
                npc_xy,
                engage_range,
                los_tiles,
                extended_tiles,
                path_tiles,
        )
        return _step_if_found(best, now_ts, ply_xy, "default")

    def _step_lotus_cardinal_align_path(
        ply_xy, npc_xy, engage_range, now_ts, los_tiles, extended_tiles, path_tiles
    ):
        """Bow Lotus: move onto cardinal line at current engage radius without generic flank path closing in."""
        if not _weapon_is_bow_lotus():
            return False
        r = max(1, int(engage_range))
        candidates = _flank_candidates(npc_xy[0], npc_xy[1], r)
        good: List[Tuple[int, int]] = []
        nx, ny = int(npc_xy[0]), int(npc_xy[1])
        for pos in candidates:
            if pos not in path_tiles:
                continue
            if not _has_los(pos[0], pos[1], nx, ny, los_tiles):
                continue
            good.append(pos)
        if not good:
            return False
        primary = [pos for pos in good if pos in extended_tiles]
        best = _shortest_path_to_any(ply_xy, primary, path_tiles) or _shortest_path_to_any(
            ply_xy, good, path_tiles
        )
        return _step_if_found(best, now_ts, ply_xy, "lotus_align")

    def _step_with_attack_end(step_fn, *step_args, delay: float = 0.0):
        _end_attack()
        step_fn(*step_args)
        if delay > 0:
            time.sleep(delay)

    def _probe_approach_path(ply_x, ply_y, npc_x, npc_y, engage_range, los_tiles, ext_tiles, path_tiles):
        best = _best_flank_path(
            (ply_x, ply_y),
            (npc_x, npc_y),
            engage_range,
            ext_tiles,
            path_tiles,
        )
        if not best:
            best = _best_los_vantage_path(
                (ply_x, ply_y),
                (npc_x, npc_y),
                engage_range,
                los_tiles,
                ext_tiles,
                path_tiles,
            )
        return best

    def _try_combat_dash_for_approach(ply_x, ply_y, npc_x, npc_y, dist_cheb, tgt_obj, engage_range: int):
        nonlocal last_combat_dash_ts
        if not COMBAT_DASH_ENABLED or ctrl_pressed:
            return False
        if tgt_obj is None or not _npc_is_priority_target(tgt_obj):
            return False
        if dist_cheb < int(COMBAT_DASH_MIN_TILES):
            return False
        mo = time.monotonic()
        if mo - last_combat_dash_ts < float(COMBAT_DASH_COOLDOWN_S):
            return False
        best = _probe_approach_path(
            int(ply_x),
            int(ply_y),
            int(npc_x),
            int(npc_y),
            int(engage_range),
            los_walkable,
            extended_walkable,
            adjusted_walkable,
        )
        if not best or len(best[0]) < 2:
            return False
        path = best[0]
        edges = _path_first_cardinal_run_edges(path)
        if edges < int(COMBAT_DASH_SKIP_TILES):
            return False
        face_toward = path[2] if len(path) > 2 else path[1]
        want = _desired_facing(int(ply_x), int(ply_y), int(face_toward[0]), int(face_toward[1]))
        if want is None:
            return False
        _end_attack()
        if _weapon_is_bow_lotus():
            if not _face_lotus_tap_in_place(
                int(ply_x), int(ply_y), int(face_toward[0]), int(face_toward[1])
            ):
                return False
        else:
            _face_in_game_best_effort(want)
        time.sleep(0.05)
        tap_key(COMBAT_DASH_KEY, times=1, gap=0.08)
        time.sleep(0.2)
        _clear_motion_intent()
        last_combat_dash_ts = time.monotonic()
        if _weapon_is_bow_lotus():
            _lotus_mark_post_kite_no_flank()
        _log_debug(f"[COMBAT] Dash ({COMBAT_DASH_KEY}) priority approach, path run {edges} edge(s)")
        _maybe_client_refresh_f12("after combat dash")
        return True

    def _npc_xy_from_valid(valid_npcs, addr):
        """Latest X/Y for locked address from current valid_npcs snapshot (moving targets)."""
        ai = _addr_int(addr)
        if ai is None:
            return None
        for n in valid_npcs:
            if _addr_int(n.get("address_x")) != ai:
                continue
            try:
                return int(n["X"]), int(n["Y"])
            except (TypeError, ValueError, KeyError):
                return None
        return None

    def _select_target_obj(valid_npcs, player_x: int, player_y: int):
        """Choose/retain target and return its live NPC object if available."""
        global current_target_npc, current_secondary_target_npc, path_fade_timestamp

        mt_on = _mt_queue_effective()
        acquire_pool = (
            _mt_viewport_subset(valid_npcs, player_x, player_y) if mt_on else valid_npcs
        )

        chosen = None
        lock_i = _addr_int(current_target_npc)
        if current_target_npc and lock_i is not None:
            chosen = next(
                (n for n in valid_npcs if _addr_int(n.get("address_x")) == lock_i),
                None,
            )
        if not chosen:
            chosen = _select_priority_target(acquire_pool, player_x, player_y)

        # Default strategy: never keep a stale lock when another interest NPC is strictly closer
        # (same tile metric as find_closest_npc). Without this, the bot pathfinds to a far mob
        # forever because the lock short-circuits _select_priority_target.
        # Multi-target queue: keep primary locked — do not steal to a closer mob mid-engage.
        if (
            chosen
            and valid_npcs
            and _normalize_combat_strategy(CONFIG_STATE.combat_strategy) == COMBAT_STRATEGY_DEFAULT
            and not mt_on
        ):
            def _dist_key_sel(n):
                nx = int(n["X"])
                ny = int(n["Y"])
                cheb = max(abs(player_x - nx), abs(player_y - ny))
                manh = abs(player_x - nx) + abs(player_y - ny)
                ai = _addr_int(n.get("address_x"))
                addr_key = ai if ai is not None else (1 << 62)
                return (cheb, manh, addr_key, nx, ny)

            best = find_closest_npc(player_x, player_y, valid_npcs)
            if best is not None and _dist_key_sel(best) < _dist_key_sel(chosen):
                chosen = best

        new_target = chosen.get("address_x") if chosen else None
        old_i = _addr_int(current_target_npc)
        new_i = _addr_int(new_target)
        if new_i != old_i:
            if current_target_npc:
                RANGE_MODE.pop(current_target_npc, None)
                bow_ranged_commit_done.pop(current_target_npc, None)
                lotus_d1_volley_tick_count.pop(current_target_npc, None)
            if new_target:
                _target_immunity_until[new_target] = time.monotonic() + IMMUNITY_SEC
                tap_key_async('f8', times=1)
            current_target_npc = new_target
            if old_i is not None and new_i is not None:
                _maybe_client_refresh_f12("retarget")

        if not current_target_npc:
            current_secondary_target_npc = None
            return None

        out_i = _addr_int(current_target_npc)
        if out_i is None:
            current_secondary_target_npc = None
            return None
        out = next((n for n in valid_npcs if _addr_int(n.get("address_x")) == out_i), None)

        if mt_on and current_target_npc:
            sub = _mt_viewport_subset(valid_npcs, player_x, player_y)
            sec_obj = _mt_pick_secondary(current_target_npc, sub, player_x, player_y)
            current_secondary_target_npc = sec_obj.get("address_x") if sec_obj else None
        else:
            current_secondary_target_npc = None

        return out

    def _live_direction(default: int = 0) -> int:
        try:
            return int(player_data_manager.get_data().get('direction', default))
        except Exception:
            return int(default)

    def _retarget_after_alignment_fail(message: str, delay: float = 0.02):
        """Release attack and force a retarget when alignment logic fails."""
        global current_target_npc, current_secondary_target_npc
        _log_debug(message)
        _end_attack()
        _clear_motion_intent(reset_wander=True)
        if current_target_npc:
            bow_ranged_commit_done.pop(current_target_npc, None)
            lotus_d1_volley_tick_count.pop(current_target_npc, None)
        current_target_npc = None
        current_secondary_target_npc = None
        time.sleep(delay)

    def _watchdog_realign(
        ply_x: int,
        ply_y: int,
        npc_x: int,
        npc_y: int,
        fallback_live_dir: int,
        engage_range: int,
        valid_npcs,
    ):
        """Quick release/face/reapply used by misaligned-CTRL watchdog."""
        target_dir_idx = _desired_facing(ply_x, ply_y, npc_x, npc_y)
        if target_dir_idx is not None:
            if _weapon_is_bow_lotus():
                if not _face_lotus_tap_in_place(ply_x, ply_y, npc_x, npc_y):
                    return
            else:
                _face_in_game_best_effort(target_dir_idx)
            time.sleep(0.03)
            fresh = _live_xy()
            if fresh is not None:
                ply_x, ply_y = int(fresh[0]), int(fresh[1])
            hit = _npc_xy_from_valid(valid_npcs, current_target_npc)
            if hit:
                npc_x, npc_y = hit
            live_dir2 = _live_direction(fallback_live_dir)
            if _aligned_for_ctrl_watchdog(ply_x, ply_y, npc_x, npc_y, live_dir2, engage_range):
                _begin_attack(current_target_npc)

    def _handle_vanished_target(npcs_snapshot, valid_npcs=None) -> bool:
        """
        Drop target immediately when it disappears from live NPC list.
        Count as kill only if we were recently attacking this same target.
        Multi-target queue: promote queued secondary when still valid (same tick, no wander gap).
        """
        global current_target_npc, current_secondary_target_npc
        if not current_target_npc:
            return False

        present_ints = set()
        for n in npcs_snapshot:
            ni = _addr_int(n.get("address_x"))
            if ni is not None:
                present_ints.add(ni)
        cti = _addr_int(current_target_npc)
        if cti is None or cti in present_ints:
            return False

        vanished_addr = current_target_npc

        if (
            valid_npcs is not None
            and _mt_queue_effective()
            and current_secondary_target_npc
        ):
            sec_i = _addr_int(current_secondary_target_npc)
            if sec_i is not None:
                sec_match = next(
                    (
                        n
                        for n in valid_npcs
                        if _addr_int(n.get("address_x")) == sec_i
                    ),
                    None,
                )
                if sec_match is not None:
                    _end_attack()
                    _clear_motion_intent()
                    try:
                        path_fade_timestamp = time.time()
                    except Exception:
                        pass
                    if recently_attacking(vanished_addr):
                        _fire_kill_once(vanished_addr, reason="VANISH")
                    bow_ranged_commit_done.pop(vanished_addr, None)
                    lotus_d1_volley_tick_count.pop(vanished_addr, None)
                    RANGE_MODE.pop(vanished_addr, None)
                    new_primary = current_secondary_target_npc
                    current_secondary_target_npc = None
                    if new_primary:
                        _target_immunity_until[new_primary] = time.monotonic() + IMMUNITY_SEC
                        tap_key_async("f8", times=1)
                    current_target_npc = new_primary
                    _maybe_client_refresh_f12("promoted secondary after vanish")
                    time.sleep(0.02)
                    return True

        _end_attack()
        _clear_motion_intent()

        try:
            path_fade_timestamp = time.time()
        except Exception:
            pass

        if recently_attacking(vanished_addr):
            _fire_kill_once(vanished_addr, reason="VANISH")

        bow_ranged_commit_done.pop(vanished_addr, None)
        lotus_d1_volley_tick_count.pop(vanished_addr, None)
        current_target_npc = None
        current_secondary_target_npc = None
        _maybe_client_refresh_f12("target vanished from live list")
        time.sleep(0.05)
        return True

    def _handle_stale_target(valid_npcs, now_ts: float, ply_x: int, ply_y: int, npc_x: int, npc_y: int) -> bool:
        """
        Track per-target movement and remove stale targets that haven't moved long enough.
        Returns True when stale-handled and caller should continue loop.
        """
        nonlocal _wander_since
        global current_target_npc, current_secondary_target_npc

        info = target_move_info.get(current_target_npc)
        pos_now = (npc_x, npc_y)

        if info is None:
            target_move_info[current_target_npc] = {"pos": pos_now, "ts": now_ts}
            return False

        if info["pos"] != pos_now:
            info["pos"] = pos_now
            info["ts"] = now_ts

        if (now_ts - info["ts"]) < LAST_MOVED_TIMER_SECONDS:
            return False

        cti_st = _addr_int(current_target_npc)
        st_mob = next(
            (n for n in valid_npcs if cti_st is not None and _addr_int(n.get("address_x")) == cti_st),
            None,
        )
        if st_mob is not None:
            try:
                if (
                    _normalize_combat_strategy(CONFIG_STATE.combat_strategy) == COMBAT_STRATEGY_CENTAUR
                    and _npc_unique_id_matches_slot(st_mob.get("unique_id"), CENTAUR_NPC_UID)
                ):
                    return False
            except (TypeError, ValueError):
                pass
        if st_mob is not None and PRIORITY_TARGETS:
            try:
                uid = st_mob.get("unique_id")
                prio_set = {int(x) for x in PRIORITY_TARGETS}
                if uid is not None and int(uid) in prio_set:
                    return False
            except (TypeError, ValueError):
                pass

        _log_info(f"[STALE] Target {current_target_npc} unmoved for {LAST_MOVED_TIMER_SECONDS}s - removing")
        _end_attack()

        try:
            if manager and current_target_npc:
                manager.remove_address(current_target_npc)
        except Exception as e:
            _warn_throttled("combat:stale_remove_err", f"[WARN] failed to remove stale target {current_target_npc}: {e}", interval_s=2.0)

        try:
            RECENT_REMOVALS[current_target_npc] = ("stale", time.monotonic())
        except Exception:
            pass

        stale_addr = current_target_npc
        _clear_motion_intent(reset_wander=True)
        bow_ranged_commit_done.pop(stale_addr, None)
        lotus_d1_volley_tick_count.pop(stale_addr, None)
        current_target_npc = None
        current_secondary_target_npc = None

        if valid_npcs:
            if _mt_queue_effective():
                pool = _mt_viewport_subset(valid_npcs, ply_x, ply_y)
                new_target = _select_priority_target(pool, ply_x, ply_y)
                current_target_npc = new_target.get("address_x") if new_target else None
                if current_target_npc:
                    _log_debug(f"[TARGET] Switching to new target after stale: {current_target_npc}")
            else:
                new_target = _select_priority_target(valid_npcs, ply_x, ply_y)
                if not new_target:
                    valid_npcs.sort(key=lambda n: abs(ply_x - n['X']) + abs(ply_y - n['Y']))
                    new_target = valid_npcs[0]
                current_target_npc = new_target.get('address_x')
                _log_debug(f"[TARGET] Switching to new target after stale: {current_target_npc}")
        else:
            _wander_since = time.monotonic()
            _clear_motion_intent(reset_wander=True)
            _log_debug("[TARGET] No valid targets after stale removal, wandering...")

        time.sleep(0.02)
        return True

    while True:
        runtime_flags = _get_runtime_flags()

        if not runtime_flags["bot_running"]:
            _end_attack_wait(0.1)
            continue

        if runtime_flags.get("heal_x_evading"):
            _end_attack()
            try:
                release_key("ctrl")
            except Exception:
                pass
            time.sleep(0.05)
            continue
            
        if runtime_flags["clicks_in_progress"] or runtime_flags["home_running"]:
            _end_attack()
            _clear_motion_intent()
            _was_home_routine_running = True  # Mark that home was running
            time.sleep(0.02)
            continue
        
        if _was_home_routine_running and not runtime_flags["home_running"]:
            if not _just_returned_from_home:
                _just_returned_from_home = True
            _was_home_routine_running = False

        if not runtime_flags["movement_allowed"]:
            _end_attack()
            time.sleep(0.05)
            continue

        latest_walkable = get_active_walkable_tiles()
        if latest_walkable:
            base_walkable = latest_walkable
        elif not base_walkable:
            base_walkable = {
                (x, y)
                for x in range(1, INVALID_COORD_LIMIT + 1)
                for y in range(1, INVALID_COORD_LIMIT + 1)
            }

        now = time.time()

        blocked_tiles = {tile: t for tile, t in blocked_tiles.items() if t > now}
        adjusted_walkable = base_walkable.difference(blocked_tiles.keys())
        los_walkable = base_walkable

        frame_version, frame_snapshot = _get_map_snapshot_if_changed(last_seen_map_version)

        if frame_snapshot is not None:
            if not frame_snapshot:
                _end_attack_wait(0.05)
                continue
            map_data_indexer.update(frame_snapshot)
            last_seen_map_version = frame_version

        player = map_data_indexer.get_player()
        if not player:
            _end_attack_wait(0.05)
            continue

        player_xy = _live_xy()
        if player_xy is None:
            player_xy = (int(player['X']), int(player['Y']))
        elif player_xy not in base_walkable:
            recovered_xy = _recover_to_walkable_neighbor(player_xy, base_walkable, tag="COMBAT")
            if recovered_xy is not None:
                player_xy = recovered_xy
            else:
                _clear_motion_intent(reset_wander=True)
                _end_attack_wait(0.02)
                continue

        gate_px, gate_py = int(player_xy[0]), int(player_xy[1])
        live_gate = _live_xy()
        if live_gate is not None:
            gate_px, gate_py = int(live_gate[0]), int(live_gate[1])

        if last_combat_player_tile is not None:
            jump = max(
                abs(gate_px - last_combat_player_tile[0]),
                abs(gate_py - last_combat_player_tile[1]),
            )
            if jump >= COMBAT_TELEPORT_CLEAR_TILES:
                _end_attack()
                _clear_motion_intent(reset_wander=True)
                addr_tp = current_target_npc
                if addr_tp:
                    RANGE_MODE.pop(addr_tp, None)
                    bow_ranged_commit_done.pop(addr_tp, None)
                    lotus_d1_volley_tick_count.pop(addr_tp, None)
                current_target_npc = None
                current_secondary_target_npc = None
                _warn_throttled(
                    "combat:teleport",
                    f"[COMBAT] Large position jump ({jump} tiles) — clearing target",
                    interval_s=2.0,
                )
                last_combat_player_tile = (gate_px, gate_py)
                time.sleep(0.02)
                continue

        last_combat_player_tile = (gate_px, gate_py)

        # Heal X: busy only when we still have a combat target AND are pathing or attacking.
        # Avoids stale current_path_tiles / target_tile after kill blocking heals forever.
        try:
            _heal_x_combat_motion_busy = bool(
                current_target_npc
                and (target_tile or current_path_tiles or is_attacking())
            )
        except Exception:
            _heal_x_combat_motion_busy = bool(target_tile or current_path_tiles)

        try:
            cur_hp_death = read_current_hp()
            max_hp_death = read_stat("max_hp")
            if (
                cur_hp_death is not None
                and max_hp_death is not None
                and max_hp_death > 0
                and cur_hp_death <= 0
            ):
                _end_attack()
                _clear_motion_intent(reset_wander=True)
                addr_dead = current_target_npc
                if addr_dead:
                    RANGE_MODE.pop(addr_dead, None)
                    bow_ranged_commit_done.pop(addr_dead, None)
                    lotus_d1_volley_tick_count.pop(addr_dead, None)
                current_target_npc = None
                current_secondary_target_npc = None
                _warn_throttled(
                    "combat:player_dead",
                    "[COMBAT] Player dead — releasing attack and clearing target",
                    interval_s=2.0,
                )
                time.sleep(0.05)
                continue
        except Exception:
            pass

        if AVOID_OTHER_PLAYERS:
            other_players = map_data_indexer.get_other_players()
            if other_players:
                player_tiles = {(int(p['X']), int(p['Y'])) for p in other_players if p.get('X') is not None and p.get('Y') is not None}
                player_tiles.discard((int(player_xy[0]), int(player_xy[1])))
                adjusted_walkable = adjusted_walkable.difference(player_tiles)

        try:
            purge_stale_npcs()
        except Exception:
            pass

        _strategy_live = _normalize_combat_strategy(CONFIG_STATE.combat_strategy)
        _centaur_strategy_on = _strategy_live == COMBAT_STRATEGY_CENTAUR
        all_npcs = map_data_indexer.get_npcs()
        all_npcs = [n for n in all_npcs if _npc_address_in_manager(n.get("address_x"))]
        if _combat_abort_if_target_stale_or_dead(all_npcs):
            _clear_motion_intent(reset_wander=False)
            time.sleep(0.012)
            continue
        npcs = [
            n
            for n in all_npcs
            if (
                (not MOB_ID_FILTERS or n.get("unique_id") in MOB_ID_FILTERS)
                or (
                    _centaur_strategy_on
                    and _npc_unique_id_matches_slot(n.get("unique_id"), CENTAUR_NPC_UID)
                )
            )
        ]
        if HEALX_COUNTERATTACK_UID is not None:
            try:
                _cau = int(HEALX_COUNTERATTACK_UID)
            except (TypeError, ValueError):
                _cau = None
            if _cau is not None:
                have_addr = {n.get("address_x") for n in npcs if n.get("address_x")}
                for n in all_npcs:
                    try:
                        if n.get("unique_id") is None or int(n["unique_id"]) != _cau:
                            continue
                    except (TypeError, ValueError):
                        continue
                    ax = n.get("address_x")
                    if ax and ax not in have_addr:
                        npcs.append(n)
                        have_addr.add(ax)
        # Must match map phantom filter: combat was still targeting pointers hidden on the map (killed / removed).
        now_m_phantom = time.monotonic()
        npcs = [n for n in npcs if not _npc_hidden_as_map_phantom(n, now_m_phantom, strict_walkable=None)]

        quarantined = (time.time() < speech_quarantine_until)

        if quarantined:
            valid_npcs = []
        else:
            valid_npcs = [npc for npc in npcs if (npc['X'], npc['Y']) in adjusted_walkable]

            if IGNORE_PROTECTION:
                valid_npcs = [npc for npc in valid_npcs if npc.get('address_x')]
            else:
                filtered = []
                for npc in valid_npcs:
                    addr = npc.get('address_x')
                    if not addr:
                        continue
                    if manager.is_protected(addr) and not (
                        _addr_int(addr) == _addr_int(current_target_npc)
                        and (is_attacking() or recently_attacking(addr))
                    ):
                        continue
                    filtered.append(npc)
                valid_npcs = filtered

        if _centaur_strategy_on:
            valid_npcs = [
                n for n in valid_npcs if _npc_unique_id_matches_slot(n.get("unique_id"), CENTAUR_NPC_UID)
            ]

        if HEALX_COUNTERATTACK_UID is not None:
            try:
                _ca_uid = int(HEALX_COUNTERATTACK_UID)
            except (TypeError, ValueError):
                _ca_uid = None
            if _ca_uid is not None:
                _ca_matched = [
                    n
                    for n in valid_npcs
                    if n.get("unique_id") is not None
                    and int(n["unique_id"]) == _ca_uid
                ]
                if _ca_matched:
                    valid_npcs = _ca_matched
                else:
                    HEALX_COUNTERATTACK_UID = None
                    _log_info(f"[HEALX] counterattack cleared (NPC type {_ca_uid} not in valid targets)")

        if not _validate_combat_target(valid_npcs):
            engaged_target_ai = None
            engaged_target_since_mono = 0.0
            try:
                if current_target_npc:
                    RANGE_MODE.pop(current_target_npc, None)
                    bow_ranged_commit_done.pop(current_target_npc, None)
                    lotus_d1_volley_tick_count.pop(current_target_npc, None)
            except Exception:
                pass
            current_target_npc = None
            current_secondary_target_npc = None
            _end_attack()
            _clear_motion_intent()
            time.sleep(0.02)
            continue

        if valid_npcs and _just_returned_from_home:
            _just_returned_from_home = False

        if ctrl_pressed and not current_target_npc:
            _end_attack()

        if target_tile and _distance_tiles(player_xy, target_tile) <= 0.5:
            _clear_motion_intent()
            try:
                current_path_tiles = []
                path_fade_timestamp = time.time()
            except Exception:
                pass

        if _handle_vanished_target(npcs, valid_npcs):
            continue

        if not valid_npcs:
            # #region agent log
            _wan_m = time.monotonic()
            if _wan_m - _last_force_reload_mono < 5.0:
                _agent_debug_ndjson_throttled(
                    f"H1:{round(_last_force_reload_mono, 4)}:{quarantined}:{len(all_npcs)}",
                    0.85,
                    "H1",
                    "ns-3.01.py:combat_thread",
                    "no_valid_npcs_within_5s_of_nuclear_reload",
                    {
                        "delta_s": round(_wan_m - _last_force_reload_mono, 3),
                        "quarantined": quarantined,
                        "all_npcs_len": len(all_npcs),
                    },
                )
            # #endregion
            if current_target_npc:
                bow_ranged_commit_done.pop(current_target_npc, None)
                lotus_d1_volley_tick_count.pop(current_target_npc, None)
            current_target_npc = None  # clear any stale choice
            current_secondary_target_npc = None
            _clear_motion_intent()

            _end_attack()

            if _wander_damage_abort:
                _wander_damage_abort = False
                _wander_since = time.monotonic()
                _log_info("[COMBAT] Damage detected during sit - entering wander mode for timeout duration")

            if _wander_since is None:
                _wander_since = time.monotonic()
            elif (time.monotonic() - _wander_since) >= WANDER_TIMEOUT_S:
                if RUN_HOME_AFTER_KILL and _start_home_routine_if_idle(delay_s=0.25):
                    _wander_since = None
                    continue  # skip doing a wander step this tick

        try:
            if HP_HOME_ENABLED and not home_routine_running.is_set():
                at_home_with_nearby = False

                try:
                    px, py = _get_xy_safe()
                    if px is not None and py is not None:
                        px, py = int(px), int(py)
                        if _distance_tiles((px, py), HOME_POS) <= HOME_NEAR_THRESH:
                            try:
                                if _has_nearby_target():
                                    at_home_with_nearby = True
                            except NameError:
                                pass
                except Exception:
                    pass

                if at_home_with_nearby:
                    pass
                else:
                    max_hp = read_stat('max_hp')
                    cur_hp = read_current_hp()
                    if max_hp and max_hp > 0 and cur_hp is not None:
                        hp_pct = (cur_hp / max_hp) * 100.0
                        low_thresh = float(HP_HOME_LOW_PCT)
                        if hp_pct <= low_thresh:
                            HP_HOME_ACTIVE = True       # <- mark strict HP-home
                            _start_home_routine_if_idle(delay_s=0.25)
                            continue

        except Exception as e:
            _warn_throttled("combat:hp_home", f"[COMBAT] HP-home gate error: {e}", interval_s=3.0)

        if not valid_npcs:
            engaged_target_ai = None
            engaged_target_since_mono = 0.0
            if quarantined:
                danger = {(n['X'], n['Y']) for n in npcs}
                danger |= {(x+1, y) for (x, y) in danger}
                danger |= {(x-1, y) for (x, y) in danger}
                danger |= {(x, y+1) for (x, y) in danger}
                danger |= {(x, y-1) for (x, y) in danger}
                tiles_for_wander = adjusted_walkable.difference(danger) or adjusted_walkable
            else:
                tiles_for_wander = adjusted_walkable

            cur_pos = player_xy
            if last_position and cur_pos == last_position:
                if not stuck_timer_start:
                    stuck_timer_start = now
                elif now - stuck_timer_start > 0.5:
                    wandering_target = random.choice(list(tiles_for_wander))
                    stuck_timer_start = None
            else:
                stuck_timer_start = None
                last_position = cur_pos

            if not wandering_target or cur_pos == wandering_target:
                wandering_target = random.choice(list(tiles_for_wander))

            path_to_wander = astar_pathfinding(cur_pos, wandering_target, adjusted_walkable)
            if path_to_wander and len(path_to_wander) > 1:
                step_x, step_y = path_to_wander[1]
                move_dir = _direction_key(cur_pos, (step_x, step_y))

                if move_dir:
                    _move_one_step_continuous(move_dir, cur_pos, (step_x, step_y))

            continue  # end wander tick

        if not sitting:
            _wander_since = None
            if _heal_x_blocks_new_engagement():
                _log_info("[HEALX] Holding new engagement until post-kill self-heal runs")
                _end_attack()
                try:
                    release_key("ctrl")
                except Exception:
                    pass
                _clear_motion_intent(reset_wander=False)
                if current_target_npc:
                    try:
                        bow_ranged_commit_done.pop(current_target_npc, None)
                        lotus_d1_volley_tick_count.pop(current_target_npc, None)
                        RANGE_MODE.pop(current_target_npc, None)
                    except Exception:
                        pass
                current_target_npc = None
                current_secondary_target_npc = None
                time.sleep(0.06)
                continue

            npc_positions = {(n['X'], n['Y']) for n in valid_npcs}
            extended_walkable = adjusted_walkable.difference(npc_positions)

            if _centaur_strategy_on and _centaur_xp_gate_blocks_engagement() and current_target_npc is None:
                _end_attack_wait(0.04)
                continue

            target_obj = _select_target_obj(valid_npcs, int(player_xy[0]), int(player_xy[1]))
            centaur_fsm.on_target_change(str(current_target_npc) if current_target_npc else None)

            if not current_target_npc:
                engaged_target_ai = None
                engaged_target_since_mono = 0.0
                _end_attack_wait(0.02)
                continue

            if not target_obj:
                engaged_target_ai = None
                engaged_target_since_mono = 0.0
                _end_attack_wait(0.02)
                continue

            cur_ai = _addr_int(current_target_npc)
            now_m = time.monotonic()
            if cur_ai is None:
                engaged_target_ai = None
                engaged_target_since_mono = 0.0
            elif engaged_target_ai != cur_ai:
                engaged_target_ai = cur_ai
                engaged_target_since_mono = now_m
            elif (now_m - engaged_target_since_mono) > 15.0 and (now_m - last_engaged_reload_mono) > 5.0:
                # #region agent log
                _agent_debug_ndjson_throttled(
                    f"H4:{current_target_npc}",
                    2.0,
                    "H4",
                    "ns-3.01.py:combat_thread",
                    "engaged_gt15s_watchdog",
                    {
                        "target": str(current_target_npc),
                        "engaged_s": round(now_m - engaged_target_since_mono, 2),
                        "action": "timer_slide_no_f12",
                    },
                )
                # #endregion
                _warn_throttled(
                    "combat:engaged_reload",
                    f"[COMBAT] Engaged same target >15s ({current_target_npc}) — slide watchdog (no F12; avoids map blank / wander)",
                    interval_s=2.0,
                )
                # F12 clears map entities in EO; valid_npcs is derived from map_data, so F12 recreates empty NPC / wander.
                last_engaged_reload_mono = now_m
                engaged_target_since_mono = now_m
                time.sleep(0.02)
                continue

            npc_x, npc_y = int(target_obj["X"]), int(target_obj["Y"])
            hit0 = _npc_xy_from_valid(valid_npcs, current_target_npc)
            if hit0:
                npc_x, npc_y = hit0
            ply_x, ply_y = player_xy

            if combat_stuck_track_addr != current_target_npc:
                combat_stuck_since_ts = None
                combat_stuck_stage = 0
                combat_aggressive_until = 0.0
                last_prog_ply = None
                last_prog_dist = None
                combat_stuck_track_addr = current_target_npc

            ranged_opening_strict = (
                FLANK_RANGE > 1
                and current_target_npc
                and not bow_ranged_commit_done.get(current_target_npc)
                and not (time.monotonic() < combat_aggressive_until)
            )
            ctrl_misalign_limit = CTRL_MISALIGN_TIMEOUT_RANGED_OPENING if ranged_opening_strict else CTRL_MISALIGN_TIMEOUT

            if FLANK_RANGE <= 1:
                engage_rng = 1
            elif current_target_npc and bow_ranged_commit_done.get(current_target_npc):
                engage_rng = 2
            else:
                engage_rng = int(FLANK_RANGE)

            if ctrl_pressed:
                hit_ctrl = _npc_xy_from_valid(valid_npcs, current_target_npc)
                if hit_ctrl:
                    npc_x, npc_y = hit_ctrl
                live_xy_ctrl = _live_xy()
                if live_xy_ctrl is not None:
                    ply_x, ply_y = live_xy_ctrl
                if ranged_opening_strict and hit_ctrl:
                    if not _has_los(ply_x, ply_y, npc_x, npc_y, los_walkable) and not _combat_is_pinned(
                        ply_x, ply_y, npc_x, npc_y, adjusted_walkable
                    ):
                        opening_los_miss_count += 1
                        if opening_los_miss_count >= 2:
                            _log_debug("[COMBAT] Ranged opening: repeated LOS loss while CTRL held — release")
                            _end_attack()
                            opening_los_miss_count = 0
                            time.sleep(0.015)
                            continue
                    else:
                        opening_los_miss_count = 0
                else:
                    opening_los_miss_count = 0
                live_dir = _live_direction(0)
                dist_wdt = max(abs(ply_x - npc_x), abs(ply_y - npc_y))
                on_wdt = (ply_y == npc_y) or (ply_x == npc_x)
                wdog_rng = engage_rng
                if (
                    _centaur_strategy_on
                    and WEAPON_MODE == WEAPON_MODE_MELEE
                    and target_obj is not None
                    and _npc_unique_id_matches_slot(target_obj.get("unique_id"), CENTAUR_NPC_UID)
                    and on_wdt
                    and dist_wdt == 2
                ):
                    wdog_rng = max(int(engage_rng), 2)
                if not _aligned_for_ctrl_watchdog(ply_x, ply_y, npc_x, npc_y, live_dir, wdog_rng):
                    if (time.time() - ctrl_pressed_since) > ctrl_misalign_limit:
                        _warn_throttled("combat:watchdog", "[watchdog] misaligned while CTRL held -> release", interval_s=1.5)
                        _end_attack()
                        _watchdog_realign(
                            ply_x, ply_y, npc_x, npc_y, live_dir, wdog_rng, valid_npcs
                        )
                        _clear_motion_intent(reset_wander=True)
                        time.sleep(0.01)
                        continue

            if _handle_stale_target(valid_npcs, now, ply_x, ply_y, npc_x, npc_y):
                continue

            hit1 = _npc_xy_from_valid(valid_npcs, current_target_npc)
            if hit1:
                npc_x, npc_y = hit1

            dx = abs(ply_x - npc_x)
            dy = abs(ply_y - npc_y)

            mono = time.monotonic()

            if FLANK_RANGE <= 1:
                ENGAGE_RANGE = 1
            elif current_target_npc and bow_ranged_commit_done.get(current_target_npc):
                ENGAGE_RANGE = 2
            else:
                ENGAGE_RANGE = FLANK_RANGE
            RETREAT_TRIGGER = 0 if ENGAGE_RANGE == 1 else 1

            dist = max(dx, dy)
            if dist <= ENGAGE_RANGE:
                combat_stuck_since_ts = None
                combat_stuck_stage = 0
                last_prog_ply = (int(ply_x), int(ply_y))
                last_prog_dist = dist
            else:
                pp = (int(ply_x), int(ply_y))
                if last_prog_ply is None:
                    last_prog_ply = pp
                    last_prog_dist = dist
                    combat_stuck_since_ts = None
                elif pp != last_prog_ply or dist < last_prog_dist:
                    last_prog_ply = pp
                    last_prog_dist = dist
                    combat_stuck_since_ts = None
                    combat_stuck_stage = 0
                else:
                    if combat_stuck_since_ts is None:
                        combat_stuck_since_ts = mono
                    el = mono - combat_stuck_since_ts
                    if el > float(COMBAT_STUCK_SECONDS) and combat_stuck_stage == 0:
                        _clear_motion_intent()
                        px, py = int(ply_x), int(ply_y)
                        for bt in list(blocked_tiles.keys()):
                            if abs(bt[0] - px) + abs(bt[1] - py) <= 2:
                                blocked_tiles.pop(bt, None)
                        _try_combat_dash_for_approach(ply_x, ply_y, npc_x, npc_y, dist, target_obj, ENGAGE_RANGE)
                        combat_stuck_stage = 1
                        combat_stuck_since_ts = mono
                    elif combat_stuck_stage == 1 and el > float(COMBAT_STUCK_AGGRESSIVE_SECONDS):
                        combat_aggressive_until = mono + 4.0
                        if FLANK_RANGE > 1 and current_target_npc:
                            bow_ranged_commit_done[current_target_npc] = True
                        combat_stuck_stage = 2
                        combat_stuck_since_ts = mono

            if FLANK_RANGE <= 1:
                ENGAGE_RANGE = 1
            elif current_target_npc and bow_ranged_commit_done.get(current_target_npc):
                ENGAGE_RANGE = 2
            else:
                ENGAGE_RANGE = FLANK_RANGE
            RETREAT_TRIGGER = 0 if ENGAGE_RANGE == 1 else 1

            aggressive_nav = mono < combat_aggressive_until

            if (
                current_target_npc
                and _weapon_is_bow_lotus()
                and not bow_ranged_commit_done.get(current_target_npc)
                and dist <= 2
            ):
                bow_ranged_commit_done[current_target_npc] = True

            if (
                current_target_npc
                and _weapon_is_bow_lotus()
                and dist >= 2
            ):
                lotus_d1_volley_tick_count.pop(current_target_npc, None)

            _combat_tick_sleep = (
                0.01 if (dist >= int(COMBAT_DASH_MIN_TILES) or aggressive_nav) else 0.02
            )

            if (
                COMBAT_DASH_ENABLED
                and not ctrl_pressed
                and dist > ENGAGE_RANGE
                and _npc_is_priority_target(target_obj)
                and dist >= int(COMBAT_DASH_MIN_TILES)
            ):
                if _try_combat_dash_for_approach(ply_x, ply_y, npc_x, npc_y, dist, target_obj, ENGAGE_RANGE):
                    time.sleep(_combat_tick_sleep)
                    continue

            if ctrl_pressed and (now - ctrl_pressed_since) >= 0.8:
                target_dir_idx = _desired_facing(ply_x, ply_y, npc_x, npc_y)

                live_dir = _live_direction(0)

                if target_dir_idx is not None and live_dir != target_dir_idx:
                    _log_debug(f"[face] safety re-face: live {live_dir} -> want {target_dir_idx}")

                    _log_debug("[face] releasing ctrl")
                    _end_attack()
                    time.sleep(0.03)  # debounce so release registers

                    if _weapon_is_bow_lotus():
                        if not _face_lotus_tap_in_place(ply_x, ply_y, npc_x, npc_y, max_taps=4):
                            _lotus_mark_post_kite_no_flank()
                            time.sleep(0.02)
                            continue
                    else:
                        desired = target_dir_idx
                        dir_key = ['down', 'left', 'up', 'right'][desired]

                        turned = False
                        for attempt in range(1, 3):
                            _log_debug(f"[face] tap {dir_key} (attempt {attempt}/2)")
                            press_key(dir_key, 1, 0.05)

                            t0 = time.time()
                            while time.time() - t0 < 0.30:
                                new_dir = _live_direction(live_dir)
                                if new_dir == desired:
                                    _log_debug(f"[face] turned OK -> {new_dir}")
                                    turned = True
                                    break
                                time.sleep(0.02)
                            if turned:
                                break

                    live = _live_direction(live_dir)
                    latest_ply = _live_xy()
                    if latest_ply is not None:
                        ply_x, ply_y = latest_ply
                    hit_face = _npc_xy_from_valid(valid_npcs, current_target_npc)
                    if hit_face:
                        npc_x, npc_y = hit_face

                    aligned_after_reface = _aligned_for_ctrl_watchdog(
                        ply_x, ply_y, npc_x, npc_y, live, engage_rng
                    )
                    if aligned_after_reface:
                        if WEAPON_MODE == WEAPON_MODE_UNARMED:
                            _end_attack()
                            time.sleep(0.01)
                            continue
                        _begin_attack(current_target_npc)

                        t0 = time.time()
                        ok = False
                        while time.time() - t0 < 0.16:           # ~100-160ms sanity window
                            d = _live_direction(live)
                            latest_ply = _live_xy()
                            if latest_ply is not None:
                                ply_x, ply_y = latest_ply
                            hit_sanity = _npc_xy_from_valid(valid_npcs, current_target_npc)
                            if hit_sanity:
                                npc_x, npc_y = hit_sanity
                            if _aligned_for_ctrl_watchdog(ply_x, ply_y, npc_x, npc_y, d, engage_rng):
                                ok = True
                                break
                            time.sleep(0.02)

                        if not ok:
                            if FLANK_RANGE > 1:
                                _log_debug("[face] post-hold ranged sanity miss -> release only, keep target")
                                _end_attack()
                                time.sleep(0.01)
                            else:
                                _retarget_after_alignment_fail("[face] post-hold failed (target moved) -> release + retarget")
                            continue
                    else:
                        if FLANK_RANGE > 1:
                            _log_debug("[face] ranged re-face incomplete -> release only, keep target")
                            _end_attack()
                            time.sleep(0.01)
                        else:
                            _retarget_after_alignment_fail("[face] not aligned/adjacent -> NO hold; retarget")
                        continue

            on_line = (ply_y == npc_y) or (ply_x == npc_x)
            los_ok = _has_los(ply_x, ply_y, npc_x, npc_y, los_walkable)
            pinned = _combat_is_pinned(ply_x, ply_y, npc_x, npc_y, adjusted_walkable)

            centaur_suppress_retreat = (
                _centaur_strategy_on
                and WEAPON_MODE == WEAPON_MODE_MELEE
                and target_obj is not None
                and _npc_unique_id_matches_slot(target_obj.get("unique_id"), CENTAUR_NPC_UID)
            )
            if centaur_suppress_retreat:
                ce_burst = (
                    bool(ctrl_pressed)
                    and on_line
                    and 1 <= dist <= int(ENGAGE_RANGE)
                    and los_ok
                    and not pinned
                )
                centaur_fsm.accumulate_estimate(
                    ctrl_on=bool(ctrl_pressed),
                    burst_eligible=ce_burst,
                    now_mono=time.monotonic(),
                )
                if _centaur_attempt_micro_kite(
                    ply_x, ply_y, npc_x, npc_y, adjusted_walkable, valid_npcs
                ):
                    continue

            if (
                _weapon_is_bow_lotus()
                and not centaur_suppress_retreat
                and current_target_npc
                and pinned
                and on_line
                and dist == 1
            ):
                if _lotus_try_sidestep_escape(ply_x, ply_y, npc_x, npc_y, adjusted_walkable):
                    last_combat_time = now
                    _lotus_mark_post_kite_no_flank()
                    time.sleep(0.02)
                    continue

            _gate_xy = _live_xy()
            if _gate_xy is None:
                _gate_xy = (ply_x, ply_y)
            _dtt = _distance_tiles(_gate_xy, target_tile) if target_tile else 0.0
            retreat_enter = RETREAT_TRIGGER
            # Bow Lotus at engage 3: max(retreat_enter, ENGAGE_RANGE-1) == 2 kept RANGE_MODE "retreating"
            # while dist<=2 — second combat tick ran retreat again (2 tiles back). Lotus needs exactly one step.
            if _weapon_is_bow_lotus():
                retreat_hold_until = int(retreat_enter)
            else:
                retreat_hold_until = max(int(retreat_enter), int(ENGAGE_RANGE) - 1)
            _state_rm_pre = RANGE_MODE.get(current_target_npc)
            _would_retreat = on_line and los_ok and (
                (dist <= retreat_enter and not aggressive_nav)
                or (_state_rm_pre == "retreating" and dist <= retreat_hold_until)
            )
            if target_tile and _dtt is not None and _dtt > 0.5:
                if now - _pending_log_ts >= 0.08:
                    _pending_log_ts = now
                    # region agent log
                    _debug_session_log(
                        "combat_motion_inflight",
                        {
                            "dtt": round(float(_dtt), 3),
                            "target_tile": [int(target_tile[0]), int(target_tile[1])],
                            "gate_xy": [int(_gate_xy[0]), int(_gate_xy[1])],
                            "dist_npc": dist,
                            "ENGAGE_RANGE": ENGAGE_RANGE,
                            "would_retreat": _would_retreat,
                            "retreating_state": _state_rm_pre,
                            "dist_gt_engage": dist > ENGAGE_RANGE,
                            "runId": "dbg-extra-step",
                        },
                        "H6",
                    )
                    # endregion

            state = RANGE_MODE.get(current_target_npc)
            if state == "retreating" and dist > retreat_hold_until:
                RANGE_MODE.pop(current_target_npc, None)
                state = None

            if (not centaur_suppress_retreat) and on_line and los_ok and (
                (dist <= retreat_enter and not aggressive_nav)
                or (state == "retreating" and dist <= retreat_hold_until)
            ):
                # Pinned: back tile blocked — do not retreat / drop attack; kill first.
                if pinned:
                    RANGE_MODE.pop(current_target_npc, None)
                else:
                    RANGE_MODE[current_target_npc] = "retreating"
                    # region agent log
                    _debug_session_log(
                        "combat_retreat_step",
                        {
                            "dist": dist,
                            "ENGAGE_RANGE": ENGAGE_RANGE,
                            "sticky": bool(COMBAT_STICKY_TARGET),
                            "flank": int(FLANK_RANGE),
                            "ply": [int(ply_x), int(ply_y)],
                            "npc": [int(npc_x), int(npc_y)],
                            "target_tile_before": [int(target_tile[0]), int(target_tile[1])] if target_tile else None,
                            "runId": "post-fix-phased-open-then-standoff",
                        },
                        "H-kite",
                    )
                    # endregion
                    _step_with_attack_end(
                        _step_retreat_path,
                        (ply_x, ply_y), (npc_x, npc_y), ENGAGE_RANGE, now, extended_walkable, adjusted_walkable,
                    )
                    _lotus_mark_post_kite_no_flank()
                    continue

            if (
                centaur_suppress_retreat
                and RANGE_MODE.get(current_target_npc) != "retreating"
                and on_line
                and dist == 2
                and los_ok
                and WEAPON_MODE == WEAPON_MODE_MELEE
            ):
                fresh_s = _live_xy()
                if fresh_s is not None:
                    ply_x, ply_y = int(fresh_s[0]), int(fresh_s[1])
                hit_s = _npc_xy_from_valid(valid_npcs, current_target_npc)
                if hit_s:
                    npc_x, npc_y = hit_s
                on_s = (ply_y == npc_y) or (ply_x == npc_x)
                dist_s = max(abs(ply_x - npc_x), abs(ply_y - npc_y))
                los_s = _has_los(ply_x, ply_y, npc_x, npc_y, los_walkable)
                if on_s and dist_s == 2 and los_s:
                    want_s = _desired_facing(ply_x, ply_y, npc_x, npc_y)
                    if want_s is not None:
                        _face_in_game_best_effort(want_s)
                        time.sleep(0.04)
                    if want_s is not None and _live_direction(0) == want_s and WEAPON_MODE != WEAPON_MODE_UNARMED:
                        if not ctrl_pressed:
                            _begin_attack(current_target_npc)
                    last_combat_time = now
                time.sleep(0.02)
                continue

            if RANGE_MODE.get(current_target_npc) != "retreating" and on_line and 1 <= dist <= ENGAGE_RANGE and (los_ok or pinned):
                fresh_player_xy = _live_xy()
                if fresh_player_xy is not None:
                    ply_x, ply_y = fresh_player_xy

                hit_atk = _npc_xy_from_valid(valid_npcs, current_target_npc)
                if hit_atk:
                    npc_x, npc_y = hit_atk
                on_atk = (ply_y == npc_y) or (ply_x == npc_x)
                dist_atk = max(abs(ply_x - npc_x), abs(ply_y - npc_y))
                los_atk = _has_los(ply_x, ply_y, npc_x, npc_y, los_walkable)
                pin_atk = _combat_is_pinned(ply_x, ply_y, npc_x, npc_y, adjusted_walkable)
                if not (on_atk and 1 <= dist_atk <= ENGAGE_RANGE and (los_atk or pin_atk)):
                    time.sleep(0.02)
                    continue

                if (
                    _weapon_is_bow_lotus()
                    and dist_atk == 1
                    and on_atk
                    and current_target_npc
                    and not aggressive_nav
                    and not pin_atk
                ):
                    vc = lotus_d1_volley_tick_count.get(current_target_npc, 0) + 1
                    lotus_d1_volley_tick_count[current_target_npc] = vc
                    if vc >= LOTUS_DIST1_VOLLEY_TICKS:
                        lotus_d1_volley_tick_count.pop(current_target_npc, None)
                        RANGE_MODE[current_target_npc] = "retreating"
                        _step_with_attack_end(
                            _step_retreat_path,
                            (ply_x, ply_y), (npc_x, npc_y), ENGAGE_RANGE, now, extended_walkable, adjusted_walkable,
                        )
                        _lotus_mark_post_kite_no_flank()
                        continue

                target_dir_idx = _desired_facing(ply_x, ply_y, npc_x, npc_y)

                if target_dir_idx is not None:
                    pre_atk_tile = (int(ply_x), int(ply_y))
                    lotus_face_ok = True
                    if _weapon_is_bow_lotus():
                        lotus_face_ok = _face_lotus_tap_in_place(ply_x, ply_y, npc_x, npc_y)
                    else:
                        _face_in_game_best_effort(target_dir_idx)
                    time.sleep(0.05)
                    fresh2 = _live_xy()
                    if fresh2 is not None:
                        ply_x, ply_y = fresh2
                    if _weapon_is_bow_lotus() and (
                        not lotus_face_ok
                        or (
                            fresh2 is not None
                            and (int(fresh2[0]), int(fresh2[1])) != pre_atk_tile
                        )
                    ):
                        _lotus_mark_post_kite_no_flank()
                        last_combat_time = now
                        time.sleep(0.02)
                        continue
                    hit2 = _npc_xy_from_valid(valid_npcs, current_target_npc)
                    if hit2:
                        npc_x, npc_y = hit2
                    on2 = (ply_y == npc_y) or (ply_x == npc_x)
                    dist2 = max(abs(ply_x - npc_x), abs(ply_y - npc_y))
                    los2 = _has_los(ply_x, ply_y, npc_x, npc_y, los_walkable)
                    pin2 = _combat_is_pinned(ply_x, ply_y, npc_x, npc_y, adjusted_walkable)
                    want = _desired_facing(ply_x, ply_y, npc_x, npc_y)
                    if want is not None and _live_direction(0) == want and (
                        on2 and 1 <= dist2 <= ENGAGE_RANGE and (los2 or pin2)
                    ):
                        if WEAPON_MODE == WEAPON_MODE_UNARMED:
                            _unarmed_directional_click_burst(ply_x, ply_y, npc_x, npc_y, current_target_npc)
                        elif not ctrl_pressed:
                            _begin_attack(current_target_npc)
                    last_combat_time = now
                time.sleep(0.02)
                continue

            if (
                RANGE_MODE.get(current_target_npc) != "retreating"
                and on_line
                and 1 <= dist <= ENGAGE_RANGE
                and not los_ok
                and not pinned
                and not aggressive_nav
            ):
                _step_with_attack_end(
                    _step_los_blocked_path,
                    (ply_x, ply_y), (npc_x, npc_y), ENGAGE_RANGE, now, los_walkable, extended_walkable, adjusted_walkable,
                    delay=0.02,
                )
                continue

            if (
                _weapon_is_bow_lotus()
                and not centaur_suppress_retreat
                and current_target_npc
                and RANGE_MODE.get(current_target_npc) != "retreating"
                and not aggressive_nav
                and dist <= ENGAGE_RANGE
                and (not on_line)
                and (los_ok or pinned)
            ):
                if _step_lotus_cardinal_align_path(
                    (ply_x, ply_y),
                    (npc_x, npc_y),
                    ENGAGE_RANGE,
                    now,
                    los_walkable,
                    extended_walkable,
                    adjusted_walkable,
                ):
                    time.sleep(_combat_tick_sleep)
                    continue

            if dist > ENGAGE_RANGE:
                _step_with_attack_end(
                    _step_approach_path,
                    (ply_x, ply_y), (npc_x, npc_y), ENGAGE_RANGE, now, los_walkable, extended_walkable, adjusted_walkable,
                )
                time.sleep(_combat_tick_sleep)
                continue

            if (
                _weapon_is_bow_lotus()
                and mono < lotus_no_default_path_until
                and dist <= ENGAGE_RANGE
            ):
                if on_line and (los_ok or pinned) and 1 <= dist <= ENGAGE_RANGE:
                    wface = _desired_facing(ply_x, ply_y, npc_x, npc_y)
                    if wface is not None and _live_direction(0) != wface:
                        if not _face_lotus_tap_in_place(ply_x, ply_y, npc_x, npc_y):
                            _lotus_mark_post_kite_no_flank()
                time.sleep(_combat_tick_sleep)
                continue

            _step_default_path((ply_x, ply_y), (npc_x, npc_y), ENGAGE_RANGE, now, los_walkable, extended_walkable, adjusted_walkable)
            time.sleep(_combat_tick_sleep)
            continue

        _end_attack_wait(0.02)

def main_full_bot():
    global BOT_GUI, _BOOT_SPLASH
    _set_bot_running(False)

    _parse_nsbot_cli_early()
    _register_close_console_on_process_exit_once()
    _install_windows_console_ctrl_handler()
    _apply_windows_trainer_process_tweaks()

    if NSBOT_CLI_AOB_EXPORT:
        try:
            _run_aob_export_cli()
        except Exception as exc:
            print(f"[AOB] Export failed: {exc}")
            sys.exit(1)
        sys.exit(0)

    splash = BootSplash()
    _BOOT_SPLASH = splash
    splash.set_status("Loading… (0%)")
    splash.pulse()

    _print_boot_banner()
    _hide_console_window()

    total_boot_steps = 9
    progress_step = 0

    def _advance(label: str):
        nonlocal progress_step
        progress_step = min(progress_step + 1, total_boot_steps)
        _boot_progress(progress_step, total_boot_steps, label)

    _boot_progress(0, total_boot_steps, "Preparing launch")

    load_settings()
    _advance("Settings loaded")

    if not resurrect_points or len(resurrect_points) != 4:
        record_direction_points(splash=splash)

    try:
        select_target_pid_preboot(splash=splash)
    except GameProcessNotFoundError as exc:
        splash.show_fatal("Target selection failed", str(exc), discord_support=True)
        return
    except Exception as exc:
        splash.show_fatal("Target selection failed", str(exc))
        return
    _advance("Target PID locked")
    patch_adds_with_nops()
    _advance("Memory patched")
    initialize_pymem()
    _advance("Pymem attached")

    resolve_ok = resolve_all_aobs()
    if not resolve_ok:
        miss = ", ".join(_LAST_AOB_MISSING) if _LAST_AOB_MISSING else "unknown"
        splash.show_fatal(
            "Startup failed",
            "Memory pattern (AOB) resolution failed.\n\n"
            f"Missing: {miss}\n\n"
            f"Add patterns to:\n{_nsbot_aob_overrides_path()}\n\n"
            "Copy config/aob_overrides.example.json as a starting point.",
        )
        return
    _advance("Signatures resolved")
    if not initialize_background_input(TARGET_PID):
        splash.show_fatal(
            "Input backend unavailable",
            "Background input could not be initialized.\n\n"
            "There is no legacy fallback; fix permissions or input dependencies and retry.",
        )
        return
    _advance("Input backend ready")
    try:
        start_frida_exp()
        if walkAddress is not None:
            start_frida_session_xy(walkAddress)
        else:
            _log_warn("[XY] Walk hook skipped; locking X/Y from directional hook (ebx+8 / ebx+0xC) if needed.")
        if not start_frida_session_directional(
            directionalAddress, splash=splash, emit_xy_fallback=(walkAddress is None)
        ):
            splash.show_fatal(
                "Direction capture failed",
                "The bot did not see character movement in time (~15s).\n\n"
                "Focus Endless Online and walk once or press arrow keys, then restart the bot.\n"
                "If the client was minimized or covered, bring it to the front first.",
            )
            return
        start_frida_map_id()
        _advance("Frida telemetry online")

        for target, args in (
            (start_frida, (npcAddress,)),
            (start_frida_entity_mov_extras, (npcAddress,)),
            (start_frida_entity_mov_clears, (npcAddress,)),
            (start_frida_other_players, ()),
            (start_frida_speech_monitor, ()),
        ):
            threading.Thread(target=target, args=args, daemon=True).start()

        timeout = time.time() + 10
        while (x_address is None or y_address is None or directional_address is None):
            if time.time() > timeout:
                splash.show_fatal(
                    "Pointer initialization timeout",
                    "Position or direction pointers did not arrive in time.\n\n"
                    "Ensure the game client is responsive and try again.",
                )
                return
            if splash is not None:
                try:
                    xy_ok = x_address is not None and y_address is not None
                    dir_ok = directional_address is not None
                    splash.set_status(
                        "Waiting for game pointers…\n"
                        f"Position (X/Y): {'ready' if xy_ok else 'pending'}   "
                        f"Direction: {'ready' if dir_ok else 'pending'}"
                    )
                    splash.pulse()
                except Exception:
                    pass
            time.sleep(0.1)

        global heal_x_manager
        heal_x_manager = HealXManager()
        heal_x_manager.start()

        runtime_threads = [
            (check_player_data, (x_address, y_address)),
            (start_frida_current_hp, ()),
            (start_frida_current_mana, ()),
            (start_frida_total_kills, ()),
            (combat_thread, ()),
            (key_listener, ()),
        ]
        for target, args in runtime_threads:
            threading.Thread(target=target, args=args, daemon=True).start()
        _advance("Runtime threads online")

        # Keep NS-Loader visible until the real dashboard exists (no early "auto closing" copy).
        try:
            splash.set_status("Opening NSBOT menu…")
            splash.pulse()
        except Exception:
            pass
        BOT_GUI = PlayerDataPopup(player_data_manager)
        try:
            BOT_GUI.root.update_idletasks()
            BOT_GUI.root.update()
        except Exception:
            pass
        try:
            splash.close()
        except Exception:
            pass
        _advance("Dashboard ready")

        def _focus_main_dashboard():
            try:
                BOT_GUI.root.update_idletasks()
                BOT_GUI.root.lift()
                BOT_GUI.root.focus_force()
            except Exception:
                pass

        try:
            BOT_GUI.root.after(80, _focus_main_dashboard)
            BOT_GUI.root.after(350, _focus_main_dashboard)
        except Exception:
            _focus_main_dashboard()

        threading.Thread(target=_game_client_watchdog_loop, daemon=True).start()
        threading.Thread(target=_bot_sanity_watchdog_loop, daemon=True, name="bot-sanity").start()
        BOT_GUI.run()
    finally:
        shutdown_background_input()

def main():
    main_full_bot()
    # After a normal GUI shutdown, hard-exit so no Tk/Frida threads keep the process (and console) alive.
    if sys.platform == "win32":
        raw = (_nsbot_env("NSBOT_KEEP_CONSOLE_ON_EXIT", "", "") or "").strip().lower()
        if raw not in ("1", "true", "yes", "on"):
            _close_attached_console_host_on_exit()
            os._exit(0)


if __name__ == "__main__":
    main()


