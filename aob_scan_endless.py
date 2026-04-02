#!/usr/bin/env python3
"""
Offline AOB helper: scan Endless.exe (PE32) .text for the same patterns NSBOT uses.

  python aob_scan_endless.py "C:\\Path\\To\\Endless.exe"
  python aob_scan_endless.py "Endless Online V50 (Latest)"   # folder: picks main .exe

Outputs JSON with RVAs (relative to the module, same convention as Frida base-relative hooks).
If built-ins return 0 hits, use the "relaxed" NPC probe or paste candidate bytes from Ghidra/x32dbg.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Mirrors defaults in ns-3.01.py (keep in sync when updating the bot).
PATTERNS: Dict[str, str] = {
    "npc": "66 89 90 A0 00 00 00",
    "npc_relaxed": "66 89 ?? A0 00 00 00",
    "walk": "BA 02 00 00 00 89 41 08 8D 85 E8 FD FF FF",
    "walk_legacy_v49": "BA 02 00 00 00 89 41 08 8D 85 F4 FD FF FF",
    "directional": "88 53 56 8B 0D ?? ?? ?? ?? 8B 01 8B 90 ?? ?? 00 00",
    "speech": "89 8B 8C 02 00 00",
    "exp": "8B 55 0C 33 F6 89 53 28 81 FE ?? ?? 00 00",
    "hp": "89 B4 8B F0 01 00 00",
    "mana": "89 B4 8B 88 03 00 00",
    "other_players": "66 89 91 50 01 00 00",
    "map_id": "89 4B 14 8B 85 1C FF FF FF 89 43 1C",
    "kill_counter": "8B D7 E8 ?? ?? ?? ?? FF 43 10 8B C3 8B 10 FF 52 70",
    "npc_add1": "66 01 81 A0 00 00 00",
    "npc_add2": "66 01 82 A2 00 00 00",
}


@dataclass
class PESection:
    name: str
    virtual_address: int
    virtual_size: int
    raw_offset: int
    raw_size: int


def _read_c_string(b: bytes, maxlen: int = 8) -> str:
    return b[:maxlen].split(b"\0", 1)[0].decode("ascii", errors="replace")


def parse_pe32_sections(path: Path) -> Tuple[List[PESection], int, int]:
    """Return (sections, image_base, size_of_image) for a 32-bit PE."""
    data = path.read_bytes()
    if len(data) < 0x40 or data[0:2] != b"MZ":
        raise ValueError("Not a PE file (missing MZ).")
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if e_lfanew + 24 > len(data):
        raise ValueError("Invalid e_lfanew.")
    if data[e_lfanew : e_lfanew + 4] != b"PE\0\0":
        raise ValueError("Not a PE file (missing PE signature).")

    coff = e_lfanew + 4
    num_sections = struct.unpack_from("<H", data, coff + 2)[0]
    opt_size = struct.unpack_from("<H", data, coff + 16)[0]
    magic = struct.unpack_from("<H", data, coff + 20)[0]
    if magic != 0x10B:
        raise ValueError(f"Expected PE32 optional header (magic 0x10B), got 0x{magic:04x}.")

    opt_start = coff + 20
    image_base = struct.unpack_from("<I", data, opt_start + 28)[0]
    size_of_image = struct.unpack_from("<I", data, opt_start + 56)[0]

    sec_start = opt_start + opt_size
    sections: List[PESection] = []
    for i in range(num_sections):
        o = sec_start + i * 40
        if o + 40 > len(data):
            break
        name = _read_c_string(data[o : o + 8])
        vsz, va, rsz, raw = struct.unpack_from("<IIII", data, o + 8)
        sections.append(
            PESection(
                name=name,
                virtual_address=va,
                virtual_size=vsz,
                raw_offset=raw,
                raw_size=rsz,
            )
        )
    return sections, image_base, size_of_image


def file_offset_to_rva(sections: Sequence[PESection], file_off: int) -> Optional[int]:
    for s in sections:
        if s.raw_size and s.raw_offset <= file_off < s.raw_offset + s.raw_size:
            return s.virtual_address + (file_off - s.raw_offset)
    return None


def pattern_to_mask(pat: str) -> Tuple[bytes, List[bool]]:
    parts = pat.upper().split()
    raw: List[int] = []
    mask: List[bool] = []
    for p in parts:
        if p == "??":
            raw.append(0)
            mask.append(False)
        else:
            if len(p) != 2:
                raise ValueError(f"Bad hex token: {p!r}")
            raw.append(int(p, 16))
            mask.append(True)
    return bytes(raw), mask


def scan_region(buf: bytes, pat: str, limit: int = 50) -> List[int]:
    """Return list of offsets within buf where pattern matches (max `limit` hits)."""
    needle, mask = pattern_to_mask(pat)
    n = len(needle)
    hits: List[int] = []
    for i in range(0, len(buf) - n + 1):
        ok = True
        for j in range(n):
            if mask[j] and buf[i + j] != needle[j]:
                ok = False
                break
        if ok:
            hits.append(i)
            if len(hits) >= limit:
                break
    return hits


def find_dot_text(sections: Sequence[PESection]) -> Optional[PESection]:
    for s in sections:
        if s.name.strip("\0") == ".text":
            return s
    return None


def resolve_client_exe(arg: Path) -> Path:
    """Resolve a path to an .exe: use file directly, or pick the best match inside a folder."""
    p = arg.expanduser()
    if p.is_file() and p.suffix.lower() == ".exe":
        return p.resolve()
    if not p.is_dir():
        raise FileNotFoundError(f"Not a file or directory: {arg}")

    direct = list(p.glob("*.exe"))
    deep = list(p.rglob("*.exe")) if not direct else direct
    candidates = direct if direct else deep
    if not candidates:
        raise FileNotFoundError(f"No .exe found under directory: {arg}")

    def rank(pe: Path) -> Tuple[int, int, str]:
        name = pe.name.lower()
        pri = 0
        if name == "endless.exe":
            pri = 4
        elif "endless" in name and "online" not in name:
            pri = 3
        elif "endless" in name:
            pri = 2
        elif name.endswith(".exe"):
            pri = 1
        try:
            sz = pe.stat().st_size
        except OSError:
            sz = 0
        return (-pri, -sz, name)

    chosen = sorted(candidates, key=rank)[0]
    return chosen.resolve()


def build_scan_report(path: Path, *, max_hits: int = 8) -> Dict[str, Any]:
    """Run the full scan and return the report dict (no printing)."""
    sections, image_base, size_of_image = parse_pe32_sections(path)
    text = find_dot_text(sections)
    if text is None or text.raw_size == 0:
        raise ValueError("No non-empty .text section found.")

    raw = path.read_bytes()
    if text.raw_offset + text.raw_size > len(raw):
        raise ValueError(".text raw bounds past EOF.")
    text_buf = raw[text.raw_offset : text.raw_offset + text.raw_size]

    report: Dict[str, Any] = {
        "exe": str(path.resolve()),
        "image_base_hex": hex(image_base),
        "size_of_image_hex": hex(size_of_image),
        "text_rva_hex": hex(text.virtual_address),
        "text_raw_size": text.raw_size,
        "patterns": {},
    }

    scan_cap = max(50, max_hits)

    npc_relaxed_candidates: List[str] = []

    for key, pat in PATTERNS.items():
        rel_hits = scan_region(text_buf, pat, limit=scan_cap)
        rvas = []
        for rh in rel_hits[:max_hits]:
            foff = text.raw_offset + rh
            rva = file_offset_to_rva(sections, foff)
            if rva is not None:
                rvas.append({"file_offset": foff, "rva": rva, "rva_hex": hex(rva)})
            if key == "npc_relaxed" and len(npc_relaxed_candidates) < 48:
                chunk = text_buf[rh : rh + 7]
                npc_relaxed_candidates.append(" ".join(f"{b:02X}" for b in chunk))

        info: Dict[str, Any] = {
            "hit_count_capped": len(rel_hits),
            "sample_rvas": rvas,
        }
        if key == "npc_relaxed":
            info["sample_opcodes_7"] = list(npc_relaxed_candidates)
        report["patterns"][key] = info

    opc = (report["patterns"].get("npc_relaxed") or {}).get("sample_opcodes_7")
    if isinstance(opc, list) and opc:
        report["npc_relaxed_unique_7byte"] = sorted(frozenset(opc))

    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Scan Endless.exe .text for NSBOT AOB patterns.")
    ap.add_argument(
        "exe",
        type=Path,
        help="Path to Endless.exe, or a client folder containing it.",
    )
    ap.add_argument("--max-hits", type=int, default=8, help="Max matches per pattern (default 8).")
    args = ap.parse_args()

    try:
        path = resolve_client_exe(args.exe)
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 1

    try:
        report = build_scan_report(path, max_hits=args.max_hits)
    except ValueError as e:
        print(f"PE error: {e}", file=sys.stderr)
        return 1

    suggested: Dict[str, List[str]] = {}
    for key, pat in PATTERNS.items():
        if key.endswith("_relaxed"):
            continue
        pr = report["patterns"].get(key) or {}
        if pr.get("sample_rvas") and key in (
            "npc",
            "walk",
            "directional",
            "speech",
            "exp",
            "hp",
            "mana",
            "other_players",
            "map_id",
            "kill_counter",
        ):
            suggested.setdefault(key, []).append(pat)
    report["suggested_aob_overrides_fragment"] = {
        "_comment": "If hit_count is 0 for a hook on v0.50, add a new pattern string first in aob_overrides.json.",
        "patterns": suggested,
    }

    print(json.dumps(report, indent=2))

    critical = ("npc", "exp", "hp", "directional", "speech", "other_players")
    bad = [k for k in critical if not report["patterns"].get(k, {}).get("sample_rvas")]
    if bad:
        print(
            f"\n[!] No on-disk match in .text for: {', '.join(bad)} "
            f"(packed code, different codegen, or need relaxed/new pattern). "
            f"Try: python aob_diff_clients.py OLD_CLIENT_DIR NEW_CLIENT_DIR "
            f"— or run the live client with: python ns-3.01.py --aob-export",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
