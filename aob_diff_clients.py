#!/usr/bin/env python3
"""
Compare NSBOT AOB pattern hits between two client folders or EXEs (e.g. v0.49 vs v0.50).

  python aob_diff_clients.py "Endless Online V49 Older - Copy" "Endless Online V50 (Latest)"

Prints a table and JSON hints for config/aob_overrides.json when v0.50 lost strict matches.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

from aob_scan_endless import PATTERNS, build_scan_report, resolve_client_exe


def main() -> int:
    ap = argparse.ArgumentParser(description="Compare AOB scans between two Endless clients.")
    ap.add_argument("older", type=Path, help="Older client dir or .exe (e.g. v0.49).")
    ap.add_argument("newer", type=Path, help="Newer client dir or .exe (e.g. v0.50).")
    ap.add_argument("--max-hits", type=int, default=8)
    args = ap.parse_args()

    try:
        p_old = resolve_client_exe(args.older)
        p_new = resolve_client_exe(args.newer)
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 1

    try:
        r_old = build_scan_report(p_old, max_hits=args.max_hits)
        r_new = build_scan_report(p_new, max_hits=args.max_hits)
    except ValueError as e:
        print(f"Scan error: {e}", file=sys.stderr)
        return 1

    keys = [k for k in PATTERNS if not k.endswith("_relaxed")]

    print(f"Older: {r_old['exe']}")
    print(f"Newer: {r_new['exe']}")
    print(f"{'pattern':<18} {'v49_hits':>10} {'v50_hits':>10}  note")
    print("-" * 60)

    broken: List[str] = []
    for k in keys:
        ho = (r_old["patterns"].get(k) or {}).get("hit_count_capped", 0)
        hn = (r_new["patterns"].get(k) or {}).get("hit_count_capped", 0)
        note = ""
        if ho > 0 and hn == 0:
            note = "BROKEN on newer — need new AOB in aob_overrides.json"
            broken.append(k)
        elif hn == 0:
            note = "no hit on newer"
        elif ho == 0 and hn > 0:
            note = "newer only (unusual)"
        print(f"{k:<18} {ho:>10} {hn:>10}  {note}")

    out: Dict[str, Any] = {
        "older_exe": r_old["exe"],
        "newer_exe": r_new["exe"],
        "broken_on_newer": broken,
        "npc_relaxed_unique_newer": r_new.get("npc_relaxed_unique_7byte", []),
        "npc_relaxed_unique_older": r_old.get("npc_relaxed_unique_7byte", []),
    }

    # Suggest npc opcode lines that appear in newer but not older (heuristic for moved eax->ecx etc.)
    so: Set[str] = set(r_old.get("npc_relaxed_unique_7byte") or [])
    sn: Set[str] = set(r_new.get("npc_relaxed_unique_7byte") or [])
    only_new = sorted(sn - so)
    out["npc_7byte_only_in_newer_sample"] = only_new[:30]

    print("\n--- JSON hint ---")
    print(json.dumps(out, indent=2))

    if broken:
        print(
            "\nAdd patterns under config/aob_overrides.json -> \"patterns\" for: "
            + ", ".join(broken),
            file=sys.stderr,
        )
        if only_new:
            print(
                "Candidate NPC mov [reg+0xA0] opcodes (verify in Ghidra at listed RVA) — first line to try:",
                file=sys.stderr,
            )
            print(f"  {only_new[0]}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
