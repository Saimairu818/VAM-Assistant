"""Smoke tests for VAM Assistant v1.2.4."""

from __future__ import annotations

import json
import os
import re
import socket
import sys
import threading
import urllib.parse
import urllib.request

PROJ_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(PROJ_ROOT, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import server as srv  # noqa: E402


def test_old_chromium_compat() -> None:
    html_path = os.path.join(SRC_DIR, "web", "index.html")
    html = open(html_path, "r", encoding="utf-8").read()
    for bad in ("??", "?.", "confirm(", "aspect-ratio"):
        assert html.count(bad) == 0, f"Found incompatible token {bad!r} in index.html"
    for required in (
        "<title>VAM Assistant</title>",
        'id="categorySelect"',
        'id="pageJumpSelect"',
        'id="btnBackTop"',
        'id="btnLangToggle"',
        'id="scanProgressBanner"',
        'id="onboardingCard"',
        'id="btnOnboardFullVault"',
        'id="btnOnboardSceneVault"',
        'id="btnOnboardIntegrate"',
        'id="obStep1Wrap"',
        'id="obStep2Wrap"',
        'id="btnTutorialModal"',
        'id="tourBackdrop"',
        'id="tourSpotlight"',
        'id="tourPopover"',
        'id="btnTourNext"',
        'id="btnBatchMode"',
        'id="batchBar"',
        'id="btnBatchApply"',
        'id="btnRefreshApp"',
        'id="viewModeSelect"',
        'id="cfgThemeSelect"',
        'id="cfgScaleSelect"',
        'id="cfgVaultDir"',
        'id="cfgInboxDir"',
        'id="btnRelocateDirs"',
        'id="obVaultDir"',
        'id="obInboxDir"',
        'id="obAutoOffload"',
        'id="btnPickInboxFiles"',
        'id="btnSettingsTabFeatures"',
        'id="btnSettingsTabUI"',
        'id="settingsTabFeatures"',
        'id="settingsTabUI"',
        'id="btnMaintPanel"',
        'id="maintPanel"',
        'href="/favicon.ico"',
        'class="app-logo"',
        'id="imgModalBg"',
        'id="imgModalEl"',
        'id="btnImgZoom"',
        'id="inboxDlProgress"',
        'id="hubConsentModalBg"',
        'id="btnHubConsentAgree"',
        'id="updateBanner"',
        'id="btnSelfUpdate"',
        'id="btnSettingsSelfUpdate"',
        'id="changelogModalBg"',
        'id="btnCheckUpdate"',
        'id="btnViewChangelog"',
        'id="btnLaunchPanel"',
        'id="launchPanel"',
        'id="btnLaunchVamNow"',
        'id="sessionPluginList"',
        'id="btnSavePreset"',
        'id="btnBackFromLaunch"',
        'id="cfgCloseActionSelect"',
        'id="cfgProxyUrl"',
        'data-lang="zh-CN"',
        'id="libDepsProgressBox"',
        'id="sidebar"',
        'id="btnToggleSidebar"',
        'id="offloadPkgModalBg"',
        'id="btnOffloadPkgConfirm"',
        'id="btnExitApp"',
        'id="exitModalBg"',
        'class="btn-launch-hero"',
    ):
        assert required in html, f"Missing required element {required!r}"
    print("PASS: old-Chromium compatibility & v1.2.4 UI elements check")


def test_endpoints() -> None:
    httpd = srv.ThreadingHTTPServer(("127.0.0.1", 0), srv.VaultHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        checks = [
            ("/", "text/html"),
            ("/favicon.ico", "image/x-icon"),
            ("/assets/icon.png", "image/png"),
            ("/api/config", "application/json"),
            ("/api/download_progress", "application/json"),
            ("/api/lib_deps_progress", "application/json"),
            ("/api/check_update", "application/json"),
            ("/api/self_update_progress", "application/json"),
            ("/api/stats", "application/json"),
        ]
        if srv.vm.is_configured():
            checks.extend([
                ("/api/inbox", "application/json"),
                ("/api/scenes?tag=scene&page=1&page_size=12", "application/json"),
                ("/api/scenes?tag=character&page=1&page_size=12", "application/json"),
                ("/api/scenes?tag=clothing&page=1&page_size=12", "application/json"),
                ("/api/scenes?tag=hair&page=1&page_size=12", "application/json"),
                ("/api/scenes?tag=assets&page=1&page_size=12", "application/json"),
                ("/api/scenes?tag=favorites&page=1&page_size=12", "application/json"),
                ("/api/creators?tag=all_vault", "application/json"),
                ("/api/profiles?page=1&page_size=12", "application/json"),
                ("/api/library_deps?page=1&page_size=10", "application/json"),
                ("/api/maintenance/scan", "application/json"),
                ("/api/launchers", "application/json"),
                ("/api/session_presets", "application/json"),
                ("/api/session_preset?name=Plugins_UserDefaults.vap", "application/json"),
                ("/api/keybindings_data", "application/json"),
                ("/api/available_plugins", "application/json"),
            ])
        for path, expected_ct in checks:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=20) as r:
                body = r.read()
                ct = r.headers.get("Content-Type", "")
                assert r.status == 200, f"{path} returned {r.status}"
                assert expected_ct in ct, f"{path} unexpected Content-Type: {ct}"
                if expected_ct == "application/json":
                    data = json.loads(body.decode("utf-8"))
                    if path == "/api/config":
                        assert "detected_vam_root" in data, "Missing detected_vam_root in /api/config"
                        assert "tutorial_seen" in data, "Missing tutorial_seen in /api/config"
                        for ck in ("theme", "ui_scale", "view_mode", "vault_dir", "inbox_dir", "vamhub_consent", "app_version", "last_seen_version", "changelog", "close_action", "nav_pos", "proxy_url"):
                            assert ck in data, f"Missing {ck!r} in /api/config"
                        assert data["app_version"] == "v1.2.4", f"Unexpected app_version: {data['app_version']!r}"
                    elif path == "/api/check_update":
                        assert data.get("current_version") == "v1.2.4" and "has_update" in data, f"Invalid /api/check_update payload: {data}"
                    elif path == "/api/download_progress":
                        assert data.get("ok") is True and "running" in data, "Invalid /api/download_progress payload"
                    elif path == "/api/stats" and data.get("is_configured"):
                        for k in ("scan_progress", "active_vaultable_count", "active_scene_count", "tutorial_seen"):
                            assert k in data, f"Missing {k!r} in /api/stats"
                    elif path == "/api/scenes?tag=scene&page=1&page_size=12" and data.get("items"):
                        first_uid = data["items"][0]["uid"]
                        dep_url = f"http://127.0.0.1:{port}/api/package_deps?uid={urllib.parse.quote(first_uid, safe='')}"
                        with urllib.request.urlopen(dep_url, timeout=20) as dr:
                            dbody = dr.read()
                            assert dr.status == 200, f"/api/package_deps returned {dr.status}"
                            ddata = json.loads(dbody.decode("utf-8"))
                            assert ddata.get("ok") is True
                            print(f"PASS: GET /api/package_deps -> 200 ({len(dbody)} bytes)")
                    elif path == "/api/profiles?page=1&page_size=12" and data.get("items"):
                        first_rel = data["items"][0]["rel_path"]
                        pdep_url = f"http://127.0.0.1:{port}/api/profile_deps?rel={urllib.parse.quote(first_rel, safe='')}"
                        with urllib.request.urlopen(pdep_url, timeout=20) as pr:
                            pbody = pr.read()
                            assert pr.status == 200, f"/api/profile_deps returned {pr.status}"
                            pdata = json.loads(pbody.decode("utf-8"))
                            assert pdata.get("ok") is True
                            for pk in ("active", "vault_mounted", "vault_unmounted", "missing", "older"):
                                assert pk in pdata, f"Missing {pk!r} in /api/profile_deps"
                            print(f"PASS: GET /api/profile_deps -> 200 ({len(pbody)} bytes)")
                print(f"PASS: GET {path} -> 200 ({len(body)} bytes)")
        # Regression test: POST /api/play when VaM is not running must return ok=True + vam_not_running=True
        orig_running = srv.vm.is_vam_running
        try:
            srv.vm.is_vam_running = lambda: False
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/play",
                data=json.dumps({"uid": "Test.Scene.1", "scene_path": "Saves/scene/test.json"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as pr:
                assert pr.status == 200
                pdata = json.loads(pr.read().decode("utf-8"))
                assert pdata.get("ok") is True and pdata.get("vam_not_running") is True, f"Unexpected /api/play payload: {pdata}"
            print("PASS: POST /api/play (VaM stopped -> ok=True, vam_not_running=True)")
        finally:
            srv.vm.is_vam_running = orig_running
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_port_fallback() -> None:
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        blocker.bind(("127.0.0.1", 0))
        blocker.listen(1)
        busy_port = blocker.getsockname()[1]
        httpd, actual_port = srv.bind_http_server("127.0.0.1", busy_port)
        try:
            assert actual_port != busy_port, f"Expected fallback port different from {busy_port}"
            assert srv.vm.get_active_port() == actual_port, "vm.get_active_port() did not match bound port"
            print(f"PASS: port fallback ({busy_port} busy -> {actual_port})")
        finally:
            httpd.server_close()
    finally:
        blocker.close()
        srv.vm.set_active_port(0)


def test_i18n_hygiene() -> None:
    html_path = os.path.join(SRC_DIR, "web", "index.html")
    vm_path = os.path.join(SRC_DIR, "vault_manager.py")
    bad_tokens = ("嘅", "唔", "喺", "撳", "睇", "搵", "揀", "慳", "呢個", "搬返", "玩完", "一次過")
    for p in (
        html_path,
        vm_path,
        os.path.join(PROJ_ROOT, "README.zh-TW.md"),
        os.path.join(PROJ_ROOT, "README.zh-CN.md"),
    ):
        txt = open(p, "r", encoding="utf-8").read()
        for tok in bad_tokens:
            assert tok not in txt, f"Found Cantonese token {tok!r} in {p}"

    html = open(html_path, "r", encoding="utf-8").read()
    m = re.search(
        r"const I18N = \{\s*zh: \{(.*?)\n      \},\s*'zh-CN': \{(.*?)\n      \},\s*en: \{(.*?)\n      \}\s*\};",
        html,
        re.S,
    )
    assert m is not None, "Could not parse I18N blocks (zh, zh-CN, en) in index.html"
    zh_keys = set(re.findall(r"^\s*([a-zA-Z0-9_]+)\s*:", m.group(1), re.M))
    cn_keys = set(re.findall(r"^\s*([a-zA-Z0-9_]+)\s*:", m.group(2), re.M))
    en_keys = set(re.findall(r"^\s*([a-zA-Z0-9_]+)\s*:", m.group(3), re.M))
    assert zh_keys == cn_keys == en_keys, (
        f"I18N mismatch: zh-en={sorted(zh_keys ^ en_keys)}, zh-cn={sorted(zh_keys ^ cn_keys)}"
    )
    # Truncation guard: ensure UTF-16 surrogate-pair emojis never drop trailing chars in zh-CN
    zh_map = dict(re.findall(r"^\s*([a-zA-Z0-9_]+):\s*'([^']*)'", m.group(1), re.M))
    cn_map = dict(re.findall(r"^\s*([a-zA-Z0-9_]+):\s*'([^']*)'", m.group(2), re.M))
    assert cn_map.get("unmountBtn", "").endswith("全部卸载"), f"Truncated unmountBtn: {cn_map.get('unmountBtn')!r}"
    for k, zv in zh_map.items():
        if k == "googleSearch":
            continue
        cv = cn_map.get(k, "")
        assert len(cv) >= len(zv) - 2, f"Possible zh-CN truncation for {k}: zh={zv!r} cn={cv!r}"
    print(f"PASS: I18N hygiene (0 Cantonese tokens, {len(zh_keys)}/{len(cn_keys)}/{len(en_keys)} zh/zh-CN/en keys in sync, no truncation)")


def test_cn_support() -> None:
    vm = srv.vm
    assert vm._normalize_proxy_url("") == ""
    assert vm._normalize_proxy_url("http://127.0.0.1:7890") == "http://127.0.0.1:7890"
    assert vm._normalize_proxy_url("https://proxy.example:8443") == "https://proxy.example:8443"
    for bad_proxy in ("file:///C:/test", "127.0.0.1:7890", "ftp://proxy:21"):
        try:
            vm._normalize_proxy_url(bad_proxy)
            raise AssertionError(f"Expected ValueError for proxy {bad_proxy!r}")
        except ValueError:
            pass

    prev_lang = vm.CONFIG.get("lang")
    try:
        vm.CONFIG["lang"] = "zh-CN"
        assert "cn.bing.com" in vm._google_search_url("Creator.Pkg.1")
        vm.CONFIG["lang"] = "zh"
        assert "www.google.com" in vm._google_search_url("Creator.Pkg.1")
        vm.CONFIG["lang"] = "en"
        assert "www.google.com" in vm._google_search_url("Creator.Pkg.1")
    finally:
        vm.CONFIG["lang"] = prev_lang

    for entry in vm.CHANGELOG:
        for k in ("zh", "zh-CN", "en"):
            assert k in entry and entry[k], f"Missing {k!r} in CHANGELOG {entry.get('version')}"
    print("PASS: Mainland China support (zh-CN changelog, Bing fallback, HTTP proxy validation)")


def test_hub_download_guards() -> None:
    import tempfile

    vm = srv.vm
    ok_url = "https://hub.virtamate.com/resources/94/version/81668/download?file=519338"
    ok_cdn = "https://1424104733.rsc.cdn77.org/internal_data/attachments/45/45183-test.data"
    assert vm._validate_hub_download_url(ok_url) == ok_url
    assert vm._validate_hub_download_url(ok_cdn) == ok_cdn
    for bad_url in (
        "http://hub.virtamate.com/resources/94/version/81668/download?file=519338",
        "https://1424104733.rsc.cdn77.org/other/path.var",
        "https://example.com/a.var",
        "file:///C:/Windows/System32/cmd.exe",
    ):
        try:
            vm._validate_hub_download_url(bad_url)
            raise AssertionError(f"Expected ValueError for {bad_url!r}")
        except ValueError:
            pass

    assert vm._sanitize_var_filename("AcidBubbles.Timeline.291.var") == "AcidBubbles.Timeline.291.var"
    assert vm._sanitize_var_filename("作者.中文場景.1.var") == "作者.中文場景.1.var"
    assert vm._sanitize_var_filename("../../evil/Creator.Pkg.1.var") == "Creator.Pkg.1.var"
    for bad_fn in ("not_a_var.exe", "..var", ".var", ""):
        try:
            vm._sanitize_var_filename(bad_fn)
            raise AssertionError(f"Expected ValueError for {bad_fn!r}")
        except ValueError:
            pass

    prev_consent = vm.CONFIG.get("vamhub_consent", False)
    try:
        vm.CONFIG["vamhub_consent"] = False
        with tempfile.TemporaryDirectory() as tmp:
            res = vm.download_hub_dep_to_inbox(
                dep="AcidBubbles.Timeline.latest",
                download_url=ok_url,
                confirm_consent=False,
                target_dir=tmp,
            )
            assert res.get("ok") is False and res.get("needs_consent") is True, f"Unexpected result: {res}"
    finally:
        vm.CONFIG["vamhub_consent"] = prev_consent
    print("PASS: hub download URL/filename/consent guards")


def test_version_compare() -> None:
    pv = srv.vm._parse_version_tuple
    assert pv("v1.1.1") > pv("v1.1"), "v1.1.1 should be > v1.1"
    assert pv("v1.2.0") > pv("v1.1.1"), "v1.2.0 should be > v1.1.1"
    assert pv("v1.1.1.0") == pv("v1.1.1"), "v1.1.1.0 should equal v1.1.1"
    assert pv("v2.0") > pv("v1.2.0"), "v2.0 should be > v1.2.0"
    print("PASS: version comparison check")


def test_session_preset_logic() -> None:
    vm = srv.vm
    assert vm.DEFAULT_SESSION_PRESET == "Plugins_UserDefaults.vap"
    assert vm._sanitize_vap_name("Plugins_VR") == "Plugins_VR.vap"
    assert vm._sanitize_vap_name("Plugins_default.vap") == "Plugins_default.vap"
    for bad in ("../evil.vap", "a/b.vap", "..vap", ".vap", ""):
        try:
            vm._sanitize_vap_name(bad)
            raise AssertionError(f"Expected ValueError for {bad!r}")
        except ValueError:
            pass

    sample_vap = {
        "setUnlistedParamsToDefault": "true",
        "storables": [
            {"id": "CoreControl", "hidden": "false"},
            {
                "id": "PluginManager",
                "plugins": {
                    "plugin#0": "A.First.1:/Custom/Scripts/First.cslist",
                    "plugin#1": "B.Second.1:/Custom/Scripts/Second.cslist",
                },
            },
            {"id": "plugin#0_First.Main", "enabled": "true", "pluginLabel": "First"},
            {"id": "plugin#1_Second.Main", "enabled": "true", "pluginLabel": "Second", "Speed": "0.5"},
            {"id": "plugin#1_Second.Extra", "enabled": "true", "Pulse": "true"},
        ],
    }
    plugins, _ = vm._parse_vap_plugins(sample_vap)
    assert len(plugins) == 2 and len(plugins[1]["storables"]) == 2
    # Drop plugin#0 and rebuild -> plugin#1 must re-index cleanly to plugin#0
    rebuilt = vm._rebuild_vap_from_plugins(sample_vap, [plugins[1]])
    p2, _ = vm._parse_vap_plugins(rebuilt)
    assert len(p2) == 1 and p2[0]["slot"] == "plugin#0"
    assert [s["id"] for s in p2[0]["storables"]] == ["plugin#0_Second.Main", "plugin#0_Second.Extra"]
    assert p2[0]["storables"][1]["Pulse"] == "true"

    # ensure_bridge_in_vap: inject -> idempotent -> re_enable
    inj, status1 = vm.ensure_bridge_in_vap(rebuilt)
    assert status1 == "injected"
    _, status2 = vm.ensure_bridge_in_vap(inj)
    assert status2 == "already_present"
    inj_plugins, _ = vm._parse_vap_plugins(inj)
    inj_plugins[-1]["enabled"] = False
    inj_plugins[-1]["storables"][0]["enabled"] = "false"
    disabled_vap = vm._rebuild_vap_from_plugins(inj, inj_plugins)
    reen, status3 = vm.ensure_bridge_in_vap(disabled_vap)
    assert status3 == "re_enabled"
    reen_plugins, _ = vm._parse_vap_plugins(reen)
    assert reen_plugins[-1]["enabled"] is True

    # Static .cs schema parser
    cs_sample = '''
    namespace MyNS {
        public class DemoPlugin : MVRScript {
            void Init() {
                var b = new JSONStorableBool("Show Log", false);
                var f = new JSONStorableFloat("Scale Modifier", 1.0f, OnChange, 0f, 5f, false);
                var c = new JSONStorableColor("Tint", HSVColor.red);
                var ch = new JSONStorableStringChooser("Mode", new List<string> { "Fast", "Quality" }, "Fast", "Mode");
                var s = new JSONStorableString("Title", "Hello");
            }
        }
    }
    '''
    schema = vm._parse_cs_schema_text(cs_sample)
    assert "MyNS.DemoPlugin" in schema["storable_classes"]
    assert schema["params"]["Show Log"]["type"] == "bool"
    assert schema["params"]["Scale Modifier"]["min"] == 0.0 and schema["params"]["Scale Modifier"]["max"] == 5.0
    assert schema["params"]["Tint"]["type"] == "color"
    assert schema["params"]["Mode"]["choices"] == ["Fast", "Quality"]
    assert schema["params"]["Title"]["default"] == "Hello"
    print("PASS: session preset re-index, bridge inject & .cs schema parser")


def test_unmount_package_guard() -> None:
    import sqlite3
    import tempfile

    vm = srv.vm
    orig_vault, orig_mounted, orig_db = vm.VAULT_DIR, vm.MOUNTED_DIR, vm.DB_PATH
    try:
        with tempfile.TemporaryDirectory() as tmp:
            vdir = os.path.join(tmp, "vault")
            mdir = os.path.join(tmp, "mounted")
            dbp = os.path.join(tmp, "test.db")
            os.makedirs(vdir)
            os.makedirs(mdir)
            vm.VAULT_DIR, vm.MOUNTED_DIR, vm.DB_PATH = vdir, mdir, dbp
            conn = vm.get_conn()
            # Case 1: genuine hardlink -> must unlink safely
            v1 = os.path.join(vdir, "A.Scene.1.var")
            m1 = os.path.join(mdir, "A.Scene.1.var")
            open(v1, "wb").write(b"fakevar1")
            os.link(v1, m1)
            # Case 2: standalone copy (st_nlink == 1) -> must REFUSE to unlink
            v2 = os.path.join(vdir, "B.Dep.1.var")
            m2 = os.path.join(mdir, "B.Dep.1.var")
            open(v2, "wb").write(b"fakevar2")
            open(m2, "wb").write(b"fakevar2-copy")
            conn.execute(
                "INSERT INTO packages (uid, creator, pkg_name, pkg_key, version, location, rel_path, size_bytes, mtime, scenes_json, deps_json, is_mounted, tag, category) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("A.Scene.1", "A", "Scene", "a.scene", 1, "vault", "A.Scene.1.var", 8, 0.0, "[]", '["B.Dep.1"]', 1, "scene", "Scene"),
            )
            conn.execute(
                "INSERT INTO packages (uid, creator, pkg_name, pkg_key, version, location, rel_path, size_bytes, mtime, scenes_json, deps_json, is_mounted, tag, category) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("B.Dep.1", "B", "Dep", "b.dep", 1, "vault", "B.Dep.1.var", 8, 0.0, "[]", "[]", 1, "scene", "Scene"),
            )
            conn.commit()
            conn.close()

            res = vm.unmount_package("A.Scene.1", include_deps=True)
            assert res["ok"] is True
            assert res["unmounted_count"] == 1 and "A.Scene.1" in res["unmounted"]
            assert not os.path.exists(m1) and os.path.exists(v1), "Hardlink removed, vault kept"
            assert os.path.exists(m2), "Must NOT unlink standalone non-hardlink copy"
            assert len(res["skipped_unsafe"]) == 1
    finally:
        vm.VAULT_DIR, vm.MOUNTED_DIR, vm.DB_PATH = orig_vault, orig_mounted, orig_db
    print("PASS: unmount_package hardlink safety guard")


def test_self_update_guards() -> None:
    import vault_manager as vm

    assert vm.is_valid_release_exe_url(
        "https://github.com/Saimairu818/VAM-Assistant/releases/download/v1.2.1/VAM-Assistant-v1.2.1.exe"
    )
    assert not vm.is_valid_release_exe_url("http://github.com/Saimairu818/VAM-Assistant/releases/download/v1.2.1/VAM-Assistant-v1.2.1.exe")
    assert not vm.is_valid_release_exe_url("https://evil.example/Saimairu818/VAM-Assistant/releases/download/v1.2.1/VAM-Assistant-v1.2.1.exe")
    assert not vm.is_valid_release_exe_url("https://github.com/other/repo/releases/download/v1.2.1/app.exe")
    assert not vm.is_valid_release_exe_url("https://github.com/Saimairu818/VAM-Assistant/releases/download/v1.2.1/source.zip")

    assert vm.resolve_self_update_target_exe(r"C:\Tools\VAM-Assistant-v1.2.0.exe", "VAM-Assistant-v1.2.1.exe") == r"C:\Tools\VAM-Assistant-v1.2.1.exe"
    assert vm.resolve_self_update_target_exe(r"C:\Tools\VAM-Assistant.exe", "VAM-Assistant-v1.2.1.exe") == r"C:\Tools\VAM-Assistant.exe"

    res = vm.start_self_update()
    assert res["ok"] is False and "standalone" in res["error"].lower()

    # End-to-end PowerShell updater script test (versioned rename + in-place replace)
    if os.name == "nt":
        import shutil
        import subprocess
        import tempfile

        ps_exe = shutil.which("powershell.exe") or "powershell.exe"
        with tempfile.TemporaryDirectory() as tmp:
            # Case 1: versioned upgrade (VAM-Assistant-v1.2.1.exe -> VAM-Assistant-v1.2.2.exe)
            cur1 = os.path.join(tmp, "VAM-Assistant-v1.2.1.exe")
            tgt1 = os.path.join(tmp, "VAM-Assistant-v1.2.2.exe")
            stg1 = tgt1 + ".updating"
            ps1_1 = os.path.join(tmp, "upd1.ps1")
            open(cur1, "wb").write(b"MZ_OLD_EXE")
            open(stg1, "wb").write(b"MZ_NEW_EXE")
            open(ps1_1, "w", encoding="utf-8-sig").write(vm._SELF_UPDATE_PS_SCRIPT)
            p1 = subprocess.Popen(
                [ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                 "-File", ps1_1, "-OldPid", "999999", "-CurrentExe", cur1, "-StagedExe", stg1, "-TargetExe", tgt1, "-SkipLaunch"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=vm.SELF_UPDATE_CREATION_FLAGS, close_fds=True,
            )
            assert p1.wait(timeout=15) == 0
            assert os.path.isfile(tgt1) and open(tgt1, "rb").read() == b"MZ_NEW_EXE", "Target EXE not swapped"
            assert not os.path.exists(cur1), "Old versioned EXE was not removed"
            assert not os.path.exists(stg1), "Staged .updating file was not moved"
            assert not os.path.exists(ps1_1), "Updater .ps1 did not self-delete"

            # Case 2: in-place replace (VAM-Assistant.exe -> VAM-Assistant.exe)
            cur2 = os.path.join(tmp, "VAM-Assistant.exe")
            stg2 = cur2 + ".updating"
            ps1_2 = os.path.join(tmp, "upd2.ps1")
            open(cur2, "wb").write(b"MZ_OLD_INPLACE")
            open(stg2, "wb").write(b"MZ_NEW_INPLACE")
            open(ps1_2, "w", encoding="utf-8-sig").write(vm._SELF_UPDATE_PS_SCRIPT)
            p2 = subprocess.Popen(
                [ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                 "-File", ps1_2, "-OldPid", "999999", "-CurrentExe", cur2, "-StagedExe", stg2, "-TargetExe", cur2, "-SkipLaunch"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=vm.SELF_UPDATE_CREATION_FLAGS, close_fds=True,
            )
            assert p2.wait(timeout=15) == 0
            assert os.path.isfile(cur2) and open(cur2, "rb").read() == b"MZ_NEW_INPLACE", "In-place EXE not swapped"
            assert not os.path.exists(stg2), "In-place staged file was not moved"
            assert not os.path.exists(ps1_2), "In-place updater .ps1 did not self-delete"

    print("PASS: self-updater URL, target path, frozen guards & real PowerShell swap")


if __name__ == "__main__":
    test_old_chromium_compat()
    test_i18n_hygiene()
    test_cn_support()
    test_port_fallback()
    test_version_compare()
    test_hub_download_guards()
    test_self_update_guards()
    test_session_preset_logic()
    test_unmount_package_guard()
    test_endpoints()
    print("ALL VAM ASSISTANT v1.2.4 SMOKE TESTS PASSED!")
