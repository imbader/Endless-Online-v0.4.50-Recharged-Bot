"""
Endless Online — NordVPN split-tunnel helper: mirror installs per slot and launch with a unique image path.

Each slot is a full copy of the canonical game folder under instances_parent/<folder_name>/.
NordVPN (and similar) keys split rules to the on-disk path of the process executable; identical
paths group all instances under one rule.

Usage:
  py -3.11 eo_split_launcher.py init --config eo_split_config.json
  py -3.11 eo_split_launcher.py sync --config eo_split_config.json
  py -3.11 eo_split_launcher.py paths --config eo_split_config.json
  py -3.11 eo_split_launcher.py launch --slot 1 --config eo_split_config.json

See nordvpn_split_tunnel_setup.txt for NordVPN UI steps, Task Manager checks, and fallbacks.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

CONFIG_ENV = "EO_SPLIT_CONFIG"


@dataclass(frozen=True)
class Slot:
    id: int
    folder_name: str


@dataclass(frozen=True)
class SplitConfig:
    canonical_game_root: Path
    instances_parent: Path
    exe_relative: Path
    slots: List[Slot]
    sync_exclude_dirs: List[str]
    sync_extra_robocopy_args: List[str]


def _script_dir() -> Path:
    return Path(__file__).resolve().parent


def _load_config_file(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("Config root must be a JSON object.")
    return data


def _resolve_path(base: Path, value: str) -> Path:
    p = Path(value)
    if not p.is_absolute():
        p = (base / p).resolve()
    return p


def load_split_config(config_path: Path) -> SplitConfig:
    raw = _load_config_file(config_path)
    base = _script_dir()

    cgr = raw.get("canonical_game_root")
    if not isinstance(cgr, str) or not cgr.strip():
        raise ValueError("canonical_game_root is required.")
    canonical = _resolve_path(base, cgr.strip())

    ip = raw.get("instances_parent")
    if not isinstance(ip, str) or not ip.strip():
        raise ValueError("instances_parent is required.")
    instances_parent = _resolve_path(base, ip.strip())

    exe_rel = raw.get("exe_relative")
    if not isinstance(exe_rel, str) or not exe_rel.strip():
        exe_rel = "Endless Online.exe"
    exe_relative = Path(exe_rel.strip())

    slots_raw = raw.get("slots")
    if not isinstance(slots_raw, list) or not slots_raw:
        raise ValueError("slots must be a non-empty array.")
    slots: List[Slot] = []
    for i, item in enumerate(slots_raw):
        if not isinstance(item, dict):
            raise ValueError(f"slots[{i}] must be an object.")
        sid = item.get("id")
        fn = item.get("folder_name")
        if not isinstance(sid, int):
            raise ValueError(f"slots[{i}].id must be an integer.")
        if not isinstance(fn, str) or not fn.strip():
            raise ValueError(f"slots[{i}].folder_name must be a non-empty string.")
        slots.append(Slot(id=sid, folder_name=fn.strip()))

    excl = raw.get("sync_exclude_dirs")
    if excl is None:
        sync_exclude: List[str] = [".git", ".venv", "__pycache__"]
    elif isinstance(excl, list):
        sync_exclude = [str(x) for x in excl]
    else:
        raise ValueError("sync_exclude_dirs must be an array of strings.")

    extra = raw.get("sync_extra_robocopy_args")
    if extra is None:
        robocopy_extra: List[str] = []
    elif isinstance(extra, list):
        robocopy_extra = [str(x) for x in extra]
    else:
        raise ValueError("sync_extra_robocopy_args must be an array of strings.")

    return SplitConfig(
        canonical_game_root=canonical,
        instances_parent=instances_parent,
        exe_relative=exe_relative,
        slots=slots,
        sync_exclude_dirs=sync_exclude,
        sync_extra_robocopy_args=robocopy_extra,
    )


def slot_root(cfg: SplitConfig, slot: Slot) -> Path:
    return (cfg.instances_parent / slot.folder_name).resolve()


def slot_exe(cfg: SplitConfig, slot: Slot) -> Path:
    return (slot_root(cfg, slot) / cfg.exe_relative).resolve()


def cmd_init(cfg: SplitConfig) -> None:
    if not cfg.canonical_game_root.is_dir():
        raise SystemExit(
            f"Canonical game root does not exist or is not a directory:\n{cfg.canonical_game_root}"
        )
    cfg.instances_parent.mkdir(parents=True, exist_ok=True)
    for slot in cfg.slots:
        slot_root(cfg, slot).mkdir(parents=True, exist_ok=True)
    print(f"Created instance folders under:\n{cfg.instances_parent}")
    print("Run: sync (then add each printed .exe path in NordVPN split tunneling).")


def _robocopy_sync(src: Path, dst: Path, exclude_dirs: Sequence[str], extra_args: Sequence[str]) -> int:
    if sys.platform != "win32":
        raise SystemExit("robocopy sync requires Windows. On other OSes, copy the folder manually.")
    src_s = str(src) + "\\"
    dst_s = str(dst) + "\\"
    xd: List[str] = []
    for name in exclude_dirs:
        if name.strip():
            xd.extend(["/XD", name.strip()])
    cmd = [
        "robocopy",
        src_s,
        dst_s,
        "/E",
        "/XO",
        "/FFT",
        "/R:2",
        "/W:2",
        "/NFL",
        "/NDL",
        "/NJH",
        "/NJS",
        *xd,
        *list(extra_args),
    ]
    proc = subprocess.run(cmd, check=False)
    # robocopy exit codes: 0-7 success per MS docs
    code = proc.returncode
    if code >= 8:
        print(f"robocopy failed with exit code {code}", file=sys.stderr)
        return code
    return 0


def cmd_sync(cfg: SplitConfig) -> None:
    if not cfg.canonical_game_root.is_dir():
        raise SystemExit(f"Missing canonical directory:\n{cfg.canonical_game_root}")
    cfg.instances_parent.mkdir(parents=True, exist_ok=True)
    for slot in cfg.slots:
        root = slot_root(cfg, slot)
        root.mkdir(parents=True, exist_ok=True)
        print(f"Syncing -> {root}")
        rc = _robocopy_sync(
            cfg.canonical_game_root,
            root,
            cfg.sync_exclude_dirs,
            cfg.sync_extra_robocopy_args,
        )
        if rc != 0:
            raise SystemExit(rc)
    print("Sync finished. Re-run after game updates to refresh copies.")


def _popen_kwargs_windows_detached() -> Dict[str, Any]:
    if sys.platform != "win32":
        return {}
    DETACHED_PROCESS = 0x00000008
    return {"creationflags": DETACHED_PROCESS}


def cmd_launch(cfg: SplitConfig, slot_id: int, extra_args: List[str]) -> None:
    slot = next((s for s in cfg.slots if s.id == slot_id), None)
    if slot is None:
        known = ", ".join(str(s.id) for s in cfg.slots)
        raise SystemExit(f"Unknown slot id {slot_id}. Configured ids: {known}")

    exe = slot_exe(cfg, slot)
    if not exe.is_file():
        raise SystemExit(
            f"Executable not found:\n{exe}\nRun sync after init, and verify exe_relative / paths."
        )

    root = slot_root(cfg, slot)
    kw: Dict[str, Any] = {
        "cwd": str(root),
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    kw.update(_popen_kwargs_windows_detached())
    cmd_line = [str(exe), *extra_args]
    try:
        subprocess.Popen(cmd_line, **kw)
    except OSError as e:
        raise SystemExit(f"Failed to start process: {e}") from e
    print(f"Started slot {slot_id}: {exe}")


def cmd_paths(cfg: SplitConfig) -> None:
    print("Add each path in NordVPN (Split tunneling -> browse / add application).\n")
    for slot in cfg.slots:
        exe = slot_exe(cfg, slot)
        print(f"Slot {slot.id} ({slot.folder_name}):\n  {exe}\n")


def cmd_list_slots(cfg: SplitConfig) -> None:
    for slot in cfg.slots:
        root = slot_root(cfg, slot)
        exe = slot_exe(cfg, slot)
        ok = exe.is_file()
        status = "ready" if ok else "missing exe (run sync)"
        print(f"  {slot.id}: {root} — {status}")


def _default_config_path() -> Path:
    env = os.environ.get(CONFIG_ENV)
    if env:
        return Path(env).expanduser().resolve()
    cand = _script_dir() / "eo_split_config.json"
    return cand


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="EO split-tunnel instance sync and launch.")
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help=f"JSON config (default: {_default_config_path()} or {CONFIG_ENV} env).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Create instance folders under instances_parent.")
    sub.add_parser("sync", help="Copy newer/missing canonical files into each slot (robocopy /E /XO /XN).")
    sub.add_parser("paths", help="Print each slot .exe path for NordVPN.")
    sub.add_parser("list", help="List slots and whether the exe exists.")

    p_launch = sub.add_parser("launch", help="Start game for one slot.")
    p_launch.add_argument("--slot", type=int, required=True)
    p_launch.add_argument(
        "game_args",
        nargs="*",
        help="Extra arguments passed to the game executable.",
    )

    args = parser.parse_args(argv)
    cfg_path = args.config if args.config is not None else _default_config_path()
    if not cfg_path.is_file():
        raise SystemExit(
            f"Config not found: {cfg_path}\n"
            f"Copy eo_split_config.example.json to eo_split_config.json and edit paths, "
            f"or pass --config."
        )
    cfg = load_split_config(cfg_path.resolve())

    if args.command == "init":
        cmd_init(cfg)
    elif args.command == "sync":
        cmd_sync(cfg)
    elif args.command == "paths":
        cmd_paths(cfg)
    elif args.command == "list":
        cmd_list_slots(cfg)
    elif args.command == "launch":
        cmd_launch(cfg, args.slot, list(args.game_args))
    else:
        parser.error("Unknown command")


if __name__ == "__main__":
    main()
