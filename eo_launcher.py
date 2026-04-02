"""
NSBOT / Endless Online launcher — small GUI to start the game and optionally ns-3.01.py.

Why not a DLL: a DLL cannot sensibly own a startup GUI and spawn processes by itself; it must
load into another app. This script is the right shape for "pick trainer yes/no → launch EO → run bot".

Copy launcher_config.example.json to launcher_config.json and set game_exe to your client.
Paths in the config file may be absolute or relative to this script's directory.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import tkinter as tk
    from tkinter import messagebox
except ImportError:
    print("tkinter is required for the launcher GUI.", file=sys.stderr)
    sys.exit(1)

CONFIG_NAME = "launcher_config.json"
DEFAULT_TRAINER = "ns-3.01.py"
DEFAULT_PYTHON = "py"
DEFAULT_PY_ARGS: List[str] = ["-3.11"]


def _script_dir() -> Path:
    return Path(__file__).resolve().parent


def _load_config() -> Dict[str, Any]:
    path = _script_dir() / CONFIG_NAME
    if not path.is_file():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _resolve_path(base: Path, value: str) -> Path:
    p = Path(value)
    if not p.is_absolute():
        p = (base / p).resolve()
    return p


def _find_game_exe(cfg: Dict[str, Any]) -> Optional[Path]:
    base = _script_dir()
    raw = cfg.get("game_exe")
    if isinstance(raw, str) and raw.strip():
        cand = _resolve_path(base, raw.strip())
        if cand.is_file():
            return cand

    for name in (
        "Endless.exe",
        "EO.exe",
        "Endless Online.exe",
        "EndlessOnline.exe",
    ):
        cand = base / name
        if cand.is_file():
            return cand.resolve()
    return None


def _popen_kwargs_windows(*, new_console: bool, detached: bool) -> Dict[str, Any]:
    if sys.platform != "win32":
        return {}
    CREATE_NEW_CONSOLE = 0x00000010
    DETACHED_PROCESS = 0x00000008
    flags = 0
    if new_console:
        flags |= CREATE_NEW_CONSOLE
    if detached:
        flags |= DETACHED_PROCESS
    return {"creationflags": flags}


def _launch_game(exe: Path) -> subprocess.Popen:
    kw: Dict[str, Any] = {
        "cwd": str(exe.parent),
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    kw.update(_popen_kwargs_windows(new_console=False, detached=True))
    return subprocess.Popen([str(exe)], **kw)


def _launch_trainer(script: Path, cfg: Dict[str, Any]) -> subprocess.Popen:
    python_cmd = cfg.get("python_cmd") or DEFAULT_PYTHON
    py_args = cfg.get("python_args")
    if not isinstance(py_args, list):
        py_args = list(DEFAULT_PY_ARGS)
    else:
        py_args = [str(x) for x in py_args]

    extra = cfg.get("trainer_extra_args")
    if not isinstance(extra, list):
        extra = []
    else:
        extra = [str(x) for x in extra]

    # Default: no dedicated cmd window (GUI-only). Set trainer_new_console true for live stdout/stderr.
    new_console = bool(cfg.get("trainer_new_console", False))
    cmd = [str(python_cmd), *py_args, str(script), *extra]
    kw: Dict[str, Any] = {"cwd": str(script.parent)}
    env = os.environ.copy()
    trainer_env = cfg.get("trainer_env")
    if isinstance(trainer_env, dict):
        for ek, ev in trainer_env.items():
            env[str(ek)] = str(ev) if ev is not None else ""
    kw["env"] = env
    if new_console and sys.platform == "win32":
        # Own console window so NSBOT logs are visible (like your .bat).
        kw.update(_popen_kwargs_windows(new_console=True, detached=False))
        return subprocess.Popen(cmd, **kw)
    kw["stdin"] = subprocess.DEVNULL
    kw["stdout"] = subprocess.DEVNULL
    kw["stderr"] = subprocess.DEVNULL
    kw.update(_popen_kwargs_windows(new_console=False, detached=True))
    return subprocess.Popen(cmd, **kw)


def main() -> None:
    cfg = _load_config()
    base = _script_dir()

    game = _find_game_exe(cfg)
    if game is None:
        messagebox.showerror(
            "NSBOT Launcher",
            f"Could not find the game executable.\n\n"
            f"Place Endless.exe next to this launcher, or create\n"
            f"{CONFIG_NAME}\n"
            f"(see launcher_config.example.json) with \"game_exe\" set.",
        )
        sys.exit(1)

    trainer_name = cfg.get("trainer_script") or DEFAULT_TRAINER
    trainer = _resolve_path(base, str(trainer_name))
    if not trainer.is_file():
        messagebox.showerror(
            "NSBOT Launcher",
            f"Trainer script not found:\n{trainer}",
        )
        sys.exit(1)

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    root.update()

    choice = messagebox.askyesnocancel(
        "NSBOT Launcher",
        "Start Endless Online now.\n\n"
        "Yes — Launch game and auto-run NSBOT (ns-3.01.py)\n"
        "No — Launch game only\n"
        "Cancel — Exit without launching",
    )
    root.destroy()

    if choice is None:
        return

    try:
        _launch_game(game)
    except OSError as e:
        messagebox.showerror("NSBOT Launcher", f"Failed to start game:\n{e}")
        sys.exit(1)

    if choice is True:
        try:
            _launch_trainer(trainer, cfg)
        except OSError as e:
            messagebox.showerror(
                "NSBOT Launcher",
                f"Game started, but trainer failed:\n{e}\n\n"
                f"Command was: py -3.11 … {trainer.name}",
            )
            sys.exit(1)


if __name__ == "__main__":
    main()
