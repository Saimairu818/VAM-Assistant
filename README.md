# VAM Assistant

> **English** | [繁體中文](README.zh-TW.md) | [简体中文](README.zh-CN.md)

A lightweight, open-source **Virt-A-Mate (VaM)** mod loader and desktop utility that keeps `AddonPackages` minimal using **0-byte NTFS hardlinks**. Mount Scenes, Characters, and Saved Presets with their dependencies on demand—even while VaM is running—launch the game with pre-loaded Session Presets, scan and download dependencies directly from the VaM Hub, and manage everything from your desktop or inside VaM's VR Web Browser.

## Key Features

- **Automatic Mod Classification** — Automatically sorts `.var` packages into **Clothing, Scenes, Characters/Looks, Hair, Morphs, and Other Assets**, with batch re-categorize and lock support so your overrides stay put.
- **0-Byte Mount & Offload Vault System** — Archives heavy `.var` libraries on the same NTFS drive and hardlinks only what you need into `AddonPackages`. Offload individual packages (with live-VaM warnings), offload all at once, or auto-offload when VaM exits.
- **Hot-Swap Scenes & Mount Dependencies While Running** — Mount dependencies and load scenes directly into an already-running VaM session from the desktop app or VaM's built-in VR Web Browser via `VaMVaultBridge.cs`.
- **Scan Existing Presets to Mount Appearances & Dependencies** — Scans your Saved Person Presets/Looks to detect all required appearance packages and dependencies, mounting everything in one click.
- **Launch VaM with Pre-Loaded Session Presets** — Launch VaM using any `.bat` launcher (including custom scripts like VirtualDesktop) with pre-loaded `Custom\PluginPresets\*.vap` Session Presets, automatic `VaMVaultBridge.cs` injection, VaM-style visual plugin settings, and a built-in `Keybindings.cslist` hotkey editor.
- **Scan & Download Dependencies Directly** — Scan single packages, Saved Profiles, or your entire library against the official VaM Hub API and download missing or outdated dependencies directly into `Install_New_Mods` (with live progress, cancel support, and ZIP validation).
- **One-Click Auto-Updater & VR-Ready Bilingual UI** — Standalone Windows app (`VAM-Assistant-v1.3.1.exe`) with in-app self-updating, System Tray integration, full **English / 繁體中文** support, and strict ES2017 compatibility for VaM's embedded VR Chromium browser.
- **Scene → Character Preset Export (with Offline ParentLink CUA)** — Extract `.vap` appearance presets and VaM-compatible `Preset_<Name>.jpg` thumbnails straight from `.var` scenes offline (with `SELF:/` rewriting, multi-Person picker, and look-only mode). Automatically computes Blazedust CUAManager `cuabLinkTo` offsets for `ParentLink` CUAs, writes zero-conflict `options_VAMA_<Name>.json` auto-triggers and 0-delta trigger morphs (with optional `VaMVaultBridge.cs` live capture fallback), and chains CUA dependencies into Saved Profiles.
- **Universal Safe Delete to Recycle Bin** — Safely delete single `.var` cards, batch-delete by multi-select or creator, delete Saved Profiles (with optional linked CUA preset/trigger/morph cleanup), and delete pending Inbox files. Always moves files to the Windows Recycle Bin (`SHFileOperationW`) with NTFS hardlink safety guards and reverse-dependency warnings.

## Roadmap (WIP)

- **(WIP) Illusion-Style Character Cards** — Create shareable Illusion-style character cards (images with embedded preset data) for effortless character preset import and export.

<details>
<summary><strong>More Details & Power-User Tools</strong></summary>

- **Collapsible Left Sidebar & Themed Close Dialog**: Brand header & version pill at the top, centered collapsible status bar (`Active`, `Vaulted`, `Mounted`, `Bridge`), floating `<` / `>` edge toggle, bottom `中 | EN` segmented toggle, red Exit button, and a Dark/Light themed close-window dialog (**Quit & Stop Server**, **Keep in Tray**, or **Cancel**).
- **Smart Launch Redirect**: Clicking **▶ Play** on a scene or character card while VaM is not running automatically redirects straight to the full-page **🎮 Launch VaM** view.
- **Install New Mods Inbox**: Native multi-file `.var` mover, automatic sorting into Active/Vault, Recycle Bin versioning, and Unicode/CJK `.var` support.
- **Saved Profiles, Favorites & Lightbox**: One-click **⚡ Mount All Profile Deps & Rescan**, **❤️ Favorites**, full-size **Image Inspector Lightbox** (1:1 zoom, gallery nav, `Esc`/`←`/`→`), and collapsible **ℹ️ Dependency Inspector**.
- **2-Step Onboarding & 13-Step Spotlight Tour**: Native folder picker with auto-detection, gated 2-step setup, and replayable interactive guide.
- **Maintenance & Split Settings**: Old duplicate `.var` cleaner, corrupt/0-byte scanner, Category Active/Vault manager, relocatable Vault/Inbox folders, Dark/Light/System themes, 4 UI scales, and 4 view modes (List / Small / Medium / Large).
- **Automatic Local Port Fallback**: Automatically binds to the first available local port (`8765` → `8766–8785` → `18765–18785` → ephemeral OS port) and syncs VaM's `browse_sites.json` bookmark.

</details>

## Safety & Privacy Guarantees

- **NTFS Hardlink Safety Guard**: Never unlinks an active `.var` unless `st_nlink >= 2` and `os.path.samefile` confirms it points to the Vault copy.
- **Recycle Bin Only**: Superseded, old, and corrupt `.var` files are sent to the Windows Recycle Bin (`SHFileOperationW`)—never permanently deleted.
- **Local-Only & No Telemetry**: Runs strictly on `127.0.0.1` with zero telemetry. Outbound network requests are limited to the optional VaM Hub API (dependency lookups/downloads) and GitHub Releases API (update checks and verified `.exe` self-updates).

## Quick Start (End Users)

1. Download **`VAM-Assistant-v1.3.1.exe`** from the GitHub **Releases** page and run it (placing it inside your VaM folder enables auto-detection).
2. Select your VaM folder (containing `VaM.exe`) and click **💾 Save & Verify**.
3. Complete the 2-step Onboarding Card:
   - **Step 1**: Click **🔌 Integrate with VaM** to install the session plugin and browser bookmark.
   - **Step 2**: Confirm your Vault/Inbox folders and auto-offload preference, then choose **📦 Vault All Assets** or **🎬 Vault Scenes Only**.
4. **Enable `VaMVaultBridge.cs` in VaM** (choose either option):
   - **Option A (Recommended)**: Click **🎮 Launch VaM** in VAM Assistant, pick your `.bat` launcher, keep **Auto-load VaMVaultBridge.cs on launch** checked, and click **▶ Launch VaM**.
   - **Option B (Manual)**: Inside VaM, open **Main Menu → Session Plugins → Add Plugin → Select File → `Custom/Scripts/VaMVaultBridge/VaMVaultBridge.cs` → Save As Default** (and make sure **User Preferences → Security → Enable Plugins** is enabled).
5. Optional (VR): Open VaM's built-in **Web Browser** and click the **VAM Assistant** bookmark (auto-synced to the active local port).

## Folder Layout Created in VaM

- `AddonPackages\` — Active core packages plus currently mounted NTFS hardlinks.
- `AddonPackages_Vault\` — Archived `.var` library (customizable via Settings, must stay on the same NTFS drive).
- `Install_New_Mods\` — Drop-in / picker inbox for installing new `.var` mods (customizable via Settings).
- `VaMVaultManager\` — Local runtime data (`vault.db`, caches, dependency reports, preset/keybindings backups).
- `config.local.json` — Machine-local configuration (kept separate from the shareable `config.json` defaults).

## Requirements

- **Windows 10 / 11**
- **NTFS drive** for VaM (the Vault directory must reside on the same NTFS drive as `VaM.exe` for hardlinks to work)
- **Python 3.10+** *(only required when running or building from source)*

## Run from Source

**Zero-dependency web server mode** (opens in your browser):

```powershell
python src\server.py
```

**Desktop app mode** (frameless window + System Tray icon):

```powershell
python -m pip install -r requirements-build.txt
python src\desktop_app.py
```

## Build & Test

**Compile standalone `.exe` from source** (outputs `dist\VAM-Assistant-v1.3.1.exe`; override with `-Version`):

```powershell
python -m pip install -r requirements-build.txt
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

**Build release package**:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1
```

**Run smoke tests** (35 automated checks for ES2017 compatibility, 372/372 EN/Traditional Chinese I18N parity, port fallback, version comparison, Hub download guards, real PowerShell self-updater swap & self-delete test, `unmount_package` hardlink guard, `POST /api/play` redirect test, icon routes, and API endpoints):

```powershell
python tests\test_smoke.py
```

## Project Structure

- `src/vault_manager.py` — NTFS hardlink Vault engine, SQLite WAL indexer, inbox installer, dependency scanner & Hub downloader, self-updater, launcher/preset/keybindings editor, structural classifier, and maintenance tools.
- `src/server.py` — Zero-dependency `ThreadingHTTPServer`, automatic port fallback, `VaM.exe` exit watcher, themed close-window confirmation dialog, and native folder/file pickers.
- `src/desktop_app.py` — Standalone desktop launcher (single-instance check, Edge/Chrome `--app=` window, `pystray` tray icon).
- `src/web/index.html` — Single-file, ES2017-compatible bilingual Web UI.
- `plugin/VaMVaultBridge.cs` — Sandbox-safe VaM `MVRScript` session plugin.
- `scripts/` — `Start_VAM_Assistant.bat`, `deploy_plugin.ps1`, `build_exe.ps1`, `build_release.ps1`.
- `tests/test_smoke.py` — Automated compatibility, safety guard, self-updater, and API endpoint smoke test suite.
- `config.json` — Shareable default configuration template.
- `GEMINI.md` & `.agents/` — Development rules and AI coding runbook for contributors using Google Antigravity or similar tools.

## License

Created by **Saimairu** with **Google Antigravity** · [MIT](LICENSE)
