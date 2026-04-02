# NSBOT 4.1

NSBOT is a trainer-style automation tool for **Endless Online Recharged**. It uses **Frida** and **Pymem** to resolve runtime **AOB (array-of-bytes)** patterns instead of fixed pointers, and ships with a full **Tkinter** control panel, pathfinding, and background input.

**Target client:** Endless Online **0.50** (March 2026 build) as wired in `ns-3.01.py`. Other builds may require AOB updates.

---

## Disclaimer

This software is provided **as-is** for educational and research purposes. Third-party tools that read memory or automate input typically violate the game’s Terms of Service. Use may result in **account sanctions**. The authors and contributors are **not** responsible for bans, data loss, or damage arising from use. **Use at your own risk.**

---

## Features (summary)

- **AOB-driven memory:** Player position, HP/MP, map ID, NPCs, chat, and related fields resolved via scan lists with optional `config/aob_overrides.json` tuning.
- **Full dashboard:** NSBOT 4.1 UI for botting, harvesting, healing, NPC filters, map tools, and settings.
- **Background input:** Sends input to the game window via low-level paths (see `input_spoofer.js` and related integration).
- **Pathfinding:** A* and Bresenham-based navigation using walkable tile sets under `walkable_maps/`.
- **Multi-client:** Attach to the correct `Endless.exe` when several clients are open (PID selection flow).
- **Launcher:** Optional `eo_launcher.py` / `Launch_EO.bat` to start the game and optionally NSBOT.

---

## Requirements

| Item | Notes |
|------|--------|
| **OS** | **Windows 10/11 (64-bit)** is the supported platform. |
| **Python** | **3.10 or 3.11** recommended. |
| **Game** | Endless Online Recharged client running; elevated access as noted below. |
| **Privileges** | Run **as Administrator** when required for memory attach and input (see in-game/antivirus policies). |
| **Frida** | **16.1.x** (`requirements.txt` pins `16.1.4`). Do not upgrade to Frida 17 without porting. |

---

## Installation

1. Clone or extract this repository.
2. Create a virtual environment (recommended):

   ```bat
   py -3.11 -m venv .venv
   .venv\Scripts\activate
   ```

3. Install dependencies:

   ```bat
   py -3.11 -m pip install --upgrade pip
   py -3.11 -m pip install -r requirements.txt
   ```

4. Optional splash assets (recommended):
   - `config/eo_ns.png` — window / tray-style icon (PNG).
   - `config/header.jpg` — NS-Loader banner (JPEG; requires Pillow).

---

## Quick start

1. Start **Endless Online** and log in.
2. From the repo root:

   ```bat
   py -3.11 ns-3.01.py
   ```

   **Windows (double-click):** run **`Start-NSBOT.bat`** — sets a Discord-style console banner, runs a **first-time-only** `pip install -r requirements.txt` (missing packages only, no forced upgrades), then starts **`ns-3.01.py`**. To re-check deps after editing `requirements.txt`, delete **`config/.nsbot_deps_ok`**.

   Or use **`Launch_EO.bat`** / **`eo_launcher.py`** per your workflow.

3. On first run, NSBOT creates **`config/nsbot_config.json`** (legacy: `cerabot_config.json` may be read once for migration).  
4. If AOBs fail after a game patch, copy `config/aob_overrides.example.json` to `config/aob_overrides.json` and adjust patterns (or use `aob_scan_endless.py` / `aob_diff_clients.py` in a reverse-engineering workflow).

CLI helpers:

```bat
py -3.11 aob_scan_endless.py --help
py -3.11 aob_diff_clients.py --help
```

---

## Configuration and data (what to share)

| Path | Purpose |
|------|--------|
| `config/nsbot_config.json` | **User settings** (local; do not commit secrets or copyrighted data). |
| `config/aob_overrides.json` | Optional pattern overrides (create from `aob_overrides.example.json`). |
| `walkable_maps/*.json` | Walkable / warp tile data used by the map tab and pathfinding. |
| `launcher_config.example.json` | Example launcher paths; copy to your own `launcher_config.json` if used. |

**Do not redistribute** personal profiles, hotkey exports, or logs you do not own.

---

## Repository layout (core)

```
ns-3.01.py              Main trainer / GUI
eo_launcher.py          Optional game + NSBOT launcher
aob_scan_endless.py     Offline / helper AOB scan utility
aob_diff_clients.py     Compare patterns across client builds
input_spoofer.js        Frida input helper (loaded by the trainer as wired in code)
Launch_EO.bat           Example Windows launcher
Start-NSBOT.bat         Double-click: banner + one-time pip check + ns-3.01.py
config/                 README, AOB example, user JSON (generated locally)
walkable_maps/          Tile / walk data and README
requirements.txt        Python dependencies
readme.md               This file
tools/                  Release helper scripts (e.g. public folder copy)
```

---

## Environment variables (optional)

NSBOT reads **`NSBOT_*`** variables first, with legacy **`CERABOT_*`** aliases where noted in code. Examples include `NSBOT_SHOW_CONSOLE`, `NSBOT_TARGET_PID`, `NSBOT_WIN_PRIORITY`, and **`NSBOT_KEEP_CONSOLE_ON_EXIT`** (set to `1` to leave the hosting cmd window open when the app exits).

After a **normal** GUI exit, the trainer requests the attached console window to close and then terminates the process so the terminal does not sit open. If you still see a blank cmd when launching from **VS Code** or **Windows Terminal**, start via **`eo_launcher.py`** (default: no extra trainer console) or run with **`pythonw.exe`** / set `trainer_new_console` to `false` in `launcher_config.json`.

---

## Building a clean “public” folder

For releases, ship **source and examples** only:

- Include: Python sources, `input_spoofer.js`, examples (`*.example.*`), `walkable_maps/`, `config/README.md`, `config/aob_overrides.example.json`.
- Exclude: `config/nsbot_config.json`, `config/cerabot_config.json`, `config/logs/`, character or build preset JSON (e.g. `Tank.json`, `Miner.json`), `walkable_recents.json`, `whats_new_ack.json`, debug `*.log`, and local backups.

**Automated copy (Windows):** you must run the script **from the repository folder** (where `ns-3.01.py` is), not from `C:\Windows\System32`.

- Easiest: double-click **`Copy-Public-Release.bat`** in the repo root.
- Or in PowerShell:

  ```powershell
  cd "D:\path\to\your\NSBOT-repo"
  powershell -ExecutionPolicy Bypass -File ".\tools\copy_public_release.ps1"
  ```

- Or use the **full path** to the `.ps1` file from any directory.

Default destination is `Desktop\Public Release\ns-4.1-OfficialRelease` if you omit `-Destination`.

---

## Credits

Original project lineage and upstream contributions are credited in the in-app **Credits** dialog (see **`ns-3.01.py`**). NSBOT 4.1 branding reflects this maintained fork.

---

## License

No license file is bundled in this snapshot; confirm terms with the repository owner before redistributing or modifying for public downstream projects.
