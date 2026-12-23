"""Zero-dependency HTTP server for VaM Vault Manager Web UI."""

from __future__ import annotations

import json
import mimetypes
import os
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import vault_manager as vm

HOST = str(vm.CONFIG.get("host", "127.0.0.1"))
PORT = int(vm.CONFIG.get("port", 8765))
UI_PATH = os.path.join(vm.BUNDLE_DIR, "src", "web", "index.html")
ICON_ICO_PATH = os.path.join(vm.BUNDLE_DIR, "assets", "icon.ico")
ICON_PNG_PATH = os.path.join(vm.BUNDLE_DIR, "assets", "icon.png")
OP_LOCK = threading.Lock()
_SCAN_START_LOCK = threading.Lock()


def _start_background_scan() -> bool:
    with _SCAN_START_LOCK:
        if vm.get_scan_progress().get("running"):
            return False
        vm.set_scan_progress(running=True, phase="walking", done=0, total=0, error="")

    def _run() -> None:
        try:
            with OP_LOCK:
                vm.scan_all()
        except Exception as e:
            vm.set_scan_progress(running=False, phase="error", error=str(e))

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    return True


def pick_folder_dialog(initial_dir: str = "", title: str = "Select VaM Folder (containing VaM.exe)") -> str:
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
    except Exception:
        pass
    try:
        selected = filedialog.askdirectory(
            title=title or "Select Folder",
            initialdir=initial_dir if (initial_dir and os.path.isdir(initial_dir)) else None,
            mustexist=True,
        )
        return selected.replace("/", os.sep) if selected else ""
    finally:
        try:
            root.destroy()
        except Exception:
            pass


def pick_var_files_dialog(title: str = "Select .var files to move into Install_New_Mods") -> list[str]:
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
    except Exception:
        pass
    try:
        selected = filedialog.askopenfilenames(
            title=title,
            filetypes=[("VaM Addon Packages", "*.var"), ("All Files", "*.*")],
        )
        return [p.replace("/", os.sep) for p in selected] if selected else []
    finally:
        try:
            root.destroy()
        except Exception:
            pass


def _is_vam_running() -> bool:
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq VaM.exe", "/NH"],
            creationflags=0x08000000,  # CREATE_NO_WINDOW
            stderr=subprocess.DEVNULL,
            timeout=5,
        ).decode("utf-8", errors="ignore")
        return "vam.exe" in out.lower()
    except Exception:
        return False


def _vam_exit_watcher() -> None:
    was_running = False
    while True:
        time.sleep(5)
        try:
            if not bool(vm.CONFIG.get("auto_offload_on_vam_exit", False)) or not vm.is_configured():
                was_running = False
                continue
            running = _is_vam_running()
            if was_running and not running:
                if os.path.isdir(vm.MOUNTED_DIR) and os.listdir(vm.MOUNTED_DIR):
                    with OP_LOCK:
                        vm.unmount_all()
            was_running = running
        except Exception:
            pass


def write_ipc_cmd(action: str, uid: str = "", scene: str = "") -> dict:
    os.makedirs(vm.IPC_DIR, exist_ok=True)
    payload = {
        "id": str(int(time.time() * 1000)),
        "action": action,
        "uid": uid,
        "scene": scene,
    }
    tmp_path = vm.CMD_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp_path, vm.CMD_PATH)
    return payload


def _is_safe_profile_thumb(rel_path: str) -> str | None:
    norm = rel_path.replace("/", os.sep).replace("\\", os.sep)
    full = os.path.realpath(os.path.join(vm.VAM_ROOT, norm))
    for base in vm.PROFILE_DIRS:
        base_real = os.path.realpath(base)
        try:
            if os.path.commonpath([base_real, full]) == base_real and os.path.isfile(full):
                if full.lower().endswith(vm.IMAGE_EXTS):
                    return full
        except ValueError:
            continue
    return None


class VaultHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def _send_json(self, data: dict, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            with open(UI_PATH, "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/favicon.ico":
            if not os.path.isfile(ICON_ICO_PATH):
                self.send_error(404, "Icon not found")
                return
            with open(ICON_ICO_PATH, "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "image/x-icon")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/assets/icon.png":
            if not os.path.isfile(ICON_PNG_PATH):
                self.send_error(404, "Icon not found")
                return
            with open(ICON_PNG_PATH, "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(body)
            return

        if path in ("/api/stats", "/api/status"):
            if not vm.is_configured():
                self._send_json({"ok": True, "is_configured": False, **vm.get_config_status()})
                return
            self._send_json(vm.get_stats())
            return

        if path == "/api/config":
            self._send_json({"ok": True, **vm.get_config_status()})
            return

        if path == "/api/download_progress":
            self._send_json({"ok": True, **vm.get_download_progress()})
            return

        if path == "/api/check_update":
            force = qs.get("force", ["0"])[0] == "1"
            self._send_json(vm.check_for_updates(force=force))
            return

        if path == "/api/launchers":
            self._send_json(vm.list_vam_launchers())
            return

        if path == "/api/session_presets":
            self._send_json(vm.list_session_presets())
            return

        if path == "/api/session_preset":
            name = (qs.get("name", ["Plugins_default.vap"])[0] or "Plugins_default.vap").strip()
            try:
                self._send_json(vm.get_session_preset(name))
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, 400)
            return

        if path == "/api/available_plugins":
            q = (qs.get("q", [""])[0] or "").strip()
            refresh = qs.get("refresh", ["0"])[0] == "1"
            self._send_json(vm.list_available_plugins(q=q, refresh=refresh))
            return

        if path == "/api/plugin_schema":
            ppath = (qs.get("path", [""])[0] or "").strip()
            self._send_json(vm.inspect_plugin_schema(ppath))
            return

        if path == "/api/package_deps":
            uid = (qs.get("uid", [""])[0] or "").strip()
            if not uid:
                self._send_json({"ok": False, "error": "Missing uid"}, 400)
                return
            try:
                self._send_json({"ok": True, **vm.get_package_deps_detail(uid)})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, 404)
            return

        if path == "/api/profile_deps":
            rel = (qs.get("rel", [""])[0] or "").strip()
            if not rel:
                self._send_json({"ok": False, "error": "Missing rel"}, 400)
                return
            try:
                self._send_json({"ok": True, **vm.get_profile_deps_detail(rel)})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, 404)
            return

        if path == "/api/maintenance/scan":
            self._send_json({"ok": True, **vm.scan_maintenance()})
            return

        if path == "/api/inbox":
            self._send_json(vm.check_inbox())
            return

        if path == "/api/library_deps":
            rep = vm.get_library_deps_report()
            if not rep:
                self._send_json({"ok": True, "has_report": False})
                return
            q = (qs.get("q", [""])[0] or "").strip().lower()
            kind = (qs.get("kind", ["all"])[0] or "all").strip().lower()
            hub_only = qs.get("hub_only", ["0"])[0] == "1"
            try:
                page = max(1, int(qs.get("page", ["1"])[0]))
            except ValueError:
                page = 1
            try:
                page_size = min(200, max(10, int(qs.get("page_size", ["50"])[0])))
            except ValueError:
                page_size = 50

            combined = []
            if kind in ("all", "missing"):
                for item in rep.get("missing_deps", []):
                    combined.append({"issue": "missing", **item})
            if kind in ("all", "older"):
                for item in rep.get("older_deps", []):
                    combined.append({"issue": "older", **item})

            if hub_only:
                combined = [it for it in combined if it.get("on_hub") is True]
            if q:
                combined = [
                    it for it in combined
                    if q in it["dep"].lower()
                    or any(q in s.lower() for s in it.get("required_by_sample", []))
                ]

            total = len(combined)
            pages = max(1, (total + page_size - 1) // page_size)
            offset = (page - 1) * page_size
            self._send_json({
                "ok": True,
                "has_report": True,
                "scope": rep.get("scope"),
                "timestamp": rep.get("timestamp"),
                "total_checked": rep.get("total_checked", 0),
                "packages_with_issues": rep.get("packages_with_issues", 0),
                "missing_unique_count": rep.get("missing_unique_count", 0),
                "older_unique_count": rep.get("older_unique_count", 0),
                "on_hub_count": rep.get("on_hub_count", 0),
                "total": total,
                "page": page,
                "page_size": page_size,
                "pages": pages,
                "items": combined[offset : offset + page_size],
            })
            return

        if path == "/api/library_deps_names":
            rep = vm.get_library_deps_report()
            if not rep:
                self._send_json({"ok": True, "names": []})
                return
            q = (qs.get("q", [""])[0] or "").strip().lower()
            kind = (qs.get("kind", ["all"])[0] or "all").strip().lower()
            hub_only = qs.get("hub_only", ["0"])[0] == "1"
            combined = []
            if kind in ("all", "missing"):
                for item in rep.get("missing_deps", []):
                    combined.append(item)
            if kind in ("all", "older"):
                for item in rep.get("older_deps", []):
                    combined.append(item)
            if hub_only:
                combined = [it for it in combined if it.get("on_hub") is True]
            if q:
                combined = [
                    it for it in combined
                    if q in it["dep"].lower()
                    or any(q in s.lower() for s in it.get("required_by_sample", []))
                ]
            self._send_json({"ok": True, "names": [it["dep"] for it in combined]})
            return

        if path == "/api/creators":
            tag = (qs.get("tag", ["all"])[0] or "all").strip().lower()
            subcat = (qs.get("subcat", [""])[0] or "").strip()
            if tag == "scene":
                where_sql = "location = 'vault' AND category = 'Scene' AND tag = 'scene'"
                params: list = []
            elif tag == "character":
                where_sql = "location = 'vault' AND ((category = 'Scene' AND tag = 'character') OR category = 'Look/Character')"
                params = []
            elif tag == "clothing":
                where_sql = "location = 'vault' AND category = 'Clothing'"
                params = []
            elif tag == "hair":
                where_sql = "location = 'vault' AND category = 'Hair'"
                params = []
            elif tag == "assets":
                if subcat in vm.OTHER_ASSET_CATEGORIES:
                    where_sql = "location = 'vault' AND category = ?"
                    params = [subcat]
                else:
                    where_sql = "location = 'vault' AND category IN ('Morphs','Skin/Texture','AssetBundle','Other/Preset','Audio')"
                    params = []
            elif tag == "favorites":
                where_sql = "is_favorite = 1"
                params = []
            elif tag == "all_vault":
                where_sql = "location = 'vault'"
                params = []
            else:
                where_sql = "location = 'vault' AND category IN ('Scene', 'Look/Character')"
                params = []
            conn = vm.get_conn()
            rows = conn.execute(
                f"""
                SELECT creator, COUNT(*) AS cnt
                FROM packages
                WHERE {where_sql}
                GROUP BY creator
                ORDER BY LOWER(creator) ASC
                """,
                params,
            ).fetchall()
            conn.close()
            self._send_json({"creators": [{"creator": r["creator"], "count": r["cnt"]} for r in rows]})
            return

        if path == "/api/scenes":
            q = (qs.get("q", [""])[0] or "").strip()
            creator = (qs.get("creator", [""])[0] or "").strip()
            tag = (qs.get("tag", ["all"])[0] or "all").strip().lower()
            subcat = (qs.get("subcat", [""])[0] or "").strip()
            sort = (qs.get("sort", ["newest"])[0] or "newest").strip()
            mounted_only = qs.get("mounted_only", ["0"])[0] == "1"
            try:
                page = max(1, int(qs.get("page", ["1"])[0]))
            except ValueError:
                page = 1
            try:
                page_size = min(120, max(12, int(qs.get("page_size", ["48"])[0])))
            except ValueError:
                page_size = 48

            params = []
            if tag == "scene":
                where = ["location = 'vault'", "category = 'Scene'", "tag = 'scene'"]
            elif tag == "character":
                where = ["location = 'vault'", "((category = 'Scene' AND tag = 'character') OR category = 'Look/Character')"]
            elif tag == "clothing":
                where = ["location = 'vault'", "category = 'Clothing'"]
            elif tag == "hair":
                where = ["location = 'vault'", "category = 'Hair'"]
            elif tag == "assets":
                if subcat in vm.OTHER_ASSET_CATEGORIES:
                    where = ["location = 'vault'", "category = ?"]
                    params.append(subcat)
                else:
                    where = ["location = 'vault'", "category IN ('Morphs','Skin/Texture','AssetBundle','Other/Preset','Audio')"]
            elif tag == "favorites":
                where = ["is_favorite = 1"]
            else:
                where = ["location = 'vault'", "category IN ('Scene', 'Look/Character')"]
            if q:
                like = f"%{q}%"
                where.append("(uid LIKE ? OR creator LIKE ? OR pkg_name LIKE ? OR scenes_json LIKE ?)")
                params.extend([like, like, like, like])
            if creator:
                where.append("LOWER(creator) = LOWER(?)")
                params.append(creator)
            if mounted_only:
                where.append("is_mounted = 1")

            order_map = {
                "newest": "mtime DESC",
                "name": "LOWER(pkg_name) ASC",
                "creator": "LOWER(creator) ASC, LOWER(pkg_name) ASC",
                "size": "size_bytes DESC",
            }
            order_sql = order_map.get(sort, "mtime DESC")
            where_sql = " AND ".join(where)

            conn = vm.get_conn()
            total = conn.execute(f"SELECT COUNT(*) FROM packages WHERE {where_sql}", params).fetchone()[0]
            offset = (page - 1) * page_size
            rows = conn.execute(
                f"""
                SELECT uid, creator, pkg_name, version, size_bytes, mtime, scenes_json, deps_json, is_mounted, tag, category, thumb_entry, is_favorite
                FROM packages
                WHERE {where_sql}
                ORDER BY {order_sql}
                LIMIT ? OFFSET ?
                """,
                params + [page_size, offset],
            ).fetchall()
            conn.close()

            items = []
            for r in rows:
                try:
                    scenes = json.loads(r["scenes_json"])
                except Exception:
                    scenes = []
                try:
                    deps_count = len(json.loads(r["deps_json"]))
                except Exception:
                    deps_count = 0
                items.append(
                    {
                        "uid": r["uid"],
                        "creator": r["creator"],
                        "pkg_name": r["pkg_name"],
                        "version": r["version"],
                        "size_mb": round(r["size_bytes"] / (1024 ** 2), 1),
                        "mtime": r["mtime"],
                        "scenes": scenes,
                        "deps_count": deps_count,
                        "is_mounted": bool(r["is_mounted"]),
                        "tag": r["tag"],
                        "category": r["category"],
                        "thumb_entry": r["thumb_entry"],
                        "is_favorite": bool(r["is_favorite"]),
                    }
                )
            self._send_json(
                {
                    "total": total,
                    "page": page,
                    "page_size": page_size,
                    "pages": max(1, (total + page_size - 1) // page_size),
                    "items": items,
                }
            )
            return

        if path == "/api/profiles":
            q = (qs.get("q", [""])[0] or "").strip().lower()
            ready_filter = (qs.get("ready_filter", ["all"])[0] or "all").strip().lower()
            sort = (qs.get("sort", ["name"])[0] or "name").strip()
            try:
                page = max(1, int(qs.get("page", ["1"])[0]))
            except ValueError:
                page = 1
            try:
                page_size = min(120, max(12, int(qs.get("page_size", ["48"])[0])))
            except ValueError:
                page_size = 48

            data = vm.list_saved_profiles()
            items = data["profiles"]
            if q:
                items = [p for p in items if q in p["name"].lower() or q in p["rel_path"].lower()]
            if ready_filter == "ready":
                items = [p for p in items if p["is_ready"]]
            elif ready_filter == "needs_mount":
                items = [p for p in items if not p["is_ready"]]

            if sort == "newest":
                items.sort(key=lambda x: x["mtime"], reverse=True)
            elif sort == "deps":
                items.sort(key=lambda x: (x["unmounted_vault_count"], x["total_vault_deps"]), reverse=True)
            else:
                items.sort(key=lambda x: x["name"].lower())

            total = len(items)
            pages = max(1, (total + page_size - 1) // page_size)
            offset = (page - 1) * page_size
            self._send_json(
                {
                    "total": total,
                    "page": page,
                    "page_size": page_size,
                    "pages": pages,
                    "total_vault_deps": data["total_vault_deps"],
                    "total_vault_deps_gb": data["total_vault_deps_gb"],
                    "unmounted_vault_deps": data["unmounted_vault_deps"],
                    "items": items[offset : offset + page_size],
                }
            )
            return

        if path == "/api/profile_thumb":
            rel = (qs.get("rel", [""])[0] or "").strip()
            if not rel:
                self.send_error(400, "Missing rel")
                return
            full = _is_safe_profile_thumb(rel)
            if not full:
                self.send_error(404, "Profile thumb not found")
                return
            try:
                with open(full, "rb") as f:
                    data = f.read()
                ctype = mimetypes.guess_type(full)[0] or "image/jpeg"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                self.wfile.write(data)
            except Exception:
                self.send_error(500, "Failed to read profile thumb")
            return

        if path == "/api/thumb":
            uid = (qs.get("uid", [""])[0] or "").strip()
            entry = (qs.get("entry", [""])[0] or "").strip()
            if not uid or not entry:
                self.send_error(400, "Missing uid or entry")
                return
            conn = vm.get_conn()
            row = conn.execute("SELECT location, rel_path FROM packages WHERE uid = ?", (uid,)).fetchone()
            conn.close()
            if not row:
                self.send_error(404, "Package not found")
                return
            base = vm.VAULT_DIR if row["location"] == "vault" else vm.ACTIVE_DIR
            fp = os.path.join(base, row["rel_path"])
            if not os.path.exists(fp):
                self.send_error(404, "File not found")
                return
            try:
                with zipfile.ZipFile(fp, "r") as z:
                    target = None
                    if entry in z.namelist():
                        target = entry
                    else:
                        el = entry.replace("\\", "/").lower()
                        for n in z.namelist():
                            if n.replace("\\", "/").lower() == el:
                                target = n
                                break
                    if not target:
                        self.send_error(404, "Thumb not found in archive")
                        return
                    data = z.read(target)
                ctype = mimetypes.guess_type(target)[0] or "image/jpeg"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                self.wfile.write(data)
            except Exception:
                self.send_error(500, "Failed to read thumbnail")
            return

        self.send_error(404, "Not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except Exception as e:
            self._send_json({"ok": False, "error": f"Invalid JSON: {e}"}, 400)
            return

        try:
            if path == "/api/browse_folder":
                init_dir = (body.get("initial_dir") or vm.VAM_ROOT or "").strip()
                title = (body.get("title") or "Select Folder").strip()
                selected = pick_folder_dialog(init_dir, title)
                self._send_json({"ok": True, "path": selected})
                return

            if path == "/api/setup":
                cfg = vm.configure_vam_root(
                    vam_root=body.get("vam_root"),
                    auto_offload=body.get("auto_offload_on_vam_exit"),
                    lang=body.get("lang"),
                    tutorial_seen=body.get("tutorial_seen"),
                    theme=body.get("theme"),
                    ui_scale=body.get("ui_scale"),
                    view_mode=body.get("view_mode"),
                    vault_dir=body.get("vault_dir"),
                    inbox_dir=body.get("inbox_dir"),
                    vamhub_consent=body.get("vamhub_consent"),
                    last_seen_version=body.get("last_seen_version"),
                    launch_bat=body.get("launch_bat"),
                    launch_preset=body.get("launch_preset"),
                    auto_inject_bridge=body.get("auto_inject_bridge"),
                )
                has_vam_root = bool((body.get("vam_root") or "").strip())
                scan_started = _start_background_scan() if (has_vam_root and cfg.get("is_configured")) else False
                self._send_json({"ok": True, "config": cfg, "scan_started": scan_started})
                return

            if path == "/api/relocate_dirs":
                with OP_LOCK:
                    res = vm.relocate_directories(
                        new_vault_dir=body.get("vault_dir"),
                        new_inbox_dir=body.get("inbox_dir"),
                    )
                self._send_json(res)
                return

            if path == "/api/integrate_vam":
                self._send_json(vm.integrate_vam())
                return

            if path == "/api/toggle_favorite":
                uid = (body.get("uid") or "").strip()
                if not uid:
                    self._send_json({"ok": False, "error": "Missing uid"}, 400)
                    return
                self._send_json({"ok": True, **vm.toggle_favorite(uid)})
                return

            if path == "/api/refresh_tags":
                with OP_LOCK:
                    res = vm.refresh_tags()
                self._send_json({"ok": True, **res})
                return

            if path == "/api/maintenance/clean_old":
                with OP_LOCK:
                    res = vm.clean_old_versions()
                self._send_json(res)
                return

            if path == "/api/maintenance/clean_corrupt":
                with OP_LOCK:
                    res = vm.clean_corrupt_files()
                self._send_json(res)
                return

            if path == "/api/scan_library_deps":
                scope = (body.get("scope") or "all").strip().lower()
                with OP_LOCK:
                    rep = vm.scan_library_dependencies(scope)
                self._send_json({
                    "ok": True,
                    "has_report": True,
                    "scope": rep["scope"],
                    "timestamp": rep["timestamp"],
                    "total_checked": rep["total_checked"],
                    "packages_with_issues": rep["packages_with_issues"],
                    "missing_unique_count": rep["missing_unique_count"],
                    "older_unique_count": rep["older_unique_count"],
                    "on_hub_count": rep.get("on_hub_count", 0),
                })
                return

            if path == "/api/install_inbox":
                with OP_LOCK:
                    res = vm.install_inbox()
                self._send_json(res)
                return

            if path == "/api/download_hub_dep":
                if not vm.is_configured():
                    self._send_json({"ok": False, "error": "Please configure a valid VaM folder first."}, 400)
                    return
                res = vm.download_hub_dep_to_inbox(
                    dep=(body.get("dep") or "").strip(),
                    download_url=(body.get("download_url") or "").strip(),
                    hub_filename=(body.get("hub_filename") or "").strip(),
                    confirm_consent=bool(body.get("confirm_consent")),
                )
                self._send_json(res)
                return

            if path == "/api/download_hub_deps":
                if not vm.is_configured():
                    self._send_json({"ok": False, "error": "Please configure a valid VaM folder first."}, 400)
                    return
                items = body.get("items")
                if not isinstance(items, list):
                    self._send_json({"ok": False, "error": "items must be a list"}, 400)
                    return
                res = vm.start_batch_hub_download(
                    items,
                    confirm_consent=bool(body.get("confirm_consent")),
                )
                self._send_json(res)
                return

            if path == "/api/download_cancel":
                self._send_json(vm.cancel_hub_download())
                return

            if path == "/api/launch_vam":
                res = vm.launch_vam(
                    bat_name=(body.get("bat_name") or "").strip(),
                    preset_name=(body.get("preset_name") or "Plugins_default.vap").strip(),
                    auto_inject_bridge=bool(body.get("auto_inject_bridge", True)),
                )
                self._send_json(res)
                return

            if path == "/api/save_session_preset":
                plugins = body.get("plugins")
                if not isinstance(plugins, list):
                    self._send_json({"ok": False, "error": "plugins must be a list"}, 400)
                    return
                res = vm.save_session_preset(
                    name=(body.get("name") or "").strip(),
                    plugins=plugins,
                    set_as_default=bool(body.get("set_as_default", False)),
                )
                self._send_json(res)
                return

            if path == "/api/delete_session_preset":
                res = vm.delete_session_preset((body.get("name") or "").strip())
                self._send_json(res)
                return

            if path == "/api/open_plugin_data":
                if not vm.is_configured():
                    self._send_json({"ok": False, "error": "Please configure a valid VaM folder first."}, 400)
                    return
                pd = os.path.join(vm.VAM_ROOT, "Saves", "PluginData")
                os.makedirs(pd, exist_ok=True)
                os.startfile(pd)
                self._send_json({"ok": True, "path": pd})
                return

            if path == "/api/open_inbox":
                os.makedirs(vm.INBOX_DIR, exist_ok=True)
                os.startfile(vm.INBOX_DIR)
                self._send_json({"ok": True, "path": vm.INBOX_DIR})
                return

            if path == "/api/pick_inbox_files":
                if not vm.is_configured():
                    self._send_json({"ok": False, "error": "Please configure a valid VaM folder first."}, 400)
                    return
                selected = pick_var_files_dialog()
                if not selected:
                    self._send_json({"ok": True, "cancelled": True, "moved": 0, "moved_files": [], "skipped": 0, "errors": []})
                    return
                moved_files: list[str] = []
                skipped = 0
                errors: list[str] = []
                with OP_LOCK:
                    os.makedirs(vm.INBOX_DIR, exist_ok=True)
                    for src in selected:
                        if not os.path.isfile(src) or not src.lower().endswith(".var"):
                            skipped += 1
                            continue
                        fn = os.path.basename(src)
                        dst = os.path.join(vm.INBOX_DIR, fn)
                        if os.path.normcase(os.path.abspath(src)) == os.path.normcase(os.path.abspath(dst)):
                            skipped += 1
                            continue
                        try:
                            if os.path.isfile(dst):
                                vm._send_to_recycle_bin(dst)
                            shutil.move(src, dst)
                            moved_files.append(fn)
                        except Exception as e:
                            errors.append(f"{fn}: {e}")
                self._send_json({
                    "ok": True,
                    "cancelled": False,
                    "moved": len(moved_files),
                    "moved_files": moved_files,
                    "skipped": skipped,
                    "errors": errors,
                    "inbox_dir": vm.INBOX_DIR,
                })
                return

            if path == "/api/move_category":
                cat = (body.get("category") or "").strip()
                target = (body.get("target") or "").strip().lower()
                if not cat or target not in ("active", "vault"):
                    self._send_json({"ok": False, "error": "Invalid category or target"}, 400)
                    return
                with OP_LOCK:
                    res = vm.move_category(cat, target)
                self._send_json(res)
                return

            if path == "/api/set_tag":
                uid = (body.get("uid") or "").strip()
                tag = (body.get("tag") or "").strip().lower()
                if not uid or tag not in ("scene", "character"):
                    self._send_json({"ok": False, "error": "Invalid uid or tag"}, 400)
                    return
                with OP_LOCK:
                    res = vm.set_package_tag(uid, tag)
                self._send_json({"ok": True, **res})
                return

            if path == "/api/set_category":
                target = (body.get("target") or "").strip()
                uids = body.get("uids") if isinstance(body.get("uids"), list) else None
                creator = (body.get("creator") or "").strip()
                only_current_tab = bool(body.get("only_current_tab", False))
                source_tab = (body.get("source_tab") or "").strip()
                source_subcat = (body.get("source_subcat") or "").strip()
                if target not in vm.VALID_RECAT_TARGETS or (not uids and not creator):
                    self._send_json({"ok": False, "error": "Invalid target, uids, or creator"}, 400)
                    return
                with OP_LOCK:
                    res = vm.set_packages_category(
                        target=target,
                        uids=uids,
                        creator=creator,
                        only_current_tab=only_current_tab,
                        source_tab=source_tab,
                        source_subcat=source_subcat,
                    )
                self._send_json({"ok": True, **res})
                return

            if path == "/api/mount":
                uid = (body.get("uid") or "").strip()
                if not uid:
                    self._send_json({"ok": False, "error": "Missing uid"}, 400)
                    return
                with OP_LOCK:
                    res = vm.mount_package(uid)
                self._send_json({"ok": True, **res})
                return

            if path == "/api/mount_and_rescan":
                uid = (body.get("uid") or "").strip()
                if not uid:
                    self._send_json({"ok": False, "error": "Missing uid"}, 400)
                    return
                with OP_LOCK:
                    res = vm.mount_package(uid)
                    cmd = write_ipc_cmd("rescan", uid=uid)
                self._send_json({"ok": True, "cmd": cmd, **res})
                return

            if path == "/api/play":
                uid = (body.get("uid") or "").strip()
                scene_path = (body.get("scene_path") or "").strip()
                if not uid or not scene_path:
                    self._send_json({"ok": False, "error": "Missing uid or scene_path"}, 400)
                    return
                with OP_LOCK:
                    res = vm.mount_package(uid)
                    scene_ref = f"{uid}:/{scene_path.replace(chr(92), '/')}"
                    cmd = write_ipc_cmd("load_scene", uid=uid, scene=scene_ref)
                self._send_json({"ok": True, "cmd": cmd, **res})
                return

            if path == "/api/mount_profile":
                rel = (body.get("rel") or "").strip()
                do_rescan = bool(body.get("rescan", True))
                if not rel:
                    self._send_json({"ok": False, "error": "Missing rel"}, 400)
                    return
                with OP_LOCK:
                    res = vm.mount_profile(rel)
                    cmd = write_ipc_cmd("rescan") if do_rescan else None
                self._send_json({"ok": True, "cmd": cmd, **res})
                return

            if path == "/api/mount_all_profiles":
                do_rescan = bool(body.get("rescan", True))
                with OP_LOCK:
                    res = vm.mount_all_profiles()
                    cmd = write_ipc_cmd("rescan") if do_rescan else None
                self._send_json({"ok": True, "cmd": cmd, **res})
                return

            if path == "/api/rescan_vam":
                cmd = write_ipc_cmd("rescan")
                self._send_json({"ok": True, "cmd": cmd})
                return

            if path == "/api/unmount_all":
                with OP_LOCK:
                    res = vm.unmount_all()
                self._send_json({"ok": True, **res})
                return

            if path == "/api/scan":
                if body.get("async"):
                    started = _start_background_scan()
                    self._send_json({"ok": True, "scan_started": started})
                    return
                with OP_LOCK:
                    res = vm.scan_all()
                self._send_json({"ok": True, "stats": res})
                return

            if path == "/api/vault_all":
                with OP_LOCK:
                    res = vm.vault_all_assets()
                self._send_json({"ok": True, **res})
                return

            if path == "/api/vault_scenes_only":
                with OP_LOCK:
                    res = vm.vault_scenes()
                self._send_json({"ok": True, **res})
                return

            if path == "/api/vault_new_scenes":
                with OP_LOCK:
                    vm.scan_all()
                    res = vm.vault_all_assets()
                self._send_json({"ok": True, **res})
                return

            if path == "/api/restore_all":
                with OP_LOCK:
                    res = vm.restore_all()
                self._send_json(res, 200 if res.get("ok") else 409)
                return

            self._send_json({"ok": False, "error": "Not found"}, 404)
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, 500)


def bind_http_server(host: str, preferred_port: int) -> tuple[ThreadingHTTPServer, int]:
    global PORT
    candidates: list[int] = []
    for p in [preferred_port, *range(preferred_port + 1, preferred_port + 21), *range(18765, 18786), 0]:
        if 0 <= p <= 65535 and p not in candidates:
            candidates.append(p)
    last_err: OSError | None = None
    for p in candidates:
        try:
            server = ThreadingHTTPServer((host, p), VaultHandler)
            actual_port = int(server.server_address[1])
            PORT = actual_port
            vm.set_active_port(actual_port)
            return server, actual_port
        except OSError as e:
            last_err = e
    raise last_err if last_err is not None else OSError("No available local port found")


def start_server_thread(host: str | None = None, port: int | None = None) -> tuple[ThreadingHTTPServer, threading.Thread]:
    if vm.IPC_DIR:
        os.makedirs(vm.IPC_DIR, exist_ok=True)
    watcher = threading.Thread(target=_vam_exit_watcher, daemon=True)
    watcher.start()
    bind_host = host or HOST
    bind_port = int(port if port is not None else PORT)
    server, _ = bind_http_server(bind_host, bind_port)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server, t


def main() -> None:
    if vm.IPC_DIR:
        os.makedirs(vm.IPC_DIR, exist_ok=True)
    watcher = threading.Thread(target=_vam_exit_watcher, daemon=True)
    watcher.start()
    server, actual_port = bind_http_server(HOST, PORT)
    try:
        vm.sync_vam_port_if_integrated()
    except Exception:
        pass
    print(f"VAM Assistant running at http://{HOST}:{actual_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
