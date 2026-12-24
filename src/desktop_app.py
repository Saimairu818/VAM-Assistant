"""Standalone desktop entry point for VAM Assistant (.exe + System Tray + App Window)."""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import webbrowser

# Ensure src directory is importable when running from source
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import server as srv  # noqa: E402
import vault_manager as vm  # noqa: E402


RUNTIME_STATE_PATH = os.path.join(tempfile.gettempdir(), "vam_assistant_runtime.json")


def _read_runtime_port() -> int | None:
    try:
        if os.path.isfile(RUNTIME_STATE_PATH):
            data = json.loads(open(RUNTIME_STATE_PATH, "r", encoding="utf-8").read())
            p = int(data.get("port", 0))
            return p if 1 <= p <= 65535 else None
    except Exception:
        pass
    return None


def _write_runtime_state(host: str, port: int) -> None:
    try:
        with open(RUNTIME_STATE_PATH, "w", encoding="utf-8") as f:
            json.dump({"host": host, "port": int(port), "pid": os.getpid()}, f)
    except Exception:
        pass


def _clear_runtime_state() -> None:
    try:
        if os.path.isfile(RUNTIME_STATE_PATH):
            os.remove(RUNTIME_STATE_PATH)
    except Exception:
        pass


def _show_error_dialog(title: str, message: str) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(0, str(message), str(title), 0x10)
    except Exception:
        pass


def _server_alive(url: str) -> bool:
    try:
        # Bypass system proxies (e.g. Clash/v2rayN) for local 127.0.0.1 health checks
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url + "/api/config", timeout=1.2) as r:
            if r.status != 200:
                return False
            data = json.loads(r.read().decode("utf-8"))
            return (
                isinstance(data, dict)
                and data.get("ok") is True
                and "vam_root" in data
                and "detected_vam_root" in data
            )
    except Exception:
        return False


def _find_chromium_app_browser() -> str | None:
    candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None


def open_app_window(url: str) -> None:
    browser = _find_chromium_app_browser()
    if browser:
        try:
            subprocess.Popen(
                [browser, f"--app={url}", "--window-size=1280,860"],
                creationflags=0x08000000,  # CREATE_NO_WINDOW
            )
            return
        except Exception:
            pass
    webbrowser.open(url)


def _load_tray_image():
    from PIL import Image, ImageDraw

    ico_path = os.path.join(vm.BUNDLE_DIR, "assets", "icon.ico")
    if os.path.isfile(ico_path):
        try:
            return Image.open(ico_path)
        except Exception:
            pass
    img = Image.new("RGBA", (64, 64), (24, 28, 38, 255))
    d = ImageDraw.Draw(img)
    d.polygon([(14, 16), (26, 16), (32, 40), (32, 50)], fill=(79, 140, 255, 255))
    d.polygon([(50, 16), (38, 16), (32, 40), (32, 50)], fill=(139, 92, 246, 255))
    return img


def main() -> None:
    host = srv.HOST
    port = srv.PORT

    # Single-instance: check saved runtime port first, then default port
    candidate_ports: list[int] = []
    saved_port = _read_runtime_port()
    if saved_port:
        candidate_ports.append(saved_port)
    if port not in candidate_ports:
        candidate_ports.append(port)
    for cp in candidate_ports:
        candidate_url = f"http://{host}:{cp}"
        if _server_alive(candidate_url):
            open_app_window(candidate_url)
            return

    try:
        httpd, _ = srv.start_server_thread(host, port)
        actual_port = int(httpd.server_address[1])
        url = f"http://{host}:{actual_port}"
        _write_runtime_state(host, actual_port)
        try:
            vm.sync_vam_port_if_integrated()
        except Exception:
            pass
    except Exception as e:
        _show_error_dialog(
            "VAM Assistant — Startup Error",
            f"Failed to start local server on {host}:\n{e}",
        )
        return

    open_app_window(url)

    try:
        import pystray
    except ImportError:
        # Fallback if pystray is unavailable
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            httpd.shutdown()
            httpd.server_close()
        return

    tray_holder: dict[str, object] = {"tray": None}

    def _trigger_shutdown() -> None:
        _clear_runtime_state()
        t = tray_holder.get("tray")
        if t is not None:
            try:
                t.stop()
            except Exception:
                pass
        try:
            httpd.shutdown()
            httpd.server_close()
        except Exception:
            pass
        os._exit(0)

    srv.set_shutdown_callback(_trigger_shutdown)
    srv.set_reopen_callback(lambda: open_app_window(url))

    def on_open(icon, item):
        open_app_window(url)

    def on_open_inbox(icon, item):
        if vm.INBOX_DIR:
            os.makedirs(vm.INBOX_DIR, exist_ok=True)
            os.startfile(vm.INBOX_DIR)

    def on_offload(icon, item):
        try:
            if vm.is_configured():
                with srv.OP_LOCK:
                    vm.unmount_all()
        except Exception:
            pass

    def on_quit(icon, item):
        _trigger_shutdown()

    menu = pystray.Menu(
        pystray.MenuItem("Open VAM Assistant", on_open, default=True),
        pystray.MenuItem("Open Install_New_Mods Folder", on_open_inbox),
        pystray.MenuItem("Offload All Mounted", on_offload),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit VAM Assistant", on_quit),
    )

    tray = pystray.Icon("VAMAssistant", _load_tray_image(), "VAM Assistant — by Saimairu", menu)
    tray_holder["tray"] = tray
    tray.run()


if __name__ == "__main__":
    main()
