# VAM Assistant — Project Rules

VAM Assistant is an open-source desktop & web utility for managing Virt-A-Mate (VaM) `.var` libraries via an on-demand NTFS hardlink Vault, dependency scanning against the official VaM Hub API, Saved Person Profile mounting, and an in-game VaM session plugin.

## Core Layout

- `src/vault_manager.py` — NTFS hardlink Vault engine, SQLite WAL indexer (`vault.db`), inbox installer, dependency scanner, structural classifier, maintenance tools, and PyInstaller path handling.
- `src/server.py` — Zero-dependency `ThreadingHTTPServer` (`127.0.0.1:8765`), `VaM.exe` exit watcher, and native folder picker (`POST /api/browse_folder`).
- `src/desktop_app.py` — Standalone desktop launcher (single-instance check, embedded server thread, Edge/Chrome `--app=` window, `pystray` tray icon).
- `src/web/index.html` — Single-file Web UI (also compatible with VaM's embedded Chromium browser).
- `plugin/VaMVaultBridge.cs` — Sandbox-safe VaM `MVRScript` session plugin.
- `scripts/` — `Start_VAM_Assistant.bat`, `deploy_plugin.ps1`, `build_exe.ps1`, `build_release.ps1`.
- `tests/test_smoke.py` — Automated old-Chromium compatibility and API endpoint smoke tests.

## Engineering Rules

1. **VaM Old-Chromium (ES2017) Compatibility (`src/web/index.html`)**
   - Never use `??`, `?.`, `confirm(`, or CSS `aspect-ratio`.
   - Use 2-click inline confirmations (`requireTwoClick`) instead of native browser dialogs.
   - Keep English and Traditional Chinese (`I18N`) strings 100% in sync, including the First-Run Setup UI and dynamic dropdown options even before `state.lastStats` is loaded.

2. **NTFS Hardlink Safety**
   - Never unlink an active `.var` unless `st_nlink >= 2` and `os.path.samefile` confirms it points to the Vault copy.
   - Send superseded, old, or corrupt `.var` files to the Windows Recycle Bin (`SHFileOperationW`), never permanent deletion.

3. **Open-Source Hygiene**
   - Never commit or bundle `config.local.json`, `HANDOFF.md`, `.agents/rules/local-prefs.md`, `*.db*`, `dist/`, `build/`, or personal paths, usernames, or emails.
   - Keep shareable defaults in `config.json` with empty `vam_root` and `data_dir` and `"lang": "en"`.

4. **Session Handoff**
   - If `HANDOFF.md` exists in the workspace root, read it at the start of a session for machine-local context and active TODOs.

## Standard Commands

- **Smoke tests:** `python tests/test_smoke.py`
- **Build standalone EXE:** `powershell -ExecutionPolicy Bypass -File .\scripts\build_exe.ps1`
- **Build release package:** `powershell -ExecutionPolicy Bypass -File .\scripts\build_release.ps1`
