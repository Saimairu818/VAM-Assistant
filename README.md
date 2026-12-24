# VAM Assistant

> **English** | [繁體中文](README.zh-TW.md)

A lightweight, open-source **Virt-A-Mate (VaM)** desktop & web utility that keeps `AddonPackages` ultra-light using **0-byte NTFS hardlinks**. Mount Scenes, Characters, and Saved Profiles with their dependencies on demand, launch VaM with your Session Plugin Presets and `VaMVaultBridge.cs` auto-loaded, scan and download missing dependencies from the official VaM Hub API, and control everything from a standalone desktop app or directly inside VaM's VR Web Browser.

## Key Features

### Desktop App & Modern Collapsible Sidebar
- **Standalone Windows App (`VAM-Assistant-v1.2.3.exe`)**: Opens in a dedicated frameless Edge/Chrome `--app=` window with a single-instance guard and a Windows System Tray menu (**Open VAM Assistant**, **Open Install_New_Mods Folder**, **Offload All Mounted**, **Quit VAM Assistant**).
- **Collapsible Left Sidebar**: Fixed left menu with brand header & version pill at the top, 8 ordered quick-action items, a **centered collapsible status bar** (`Active`, `Vaulted`, `Mounted`, `Bridge`), a **floating `<` / `>` edge toggle** outside the divider, a bottom **`中 | EN` segmented toggle**, and a **red Exit button** (dark red on hover).
- **Themed Close-Window Dialog**: Closing the window opens a Dark/Light themed dialog matching the app (with app icon and Windows 11 dark titlebar) letting you choose **Quit & Stop Server**, **Keep in Tray**, or **Cancel** (re-opens window)—with an optional **Remember my choice** checkbox configurable in Settings.
- **One-Click In-App Auto-Updater & Changelog**: Automatically checks GitHub Releases on launch (plus manual check in **⚙️ Settings → ⚙️ Features**). Downloads the latest `.exe` with live progress, verifies the official GitHub URL, file size, and `MZ` PE header, safely swaps the executable with rollback protection, restarts automatically, and displays the **What's New** changelog popup.

### Launch VaM & Session Plugin Preset Editor
- **Dedicated Full-Page `🎮 Launch VaM` View**: Anchored permanently as a large hero button at the top-right. Clicking **▶ Play** on a scene or character card while VaM is not running automatically redirects straight to the Launch VaM page.
- **Dynamic Launcher & Preset Scanning**: Discovers root `.bat` launchers (including custom scripts like VirtualDesktop) and `Custom\PluginPresets\*.vap`, writes VaM's startup preset (`Plugins_UserDefaults.vap`) with automatic backups, and optionally auto-injects `VaMVaultBridge.cs` on launch.
- **VaM-Style Visual Plugin Settings Editor**: Edits Session Preset plugin parameters with toggles, sliders (including fine/coarse nudge buttons & Reset), HSV color pickers, and dropdowns backed by static `.cs` / `.cslist` schema scanning.
- **Built-In `Keybindings.cslist` Editor**: Interactively view, bind, and save AcidBubbles Keybindings (`Saves\PluginData\Keybindings\defaults.keybindings`) with automatic backups directly inside the preset drawer.

### NTFS Hardlink Vault & Safe Offloading
- **0-Byte On-Demand Mounting**: Moves heavy `.var` packages into the Vault and hardlinks only what you need into `AddonPackages` with zero extra disk usage.
- **Per-Package `⏏ Offload` & `🧹 Offload All`**: Offload an individual mounted scene/character (including its Vault dependencies) or everything at once—with live-VaM warnings reminding you that offloading during an active session may affect the running scene.
- **Relocatable Folders & Auto-Offload**: Move your Vault (same NTFS drive as `VaM.exe`) or `Install_New_Mods` inbox anytime from **⚙️ Settings → ⚙️ Features**. Optionally auto-offload mounted packages when `VaM.exe` exits, and use **⟳ Refresh Assistant** for quick incremental rescans.

### In-Game VR Web Browser Companion
- **Automatic Local Port Fallback**: Automatically binds to the first available local port (`8765` → `8766–8785` → `18765–18785` → ephemeral OS port) if `8765` is busy, and syncs the VaM browser bookmark (`browse_sites.json`) to the active port.
- **Sandbox-Safe Bridge Plugin**: Includes `VaMVaultBridge.cs` and a strictly ES2017-compatible Web UI so everything works smoothly inside VaM's embedded Chromium browser.

### Smart Classifier, Batch Override, Saved Profiles & Lightbox
- **Structural Classifier + SQLite WAL Indexer**: Fast, creator-agnostic classification into Scenes, Characters, Clothing, Hair, and Other Assets.
- **Batch Re-categorize**: Use **☑️ Batch Edit** to reclassify packages by multi-select or by entire creator. Changes are locked (`category_locked`) so future rescans never overwrite them.
- **Saved Profiles & Favorites**: Browse the **⭐ Saved Profiles** tab with one-click dependency mounting (**⚡ Mount All Profile Deps & Rescan**), plus **❤️ Favorites** for quick access.
- **Image Inspector Lightbox**: Click any thumbnail or Saved Profile portrait to open a full-size viewer with 1:1 zoom toggle, multi-scene gallery navigation, and keyboard shortcuts (`Esc`, `←`, `→`).
- **Dependency Inspector**: Click **ℹ️** on any package or Saved Profile to inspect full dependency trees with collapsible lists and VaM Hub links.

### Install New Mods Inbox & One-Click VaM Hub Downloader
- **Native Move-to-Inbox Picker**: Click **📦 Move .var Files** to pick downloaded `.var` files and move them into `Install_New_Mods` without manual dragging.
- **Automated Sorting & Recycling**: Automatically sorts installed packages into Active/Vault, moves superseded versions to the Windows Recycle Bin, and supports Unicode/CJK `.var` package references.
- **One-Click VaM Hub Download to Inbox**: Download individual missing/older VaM Hub dependencies or click **⬇️ Download All Hub Deps to Inbox** directly into `Install_New_Mods` with live progress, cancel support, one-time 18+ Terms-of-Use confirmation, and atomic `.var` ZIP validation.
- **Full Library Dependency Scanner**: Open **🔍 Library Deps** to batch-check dependencies against the official VaM Hub `findPackages` API, complete with direct download, VaM Hub page, and Google search links.

### Guided Setup, 13-Step Interactive Tour & Maintenance Tools
- **2-Step First-Run Onboarding**: Uses a native folder picker and auto-detects your VaM folder when placed inside it (e.g. `D:\Games\VAM`). Step 1 integrates the VaM session plugin and browser bookmark before unlocking Step 2 (custom Vault/Inbox paths, auto-offload on VaM exit, and **📦 Vault All Assets** vs **🎬 Vault Scenes Only** archiving).
- **13-Step Interactive Spotlight Tour**: Highlights each control and explains what it does. Replay anytime from **❓ Guide** or **⚙️ Settings → 🎨 Appearance & UI**.
- **Maintenance Panel**: Dedicated **🧰 Maintenance** view featuring an old `.var` duplicate cleaner, corrupt/0-byte file scanner, and Category Active/Vault manager.
- **Split Settings & Bilingual UI**: Organized into **⚙️ Features** and **🎨 Appearance & UI** (Dark / Light / Follow Windows theme, 4 UI scales, 4 view modes: List / Small / Medium / Large). Complete **English / 繁體中文** localization kept 100% in sync.

## Safety & Privacy Guarantees

- **NTFS Hardlink Safety Guard**: Never unlinks an active `.var` unless `st_nlink >= 2` and `os.path.samefile` confirms it points to the Vault copy.
- **Recycle Bin Only**: Superseded, old, and corrupt `.var` files are sent to the Windows Recycle Bin (`SHFileOperationW`)—never permanently deleted.
- **Local-Only & No Telemetry**: Runs strictly on `127.0.0.1` with zero telemetry. Outbound network requests are limited to the optional VaM Hub API (dependency lookups/downloads) and GitHub Releases API (update checks and verified `.exe` self-updates).

## Quick Start (End Users)

1. Download **`VAM-Assistant-v1.2.3.exe`** from the GitHub **Releases** page and run it (placing it inside your VaM folder enables auto-detection).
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

**Compile standalone `.exe` from source** (outputs `dist\VAM-Assistant-v1.2.3.exe`; override with `-Version`):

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
