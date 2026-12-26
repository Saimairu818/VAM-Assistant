"""Smoke tests for VAM Assistant v1.3.2."""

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
        'id="btnOnboardSkipVault"',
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
        'id="extractPresetModalBg"',
        'id="deleteModalBg"',
        'id="btnBatchDelete"',
        'class="btn-launch-hero"',
    ):
        assert required in html, f"Missing required element {required!r}"
    print("PASS: old-Chromium compatibility & v1.3.2 UI elements check")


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
                        for ck in ("theme", "ui_scale", "view_mode", "vault_dir", "inbox_dir", "vamhub_consent", "app_version", "last_seen_version", "changelog", "close_action", "nav_pos", "proxy_url", "onboarding_vault_skipped"):
                            assert ck in data, f"Missing {ck!r} in /api/config"
                        assert data["app_version"] == "v1.3.2", f"Unexpected app_version: {data['app_version']!r}"
                    elif path == "/api/check_update":
                        assert data.get("current_version") == "v1.3.2" and "has_update" in data, f"Invalid /api/check_update payload: {data}"
                    elif path == "/api/download_progress":
                        assert data.get("ok") is True and "running" in data, "Invalid /api/download_progress payload"
                    elif path == "/api/stats" and data.get("is_configured"):
                        for k in ("scan_progress", "active_vaultable_count", "active_scene_count", "tutorial_seen", "onboarding_vault_skipped"):
                            assert k in data, f"Missing {k!r} in /api/stats"
                    elif path == "/api/scenes?tag=scene&page=1&page_size=12" and data.get("items"):
                        first_item = data["items"][0]
                        assert first_item.get("location") in ("vault", "active"), f"Missing location in /api/scenes item: {first_item}"
                        first_uid = first_item["uid"]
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

    import ssl
    ctx = srv.vm._get_ssl_context()
    assert isinstance(ctx, ssl.SSLContext) and ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.cert_store_stats().get("x509_ca", 0) > 0, "Expected CA certs loaded into SSL context"
    print(f"PASS: SSL context CA bundle loaded ({ctx.cert_store_stats()['x509_ca']} CA certs)")


def test_scene_preset_extractor() -> None:
    import tempfile
    import zipfile

    vm = srv.vm
    orig_vam_root = vm.VAM_ROOT
    orig_active = vm.ACTIVE_DIR
    orig_vault = vm.VAULT_DIR
    orig_profile_dirs = list(vm.PROFILE_DIRS)
    orig_find = vm._find_package_file
    with tempfile.TemporaryDirectory() as tmp:
        try:
            vm.VAM_ROOT = tmp
            vm.ACTIVE_DIR = os.path.join(tmp, "AddonPackages")
            vm.VAULT_DIR = os.path.join(tmp, "AddonPackages_Vault")
            vm.PROFILE_DIRS = [os.path.join(tmp, "Custom", "Atom", "Person", "Appearance")]
            os.makedirs(vm.ACTIVE_DIR, exist_ok=True)
            os.makedirs(vm.VAULT_DIR, exist_ok=True)

            # Build synthetic .var scene with Person (posed hip) + ParentLinked CUA + PhysicsLink CUA (ignored) + SELF:/ refs
            scene_json = {
                "atoms": [
                    {
                        "id": "Heroine",
                        "type": "Person",
                        "storables": [
                            {"id": "control", "position": {"x": 0, "y": 0, "z": 0}},
                            {
                                "id": "hip",
                                "rootPosition": {"x": "0", "y": "1.0", "z": "0"},
                                "rootRotation": {"x": "0", "y": "0", "z": "0"},
                            },
                            {"id": "abdomen", "position": {"x": "0", "y": "0.1", "z": "0"}, "rotation": {"x": "0", "y": "0", "z": "0"}},
                            {"id": "abdomen2", "position": {"x": "0", "y": "0.1", "z": "0"}, "rotation": {"x": "0", "y": "0", "z": "0"}},
                            {"id": "chest", "position": {"x": "0", "y": "0.1", "z": "0"}, "rotation": {"x": "0", "y": "0", "z": "0"}},
                            {"id": "neck", "position": {"x": "0", "y": "0.2", "z": "0"}, "rotation": {"x": "0", "y": "0", "z": "0"}},
                            {"id": "head", "position": {"x": "0", "y": "0.1", "z": "0"}, "rotation": {"x": "0", "y": "0", "z": "0"}},
                            {"id": "PluginManager", "plugins": {"plugin#0": "SELF:/Custom/Scripts/SomePlugin.cs"}},
                            {"id": "plugin#0_SomePlugin", "enabled": "true"},
                            {
                                "id": "geometry",
                                "character": "Female Custom",
                                "clothing": [
                                    {"id": "TestMaker.Outfit.1:/Custom/Clothing/Female/Dress.vam", "internalId": "TestMaker:Dress", "enabled": "true"}
                                ],
                                "hair": [
                                    {"id": "HairMaker.Long.1:/Custom/Hair/Female/LongHair.vam", "internalId": "HairMaker:LongHair", "enabled": "true"}
                                ],
                                "morphs": [
                                    {"uid": "SELF:/Custom/Atom/Person/Morphs/female/HeroFace.vmi", "name": "HeroFace", "value": "0.85"},
                                ],
                            },
                            {"id": "skin", "Diffuse Color": {"h": 0, "s": 0, "v": 1}},
                            {"id": "HairMaker:LongHairSim", "enabled": "true"},
                            {"id": "TestMaker:DressMaterialCombined", "url": "SELF:/Custom/Textures/dress.png"},
                        ],
                    },
                    {
                        "id": "CUA_HeroHair",
                        "type": "CustomUnityAsset",
                        "containerPosition": {"x": "0.0", "y": "1.65", "z": "0.02"},
                        "containerRotation": {"x": "0", "y": "0", "z": "0"},
                        "storables": [
                            {"id": "control", "linkTo": "Heroine:head", "positionState": "ParentLink", "rotationState": "ParentLink"},
                            {"id": "asset", "assetUrl": "SELF:/Custom/Assets/hair.assetbundle"},
                        ],
                    },
                    {
                        "id": "CUA_PhysicsIgnored",
                        "type": "CustomUnityAsset",
                        "storables": [
                            {"id": "control", "linkTo": "Heroine:rHand", "positionState": "PhysicsLink", "rotationState": "PhysicsLink"},
                            {"id": "asset", "assetUrl": "SELF:/Custom/Assets/prop.assetbundle"},
                        ],
                    },
                ]
            }
            var_path = os.path.join(vm.VAULT_DIR, "Author.HeroScene.1.var")
            with zipfile.ZipFile(var_path, "w") as zf:
                zf.writestr("Saves/scene/HeroScene.json", json.dumps(scene_json))
                zf.writestr("Saves/scene/HeroScene.jpg", b"\xff\xd8\xff\xe0MOCKJPG")

            vm._find_package_file = lambda uid: (var_path, {"uid": uid, "location": "vault", "rel_path": "Author.HeroScene.1.var", "thumb_entry": "Saves/scene/HeroScene.jpg"})

            # 0. Unity Euler <-> Quaternion round-trip (normal + gimbal lock)
            for test_ang in ((12.5, 47.0, 330.0), (90.0, 25.0, 0.0), (270.0, 140.0, 0.0), (355.0, 0.5, 2.0)):
                q1 = vm._unity_euler_to_quat(*test_ang)
                e_rt = vm._quat_to_unity_euler(q1)
                q2 = vm._unity_euler_to_quat(*e_rt)
                dot = abs(sum(a * b for a, b in zip(q1, q2)))
                assert dot > 0.99999, f"Euler round-trip failed for {test_ang}: got {e_rt}, dot={dot}"

            # 1. Inspect scene persons (strictly ParentLink CUA only!)
            info = vm.inspect_scene_persons("Author.HeroScene.1", "Saves/scene/HeroScene.json")
            assert info["ok"] is True and len(info["persons"]) == 1
            p0 = info["persons"][0]
            assert p0["atom_id"] == "Heroine" and p0["gender"] == "female"
            assert len(p0["linked_cuas"]) == 1 and p0["linked_cuas"][0]["id"] == "CUA_HeroHair"
            assert p0["linked_cuas"][0]["link_rb"] == "head"
            assert len(p0["custom_morphs"]) == 1 and p0["custom_morphs"][0]["name"] == "HeroFace"
            assert p0["person_plugins"] == ["SomePlugin.cs"]

            # 2. Build .vap (include_clothing=True vs False)
            person_atom = scene_json["atoms"][0]
            vap_full = vm._build_vap_from_person(person_atom, "Author.HeroScene.1", include_clothing=True)
            sids_full = {s["id"] for s in vap_full["storables"]}
            assert "geometry" in sids_full and "skin" in sids_full
            assert "HairMaker:LongHairSim" in sids_full and "TestMaker:DressMaterialCombined" in sids_full
            assert "control" not in sids_full and "hip" not in sids_full and "PluginManager" not in sids_full and "plugin#0_SomePlugin" not in sids_full
            assert "SELF:/" not in json.dumps(vap_full), "SELF:/ was not rewritten in full .vap"
            assert "Author.HeroScene.1:/Custom/Textures/dress.png" in json.dumps(vap_full)

            vap_look = vm._build_vap_from_person(person_atom, "Author.HeroScene.1", include_clothing=False)
            sids_look = {s["id"] for s in vap_look["storables"]}
            assert "HairMaker:LongHairSim" in sids_look
            assert "TestMaker:DressMaterialCombined" not in sids_look
            geom_look = next(s for s in vap_look["storables"] if s["id"] == "geometry")
            assert geom_look["clothing"] == [], "Clothing should be stripped when include_clothing=False"

            # 3. Full offline ParentLink CUA extraction (no VaM needed!) + thumbnail naming (Preset_<Name>.jpg)
            off_res = vm.extract_scene_preset_cua_offline(
                "Author.HeroScene.1",
                "Saves/scene/HeroScene.json",
                "Heroine",
                "HeroineOff",
                include_clothing=True,
                trigger_mode="auto",
                overwrite=True,
            )
            assert off_res["ok"] is True and off_res["mode"] == "cua_offline" and off_res["cua_count"] == 1
            vap_fp = os.path.join(tmp, off_res["vap_rel_path"].replace("/", os.sep))
            jpg_fp = os.path.splitext(vap_fp)[0] + ".jpg"
            assert os.path.isfile(vap_fp), "Missing extracted .vap"
            assert os.path.isfile(jpg_fp), "Expected Preset_<Name>.jpg (without .vap) for VaM browser"
            assert not os.path.exists(vap_fp + ".jpg"), "Should NOT write Preset_<Name>.vap.jpg"
            assert off_res["thumb_rel_path"].endswith("Preset_HeroineOff.jpg")

            # Verify 0-delta trigger morph + CUAManager preset + FK offset + options_VAMA trigger
            morph_uid = off_res["trigger_morph_rel_path"]
            morph_name = off_res["trigger_morph_name"]
            vmb_path = os.path.join(tmp, morph_uid[:-4].replace("/", os.sep) + ".vmb")
            vmi_path = os.path.join(tmp, morph_uid.replace("/", os.sep))
            assert open(vmb_path, "rb").read() == b"\x00\x00\x00\x00"
            vmi_data = json.load(open(vmi_path, "r", encoding="utf-8"))
            assert vmi_data["id"] == morph_name and vmi_data["numDeltas"] == "0"

            p_json = json.load(open(os.path.join(tmp, off_res["cuam_preset_rel_path"].replace("/", os.sep)), "r", encoding="utf-8"))
            t_json = json.load(open(os.path.join(tmp, off_res["cuam_trigger_rel_path"].replace("/", os.sep)), "r", encoding="utf-8"))
            assert p_json["type"] == "linkedAsset" and len(p_json["items"]) == 1
            assert "Author.HeroScene.1:/Custom/Assets/hair.assetbundle" in json.dumps(p_json)
            cuab_st = next(s for s in p_json["items"][0]["atoms"][0]["storables"] if s["id"] == "cuabLinkTo")
            assert cuab_st["linkTo"] == "head"
            assert abs(float(cuab_st["posy"]) - 0.05) < 1e-4, f"Expected FK offset posy=0.05, got {cuab_st['posy']}"
            assert abs(float(cuab_st["posz"]) - 0.02) < 1e-4, f"Expected FK offset posz=0.02, got {cuab_st['posz']}"
            assert t_json["autoMorphLoaders"][0]["type"] == "CUAMPreset"
            assert t_json["autoMorphLoaders"][0]["preset"] == "HeroineOff"

            # Verify Saved Profile CUA dependency chaining
            _, tmap = vm._load_cuam_trigger_map()
            matched_presets, cua_refs = vm._get_linked_cuam_info(open(vap_fp, "r", encoding="utf-8").read(), tmap)
            assert matched_presets == ["HeroineOff"]
            assert "Author.HeroScene.1" in cua_refs
            print("PASS: scene->preset extractor (ParentLink-only, offline FK CUA, Preset_.jpg thumb, Euler round-trip, profile chaining)")
        finally:
            vm.VAM_ROOT = orig_vam_root
            vm.ACTIVE_DIR = orig_active
            vm.VAULT_DIR = orig_vault
            vm.PROFILE_DIRS = orig_profile_dirs
            vm._find_package_file = orig_find


def test_recycle_bin_delete_guards() -> None:
    import sqlite3
    import tempfile

    vm = srv.vm
    orig_vam_root = vm.VAM_ROOT
    orig_active = vm.ACTIVE_DIR
    orig_mounted = vm.MOUNTED_DIR
    orig_vault = vm.VAULT_DIR
    orig_inbox = vm.INBOX_DIR
    orig_db = vm.DB_PATH
    orig_profile_dirs = list(vm.PROFILE_DIRS)
    orig_recycle = vm._send_to_recycle_bin
    recycled: list[str] = []

    def fake_recycle(path: str) -> bool:
        if os.path.exists(path):
            recycled.append(path)
            os.remove(path)
            return True
        return False

    with tempfile.TemporaryDirectory() as tmp:
        try:
            vm.VAM_ROOT = tmp
            vm.ACTIVE_DIR = os.path.join(tmp, "AddonPackages")
            vm.MOUNTED_DIR = os.path.join(vm.ACTIVE_DIR, "_VaultMounted")
            vm.VAULT_DIR = os.path.join(tmp, "AddonPackages_Vault")
            vm.INBOX_DIR = os.path.join(tmp, "Install_New_Mods")
            vm.DB_PATH = os.path.join(tmp, "vault.db")
            vm.PROFILE_DIRS = [os.path.join(tmp, "Custom", "Atom", "Person", "Appearance")]
            vm._send_to_recycle_bin = fake_recycle
            os.makedirs(vm.MOUNTED_DIR, exist_ok=True)
            os.makedirs(vm.VAULT_DIR, exist_ok=True)
            os.makedirs(vm.INBOX_DIR, exist_ok=True)
            os.makedirs(vm.PROFILE_DIRS[0], exist_ok=True)

            # 1. Packages: hardlink unmount + reverse-dep warning + recycle + DB delete
            dep_var = os.path.join(vm.VAULT_DIR, "Maker.Dep.1.var")
            dep_link = os.path.join(vm.MOUNTED_DIR, "Maker.Dep.1.var")
            scene_var = os.path.join(vm.VAULT_DIR, "Maker.Scene.1.var")
            open(dep_var, "wb").write(b"DEP")
            os.link(dep_var, dep_link)
            open(scene_var, "wb").write(b"SCENE")

            conn = vm.get_conn()
            vm.init_db(conn)
            conn.executemany(
                "INSERT INTO packages (uid, creator, pkg_name, version, pkg_key, location, rel_path, size_bytes, mtime, category, scenes_json, deps_json, is_mounted) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [
                    ("Maker.Dep.1", "Maker", "Dep", 1, "maker.dep", "vault", "Maker.Dep.1.var", 3, 1.0, "Hair", "[]", "[]", 1),
                    ("Maker.Scene.1", "Maker", "Scene", 1, "maker.scene", "vault", "Maker.Scene.1.var", 5, 1.0, "Scene", "[]", json.dumps(["Maker.Dep.1"]), 0),
                ],
            )
            conn.commit()
            conn.close()

            prev = vm.preview_delete_packages(uids=["Maker.Dep.1"])
            assert prev["count"] == 1 and prev["mounted_count"] == 1
            assert prev["reverse_deps_count"] == 1 and prev["reverse_deps_sample"] == ["Maker.Scene.1"]

            dres = vm.delete_packages(uids=["Maker.Dep.1"])
            assert dres["deleted_count"] == 1 and dres["unlinked_count"] == 1
            assert not os.path.exists(dep_link), "Mounted hardlink should be unlinked"
            assert not os.path.exists(dep_var) and dep_var in recycled, "Vault file should be sent to Recycle Bin"
            conn = vm.get_conn()
            rem = [r[0] for r in conn.execute("SELECT uid FROM packages").fetchall()]
            conn.close()
            assert rem == ["Maker.Scene.1"]

            # 2. Profile + linked CUA files + traversal guard
            recycled.clear()
            vap_fp = os.path.join(vm.PROFILE_DIRS[0], "Preset_Alice.vap")
            jpg_fp = os.path.join(vm.PROFILE_DIRS[0], "Preset_Alice.jpg")
            morph_uid, morph_name = vm._create_vama_trigger_morph("VAMA_CUA_Alice", "female")
            cuam_paths = vm._write_cuam_preset_and_trigger("Alice", [], "Author.Alice.1", morph_name)
            vap_data = {"storables": [{"id": "geometry", "morphs": [{"uid": morph_uid, "name": morph_name, "value": "1"}]}]}
            open(vap_fp, "w", encoding="utf-8").write(json.dumps(vap_data))
            open(jpg_fp, "wb").write(b"\xff\xd8\xff\xe0JPG")

            rel_vap = os.path.relpath(vap_fp, tmp).replace("\\", "/")
            pprev = vm.preview_delete_profile(rel_vap)
            assert len(pprev["primary_files"]) == 2
            assert len(pprev["cua_files"]) == 4, f"Expected preset + options_VAMA + vmi + vmb, got {pprev['cua_files']}"

            pres = vm.delete_profile(rel_vap, delete_cua_files=True)
            assert pres["deleted_count"] == 6, f"Expected 6 recycled files, got {pres}"
            assert not os.path.exists(vap_fp) and not os.path.exists(jpg_fp)
            assert not os.path.exists(os.path.join(tmp, cuam_paths["cuam_preset_rel_path"].replace("/", os.sep)))
            assert not os.path.exists(os.path.join(tmp, cuam_paths["cuam_trigger_rel_path"].replace("/", os.sep)))

            try:
                vm.delete_profile("Custom/Atom/Person/Appearance/../../../secret.txt")
                raise AssertionError("Expected ValueError for profile path traversal")
            except ValueError:
                pass

            # 3. Inbox delete + traversal guard
            recycled.clear()
            inb_fp = os.path.join(vm.INBOX_DIR, "New.Mod.1.var")
            open(inb_fp, "wb").write(b"MOD")
            ires = vm.delete_inbox_files(filenames=["New.Mod.1.var", "../evil.var"])
            assert ires["deleted_count"] == 1 and ires["deleted_files"] == ["New.Mod.1.var"]
            assert len(ires["errors"]) == 1 and not os.path.exists(inb_fp)
            print("PASS: universal Recycle Bin delete (hardlink unlink, reverse deps, profile+CUA cleanup, traversal guards)")
        finally:
            vm.VAM_ROOT = orig_vam_root
            vm.ACTIVE_DIR = orig_active
            vm.MOUNTED_DIR = orig_mounted
            vm.VAULT_DIR = orig_vault
            vm.INBOX_DIR = orig_inbox
            vm.DB_PATH = orig_db
            vm.PROFILE_DIRS = orig_profile_dirs
            vm._send_to_recycle_bin = orig_recycle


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
    test_scene_preset_extractor()
    test_recycle_bin_delete_guards()
    test_endpoints()
    print("ALL VAM ASSISTANT v1.3.2 SMOKE TESTS PASSED!")
