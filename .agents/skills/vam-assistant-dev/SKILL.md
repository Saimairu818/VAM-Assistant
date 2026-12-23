---
name: vam-assistant-dev
description: >-
  Development, testing, PyInstaller packaging, and release runbook for VAM Assistant.
  Use when editing the Vault backend (src/vault_manager.py, src/server.py), updating
  the ES2017 Web UI (src/web/index.html), modifying or compile-checking the VaM C#
  session plugin (plugin/VaMVaultBridge.cs), rebuilding VAM-Assistant.exe, running
  smoke tests, or preparing GitHub releases.
---

# VAM Assistant Development Runbook

## 1. Backend (`src/vault_manager.py`, `src/server.py`)

- **Storage & Safety:**
  - Uses SQLite WAL (`vault.db`) for package metadata, thumbnails, dependency graph, and favorites.
  - NTFS hardlink mount/unmount requires verifying `st_nlink >= 2` and `os.path.samefile` before unlinking any active `.var`.
  - Old/superseded files are moved to the Windows Recycle Bin via `SHFileOperationW`.
- **Frozen / PyInstaller Paths:**
  - Keep `APP_DIR` (writable config/runtime) and `BUNDLE_DIR` (bundled read-only assets like `src/web/index.html` and `assets/icon.ico`) separated via `sys.frozen`.
- **Structural Scene vs. Character Classifier:**
  - `_classify_scene_structural` uses fast byte-regex instead of full `json.loads()` to keep scans fast across thousands of `.var` files.
  - JSON payloads larger than 15 MB default directly to `'scene'`.
- **Saved Person Profiles:**
  - Parse `.var` references with a Unicode-safe regex so CJK package names are captured:
    `"([^"\/\\:]+?\.[^"\/\\:]+?\.(?:\d+|latest)):\/`
  - Keep profile listing cached by `(path, mtime)` and cache the dependency graph to avoid lag on 5-second `/api/stats` polling.
- **VaM Hub Dependency Lookup:**
  - Query the official batch API: `POST https://hub.virtamate.com/citizenx/api.php` with `{"source":"VaM","action":"findPackages","packages":"..."}` to resolve real `resource_id` and direct `downloadUrl` values.
- **Server (`src/server.py`):**
  - Zero-dependency `ThreadingHTTPServer` bound to `127.0.0.1:8765`.
  - Includes a `VaM.exe` exit watcher daemon thread (`_vam_exit_watcher`), native folder picker (`POST /api/browse_folder` via `tkinter.filedialog.askdirectory`), and `start_server_thread()`.

## 2. Web UI (`src/web/index.html`)

- **Old-Chromium Compatibility (ES2017):**
  - Forbidden syntax/features: `??`, `?.`, `confirm(`, CSS `aspect-ratio`.
  - Use `requireTwoClick` inline confirmations instead of native dialogs.
- **i18n (`applyLanguage()`):**
  - Must update all static labels, First-Run Setup banner strings, modal labels, and dynamic dropdown options unconditionally—even before `state.lastStats` is loaded.
- **Navigation Controls:**
  - Category dropdown (`#categorySelect`), page-jump dropdowns (`#pageJumpSelect`, `#libDepsPageJump`), and floating Back-to-Top button (`#btnBackTop`).

## 3. VaM Session Plugin (`plugin/VaMVaultBridge.cs`)

- Keep code compliant with VaM's C# `MVRScript` sandbox.
- To verify compilation against a local VaM installation's `Assembly-CSharp.dll`, pass `/noconfig` to `csc.exe` so `System.dll` and `System.Core.dll` are not double-imported:
  ```powershell
  csc.exe /noconfig /target:library /out:$env:TEMP\VaMVaultBridge.dll `
    /r:"<VAM_ROOT>\VaM_Data\Managed\Assembly-CSharp.dll" `
    /r:"<VAM_ROOT>\VaM_Data\Managed\UnityEngine.CoreModule.dll" `
    /r:"<VAM_ROOT>\VaM_Data\Managed\System.dll" `
    /r:"<VAM_ROOT>\VaM_Data\Managed\System.Core.dll" `
    .\plugin\VaMVaultBridge.cs
  ```

## 4. Desktop EXE Packaging (`src/desktop_app.py`, `scripts/build_exe.ps1`)

- `desktop_app.py` performs a single-instance check, starts the embedded server thread, opens a standalone Edge/Chrome `--app=` window, and registers a `pystray` tray icon.
- PyInstaller builds (`scripts/build_exe.ps1`) **must** include:
  - `--paths "src"`
  - `--hidden-import "server"`
  - `--hidden-import "vault_manager"`
  - `--hidden-import "tkinter"`
  - `--hidden-import "tkinter.filedialog"`

## 5. Verification & Release Checklist

1. Run smoke tests:
   ```powershell
   python tests/test_smoke.py
   ```
   Confirm all 15 checks pass (old-Chromium compatibility + API endpoints).
2. Rebuild standalone EXE:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\build_exe.ps1
   ```
3. Launch-test `dist\VAM-Assistant.exe` and verify:
   - `GET http://127.0.0.1:8765/api/config` returns `ok=True`
   - `GET http://127.0.0.1:8765/` returns `200 OK`
4. Privacy check before committing or releasing:
   - Confirm `config.local.json`, `HANDOFF.md`, `.agents/rules/local-prefs.md`, `*.db*`, `dist/`, and `build/` are untracked/excluded.
5. Tagging a release (`v*`) triggers `.github/workflows/release.yml` to build and publish `VAM-Assistant.exe` automatically.
