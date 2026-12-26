"""Core engine for VaM Vault Manager (NTFS hardlink on-demand scene & character loader)."""

from __future__ import annotations

import copy
import ctypes
import io
import json
import math
import os
import re
import shutil
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import quote, unquote, urlparse

PROJ_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
    BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
else:
    APP_DIR = PROJ_ROOT
    BUNDLE_DIR = PROJ_ROOT

CONFIG_DEFAULT_PATH = os.path.join(BUNDLE_DIR, "config.json")
CONFIG_LOCAL_PATH = os.path.join(APP_DIR, "config.local.json")

APP_VERSION = "v1.3.2"
GITHUB_REPO = "Saimairu818/VAM-Assistant"
GITHUB_RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases"
CHANGELOG: list[dict[str, Any]] = [
    {
        "version": "v1.3.2",
        "date": "2026-12-26",
        "zh": [
            "修正 Windows 獨立 EXE 一鍵自動更新與 HTTPS 下載時可能出現「SSL: CERTIFICATE_VERIFY_FAILED (unable to get issuer certificate)」的問題：打包時內建 Mozilla certifi CA 憑證庫，並在 _open_url() 中合併系統憑證庫進行驗證",
        ],
        "zh-CN": [
            "修复 Windows 独立 EXE 一键自动更新与 HTTPS 下载时可能出现「SSL: CERTIFICATE_VERIFY_FAILED (unable to get issuer certificate)」的问题：打包时内置 Mozilla certifi CA 证书库，并在 _open_url() 中合并系统证书库进行验证",
        ],
        "en": [
            "Fixed Windows standalone EXE 'SSL: CERTIFICATE_VERIFY_FAILED (unable to get issuer certificate)' errors during one-click self-updates and HTTPS downloads by bundling Mozilla's certifi CA store alongside the Windows certificate store in _open_url()",
        ],
    },
    {
        "version": "v1.3.1",
        "date": "2026-12-26",
        "zh": [
            "新增首次設定「🚀 暫不搬移檔案（直接開始）」選項（onboarding_vault_skipped），不歸檔至 Vault 也可立即開始使用 VAM Assistant",
            "全面支援常駐檔案庫（AddonPackages）瀏覽與操作：場景、角色、服裝、頭髮、其他資產、作者篩選、批次修改分類與批次刪除現已同時涵蓋常駐與 Vault 套件（藍色「常駐」標籤），可直接遊玩、抽取 Preset、檢視依賴、收藏與安全刪除",
        ],
        "zh-CN": [
            "新增首次设置「🚀 暂不移动文件（直接开始）」选项（onboarding_vault_skipped），不归档至 Vault 也可立即开始使用 VAM Assistant",
            "全面支持常驻文件库（AddonPackages）浏览与操作：场景、角色、服装、头发、其他资产、作者筛选、批量修改分类与批量删除现已同时涵盖常驻与 Vault 套件（蓝色「常驻」标签），可直接游玩、抽取 Preset、查看依赖、收藏与安全删除",
        ],
        "en": [
            "Added zero-offload Onboarding option ('Skip Offloading / Start Directly', persisted via onboarding_vault_skipped) so users can start using VAM Assistant without moving any files to the Vault",
            "Added full Active library (AddonPackages) support: Scenes, Characters, Clothing, Hair, Other Assets, Creators, Batch Re-categorize, and Batch Delete now include Active packages with a blue Active badge (Play, Extract Preset, Deps, Favorite, and Recycle Bin Delete all work directly)",
        ],
    },
    {
        "version": "v1.3.0",
        "date": "2026-12-26",
        "zh": [
            "新增「🎭 從場景抽取角色預設」：免開 VaM 直接從 .var 場景秒抽 .vap 外觀與 VaM 相容縮圖（Preset_<名稱>.jpg），自動改寫 SELF:/ 引用、支援多人物選擇與「純外型去衫」模式",
            "新增離線 ParentLink CUA 抽取與 Blazedust CUAManager 自動觸發：透過 Daz3D 正向運動學（FK）免開遊戲直接算出 cuabLinkTo 偏移，寫入 preset_<名稱>.json、零衝突 options_VAMA_<名稱>.json 與可選 0-Delta 空 Morph（亦保留 VaMVaultBridge.cs 即時擷取備用模式）",
            "已儲存角色（Saved Profiles）支援 CUA 依賴連動與「🧩 CUA」徽章：檢視或一鍵掛載時自動包含關聯 CUAManager 預設所需的 .var 依賴",
            "新增全站「🗑️ 安全刪除至 Windows 資源回收筒」：支援單一套件、批次多選／依作者、已儲存角色（可選連同清理 CUA 預設／觸發／空 Morph）與待安裝 Inbox 檔案，內建 NTFS 硬連結安全解除與反向依賴警告",
        ],
        "zh-CN": [
            "新增「🎭 从场景抽取角色预设」：免开 VaM 直接从 .var 场景秒抽 .vap 外观与 VaM 兼容缩略图（Preset_<名称>.jpg），自动改写 SELF:/ 引用、支持多人物选择与「纯外型去衣」模式",
            "新增离线 ParentLink CUA 抽取与 Blazedust CUAManager 自动触发：通过 Daz3D 正向运动学（FK）免开游戏直接计算 cuabLinkTo 偏移，写入 preset_<名称>.json、零冲突 options_VAMA_<名称>.json 与可选 0-Delta 空 Morph（亦保留 VaMVaultBridge.cs 实时捕获备用模式）",
            "已保存角色（Saved Profiles）支持 CUA 依赖联动与「🧩 CUA」徽章：查看或一键挂载时自动包含关联 CUAManager 预设所需的 .var 依赖",
            "新增全站「🗑️ 安全删除至 Windows 回收站」：支持单个资源包、批量多选／按作者、已保存角色（可选连同清理 CUA 预设／触发／空 Morph）与待安装 Inbox 文件，内置 NTFS 硬链接安全解除与反向依赖警告",
        ],
        "en": [
            "Added Scene -> Character Preset Extractor: extract .vap looks and VaM-compatible Preset_<Name>.jpg thumbnails straight from .var scenes offline, with SELF:/ rewriting, multi-Person selection, and look-only (strip clothing) mode",
            "Added offline ParentLink CUA extraction with Blazedust CUAManager auto-triggers: uses Daz3D forward kinematics (FK) to compute cuabLinkTo offsets without launching VaM, writing preset_<Name>.json, zero-conflict options_VAMA_<Name>.json, and optional 0-delta trigger morphs (plus optional VaMVaultBridge.cs live capture fallback)",
            "Added Saved Profiles CUA dependency chaining (with CUA badge): profile inspection and one-click mounting automatically include .var dependencies referenced by linked CUAManager presets",
            "Added universal Safe Delete to Windows Recycle Bin: delete single .var cards, batch-delete by multi-select or creator, delete Saved Profiles (with optional linked CUA preset/trigger/morph cleanup), and delete pending Inbox files with NTFS hardlink guards and reverse-dependency warnings",
        ],
    },
    {
        "version": "v1.2.4",
        "date": "2026-12-24",
        "zh": [
            "新增完整簡體中文（zh-CN）支援（繁｜簡｜EN 三段切換、更新日誌、關閉確認視窗與 README.zh-CN.md）",
            "強化中國大陸用戶相容性：新增可選 HTTP 代理設定、本機健康檢查自動繞過代理、簡中切換必應搜尋與微軟雅黑字體",
            "修正 VaM Hub 官方 CDN77（*.rsc.cdn77.org）依賴下載被擋問題，並優化 403／網頁錯誤提示",
            "全庫依賴掃描新增即時進度條；新 Mod 安裝報告明確列出跳過與失敗原因",
        ],
        "zh-CN": [
            "新增完整简体中文（zh-CN）支持（繁｜简｜EN 三段切换、更新日志、关闭确认窗口与 README.zh-CN.md）",
            "增强中国大陆用户兼容性：新增可选 HTTP 代理设置、本地健康检查自动绕过代理、简中切换必应搜索与微软雅黑字体",
            "修复 VaM Hub 官方 CDN77（*.rsc.cdn77.org）依赖下载被拦截问题，并优化 403／网页错误提示",
            "全库依赖扫描新增实时进度条；新 Mod 安装报告明确列出跳过与失败原因",
        ],
        "en": [
            "Added full Simplified Chinese (zh-CN) localization (3-way toggle, changelog, close dialog, and README.zh-CN.md)",
            "Improved Mainland China compatibility: optional HTTP proxy setting, localhost health check proxy bypass, Bing China fallback in zh-CN, and Microsoft YaHei font",
            "Fixed VaM Hub official CDN77 (*.rsc.cdn77.org) dependency downloads being blocked and clarified 403/HTML download errors",
            "Added live progress bar for Library Dependency Scans and clear skipped/error reasons in Install New Mods reports",
        ],
    },
    {
        "version": "v1.2.3",
        "date": "2026-12-24",
        "zh": [
            "修正一鍵自動更新在 Windows 上因程序旗標衝突導致未執行替換與自動重啟的問題，並強化特殊字元路徑相容性與診斷日誌",
        ],
        "zh-CN": [
            "修复一键自动更新在 Windows 上因进程标志冲突导致未执行替换与自动重启的问题，并增强特殊字符路径兼容性与诊断日志",
        ],
        "en": [
            "Fixed Windows self-updater PowerShell launch flag conflict that prevented EXE replacement and auto-restart, plus hardened -LiteralPath handling and diagnostics log",
        ],
    },
    {
        "version": "v1.2.2",
        "date": "2026-12-24",
        "zh": [
            "修正未啟動 VaM 時，在場景或角色卡片點擊「遊玩」只跳出錯誤而未自動切換至「啟動 VaM」頁面的問題",
        ],
        "zh-CN": [
            "修复未启动 VaM 时，在场景或角色卡片点击「游玩」只弹出错误而未自动跳转至「启动 VaM」页面的问题",
        ],
        "en": [
            "Fixed clicking Play on a scene or character card when VaM is not running so it redirects directly to the Launch VaM page instead of only showing an error",
        ],
    },
    {
        "version": "v1.2.1",
        "date": "2026-12-24",
        "zh": [
            "新增一鍵自動更新功能（下載新版 EXE、驗證後自動替換並重新啟動）",
            "全新左側可摺疊選單（含品牌標題、狀態列與外部浮動收合按鈕）與獨立全頁「🎮 啟動 VaM」介面",
            "修正啟動遊戲套用 Preset 路徑（Plugins_UserDefaults.vap），新增類 VaM 遊戲內 Keybindings 快捷鍵與滑桿微調編輯器",
            "新增單一套件「⏏ 卸載」功能（含執行中警告提示）與深色主題關閉確認視窗（支援取消重開、保留系統匣或停止伺服器）",
        ],
        "zh-CN": [
            "新增一键自动更新功能（下载新版 EXE、验证后自动替换并重新启动）",
            "全新左侧可折叠菜单（含品牌标题、状态栏与外部浮动收起按钮）与独立全页「🎮 启动 VaM」界面",
            "修复启动游戏套用 Preset 路径（Plugins_UserDefaults.vap），新增类 VaM 游戏内 Keybindings 快捷键与滑块微调编辑器",
            "新增单个资源包「⏏ 卸载」功能（含运行中警告提示）与深色主题关闭确认窗口（支持取消重开、保留系统托盘或停止服务器）",
        ],
        "en": [
            "Added one-click in-app self-updater (downloads, verifies, swaps the EXE, and restarts automatically)",
            "Redesigned collapsible left sidebar (with brand header, status bar, and floating edge toggle) and dedicated full-page Launch VaM view",
            "Fixed VaM startup preset target (Plugins_UserDefaults.vap) and added in-game-style Keybindings & slider nudge controls",
            "Added per-package Offload (with live-VaM warning) and redesigned themed close-window confirmation dialog with Cancel",
        ],
    },
    {
        "version": "v1.2.0",
        "date": "2026-12-24",
        "zh": [
            "新增「🎮 啟動 VaM」面板：動態掃描遊戲目錄內的 .bat 啟動檔（含自訂啟動檔），一鍵啟動 VaM 並自動載入 VaMVaultBridge.cs",
            "新增「Session Preset 與插件設定編輯器」：動態掃描 Custom\\PluginPresets\\*.vap，支援新增／排序／停用插件、自動備份與重編 plugin#N 索引",
            "內建靜態 .cs / .cslist 參數解析：以類 VaM 遊戲內控制項（開關、滑桿、HSV 調色盤、下拉選單）視覺化編輯插件設定",
            "強化首次設定與互動導覽（13 步），清楚提示在遊戲內 Session Plugins 加入 VaMVaultBridge.cs 或直接透過 VAMA 啟動自動載入",
        ],
        "zh-CN": [
            "新增「🎮 启动 VaM」面板：动态扫描游戏目录内的 .bat 启动文件（含自定义启动脚本），一键启动 VaM 并自动加载 VaMVaultBridge.cs",
            "新增「Session Preset 与插件设置编辑器」：动态扫描 Custom\\PluginPresets\\*.vap，支持添加／排序／停用插件、自动备份与重编 plugin#N 索引",
            "内置静态 .cs / .cslist 参数解析：以类 VaM 游戏内控件（开关、滑块、HSV 调色盘、下拉菜单）可视化编辑插件设置",
            "增强首次设置与互动导览（13 步），清晰提示在游戏内 Session Plugins 添加 VaMVaultBridge.cs 或直接通过 VAMA 启动自动加载",
        ],
        "en": [
            "Added Launch VaM panel: dynamically scans root .bat launchers (including custom scripts) and auto-injects VaMVaultBridge.cs on launch",
            "Added Session Plugin Preset editor: dynamically scans Custom\\PluginPresets\\*.vap with add/reorder/toggle, automatic backups, and safe plugin#N re-indexing",
            "Added static .cs / .cslist schema scanner: edit plugin settings with VaM-style toggles, sliders, HSV color pickers, and dropdowns",
            "Enhanced onboarding and 13-step interactive tour with clear Session Plugins setup guidance",
        ],
    },
    {
        "version": "v1.1.1",
        "date": "2026-12-23",
        "zh": [
            "新增內建檢查更新功能（開啟應用程式時自動檢查 GitHub Releases 新版本，亦可於設定中手動檢查）",
            "版本更新後首次開啟將自動彈出更新日誌（Changelog）",
        ],
        "zh-CN": [
            "新增内置检查更新功能（打开应用时自动检查 GitHub Releases 新版本，也可在设置中手动检查）",
            "版本更新后首次打开将自动弹出更新日志（Changelog）",
        ],
        "en": [
            "Added built-in Check for Updates (auto-checks GitHub Releases on launch, plus manual check in Settings)",
            "Automatically shows the What's New changelog popup on first launch after updating",
        ],
    },
    {
        "version": "v1.1",
        "date": "2026-12-23",
        "zh": [
            "新增 VaM Hub 依賴一鍵下載至 Install_New_Mods（支援單項與批次進度條、取消與 18+ 條款確認）",
            "修正切換語言時動態卡片與已開啟面板未即時更新的問題",
            "新增作者署名（Saimairu）與 Windows EXE 版本資訊",
        ],
        "zh-CN": [
            "新增 VaM Hub 依赖一键下载至 Install_New_Mods（支持单项与批量进度条、取消与 18+ 条款确认）",
            "修复切换语言时动态卡片与已打开面板未即时更新的问题",
            "新增作者署名（Saimairu）与 Windows EXE 版本信息",
        ],
        "en": [
            "Added one-click VaM Hub dependency download into Install_New_Mods (single & batch with live progress, cancel, and 18+ consent)",
            "Fixed live language switching for dynamically rendered cards and open panels",
            "Added author credit (Saimairu) and Windows EXE PE version metadata",
        ],
    },
]

_UPDATE_LOCK = threading.Lock()
_UPDATE_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}


def _normalize_proxy_url(proxy_url: str) -> str:
    p = str(proxy_url or "").strip()
    if not p:
        return ""
    parsed = urlparse(p)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        raise ValueError("Proxy URL must start with http:// or https:// (e.g. http://127.0.0.1:7890)")
    return p


_SSL_CONTEXT_CACHE: ssl.SSLContext | None = None


def _get_ssl_context() -> ssl.SSLContext:
    global _SSL_CONTEXT_CACHE
    if _SSL_CONTEXT_CACHE is not None:
        return _SSL_CONTEXT_CACHE
    ctx = ssl.create_default_context()
    try:
        import certifi  # type: ignore
        ca_path = certifi.where()
        if ca_path and os.path.isfile(ca_path):
            ctx.load_verify_locations(cafile=ca_path)
    except Exception:
        pass
    _SSL_CONTEXT_CACHE = ctx
    return ctx


def _open_url(req: urllib.request.Request, timeout: int = 20):
    ctx = _get_ssl_context()
    handlers: list[Any] = [urllib.request.HTTPSHandler(context=ctx)]
    proxy = str(CONFIG.get("proxy_url") or "").strip()
    if proxy:
        parsed = urlparse(proxy)
        if parsed.scheme.lower() in ("http", "https") and parsed.hostname:
            handlers.insert(0, urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    return opener.open(req, timeout=timeout)


def _parse_version_tuple(ver: str) -> tuple[int, ...]:
    s = (ver or "").strip().lstrip("vV")
    s = re.split(r"[-+]", s, maxsplit=1)[0]
    parts: list[int] = []
    for seg in s.split("."):
        m = re.match(r"(\d+)", seg.strip())
        parts.append(int(m.group(1)) if m else 0)
    while len(parts) < 4:
        parts.append(0)
    return tuple(parts[:4])


def check_for_updates(force: bool = False) -> dict[str, Any]:
    now = time.time()
    with _UPDATE_LOCK:
        if not force and _UPDATE_CACHE["data"] is not None and (now - _UPDATE_CACHE["ts"]) < 600:
            return dict(_UPDATE_CACHE["data"])

    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    checked_at = time.strftime("%H:%M:%S")
    try:
        req = urllib.request.Request(
            api_url,
            headers={
                "User-Agent": f"VAM-Assistant/{APP_VERSION}",
                "Accept": "application/vnd.github+json",
            },
        )
        with _open_url(req, timeout=10) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
        latest_ver = str(data.get("tag_name") or "").strip()
        rel_url = str(data.get("html_url") or GITHUB_RELEASES_URL).strip()
        rel_name = str(data.get("name") or latest_ver).strip()
        rel_notes = str(data.get("body") or "").strip()[:2000]
        pub_at = str(data.get("published_at") or "").strip()
        dl_url = rel_url
        asset_name = ""
        for a in (data.get("assets") or []):
            if not isinstance(a, dict):
                continue
            aname = str(a.get("name") or "").strip()
            aurl = str(a.get("browser_download_url") or "").strip()
            if aname.lower().endswith(".exe") and aurl.startswith("https://"):
                dl_url = aurl
                asset_name = aname
                break
        has_update = bool(latest_ver) and _parse_version_tuple(latest_ver) > _parse_version_tuple(APP_VERSION)
        result: dict[str, Any] = {
            "ok": True,
            "current_version": APP_VERSION,
            "latest_version": latest_ver,
            "has_update": has_update,
            "release_name": rel_name,
            "release_url": rel_url,
            "download_url": dl_url,
            "asset_name": asset_name,
            "release_notes": rel_notes,
            "published_at": pub_at,
            "checked_at": checked_at,
            "can_self_update": bool(getattr(sys, "frozen", False)),
        }
        with _UPDATE_LOCK:
            _UPDATE_CACHE["ts"] = now
            _UPDATE_CACHE["data"] = dict(result)
        return result
    except Exception as e:
        return {
            "ok": False,
            "current_version": APP_VERSION,
            "latest_version": "",
            "has_update": False,
            "release_url": GITHUB_RELEASES_URL,
            "error": str(e),
            "checked_at": checked_at,
            "can_self_update": bool(getattr(sys, "frozen", False)),
        }


_SELF_UPDATE_LOCK = threading.Lock()
_SELF_UPDATE_STATE: dict[str, Any] = {
    "running": False,
    "phase": "idle",
    "downloaded_bytes": 0,
    "total_bytes": 0,
    "percent": 0,
    "target_version": "",
    "asset_name": "",
    "error": "",
}


def is_valid_release_exe_url(url: str) -> bool:
    u = (url or "").strip()
    if not u:
        return False
    p = urlparse(u)
    if p.scheme.lower() != "https" or p.netloc.lower() != "github.com":
        return False
    prefix = f"/{GITHUB_REPO}/releases/download/".lower()
    path_low = (p.path or "").lower()
    return path_low.startswith(prefix) and path_low.endswith(".exe")


def resolve_self_update_target_exe(current_exe: str, asset_name: str) -> str:
    cur_base = os.path.basename(current_exe or "")
    cur_dir = os.path.dirname(current_exe or "")
    safe_asset = os.path.basename((asset_name or "").strip())
    if (
        re.match(r"^VAM-Assistant-v\d.*\.exe$", cur_base, re.IGNORECASE)
        and re.match(r"^[A-Za-z0-9._-]+\.exe$", safe_asset)
    ):
        return os.path.join(cur_dir, safe_asset)
    return current_exe


def get_self_update_progress() -> dict[str, Any]:
    with _SELF_UPDATE_LOCK:
        return {"ok": True, **_SELF_UPDATE_STATE}


def _set_self_update_state(**kwargs: Any) -> None:
    with _SELF_UPDATE_LOCK:
        _SELF_UPDATE_STATE.update(kwargs)


SELF_UPDATE_CREATION_FLAGS = 0x08000000 | 0x00000200  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP (never DETACHED_PROCESS!)

_SELF_UPDATE_PS_SCRIPT = r'''param(
    [int]$OldPid,
    [string]$CurrentExe,
    [string]$StagedExe,
    [string]$TargetExe,
    [switch]$SkipLaunch
)
$ErrorActionPreference = "SilentlyContinue"
$logFile = Join-Path $env:TEMP "vama_self_update.log"
function Write-Log([string]$msg) {
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    Add-Content -LiteralPath $logFile -Value "[$ts] $msg" -Encoding UTF8 -ErrorAction SilentlyContinue
}
Remove-Item Env:_MEIPASS2 -ErrorAction SilentlyContinue
Remove-Item Env:_PYI_APPLICATION_HOME_DIR -ErrorAction SilentlyContinue
Remove-Item Env:_PYI_ARCHIVE_FILE -ErrorAction SilentlyContinue
Remove-Item Env:_PYI_PARENT_PROCESS_LEVEL -ErrorAction SilentlyContinue

Write-Log "start oldPid=$OldPid current=$CurrentExe staged=$StagedExe target=$TargetExe"

for ($i = 0; $i -lt 60; $i++) {
    $procAlive = Get-Process -Id $OldPid -ErrorAction SilentlyContinue
    $unlocked = $false
    if (-not $procAlive) {
        if (-not (Test-Path -LiteralPath $CurrentExe)) {
            $unlocked = $true
        } else {
            try {
                $fs = [System.IO.File]::Open($CurrentExe, 'Open', 'ReadWrite', 'None')
                $fs.Close()
                $unlocked = $true
            } catch {
                $unlocked = $false
            }
        }
    }
    if (-not $procAlive -and $unlocked) { break }
    Start-Sleep -Milliseconds 500
}
Write-Log "unlocked wait finished (procAlive=$([bool]$procAlive) unlocked=$unlocked)"

$swapped = $false
$oldBak = $CurrentExe + ".old"
for ($j = 0; $j -lt 20; $j++) {
    try {
        if ($CurrentExe -ieq $TargetExe) {
            if (Test-Path -LiteralPath $oldBak) { Remove-Item -LiteralPath $oldBak -Force -ErrorAction Stop }
            Move-Item -LiteralPath $CurrentExe -Destination $oldBak -Force -ErrorAction Stop
            Move-Item -LiteralPath $StagedExe -Destination $TargetExe -Force -ErrorAction Stop
            Remove-Item -LiteralPath $oldBak -Force -ErrorAction SilentlyContinue
        } else {
            if (Test-Path -LiteralPath $TargetExe) { Remove-Item -LiteralPath $TargetExe -Force -ErrorAction Stop }
            Move-Item -LiteralPath $StagedExe -Destination $TargetExe -Force -ErrorAction Stop
            if (Test-Path -LiteralPath $CurrentExe) { Remove-Item -LiteralPath $CurrentExe -Force -ErrorAction SilentlyContinue }
        }
        $swapped = $true
        break
    } catch {
        Write-Log "swap attempt $j failed: $($_.Exception.Message)"
        if ((Test-Path -LiteralPath $oldBak) -and -not (Test-Path -LiteralPath $CurrentExe)) {
            Move-Item -LiteralPath $oldBak -Destination $CurrentExe -Force -ErrorAction SilentlyContinue
        }
        Start-Sleep -Milliseconds 500
    }
}
Write-Log "swapped=$swapped"

$launchExe = if ($swapped -and (Test-Path -LiteralPath $TargetExe)) { $TargetExe } else { $CurrentExe }
if (-not $SkipLaunch -and (Test-Path -LiteralPath $launchExe)) {
    $wd = Split-Path -Parent $launchExe
    Write-Log "launching $launchExe (wd=$wd)"
    Start-Process -FilePath $launchExe -WorkingDirectory $wd
}
Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue
'''


def start_self_update(
    download_url: str = "",
    asset_name: str = "",
    target_version: str = "",
    shutdown_cb=None,
) -> dict[str, Any]:
    if not (getattr(sys, "frozen", False) and os.name == "nt"):
        return {
            "ok": False,
            "error": "Self-update is only available in the standalone Windows .exe build.",
        }

    dl_url = (download_url or "").strip()
    a_name = (asset_name or "").strip()
    t_ver = (target_version or "").strip()
    if not dl_url:
        info = check_for_updates(force=False)
        if not info.get("ok") or not info.get("has_update"):
            return {"ok": False, "error": "No newer release is currently available."}
        dl_url = str(info.get("download_url") or "").strip()
        a_name = str(info.get("asset_name") or "").strip()
        t_ver = str(info.get("latest_version") or "").strip()

    if not is_valid_release_exe_url(dl_url):
        return {"ok": False, "error": "Invalid official GitHub release EXE URL."}

    current_exe = os.path.abspath(sys.executable)
    exe_dir = os.path.dirname(current_exe)
    if not a_name:
        a_name = os.path.basename(urlparse(dl_url).path)
    target_exe = resolve_self_update_target_exe(current_exe, a_name)

    probe = os.path.join(exe_dir, f".vama_write_test_{os.getpid()}")
    try:
        with open(probe, "wb") as f:
            f.write(b"ok")
        os.remove(probe)
    except OSError:
        return {
            "ok": False,
            "error": f"Cannot write to folder {exe_dir}. Move VAM Assistant to a writable folder or run as Administrator.",
        }

    with _SELF_UPDATE_LOCK:
        if _SELF_UPDATE_STATE.get("running"):
            return {"ok": False, "error": "An update download is already in progress."}
        _SELF_UPDATE_STATE.update(
            running=True,
            phase="downloading",
            downloaded_bytes=0,
            total_bytes=0,
            percent=0,
            target_version=t_ver,
            asset_name=a_name,
            error="",
        )

    def _worker() -> None:
        staged_exe = target_exe + ".updating"
        ps1_path = os.path.join(tempfile.gettempdir(), f"vama_self_update_{os.getpid()}.ps1")
        try:
            req = urllib.request.Request(
                dl_url,
                headers={
                    "User-Agent": f"VAM-Assistant/{APP_VERSION}",
                    "Accept": "application/octet-stream",
                },
            )
            downloaded = 0
            total = 0
            with _open_url(req, timeout=60) as resp:
                try:
                    total = int(resp.headers.get("Content-Length") or 0)
                except Exception:
                    total = 0
                _set_self_update_state(total_bytes=total)
                with open(staged_exe, "wb") as out:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)
                        downloaded += len(chunk)
                        pct = int(min(100, (downloaded * 100) // total)) if total > 0 else 0
                        _set_self_update_state(downloaded_bytes=downloaded, percent=pct)

            _set_self_update_state(phase="verifying", percent=100)
            if downloaded < 5 * 1024 * 1024:
                raise RuntimeError(f"Downloaded file is unexpectedly small ({downloaded} bytes).")
            if total > 0 and downloaded != total:
                raise RuntimeError(f"Incomplete download ({downloaded}/{total} bytes).")
            with open(staged_exe, "rb") as chk:
                magic = chk.read(2)
            if magic != b"MZ":
                raise RuntimeError("Downloaded file is not a valid Windows executable.")

            _set_self_update_state(phase="applying")
            with open(ps1_path, "w", encoding="utf-8-sig") as f:
                f.write(_SELF_UPDATE_PS_SCRIPT)

            ps_exe = shutil.which("powershell.exe") or "powershell.exe"
            subprocess.Popen(
                [
                    ps_exe,
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-WindowStyle",
                    "Hidden",
                    "-File",
                    ps1_path,
                    "-OldPid",
                    str(os.getpid()),
                    "-CurrentExe",
                    current_exe,
                    "-StagedExe",
                    staged_exe,
                    "-TargetExe",
                    target_exe,
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=SELF_UPDATE_CREATION_FLAGS,
                close_fds=True,
            )
            time.sleep(0.8)
            if shutdown_cb is not None:
                shutdown_cb()
        except Exception as e:
            try:
                if os.path.isfile(staged_exe):
                    os.remove(staged_exe)
            except Exception:
                pass
            _set_self_update_state(running=False, phase="error", error=str(e))

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return {"ok": True, "started": True, "target_exe": target_exe, "asset_name": a_name}


# =============================================================================
# VaM Launcher, Session Plugin Presets & Static .cs Schema Scanner (v1.2.0)
# =============================================================================

BRIDGE_REL_PATH = "Custom/Scripts/VaMVaultBridge/VaMVaultBridge.cs"
DEFAULT_SESSION_PRESET = "Plugins_UserDefaults.vap"
_PLUGIN_SCHEMA_CACHE: dict[tuple[str, str], dict[str, Any]] = {}
_AVAILABLE_PLUGINS_CACHE: dict[str, Any] = {"ts": 0.0, "active_dir": "", "items": []}


def is_vam_running() -> bool:
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq VaM.exe", "/NH"],
            creationflags=0x08000000,
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", errors="ignore")
        return "vam.exe" in out.lower()
    except Exception:
        return False


def _read_vam_enable_plugins() -> bool:
    if not VAM_ROOT:
        return True
    prefs_fp = os.path.join(VAM_ROOT, "prefs.json")
    if not os.path.isfile(prefs_fp):
        return True
    try:
        with open(prefs_fp, "r", encoding="utf-8-sig") as f:
            prefs = json.load(f)
        return str(prefs.get("enablePlugins", "true")).lower() == "true"
    except Exception:
        return True


def _session_presets_dir() -> str:
    return os.path.join(VAM_ROOT, "Custom", "PluginPresets") if VAM_ROOT else ""


def _sanitize_vap_name(name: str) -> str:
    raw = (name or "").strip().strip('"').strip("'")
    if not raw or ".." in raw or "/" in raw or "\\" in raw:
        raise ValueError(f"Invalid preset filename: {name!r}")
    raw = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", raw).strip(" .")
    if not raw or raw.lower() in ("vap", ".vap"):
        raise ValueError(f"Invalid preset filename: {name!r}")
    if (name or "").strip().lower() == ".vap":
        raise ValueError(f"Invalid preset filename: {name!r}")
    if not raw.lower().endswith(".vap"):
        raw = raw + ".vap"
    stem = raw[:-4].strip(" .")
    if not stem or ".." in stem:
        raise ValueError(f"Invalid preset filename: {name!r}")
    return raw


def _backup_vap_file(path: str) -> str:
    if not path or not os.path.isfile(path) or not DATA_DIR:
        return ""
    bdir = os.path.join(DATA_DIR, "backups")
    os.makedirs(bdir, exist_ok=True)
    base = os.path.basename(path)
    ts = time.strftime("%Y%m%d_%H%M%S")
    dst = os.path.join(bdir, f"{base}.{ts}.bak")
    shutil.copy2(path, dst)
    # Keep at most 10 backups per preset name
    prefix = f"{base}."
    baks = sorted(
        [
            os.path.join(bdir, fn)
            for fn in os.listdir(bdir)
            if fn.startswith(prefix) and fn.endswith(".bak")
        ]
    )
    for old in baks[:-10]:
        try:
            os.remove(old)
        except OSError:
            pass
    return dst


def _default_empty_vap() -> dict[str, Any]:
    return {
        "setUnlistedParamsToDefault": "true",
        "storables": [
            {"id": "CoreControl", "hidden": "false"},
            {"id": "PluginManager", "plugins": {}},
        ],
    }


def _read_vap_json(path: str) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        return _default_empty_vap()
    return data


def _write_vap_json_atomic(path: str, data: dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=3, ensure_ascii=False)
    os.replace(tmp, path)


def _parse_vap_plugins(vap_data: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    storables = vap_data.get("storables") if isinstance(vap_data, dict) else []
    if not isinstance(storables, list):
        storables = []

    pm_plugins: dict[str, str] = {}
    other_storables: list[dict[str, Any]] = []
    by_idx: dict[int, list[dict[str, Any]]] = {}

    for st in storables:
        if not isinstance(st, dict):
            continue
        sid = str(st.get("id") or "")
        if sid == "PluginManager":
            raw_p = st.get("plugins")
            if isinstance(raw_p, dict):
                pm_plugins = {str(k): str(v) for k, v in raw_p.items()}
            continue
        m = re.match(r"^plugin#(\d+)_", sid)
        if m:
            by_idx.setdefault(int(m.group(1)), []).append(st)
            continue
        other_storables.append(st)

    slots: list[tuple[int, str, str]] = []
    for slot, ppath in pm_plugins.items():
        m = re.match(r"^plugin#(\d+)$", slot)
        idx = int(m.group(1)) if m else 9999
        slots.append((idx, slot, ppath))
    slots.sort(key=lambda x: (x[0], x[1]))

    plugins_out: list[dict[str, Any]] = []
    for idx, slot, ppath in slots:
        p_storables = by_idx.get(idx, [])
        enabled = True
        label = ""
        if p_storables:
            enabled = str(p_storables[0].get("enabled", "true")).lower() == "true"
            label = str(p_storables[0].get("pluginLabel") or "")
        plugins_out.append({
            "slot": slot,
            "path": ppath,
            "enabled": enabled,
            "pluginLabel": label,
            "storables": p_storables,
        })
    return plugins_out, other_storables


def _fallback_storable_class(plugin_path: str) -> str:
    p = (plugin_path or "").replace("\\", "/")
    if p.lower().endswith("vamvaultbridge.cs"):
        return "VaMVaultBridge.VaMVaultBridge"
    stem = os.path.splitext(os.path.basename(p.split(":/", 1)[-1]))[0]
    stem = re.sub(r"[^a-zA-Z0-9_]", "_", stem) or "Plugin"
    return stem


def _rebuild_vap_from_plugins(
    base_vap: dict[str, Any],
    plugins: list[dict[str, Any]],
) -> dict[str, Any]:
    _, other_storables = _parse_vap_plugins(base_vap)
    has_core = any(str(st.get("id") or "") == "CoreControl" for st in other_storables)
    if not has_core:
        other_storables.insert(0, {"id": "CoreControl", "hidden": "false"})

    new_pm_plugins: dict[str, str] = {}
    new_plugin_storables: list[dict[str, Any]] = []

    for new_idx, p in enumerate(plugins):
        if not isinstance(p, dict):
            continue
        ppath = str(p.get("path") or "").strip().replace("\\", "/")
        if not ppath:
            continue
        slot_key = f"plugin#{new_idx}"
        new_pm_plugins[slot_key] = ppath
        enabled_str = "true" if p.get("enabled", True) else "false"
        label = str(p.get("pluginLabel") or "")
        raw_storables = p.get("storables")
        if isinstance(raw_storables, list) and len(raw_storables) > 0:
            for st_i, st in enumerate(raw_storables):
                if not isinstance(st, dict):
                    continue
                st_copy = json.loads(json.dumps(st))
                old_id = str(st_copy.get("id") or "")
                if re.match(r"^plugin#\d+_", old_id):
                    st_copy["id"] = re.sub(r"^plugin#\d+_", f"plugin#{new_idx}_", old_id, count=1)
                else:
                    cls_name = old_id or _fallback_storable_class(ppath)
                    st_copy["id"] = f"plugin#{new_idx}_{cls_name}"
                if st_i == 0:
                    st_copy["enabled"] = enabled_str
                    st_copy["pluginLabel"] = label
                new_plugin_storables.append(st_copy)
        else:
            cls_name = _fallback_storable_class(ppath)
            new_plugin_storables.append({
                "id": f"plugin#{new_idx}_{cls_name}",
                "enabled": enabled_str,
                "pluginLabel": label,
            })

    out_storables = list(other_storables)
    out_storables.append({"id": "PluginManager", "plugins": new_pm_plugins})
    out_storables.extend(new_plugin_storables)

    return {
        "setUnlistedParamsToDefault": str(base_vap.get("setUnlistedParamsToDefault", "true")),
        "storables": out_storables,
    }


def ensure_bridge_in_vap(vap_data: dict[str, Any]) -> tuple[dict[str, Any], str]:
    plugins, _ = _parse_vap_plugins(vap_data)
    for p in plugins:
        if p["path"].replace("\\", "/").lower().endswith("vamvaultbridge.cs"):
            if p["enabled"]:
                return vap_data, "already_present"
            p["enabled"] = True
            if p.get("storables"):
                for st in p["storables"]:
                    if isinstance(st, dict):
                        st["enabled"] = "true"
            return _rebuild_vap_from_plugins(vap_data, plugins), "re_enabled"

    plugins.append({
        "path": BRIDGE_REL_PATH,
        "enabled": True,
        "pluginLabel": "VaMVaultBridge",
        "storables": [
            {
                "id": "plugin#0_VaMVaultBridge.VaMVaultBridge",
                "enabled": "true",
                "pluginLabel": "VaMVaultBridge",
            }
        ],
    })
    return _rebuild_vap_from_plugins(vap_data, plugins), "injected"


def _parse_cs_float(raw: str) -> float | None:
    s = (raw or "").strip().rstrip("fFdD")
    try:
        return float(s)
    except ValueError:
        return None


def _parse_cs_schema_text(cs_text: str) -> dict[str, Any]:
    classes: list[str] = []
    ns_match = re.search(r"\bnamespace\s+([A-Za-z_][A-Za-z0-9_.]*)", cs_text)
    ns_prefix = ns_match.group(1) + "." if ns_match else ""
    for m in re.finditer(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*[^{]*\bMVRScript\b", cs_text):
        classes.append(ns_prefix + m.group(1))

    params: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    def _add(name: str, spec: dict[str, Any]) -> None:
        if not name or name in params:
            return
        params[name] = spec
        order.append(name)

    # JSONStorableBool("Name", default)
    for m in re.finditer(
        r'new\s+JSONStorableBool\s*\(\s*"([^"]+)"\s*,\s*(true|false)\b',
        cs_text,
    ):
        _add(m.group(1), {"type": "bool", "default": m.group(2)})

    # JSONStorableFloat("Name", default, [callback,] min, max...)
    for m in re.finditer(
        r'new\s+JSONStorableFloat\s*\(\s*"([^"]+)"\s*,\s*([-+]?\d*\.?\d+[fFdD]?)\s*,\s*(?:[^,]+,\s*)?([-+]?\d*\.?\d+[fFdD]?)\s*,\s*([-+]?\d*\.?\d+[fFdD]?)\s*[,)]',
        cs_text,
    ):
        d_val = _parse_cs_float(m.group(2))
        mn_val = _parse_cs_float(m.group(3))
        mx_val = _parse_cs_float(m.group(4))
        if d_val is not None and mn_val is not None and mx_val is not None and mx_val > mn_val:
            _add(
                m.group(1),
                {"type": "float", "default": d_val, "min": mn_val, "max": mx_val},
            )

    # JSONStorableColor("Name", ...)
    for m in re.finditer(r'new\s+JSONStorableColor\s*\(\s*"([^"]+)"', cs_text):
        _add(m.group(1), {"type": "color"})

    # JSONStorableStringChooser("Name", choices, default, "label"...)
    for m in re.finditer(
        r'new\s+JSONStorableStringChooser\s*\(\s*"([^"]+)"\s*,\s*(new\s+List<string>\s*\{[^}]*\}|[^,]+?)\s*,\s*(?:"([^"]*)"|null)\s*,\s*"([^"]*)"',
        cs_text,
    ):
        name = m.group(1)
        default_val = m.group(3) if m.group(3) is not None else ""
        label = m.group(4) or name
        choices_expr = m.group(2).strip()
        choices: list[str] = []
        if "{" in choices_expr and "}" in choices_expr:
            choices = re.findall(r'"([^"]*)"', choices_expr)
        _add(name, {"type": "chooser", "default": default_val, "label": label, "choices": choices})

    # JSONStorableString("Name", "default")
    for m in re.finditer(r'new\s+JSONStorableString\s*\(\s*"([^"]+)"\s*,\s*"([^"]*)"', cs_text):
        if m.group(1).strip().lower() == "error":
            continue
        _add(m.group(1), {"type": "string", "default": m.group(2)})

    return {"storable_classes": classes, "params": params, "param_order": order}


def _merge_schema(dst: dict[str, Any], src: dict[str, Any]) -> None:
    for c in src.get("storable_classes") or []:
        if c not in dst["storable_classes"]:
            dst["storable_classes"].append(c)
    for k in src.get("param_order") or []:
        if k not in dst["params"]:
            dst["params"][k] = src["params"][k]
            dst["param_order"].append(k)


def _resolve_active_var_path(pkg_uid: str) -> str:
    if not ACTIVE_DIR or not pkg_uid:
        return ""
    exact = os.path.join(ACTIVE_DIR, pkg_uid + ".var")
    if os.path.isfile(exact):
        return exact
    if pkg_uid.lower().endswith(".latest"):
        prefix = pkg_uid[:-7].lower() + "."
        best_ver = -1
        best_fp = ""
        try:
            for fn in os.listdir(ACTIVE_DIR):
                if not fn.lower().endswith(".var"):
                    continue
                if fn.lower().startswith(prefix):
                    _, _, _, ver, _ = parse_var_filename(fn)
                    if ver > best_ver:
                        best_ver = ver
                        best_fp = os.path.join(ACTIVE_DIR, fn)
        except OSError:
            pass
        return best_fp
    return ""


def inspect_plugin_schema(plugin_path: str) -> dict[str, Any]:
    clean = (plugin_path or "").strip().replace("\\", "/")
    if not clean:
        return {"ok": True, "path": "", "in_active": False, "storable_classes": [], "params": {}, "param_order": []}
    cache_key = (clean, ACTIVE_DIR)
    if cache_key in _PLUGIN_SCHEMA_CACHE:
        return _PLUGIN_SCHEMA_CACHE[cache_key]

    merged: dict[str, Any] = {
        "ok": True,
        "path": clean,
        "in_active": False,
        "storable_classes": [],
        "params": {},
        "param_order": [],
    }

    try:
        if ":/" in clean:
            pkg_uid, inner = clean.split(":/", 1)
            inner = inner.lstrip("/")
            var_fp = _resolve_active_var_path(pkg_uid)
            if var_fp and os.path.isfile(var_fp):
                merged["in_active"] = True
                with zipfile.ZipFile(var_fp, "r") as zf:
                    names = {n.replace("\\", "/").lower(): n for n in zf.namelist()}
                    if inner.lower().endswith(".cslist"):
                        actual_list = names.get(inner.lower())
                        if actual_list:
                            base_dir = os.path.dirname(actual_list.replace("\\", "/"))
                            list_txt = zf.read(actual_list).decode("utf-8", errors="replace")
                            for ln in list_txt.splitlines():
                                rel_cs = ln.strip().replace("\\", "/")
                                if not rel_cs or rel_cs.startswith("#") or not rel_cs.lower().endswith(".cs"):
                                    continue
                                cand = f"{base_dir}/{rel_cs}" if base_dir else rel_cs
                                cand = re.sub(r"/+", "/", cand)
                                actual_cs = names.get(cand.lower())
                                if actual_cs:
                                    _merge_schema(merged, _parse_cs_schema_text(zf.read(actual_cs).decode("utf-8", errors="replace")))
                    elif inner.lower().endswith(".cs"):
                        actual_cs = names.get(inner.lower())
                        if actual_cs:
                            _merge_schema(merged, _parse_cs_schema_text(zf.read(actual_cs).decode("utf-8", errors="replace")))
        elif VAM_ROOT:
            fp = os.path.join(VAM_ROOT, clean.replace("/", os.sep))
            if os.path.isfile(fp):
                merged["in_active"] = True
                if clean.lower().endswith(".cslist"):
                    base_dir = os.path.dirname(fp)
                    list_txt = open(fp, "r", encoding="utf-8", errors="replace").read()
                    for ln in list_txt.splitlines():
                        rel_cs = ln.strip().replace("\\", "/")
                        if not rel_cs or rel_cs.startswith("#") or not rel_cs.lower().endswith(".cs"):
                            continue
                        cs_fp = os.path.join(base_dir, rel_cs.replace("/", os.sep))
                        if os.path.isfile(cs_fp):
                            _merge_schema(merged, _parse_cs_schema_text(open(cs_fp, "r", encoding="utf-8", errors="replace").read()))
                elif clean.lower().endswith(".cs"):
                    _merge_schema(merged, _parse_cs_schema_text(open(fp, "r", encoding="utf-8", errors="replace").read()))
    except Exception:
        pass

    _PLUGIN_SCHEMA_CACHE[cache_key] = merged
    return merged


def list_vam_launchers() -> dict[str, Any]:
    if not is_configured():
        return {"ok": False, "error": "Please configure a valid VaM folder first."}
    launchers: list[dict[str, Any]] = []
    try:
        for fn in os.listdir(VAM_ROOT):
            if not fn.lower().endswith(".bat"):
                continue
            fp = os.path.join(VAM_ROOT, fn)
            if not os.path.isfile(fp):
                continue
            cmd_line = ""
            try:
                with open(fp, "r", encoding="utf-8", errors="replace") as f:
                    for ln in f:
                        s = ln.strip()
                        if s and not s.startswith("@echo") and not s.lower().startswith("rem "):
                            cmd_line = s[:180]
                            break
            except OSError:
                pass
            launchers.append({
                "name": fn,
                "is_benchmark": "benchmark" in fn.lower(),
                "command": cmd_line,
                "mtime": os.path.getmtime(fp),
            })
    except OSError:
        pass

    launchers.sort(
        key=lambda x: (
            1 if x["is_benchmark"] else 0,
            0 if x["name"].lower().startswith("vam (") else 1,
            x["name"].lower(),
        )
    )
    return {
        "ok": True,
        "launchers": launchers,
        "selected_bat": str(CONFIG.get("launch_bat") or ""),
        "selected_preset": str(CONFIG.get("launch_preset") or DEFAULT_SESSION_PRESET),
        "auto_inject_bridge": bool(CONFIG.get("auto_inject_bridge", True)),
        "enable_plugins": _read_vam_enable_plugins(),
        "vam_running": is_vam_running(),
    }


def list_session_presets() -> dict[str, Any]:
    if not is_configured():
        return {"ok": False, "error": "Please configure a valid VaM folder first."}
    pdir = _session_presets_dir()
    presets: list[dict[str, Any]] = []
    has_default = False
    if os.path.isdir(pdir):
        for fn in sorted(os.listdir(pdir), key=lambda s: (0 if s.lower() == DEFAULT_SESSION_PRESET.lower() else 1, s.lower())):
            if not fn.lower().endswith(".vap"):
                continue
            fp = os.path.join(pdir, fn)
            if not os.path.isfile(fp):
                continue
            is_def = fn.lower() == DEFAULT_SESSION_PRESET.lower()
            if is_def:
                has_default = True
            plugin_count = 0
            has_bridge = False
            bridge_enabled = False
            try:
                plugins, _ = _parse_vap_plugins(_read_vap_json(fp))
                plugin_count = len(plugins)
                for p in plugins:
                    if p["path"].replace("\\", "/").lower().endswith("vamvaultbridge.cs"):
                        has_bridge = True
                        bridge_enabled = bool(p["enabled"])
                        break
            except Exception:
                pass
            st = os.stat(fp)
            presets.append({
                "name": fn,
                "is_default": is_def,
                "plugin_count": plugin_count,
                "has_bridge": has_bridge,
                "bridge_enabled": bridge_enabled,
                "size_bytes": st.st_size,
                "mtime": st.st_mtime,
            })
    return {
        "ok": True,
        "presets_dir": pdir,
        "has_default": has_default,
        "presets": presets,
    }


def get_session_preset(name: str = DEFAULT_SESSION_PRESET) -> dict[str, Any]:
    if not is_configured():
        return {"ok": False, "error": "Please configure a valid VaM folder first."}
    clean_name = _sanitize_vap_name(name or DEFAULT_SESSION_PRESET)
    fp = os.path.join(_session_presets_dir(), clean_name)
    exists = os.path.isfile(fp)
    vap_data = _read_vap_json(fp) if exists else _default_empty_vap()
    plugins, _ = _parse_vap_plugins(vap_data)
    for p in plugins:
        p["schema"] = inspect_plugin_schema(p["path"])
    return {
        "ok": True,
        "name": clean_name,
        "exists": exists,
        "is_default": clean_name.lower() == DEFAULT_SESSION_PRESET.lower(),
        "plugins": plugins,
    }


def save_session_preset(
    name: str,
    plugins: list[dict[str, Any]],
    set_as_default: bool = False,
) -> dict[str, Any]:
    if not is_configured():
        return {"ok": False, "error": "Please configure a valid VaM folder first."}
    clean_name = _sanitize_vap_name(name)
    pdir = _session_presets_dir()
    os.makedirs(pdir, exist_ok=True)
    fp = os.path.join(pdir, clean_name)
    base_vap = _read_vap_json(fp) if os.path.isfile(fp) else _default_empty_vap()
    if os.path.isfile(fp):
        _backup_vap_file(fp)
    rebuilt = _rebuild_vap_from_plugins(base_vap, plugins)
    _write_vap_json_atomic(fp, rebuilt)

    if set_as_default and clean_name.lower() != DEFAULT_SESSION_PRESET.lower():
        def_fp = os.path.join(pdir, DEFAULT_SESSION_PRESET)
        if os.path.isfile(def_fp):
            _backup_vap_file(def_fp)
        _write_vap_json_atomic(def_fp, rebuilt)

    parsed_plugins, _ = _parse_vap_plugins(rebuilt)
    return {
        "ok": True,
        "name": clean_name,
        "plugin_count": len(parsed_plugins),
        "set_as_default": bool(set_as_default),
    }


def delete_session_preset(name: str) -> dict[str, Any]:
    if not is_configured():
        return {"ok": False, "error": "Please configure a valid VaM folder first."}
    clean_name = _sanitize_vap_name(name)
    fp = os.path.join(_session_presets_dir(), clean_name)
    if not os.path.isfile(fp):
        return {"ok": False, "error": f"Preset not found: {clean_name}"}
    _backup_vap_file(fp)
    _send_to_recycle_bin(fp)
    jpg_fp = os.path.splitext(fp)[0] + ".jpg"
    if os.path.isfile(jpg_fp):
        _send_to_recycle_bin(jpg_fp)
    return {"ok": True, "deleted": clean_name}


def list_available_plugins(q: str = "", refresh: bool = False) -> dict[str, Any]:
    if not is_configured():
        return {"ok": False, "error": "Please configure a valid VaM folder first."}
    now = time.time()
    if (
        refresh
        or _AVAILABLE_PLUGINS_CACHE["active_dir"] != ACTIVE_DIR
        or (now - _AVAILABLE_PLUGINS_CACHE["ts"]) > 60
    ):
        items: list[dict[str, str]] = []
        # 1. Loose scripts in Custom/Scripts
        cs_root = os.path.join(VAM_ROOT, "Custom", "Scripts")
        if os.path.isdir(cs_root):
            for dp, _, fns in os.walk(cs_root):
                cslists = [f for f in fns if f.lower().endswith(".cslist")]
                picks = cslists if cslists else [f for f in fns if f.lower().endswith(".cs")]
                for fn in sorted(picks):
                    fp = os.path.join(dp, fn)
                    rel = os.path.relpath(fp, VAM_ROOT).replace("\\", "/")
                    items.append({"path": rel, "label": fn, "source": "local"})

        # 2. Active .var packages in AddonPackages (excluding _VaultMounted)
        if os.path.isdir(ACTIVE_DIR):
            for fn in sorted(os.listdir(ACTIVE_DIR)):
                if not fn.lower().endswith(".var"):
                    continue
                fp = os.path.join(ACTIVE_DIR, fn)
                if not os.path.isfile(fp):
                    continue
                pkg_uid = fn[:-4]
                try:
                    with zipfile.ZipFile(fp, "r") as zf:
                        names = [n.replace("\\", "/") for n in zf.namelist()]
                    cslists = [n for n in names if n.lower().endswith(".cslist")]
                    cs_files = [n for n in names if n.lower().endswith(".cs")]
                    if cslists:
                        for n in sorted(cslists):
                            items.append({
                                "path": f"{pkg_uid}:/{n}",
                                "label": f"{pkg_uid} — {os.path.basename(n)}",
                                "source": "var",
                            })
                    elif cs_files:
                        top_cs = [n for n in cs_files if "/src/" not in n.lower()] or cs_files
                        for n in sorted(top_cs[:5]):
                            items.append({
                                "path": f"{pkg_uid}:/{n}",
                                "label": f"{pkg_uid} — {os.path.basename(n)}",
                                "source": "var",
                            })
                except Exception:
                    continue

        items.sort(key=lambda x: (0 if "vamvaultbridge" in x["path"].lower() else (1 if x["source"] == "local" else 2), x["label"].lower()))
        _AVAILABLE_PLUGINS_CACHE["ts"] = now
        _AVAILABLE_PLUGINS_CACHE["active_dir"] = ACTIVE_DIR
        _AVAILABLE_PLUGINS_CACHE["items"] = items

    needle = (q or "").strip().lower()
    all_items = _AVAILABLE_PLUGINS_CACHE["items"]
    if needle:
        filtered = [it for it in all_items if needle in it["path"].lower() or needle in it["label"].lower()]
    else:
        filtered = list(all_items)
    return {"ok": True, "total": len(all_items), "items": filtered[:120]}


def launch_vam(
    bat_name: str,
    preset_name: str = DEFAULT_SESSION_PRESET,
    auto_inject_bridge: bool = True,
) -> dict[str, Any]:
    if not is_configured():
        return {"ok": False, "error": "Please configure a valid VaM folder first."}
    clean_bat = os.path.basename((bat_name or "").strip())
    if not clean_bat or not clean_bat.lower().endswith(".bat") or clean_bat != (bat_name or "").strip():
        return {"ok": False, "error": f"Invalid launcher file: {bat_name!r}"}
    bat_fp = os.path.abspath(os.path.join(VAM_ROOT, clean_bat))
    if os.path.commonpath([os.path.abspath(VAM_ROOT), bat_fp]) != os.path.abspath(VAM_ROOT) or not os.path.isfile(bat_fp):
        return {"ok": False, "error": f"Launcher not found: {clean_bat}"}

    if is_vam_running():
        return {"ok": False, "already_running": True, "error": "VaM.exe is already running."}

    clean_preset = _sanitize_vap_name(preset_name or DEFAULT_SESSION_PRESET)
    bridge_status = "skipped"

    if auto_inject_bridge:
        plugin_dst = os.path.join(VAM_ROOT, "Custom", "Scripts", "VaMVaultBridge", "VaMVaultBridge.cs")
        if not os.path.isfile(plugin_dst):
            integrate_vam()

    pdir = _session_presets_dir()
    os.makedirs(pdir, exist_ok=True)
    src_fp = os.path.join(pdir, clean_preset)
    def_fp = os.path.join(pdir, DEFAULT_SESSION_PRESET)

    if os.path.isfile(src_fp):
        vap_data = _read_vap_json(src_fp)
    elif os.path.isfile(def_fp):
        vap_data = _read_vap_json(def_fp)
    else:
        vap_data = _default_empty_vap()

    if auto_inject_bridge:
        vap_data, bridge_status = ensure_bridge_in_vap(vap_data)

    if os.path.isfile(def_fp):
        _backup_vap_file(def_fp)
    _write_vap_json_atomic(def_fp, vap_data)

    configure_vam_root(
        launch_bat=clean_bat,
        launch_preset=clean_preset,
        auto_inject_bridge=bool(auto_inject_bridge),
    )

    subprocess.Popen(
        ["cmd.exe", "/c", clean_bat],
        cwd=VAM_ROOT,
        creationflags=0x08000000,
    )
    return {
        "ok": True,
        "bat": clean_bat,
        "preset": clean_preset,
        "default_file": DEFAULT_SESSION_PRESET,
        "bridge_status": bridge_status,
        "enable_plugins": _read_vam_enable_plugins(),
    }


def _keybindings_file_path() -> str:
    return os.path.join(VAM_ROOT, "Saves", "PluginData", "Keybindings", "defaults.keybindings") if VAM_ROOT else ""


def get_keybindings_data() -> dict[str, Any]:
    if not is_configured():
        return {"ok": False, "error": "Please configure a valid VaM folder first."}
    fp = _keybindings_file_path()
    exists = os.path.isfile(fp)
    default_data: dict[str, Any] = {
        "version": "2",
        "settings": {"ShowKeypresses": "false", "MouseSensitivity": "0.7"},
        "keybindings": [],
        "analogMaps": [],
    }
    if exists:
        try:
            with open(fp, "r", encoding="utf-8-sig") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                default_data = loaded
                if not isinstance(default_data.get("settings"), dict):
                    default_data["settings"] = {}
                if not isinstance(default_data.get("keybindings"), list):
                    default_data["keybindings"] = []
                if not isinstance(default_data.get("analogMaps"), list):
                    default_data["analogMaps"] = []
        except Exception as e:
            return {"ok": False, "error": f"Failed to read defaults.keybindings: {e}"}
    return {"ok": True, "exists": exists, "path": fp, "data": default_data}


def save_keybindings_data(data: Any) -> dict[str, Any]:
    if not is_configured():
        return {"ok": False, "error": "Please configure a valid VaM folder first."}
    if not isinstance(data, dict):
        return {"ok": False, "error": "Invalid keybindings data payload."}
    fp = _keybindings_file_path()
    existing: dict[str, Any] = {}
    if os.path.isfile(fp):
        try:
            with open(fp, "r", encoding="utf-8-sig") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                existing = loaded
        except Exception:
            existing = {}
        _backup_vap_file(fp)

    settings = data.get("settings")
    if not isinstance(settings, dict):
        settings = existing.get("settings") if isinstance(existing.get("settings"), dict) else {}
    kbs = data.get("keybindings")
    if not isinstance(kbs, list):
        kbs = existing.get("keybindings") if isinstance(existing.get("keybindings"), list) else []
    analog_maps = data.get("analogMaps")
    if not isinstance(analog_maps, list):
        analog_maps = existing.get("analogMaps") if isinstance(existing.get("analogMaps"), list) else []

    out = {
        "version": str(data.get("version") or existing.get("version") or "2"),
        "settings": settings,
        "keybindings": kbs,
        "analogMaps": analog_maps,
    }
    _write_vap_json_atomic(fp, out)
    return {"ok": True, "path": fp, "binding_count": len(kbs)}


def _load_config() -> dict[str, Any]:
    merged: dict[str, Any] = {
        "vam_root": "",
        "data_dir": "",
        "vault_dir": "",
        "inbox_dir": "",
        "host": "127.0.0.1",
        "port": 8765,
        "lang": "zh",
        "theme": "dark",
        "ui_scale": "md",
        "view_mode": "md",
        "auto_offload_on_vam_exit": False,
        "tutorial_seen": False,
        "onboarding_vault_skipped": False,
        "vamhub_consent": False,
        "last_seen_version": "",
        "launch_bat": "",
        "launch_preset": "Plugins_UserDefaults.vap",
        "auto_inject_bridge": True,
        "close_action": "ask",
        "nav_pos": "top",
    }
    for path in (CONFIG_DEFAULT_PATH, CONFIG_LOCAL_PATH):
        try:
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        merged.update(data)
        except Exception:
            pass
    return merged


CONFIG: dict[str, Any] = {}
VAM_ROOT = ""
DATA_DIR = ""
ACTIVE_DIR = ""
MOUNTED_DIR = ""
VAULT_DIR = ""
INBOX_DIR = ""
DB_PATH = ""
LAST_INSTALL_REPORT_PATH = ""
LAST_LIBRARY_DEPS_REPORT_PATH = ""
IPC_DIR = ""
CMD_PATH = ""
STATUS_PATH = ""
CUA_EXTRACT_RESULT_PATH = ""
PROFILE_DIRS: list[str] = []
ACTIVE_PORT: int = 0


def get_active_port() -> int:
    return ACTIVE_PORT if ACTIVE_PORT > 0 else int(CONFIG.get("port", 8765))


def set_active_port(port: int) -> None:
    global ACTIVE_PORT
    ACTIVE_PORT = int(port) if port and int(port) > 0 else 0


def reload_paths() -> None:
    global CONFIG, VAM_ROOT, DATA_DIR, ACTIVE_DIR, MOUNTED_DIR, VAULT_DIR, INBOX_DIR
    global DB_PATH, LAST_INSTALL_REPORT_PATH, LAST_LIBRARY_DEPS_REPORT_PATH
    global IPC_DIR, CMD_PATH, STATUS_PATH, CUA_EXTRACT_RESULT_PATH, PROFILE_DIRS

    CONFIG = _load_config()
    VAM_ROOT = str(CONFIG.get("vam_root") or "").strip()
    DATA_DIR = str(CONFIG.get("data_dir") or "").strip() or (os.path.join(VAM_ROOT, "VaMVaultManager") if VAM_ROOT else os.path.join(PROJ_ROOT, "data"))
    ACTIVE_DIR = os.path.join(VAM_ROOT, "AddonPackages") if VAM_ROOT else ""
    MOUNTED_DIR = os.path.join(ACTIVE_DIR, "_VaultMounted") if ACTIVE_DIR else ""
    VAULT_DIR = str(CONFIG.get("vault_dir") or "").strip() or (os.path.join(VAM_ROOT, "AddonPackages_Vault") if VAM_ROOT else "")
    INBOX_DIR = str(CONFIG.get("inbox_dir") or "").strip() or (os.path.join(VAM_ROOT, "Install_New_Mods") if VAM_ROOT else "")
    DB_PATH = os.path.join(DATA_DIR, "vault.db")
    LAST_INSTALL_REPORT_PATH = os.path.join(DATA_DIR, "last_install_report.json")
    LAST_LIBRARY_DEPS_REPORT_PATH = os.path.join(DATA_DIR, "last_library_deps_report.json")
    IPC_DIR = os.path.join(VAM_ROOT, "Saves", "PluginData", "VaMVaultBridge") if VAM_ROOT else ""
    CMD_PATH = os.path.join(IPC_DIR, "cmd.json") if IPC_DIR else ""
    STATUS_PATH = os.path.join(IPC_DIR, "status.json") if IPC_DIR else ""
    CUA_EXTRACT_RESULT_PATH = os.path.join(IPC_DIR, "cua_extract_result.json") if IPC_DIR else ""
    PROFILE_DIRS = (
        [
            os.path.join(VAM_ROOT, "Custom", "Atom", "Person", "Appearance"),
            os.path.join(VAM_ROOT, "Saves", "Person", "appearance"),
        ]
        if VAM_ROOT
        else []
    )


reload_paths()


def is_configured() -> bool:
    return bool(VAM_ROOT and os.path.isfile(os.path.join(VAM_ROOT, "VaM.exe")))


def is_ntfs_path(path: str) -> bool:
    if not path:
        return False
    drive = os.path.splitdrive(os.path.abspath(path))[0]
    if not drive:
        return False
    root = drive + "\\"
    try:
        fs_buf = ctypes.create_unicode_buffer(64)
        ok = ctypes.windll.kernel32.GetVolumeInformationW(
            ctypes.c_wchar_p(root), None, 0, None, None, None, fs_buf, len(fs_buf)
        )
        return bool(ok) and fs_buf.value.upper() == "NTFS"
    except Exception:
        return False


def _validate_vault_dir(path: str, vam_root: str = "") -> str:
    root = vam_root or VAM_ROOT
    cleaned = os.path.abspath(path.strip().strip('"'))
    if not cleaned:
        raise ValueError("Vault folder path cannot be empty.")
    if not is_ntfs_path(cleaned):
        raise ValueError(f"Vault folder must be on an NTFS drive: {cleaned}")
    if root:
        root_abs = os.path.abspath(root)
        active_abs = os.path.join(root_abs, "AddonPackages")
        d_vam = os.path.splitdrive(root_abs)[0].upper()
        d_vault = os.path.splitdrive(cleaned)[0].upper()
        if d_vam and d_vault and d_vam != d_vault:
            raise ValueError(
                f"Vault folder ({d_vault}) must be on the same NTFS drive as VaM ({d_vam}) to support 0-byte hardlinks."
            )
        if os.path.normcase(cleaned) == os.path.normcase(root_abs):
            raise ValueError("Vault folder cannot be the VaM root folder itself.")
        try:
            if os.path.commonpath([active_abs, cleaned]) in (active_abs, cleaned):
                raise ValueError("Vault folder cannot overlap with AddonPackages.")
        except ValueError as e:
            if "overlap" in str(e):
                raise
    return cleaned


def _validate_inbox_dir(path: str, vam_root: str = "", vault_dir: str = "") -> str:
    root = vam_root or VAM_ROOT
    vdir = vault_dir or VAULT_DIR
    cleaned = os.path.abspath(path.strip().strip('"'))
    if not cleaned:
        raise ValueError("Install Mods inbox path cannot be empty.")
    if root:
        root_abs = os.path.abspath(root)
        active_abs = os.path.join(root_abs, "AddonPackages")
        if os.path.normcase(cleaned) == os.path.normcase(root_abs):
            raise ValueError("Inbox folder cannot be the VaM root folder itself.")
        try:
            if os.path.commonpath([active_abs, cleaned]) in (active_abs, cleaned):
                raise ValueError("Inbox folder cannot overlap with AddonPackages.")
        except ValueError as e:
            if "overlap" in str(e):
                raise
    if vdir and os.path.normcase(cleaned) == os.path.normcase(os.path.abspath(vdir)):
        raise ValueError("Inbox folder cannot be the same as the Vault folder.")
    return cleaned


def get_config_status() -> dict[str, Any]:
    plugin_dst = os.path.join(VAM_ROOT, "Custom", "Scripts", "VaMVaultBridge", "VaMVaultBridge.cs") if VAM_ROOT else ""
    browse_path = os.path.join(VAM_ROOT, "browse_sites.json") if VAM_ROOT else ""
    bookmark_ok = False
    if browse_path and os.path.isfile(browse_path):
        try:
            txt = open(browse_path, "r", encoding="utf-8-sig").read()
            port = get_active_port()
            bookmark_ok = f"127.0.0.1:{port}" in txt
        except Exception:
            bookmark_ok = False
    detected_root = APP_DIR if os.path.isfile(os.path.join(APP_DIR, "VaM.exe")) else ""
    default_vault = os.path.join(VAM_ROOT, "AddonPackages_Vault") if VAM_ROOT else ""
    default_inbox = os.path.join(VAM_ROOT, "Install_New_Mods") if VAM_ROOT else ""
    return {
        "vam_root": VAM_ROOT,
        "detected_vam_root": detected_root,
        "data_dir": DATA_DIR,
        "vault_dir": VAULT_DIR,
        "inbox_dir": INBOX_DIR,
        "default_vault_dir": default_vault,
        "default_inbox_dir": default_inbox,
        "host": str(CONFIG.get("host", "127.0.0.1")),
        "port": get_active_port(),
        "lang": str(CONFIG.get("lang", "zh")),
        "theme": str(CONFIG.get("theme", "dark")),
        "ui_scale": str(CONFIG.get("ui_scale", "md")),
        "view_mode": str(CONFIG.get("view_mode", "md")),
        "auto_offload_on_vam_exit": bool(CONFIG.get("auto_offload_on_vam_exit", False)),
        "is_configured": is_configured(),
        "is_ntfs": is_ntfs_path(VAM_ROOT) if VAM_ROOT else False,
        "plugin_installed": bool(plugin_dst and os.path.isfile(plugin_dst)),
        "bookmark_installed": bookmark_ok,
        "tutorial_seen": bool(CONFIG.get("tutorial_seen", False)),
        "onboarding_vault_skipped": bool(CONFIG.get("onboarding_vault_skipped", False)),
        "vamhub_consent": bool(CONFIG.get("vamhub_consent", False)),
        "app_version": APP_VERSION,
        "can_self_update": bool(getattr(sys, "frozen", False)),
        "last_seen_version": str(CONFIG.get("last_seen_version") or ""),
        "github_releases_url": GITHUB_RELEASES_URL,
        "changelog": CHANGELOG,
        "launch_bat": str(CONFIG.get("launch_bat") or ""),
        "launch_preset": str(CONFIG.get("launch_preset") or "Plugins_UserDefaults.vap"),
        "auto_inject_bridge": bool(CONFIG.get("auto_inject_bridge", True)),
        "close_action": str(CONFIG.get("close_action") or "ask"),
        "nav_pos": str(CONFIG.get("nav_pos") or "top"),
        "proxy_url": str(CONFIG.get("proxy_url") or ""),
    }


def configure_vam_root(
    vam_root: str | None = None,
    auto_offload: bool | None = None,
    lang: str | None = None,
    tutorial_seen: bool | None = None,
    onboarding_vault_skipped: bool | None = None,
    theme: str | None = None,
    ui_scale: str | None = None,
    view_mode: str | None = None,
    vault_dir: str | None = None,
    inbox_dir: str | None = None,
    vamhub_consent: bool | None = None,
    last_seen_version: str | None = None,
    launch_bat: str | None = None,
    launch_preset: str | None = None,
    auto_inject_bridge: bool | None = None,
    close_action: str | None = None,
    nav_pos: str | None = None,
    proxy_url: str | None = None,
) -> dict[str, Any]:
    cur = _load_config()
    if vam_root is not None:
        cleaned = vam_root.strip().strip('"')
        if not cleaned or not os.path.isfile(os.path.join(cleaned, "VaM.exe")):
            raise ValueError(f"VaM.exe not found in: {cleaned}")
        old_root = str(cur.get("vam_root") or "").strip()
        if old_root and os.path.normcase(os.path.abspath(old_root)) != os.path.normcase(os.path.abspath(cleaned)):
            cur["onboarding_vault_skipped"] = False
        cur["vam_root"] = cleaned
        if not cur.get("data_dir") or not os.path.isdir(str(cur.get("data_dir"))):
            cur["data_dir"] = os.path.join(cleaned, "VaMVaultManager")
    eff_root = str(cur.get("vam_root") or VAM_ROOT).strip()
    if vault_dir is not None:
        vd = str(vault_dir).strip().strip('"')
        if not vd:
            cur["vault_dir"] = ""
        else:
            valid_vd = _validate_vault_dir(vd, eff_root)
            def_vd = os.path.join(eff_root, "AddonPackages_Vault") if eff_root else ""
            cur["vault_dir"] = "" if (def_vd and os.path.normcase(valid_vd) == os.path.normcase(os.path.abspath(def_vd))) else valid_vd
    eff_vault = str(cur.get("vault_dir") or "").strip() or (os.path.join(eff_root, "AddonPackages_Vault") if eff_root else "")
    if inbox_dir is not None:
        ib = str(inbox_dir).strip().strip('"')
        if not ib:
            cur["inbox_dir"] = ""
        else:
            valid_ib = _validate_inbox_dir(ib, eff_root, eff_vault)
            def_ib = os.path.join(eff_root, "Install_New_Mods") if eff_root else ""
            cur["inbox_dir"] = "" if (def_ib and os.path.normcase(valid_ib) == os.path.normcase(os.path.abspath(def_ib))) else valid_ib
    if auto_offload is not None:
        cur["auto_offload_on_vam_exit"] = bool(auto_offload)
    if lang is not None and lang in ("zh", "zh-CN", "en"):
        cur["lang"] = lang
    if proxy_url is not None:
        cur["proxy_url"] = _normalize_proxy_url(proxy_url)
    if tutorial_seen is not None:
        cur["tutorial_seen"] = bool(tutorial_seen)
    if onboarding_vault_skipped is not None:
        cur["onboarding_vault_skipped"] = bool(onboarding_vault_skipped)
    if theme is not None and theme in ("dark", "light", "system"):
        cur["theme"] = theme
    if ui_scale is not None and ui_scale in ("sm", "md", "lg", "xl"):
        cur["ui_scale"] = ui_scale
    if view_mode is not None and view_mode in ("list", "sm", "md", "lg"):
        cur["view_mode"] = view_mode
    if vamhub_consent is not None:
        cur["vamhub_consent"] = bool(vamhub_consent)
    if last_seen_version is not None:
        cur["last_seen_version"] = str(last_seen_version).strip()
    if launch_bat is not None:
        cur["launch_bat"] = str(launch_bat).strip()
    if launch_preset is not None:
        cur["launch_preset"] = str(launch_preset).strip() or "Plugins_UserDefaults.vap"
    if auto_inject_bridge is not None:
        cur["auto_inject_bridge"] = bool(auto_inject_bridge)
    if close_action is not None and close_action in ("ask", "tray", "quit"):
        cur["close_action"] = close_action
    if nav_pos is not None and nav_pos in ("top", "bottom", "left", "right"):
        cur["nav_pos"] = nav_pos

    with open(CONFIG_LOCAL_PATH, "w", encoding="utf-8") as f:
        json.dump(cur, f, indent=2, ensure_ascii=False)
    reload_paths()
    if VAM_ROOT:
        for d in (VAULT_DIR, MOUNTED_DIR, INBOX_DIR, IPC_DIR, DATA_DIR):
            if d:
                os.makedirs(d, exist_ok=True)
    invalidate_profiles_cache()
    return get_config_status()


def _move_tree_files(src_root: str, dst_root: str) -> int:
    if not os.path.isdir(src_root):
        os.makedirs(dst_root, exist_ok=True)
        return 0
    src_abs = os.path.abspath(src_root)
    dst_abs = os.path.abspath(dst_root)
    try:
        if os.path.commonpath([src_abs, dst_abs]) == src_abs:
            raise ValueError(f"Cannot move folder into a subdirectory of itself: {dst_abs}")
    except ValueError as e:
        if "subdirectory" in str(e):
            raise
    os.makedirs(dst_abs, exist_ok=True)
    to_move: list[tuple[str, str]] = []
    for dp, _, fns in os.walk(src_abs):
        for fn in fns:
            sfp = os.path.join(dp, fn)
            rel = os.path.relpath(sfp, src_abs)
            dfp = os.path.join(dst_abs, rel)
            if os.path.exists(dfp):
                raise ValueError(f"Destination already contains file: {rel}")
            to_move.append((sfp, dfp))
    moved = 0
    for sfp, dfp in to_move:
        os.makedirs(os.path.dirname(dfp), exist_ok=True)
        shutil.move(sfp, dfp)
        moved += 1
    for dp, dns, fns in os.walk(src_abs, topdown=False):
        if dp == src_abs:
            continue
        try:
            if not dns and not fns:
                os.rmdir(dp)
            elif not os.listdir(dp):
                os.rmdir(dp)
        except OSError:
            pass
    try:
        if os.path.isdir(src_abs) and not os.listdir(src_abs):
            os.rmdir(src_abs)
    except OSError:
        pass
    return moved


def relocate_directories(
    new_vault_dir: str | None = None,
    new_inbox_dir: str | None = None,
) -> dict[str, Any]:
    if not is_configured():
        raise ValueError("Please configure a valid VaM folder first.")
    default_vault = os.path.abspath(os.path.join(VAM_ROOT, "AddonPackages_Vault"))
    default_inbox = os.path.abspath(os.path.join(VAM_ROOT, "Install_New_Mods"))
    cur_vault = os.path.abspath(VAULT_DIR)
    cur_inbox = os.path.abspath(INBOX_DIR)

    target_vault = cur_vault
    if new_vault_dir is not None:
        raw_v = str(new_vault_dir).strip().strip('"')
        target_vault = default_vault if not raw_v else _validate_vault_dir(raw_v, VAM_ROOT)

    target_inbox = cur_inbox
    if new_inbox_dir is not None:
        raw_i = str(new_inbox_dir).strip().strip('"')
        target_inbox = default_inbox if not raw_i else _validate_inbox_dir(raw_i, VAM_ROOT, target_vault)

    moved_vault = 0
    moved_inbox = 0

    if os.path.normcase(target_vault) != os.path.normcase(cur_vault):
        if os.path.isdir(MOUNTED_DIR) and os.listdir(MOUNTED_DIR):
            unmount_all()
        moved_vault = _move_tree_files(cur_vault, target_vault)

    if os.path.normcase(target_inbox) != os.path.normcase(cur_inbox):
        moved_inbox = _move_tree_files(cur_inbox, target_inbox)

    cfg = configure_vam_root(
        vault_dir=target_vault if new_vault_dir is not None else None,
        inbox_dir=target_inbox if new_inbox_dir is not None else None,
    )
    return {
        "ok": True,
        "moved_vault": moved_vault,
        "moved_inbox": moved_inbox,
        "config": cfg,
        "stats": get_stats(),
    }


def integrate_vam() -> dict[str, Any]:
    if not is_configured():
        raise ValueError("Please configure a valid VaM folder first.")
    host = str(CONFIG.get("host", "127.0.0.1"))
    port = get_active_port()
    url = f"http://{host}:{port}"

    # 1. Deploy VaMVaultBridge.cs
    src_plugin = os.path.join(BUNDLE_DIR, "plugin", "VaMVaultBridge.cs")
    dst_plugin_dir = os.path.join(VAM_ROOT, "Custom", "Scripts", "VaMVaultBridge")
    dst_plugin = os.path.join(dst_plugin_dir, "VaMVaultBridge.cs")
    os.makedirs(dst_plugin_dir, exist_ok=True)
    shutil.copy2(src_plugin, dst_plugin)

    # 2. Backup & update browse_sites.json
    browse_path = os.path.join(VAM_ROOT, "browse_sites.json")
    sites: list[list[str]] = []
    if os.path.isfile(browse_path):
        bak = browse_path + ".bak"
        if not os.path.exists(bak):
            shutil.copy2(browse_path, bak)
        try:
            data = json.loads(open(browse_path, "r", encoding="utf-8-sig").read())
            if isinstance(data, dict) and isinstance(data.get("sites"), list):
                sites = [
                    s for s in data["sites"]
                    if isinstance(s, list)
                    and len(s) >= 2
                    and str(s[0]).strip().lower() != "vam assistant"
                    and url not in str(s[1])
                ]
        except Exception:
            sites = []
    sites.insert(0, ["VAM Assistant", url])
    with open(browse_path, "w", encoding="utf-8") as f:
        json.dump({"sites": sites}, f, indent=3, ensure_ascii=False)

    # 3. Backup & update whitelist_domains.json
    wl_path = os.path.join(VAM_ROOT, "whitelist_domains.json")
    needed_domains = [host, f"{host}:{port}", "localhost", f"localhost:{port}"]
    if os.path.isfile(wl_path):
        bak = wl_path + ".bak"
        if not os.path.exists(bak):
            shutil.copy2(wl_path, bak)
        txt = open(wl_path, "r", encoding="utf-8-sig").read()
        missing_domains = [d for d in needed_domains if f'"{d}"' not in txt]
        if missing_domains:
            add_str = "".join(f'      "{d}",\n' for d in missing_domains)
            new_txt = re.sub(r'(\]\s*\}\s*)$', add_str + r'\1', txt, count=1)
            with open(wl_path, "w", encoding="utf-8") as f:
                f.write(new_txt)

    return {"ok": True, "plugin_path": dst_plugin, "bookmark_url": url, "config": get_config_status()}


def sync_vam_port_if_integrated() -> bool:
    if not is_configured():
        return False
    plugin_dst = os.path.join(VAM_ROOT, "Custom", "Scripts", "VaMVaultBridge", "VaMVaultBridge.cs")
    browse_path = os.path.join(VAM_ROOT, "browse_sites.json")
    if not (os.path.isfile(plugin_dst) and os.path.isfile(browse_path)):
        return False
    try:
        btxt = open(browse_path, "r", encoding="utf-8-sig").read()
    except Exception:
        return False
    if "vam assistant" not in btxt.lower():
        return False
    host = str(CONFIG.get("host", "127.0.0.1"))
    port = get_active_port()
    target_hostport = f"{host}:{port}"
    wl_path = os.path.join(VAM_ROOT, "whitelist_domains.json")
    wl_ok = True
    if os.path.isfile(wl_path):
        try:
            wtxt = open(wl_path, "r", encoding="utf-8-sig").read()
            wl_ok = f'"{target_hostport}"' in wtxt and f'"localhost:{port}"' in wtxt
        except Exception:
            wl_ok = True
    if target_hostport in btxt and wl_ok:
        return False
    integrate_vam()
    return True

CORE_CREATORS = {"vamx", "meshedvr"}
ANIM_ATOM_TYPES = {"AnimationPattern", "AudioSource", "UIButton", "SubScene"}
ANIM_PLUGIN_KEYWORDS = (
    "timeline", "vammoan", "vamsync", "logicbrick", "vamstory", "story",
    "dollmaster", "vrhand", "subscene", "dance", "idle",
)

_SCAN_LOCK = threading.Lock()
_SCAN_STATE: dict[str, Any] = {
    "running": False,
    "phase": "idle",
    "done": 0,
    "total": 0,
    "error": "",
}


def get_scan_progress() -> dict[str, Any]:
    with _SCAN_LOCK:
        return dict(_SCAN_STATE)


def set_scan_progress(**kwargs: Any) -> None:
    with _SCAN_LOCK:
        _SCAN_STATE.update(kwargs)
OTHER_ASSET_CATEGORIES = ("Morphs", "Skin/Texture", "AssetBundle", "Other/Preset", "Audio")

VAR_NAME_RE = re.compile(r"^([^.]+)\.(.+?)\.(\d+)(?:\s*\(\d+\))?\.var$", re.IGNORECASE)
VAR_REF_RE = re.compile(r'"([^"\/\\:]+?\.[^"\/\\:]+?\.(?:\d+|latest)):\/', re.IGNORECASE)
IMAGE_EXTS = (".jpg", ".jpeg", ".png")
LOOK_NAME_KEYWORDS = ("look", "[looks]", "appearance", "preset_")
TOGGLEABLE_CATEGORIES = (
    "Clothing",
    "Hair",
    "Morphs",
    "Skin/Texture",
    "AssetBundle",
    "Look/Character",
    "Other/Preset",
    "Audio",
)
TEXTURE_MAP_HINTS = ("normal", "_n.", "_nm.", "_d.", "rough", "spec", "bump", "alpha", "mask", "metal", "gloss", "_ao.", "occlusion")


def get_conn() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    init_db(conn)
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS packages (
            uid TEXT PRIMARY KEY,
            creator TEXT NOT NULL,
            pkg_name TEXT NOT NULL,
            version INTEGER NOT NULL,
            pkg_key TEXT NOT NULL,
            location TEXT NOT NULL,
            rel_path TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            mtime REAL NOT NULL,
            category TEXT NOT NULL,
            scenes_json TEXT NOT NULL,
            deps_json TEXT NOT NULL,
            is_mounted INTEGER NOT NULL DEFAULT 0,
            tag TEXT NOT NULL DEFAULT 'scene',
            tag_locked INTEGER NOT NULL DEFAULT 0,
            category_locked INTEGER NOT NULL DEFAULT 0,
            thumb_entry TEXT,
            is_favorite INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_pkg_key ON packages(pkg_key);
        CREATE INDEX IF NOT EXISTS idx_category ON packages(category);
        CREATE INDEX IF NOT EXISTS idx_location ON packages(location);
        CREATE INDEX IF NOT EXISTS idx_creator ON packages(creator);
        CREATE INDEX IF NOT EXISTS idx_is_mounted ON packages(is_mounted);
        """
    )
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(packages)").fetchall()}
    if "tag" not in cols:
        conn.execute("ALTER TABLE packages ADD COLUMN tag TEXT NOT NULL DEFAULT 'scene'")
    if "tag_locked" not in cols:
        conn.execute("ALTER TABLE packages ADD COLUMN tag_locked INTEGER NOT NULL DEFAULT 0")
    if "category_locked" not in cols:
        conn.execute("ALTER TABLE packages ADD COLUMN category_locked INTEGER NOT NULL DEFAULT 0")
    if "thumb_entry" not in cols:
        conn.execute("ALTER TABLE packages ADD COLUMN thumb_entry TEXT")
    if "is_favorite" not in cols:
        conn.execute("ALTER TABLE packages ADD COLUMN is_favorite INTEGER NOT NULL DEFAULT 0")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tag ON packages(tag)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_is_favorite ON packages(is_favorite)")
    conn.commit()


def parse_var_filename(filename: str) -> tuple[str, str, str, int, str]:
    uid = filename[:-4] if filename.lower().endswith(".var") else filename
    m = VAR_NAME_RE.match(filename)
    if m:
        creator = m.group(1)
        pkg_name = m.group(2)
        version = int(m.group(3))
        pkg_key = f"{creator}.{pkg_name}".lower()
        return uid, creator, pkg_name, version, pkg_key
    parts = uid.split(".", 1)
    if len(parts) == 2:
        creator, rest = parts
        pkg_key = f"{creator}.{rest}".lower()
        return uid, creator, rest, 0, pkg_key
    return uid, "Unknown", uid, 0, uid.lower()


def _collect_deps(dep_dict: Any, out: set[str]) -> None:
    if not isinstance(dep_dict, dict):
        return
    for k, v in dep_dict.items():
        if isinstance(k, str) and "." in k:
            out.add(k)
        if isinstance(v, dict) and "dependencies" in v:
            _collect_deps(v["dependencies"], out)


def _find_profile_thumb(full_path: str) -> str | None:
    # VaM commonly saves thumbnails as Preset_2b.vap.jpg or Preset_2b.jpg
    stem, _ = os.path.splitext(full_path)
    candidates = [full_path + ext for ext in IMAGE_EXTS] + [stem + ext for ext in IMAGE_EXTS]
    for c in candidates:
        if os.path.isfile(c):
            return os.path.relpath(c, VAM_ROOT).replace("\\", "/")
    return None


_CACHE_LOCK = threading.Lock()
_PROFILE_FILE_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_PROFILES_GRAPH_CACHE: tuple[Any, list[dict[str, Any]], list[str], dict[str, int]] | None = None


def invalidate_profiles_cache() -> None:
    global _PROFILES_GRAPH_CACHE
    with _CACHE_LOCK:
        _PROFILES_GRAPH_CACHE = None


def _count_profile_files() -> int:
    seen: set[str] = set()
    for base in PROFILE_DIRS:
        if not os.path.isdir(base):
            continue
        for dp, _, fns in os.walk(base):
            for fn in fns:
                if fn.lower().endswith((".vap", ".json")):
                    seen.add(os.path.normcase(os.path.join(dp, fn)))
    return len(seen)


def _scan_raw_profile_files() -> list[dict[str, Any]]:
    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    cuam_mtime, trigger_map = _load_cuam_trigger_map()
    with _CACHE_LOCK:
        for base in PROFILE_DIRS:
            if not os.path.isdir(base):
                continue
            for dp, _, fns in os.walk(base):
                for fn in fns:
                    if not fn.lower().endswith((".vap", ".json")):
                        continue
                    fp = os.path.join(dp, fn)
                    nfp = os.path.normcase(fp)
                    if nfp in seen:
                        continue
                    seen.add(nfp)
                    try:
                        st = os.stat(fp)
                    except OSError:
                        continue
                    cache_ts = st.st_mtime + cuam_mtime * 0.0001
                    cached = _PROFILE_FILE_CACHE.get(nfp)
                    if cached is not None and abs(cached[0] - cache_ts) < 1e-6:
                        items.append(cached[1])
                        continue
                    try:
                        with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                            txt = f.read()
                    except Exception:
                        continue
                    ref_keys: set[str] = set()
                    for m in VAR_REF_RE.finditer(txt):
                        ref = m.group(1).strip()
                        parts = ref.rsplit(".", 1)
                        if len(parts) == 2 and "." in parts[0]:
                            ref_keys.add(parts[0].lower())
                    cua_presets, cua_refs = _get_linked_cuam_info(txt, trigger_map)
                    for ref in cua_refs:
                        parts = ref.rsplit(".", 1)
                        if len(parts) == 2 and "." in parts[0]:
                            ref_keys.add(parts[0].lower())
                    entry = {
                        "rel_path": os.path.relpath(fp, VAM_ROOT).replace("\\", "/"),
                        "name": os.path.splitext(fn)[0],
                        "filename": fn,
                        "mtime": st.st_mtime,
                        "thumb_rel": _find_profile_thumb(fp),
                        "ref_keys": ref_keys,
                        "cua_presets": cua_presets,
                        "has_cua_preset": bool(cua_presets),
                    }
                    _PROFILE_FILE_CACHE[nfp] = (cache_ts, entry)
                    items.append(entry)
        # Evict deleted files
        stale = [k for k in _PROFILE_FILE_CACHE if k not in seen]
        for k in stale:
            del _PROFILE_FILE_CACHE[k]
    return items


def _var_has_appearance(full_path: str) -> bool:
    try:
        with zipfile.ZipFile(full_path, "r") as z:
            for n in z.namelist():
                nl = n.lower()
                if ("saves/person/appearance/" in nl or "custom/atom/person/appearance/" in nl) and nl.endswith(
                    (".json", ".vap")
                ):
                    return True
    except Exception:
        pass
    return False


_TYPE_PERSON_RE = re.compile(rb'"type"\s*:\s*"Person"')
_TYPE_ANIM_RE = re.compile(rb'"type"\s*:\s*"(?:AnimationPattern|AudioSource|UIButton|SubScene)"')
_PLUGIN_MGR_RE = re.compile(rb'"id"\s*:\s*"PluginManager"[\s\S]{0,6000}')
_MOTION_STEPS_RE = re.compile(rb'"id"\s*:\s*"MotionAnimationMaster"[\s\S]{0,500}?"(?:steps|frames)"\s*:\s*\[\s*\{')


def _classify_scene_structural(zf: zipfile.ZipFile, scene_entry: str) -> str:
    """Fast creator-agnostic structural classifier using byte regex (no full JSON parse)."""
    try:
        info = zf.getinfo(scene_entry)
        # Huge scene JSONs (> 15 MB uncompressed) are full animated/story scenes, never simple static look cards
        if info.file_size > 15 * 1024 * 1024:
            return "scene"
        raw = zf.read(info)
        persons = len(_TYPE_PERSON_RE.findall(raw))
        if persons != 1:
            return "scene"
        anim_atoms = len(_TYPE_ANIM_RE.findall(raw))
        if anim_atoms > 2:
            return "scene"
        if _MOTION_STEPS_RE.search(raw):
            return "scene"
        for m in _PLUGIN_MGR_RE.finditer(raw):
            chunk = m.group(0).lower()
            if any(kw.encode("ascii") in chunk for kw in ANIM_PLUGIN_KEYWORDS):
                return "scene"
        return "character"
    except Exception:
        return "scene"


def classify_tag(
    creator: str,
    pkg_name: str,
    pkg_key: str,
    has_appearance: bool,
    profile_ref_keys: set[str],
) -> str:
    # Fallback helper when structural scene JSON is unavailable
    pnl = pkg_name.lower()
    if pkg_key in profile_ref_keys:
        return "character"
    if any(kw in pnl for kw in LOOK_NAME_KEYWORDS):
        return "character"
    if has_appearance:
        return "character"
    return "scene"


def _pick_asset_thumb(names: list[str]) -> str | None:
    stem_imgs: dict[str, str] = {}
    item_stems: list[str] = []
    jpg_candidates: list[str] = []
    png_candidates: list[str] = []

    for name in names:
        norm = name.replace("\\", "/")
        nl = norm.lower()
        if nl.endswith(IMAGE_EXTS):
            stem = os.path.splitext(norm)[0].lower()
            if stem not in stem_imgs or nl.endswith((".jpg", ".jpeg")):
                stem_imgs[stem] = norm
            base = os.path.basename(nl)
            if not any(h in base for h in TEXTURE_MAP_HINTS):
                if nl.endswith((".jpg", ".jpeg")):
                    jpg_candidates.append(norm)
                else:
                    png_candidates.append(norm)
        elif nl.endswith((".vam", ".vap", ".json")) and (
            nl.startswith("custom/clothing/")
            or nl.startswith("custom/hair/")
            or nl.startswith("custom/atom/person/appearance/")
            or nl.startswith("saves/person/appearance/")
            or nl.startswith("saves/scene/")
        ):
            item_stems.append(os.path.splitext(norm)[0].lower())
            item_stems.append(norm.lower())  # also match file.vap.jpg

    for st in sorted(item_stems):
        if st in stem_imgs:
            return stem_imgs[st]
    if jpg_candidates:
        return sorted(jpg_candidates)[0]
    if png_candidates:
        return sorted(png_candidates)[0]
    return None


def inspect_var(full_path: str, filename: str, profile_ref_keys: set[str] | None = None) -> tuple[str, str, str, str, str | None]:
    uid, creator, pkg_name, _, pkg_key = parse_var_filename(filename)
    creator_l = creator.lower()
    cats: set[str] = set()
    scenes: list[dict[str, Any]] = []
    deps: set[str] = set()
    has_appearance = False
    thumb_entry: str | None = None

    try:
        with zipfile.ZipFile(full_path, "r") as z:
            names = z.namelist()
            scene_entries: list[str] = []
            scene_images: dict[str, str] = {}
            fallback_scene_imgs: list[str] = []

            for name in names:
                norm = name.replace("\\", "/")
                nl = norm.lower()
                if nl == "meta.json":
                    try:
                        meta = json.loads(z.read(name).decode("utf-8", errors="replace"))
                        _collect_deps(meta.get("dependencies", {}), deps)
                    except Exception:
                        pass
                elif nl.startswith("saves/scene/") and nl.endswith(".json"):
                    if nl == "saves/scene/meshedvr/default.json":
                        continue
                    base_name = os.path.basename(norm)
                    if base_name.startswith("."):
                        continue
                    cats.add("Scene")
                    scene_entries.append(norm)
                elif nl.startswith("saves/scene/") and nl.endswith(IMAGE_EXTS):
                    stem = os.path.splitext(norm)[0].lower()
                    scene_images[stem] = norm
                    fallback_scene_imgs.append(norm)
                elif (
                    nl.startswith("saves/person/appearance/")
                    or nl.startswith("custom/atom/person/appearance/")
                ) and (nl.endswith(".json") or nl.endswith(".vap")):
                    cats.add("Look/Character")
                    has_appearance = True
                elif nl.startswith("custom/clothing/"):
                    cats.add("Clothing")
                elif nl.startswith("custom/hair/"):
                    cats.add("Hair")
                elif nl.startswith("custom/atom/person/morphs/"):
                    cats.add("Morphs")
                elif nl.startswith("custom/scripts/") or nl.endswith(".cs") or nl.endswith(".cslist"):
                    cats.add("Plugin/Script")
                elif nl.startswith("custom/assets/") or nl.endswith(".assetbundle"):
                    cats.add("AssetBundle")
                elif nl.startswith("custom/atom/person/textures/") or nl.startswith("custom/atom/person/skin/"):
                    cats.add("Skin/Texture")
                elif nl.startswith("custom/sounds/"):
                    cats.add("Audio")

            fallback_img = sorted(fallback_scene_imgs)[0] if fallback_scene_imgs else None
            for se in sorted(scene_entries):
                stem = os.path.splitext(se)[0].lower()
                thumb = scene_images.get(stem) or fallback_img
                sname = os.path.splitext(os.path.basename(se))[0]
                scenes.append({"path": se, "name": sname, "thumb": thumb})

            thumb_entry = (scenes[0]["thumb"] if scenes and scenes[0].get("thumb") else None) or _pick_asset_thumb(names)
            structural_tag = _classify_scene_structural(z, scenes[0]["path"]) if scenes else None

    except Exception:
        return "Corrupt", "[]", "[]", "scene", None

    if creator_l in CORE_CREATORS:
        category = "Core/Framework"
    elif "Scene" in cats:
        category = "Scene"
    else:
        category = "Other/Preset"
        for prio in [
            "Look/Character",
            "Clothing",
            "Hair",
            "Plugin/Script",
            "Morphs",
            "AssetBundle",
            "Skin/Texture",
            "Audio",
        ]:
            if prio in cats:
                category = prio
                break

    if category == "Look/Character":
        tag = "character"
    elif structural_tag is not None:
        tag = structural_tag
    else:
        tag = classify_tag(creator, pkg_name, pkg_key, has_appearance, profile_ref_keys or set())
    return category, json.dumps(scenes, ensure_ascii=False), json.dumps(sorted(deps), ensure_ascii=False), tag, thumb_entry


def _walk_location(
    base_dir: str, location: str, skip_dir_name: str | None = None
) -> list[tuple[str, str, str, int, float, str]]:
    found: list[tuple[str, str, str, int, float, str]] = []
    if not os.path.isdir(base_dir):
        return found
    for dirpath, dirnames, filenames in os.walk(base_dir):
        if skip_dir_name and os.path.normcase(dirpath) == os.path.normcase(base_dir):
            dirnames[:] = [d for d in dirnames if d.lower() != skip_dir_name.lower()]
        for fn in filenames:
            if not fn.lower().endswith(".var"):
                continue
            fp = os.path.join(dirpath, fn)
            try:
                st = os.stat(fp)
            except OSError:
                continue
            rel = os.path.relpath(fp, base_dir)
            found.append((fp, fn, rel, st.st_size, st.st_mtime, location))
    return found


def sync_mounted_flags(conn: sqlite3.Connection) -> set[str]:
    mounted_uids: set[str] = set()
    if os.path.isdir(MOUNTED_DIR):
        for fn in os.listdir(MOUNTED_DIR):
            if fn.lower().endswith(".var"):
                mounted_uids.add(fn[:-4])
    conn.execute("UPDATE packages SET is_mounted = 0 WHERE is_mounted != 0")
    if mounted_uids:
        conn.executemany(
            "UPDATE packages SET is_mounted = 1 WHERE uid = ?",
            [(u,) for u in mounted_uids],
        )
    conn.commit()
    return mounted_uids


def scan_all(max_workers: int = 16) -> dict[str, Any]:
    set_scan_progress(running=True, phase="walking", done=0, total=0, error="")
    conn: sqlite3.Connection | None = None
    try:
        os.makedirs(VAULT_DIR, exist_ok=True)
        os.makedirs(MOUNTED_DIR, exist_ok=True)

        profile_ref_keys: set[str] = set()
        for p in _scan_raw_profile_files():
            profile_ref_keys.update(p["ref_keys"])

        conn = get_conn()
        existing = {}
        for row in conn.execute(
            "SELECT uid, location, rel_path, size_bytes, mtime, category, scenes_json, deps_json, tag, tag_locked, thumb_entry FROM packages"
        ):
            existing[row["uid"]] = row

        all_files = _walk_location(ACTIVE_DIR, "active", skip_dir_name="_VaultMounted")
        all_files.extend(_walk_location(VAULT_DIR, "vault"))

        to_inspect: list[tuple[str, str, str, int, float, str, str, str, str, int, str]] = []
        rows_to_upsert: list[tuple[Any, ...]] = []
        seen_uids: set[str] = set()
        reused = 0

        for fp, fn, rel, sz, mtime, loc in all_files:
            uid, creator, pkg_name, ver, pkg_key = parse_var_filename(fn)
            if uid in seen_uids:
                continue
            seen_uids.add(uid)
            old = existing.get(uid)
            if (
                old is not None
                and old["rel_path"] == rel
                and old["size_bytes"] == sz
                and abs(old["mtime"] - mtime) < 1e-3
                and old["location"] == loc
            ):
                reused += 1
                continue
            if (
                old is not None
                and old["size_bytes"] == sz
                and abs(old["mtime"] - mtime) < 1e-3
                and old["location"] != loc
            ):
                rows_to_upsert.append(
                    (
                        uid, creator, pkg_name, ver, pkg_key, loc, rel, sz, mtime,
                        old["category"], old["scenes_json"], old["deps_json"], 0,
                        old["tag"], old["tag_locked"], old["thumb_entry"],
                    )
                )
                reused += 1
                continue
            to_inspect.append((fp, fn, rel, sz, mtime, loc, uid, creator, pkg_name, ver, pkg_key))

        total_inspect = len(to_inspect)
        set_scan_progress(phase="inspecting", done=0, total=total_inspect)
        done_count = 0

        if to_inspect:
            def _worker(item: tuple[str, str, str, int, float, str, str, str, str, int, str]) -> tuple[Any, ...]:
                nonlocal done_count
                fp, fn, rel, sz, mtime, loc, uid, creator, pkg_name, ver, pkg_key = item
                cat, scenes_json, deps_json, tag, thumb_entry = inspect_var(fp, fn, profile_ref_keys)
                with _SCAN_LOCK:
                    done_count += 1
                    _SCAN_STATE["done"] = done_count
                return (uid, creator, pkg_name, ver, pkg_key, loc, rel, sz, mtime, cat, scenes_json, deps_json, 0, tag, 0, thumb_entry)

            with ThreadPoolExecutor(max_workers=max_workers) as ex:
                rows_to_upsert.extend(ex.map(_worker, to_inspect))

        set_scan_progress(phase="saving", done=total_inspect, total=total_inspect)

        if rows_to_upsert:
            conn.executemany(
                """
                INSERT INTO packages (
                    uid, creator, pkg_name, version, pkg_key, location, rel_path,
                    size_bytes, mtime, category, scenes_json, deps_json, is_mounted, tag, tag_locked, thumb_entry
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(uid) DO UPDATE SET
                    creator=excluded.creator,
                    pkg_name=excluded.pkg_name,
                    version=excluded.version,
                    pkg_key=excluded.pkg_key,
                    location=excluded.location,
                    rel_path=excluded.rel_path,
                    size_bytes=excluded.size_bytes,
                    mtime=excluded.mtime,
                    category=CASE WHEN packages.category_locked = 1 THEN packages.category ELSE excluded.category END,
                    scenes_json=excluded.scenes_json,
                    deps_json=excluded.deps_json,
                    thumb_entry=excluded.thumb_entry,
                    tag=CASE WHEN packages.tag_locked = 1 THEN packages.tag ELSE excluded.tag END
                """,
                rows_to_upsert,
            )

        stale_uids = set(existing.keys()) - seen_uids
        if stale_uids:
            conn.executemany("DELETE FROM packages WHERE uid = ?", [(u,) for u in stale_uids])

        conn.commit()
        sync_mounted_flags(conn)
        invalidate_profiles_cache()
        set_scan_progress(running=False, phase="idle", done=total_inspect, total=total_inspect, error="")
        stats = get_stats(conn)
        stats["inspected"] = total_inspect
        stats["reused"] = reused
        stats["removed_stale"] = len(stale_uids)
        return stats
    except Exception as e:
        set_scan_progress(running=False, phase="error", error=str(e))
        raise
    finally:
        if conn is not None:
            conn.close()


def refresh_tags(max_workers: int = 16) -> dict[str, Any]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT uid, creator, pkg_name, pkg_key, category, location, rel_path, scenes_json FROM packages WHERE tag_locked = 0 AND category IN ('Scene', 'Look/Character')"
    ).fetchall()

    def _worker(r: sqlite3.Row) -> tuple[str, str]:
        if r["category"] == "Look/Character":
            return ("character", r["uid"])
        base = VAULT_DIR if r["location"] == "vault" else ACTIVE_DIR
        fp = os.path.join(base, r["rel_path"])
        try:
            scenes = json.loads(r["scenes_json"])
        except Exception:
            scenes = []
        if not scenes:
            return ("scene", r["uid"])
        try:
            with zipfile.ZipFile(fp, "r") as z:
                new_tag = _classify_scene_structural(z, scenes[0]["path"])
                return (new_tag, r["uid"])
        except Exception:
            return ("scene", r["uid"])

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        updates = list(ex.map(_worker, rows))

    if updates:
        conn.executemany("UPDATE packages SET tag = ? WHERE uid = ?", updates)
        conn.commit()

    stats = get_stats(conn)
    conn.close()
    char_cnt = sum(1 for t, _ in updates if t == "character")
    scene_cnt = sum(1 for t, _ in updates if t == "scene")
    return {
        "updated_rows": len(updates),
        "tagged_character": char_cnt,
        "tagged_scene": scene_cnt,
        "stats": stats,
    }


def toggle_favorite(uid: str) -> dict[str, Any]:
    conn = get_conn()
    row = conn.execute("SELECT is_favorite FROM packages WHERE uid = ?", (uid,)).fetchone()
    if row is None:
        conn.close()
        raise ValueError(f"Package not found: {uid}")
    new_val = 0 if row["is_favorite"] else 1
    conn.execute("UPDATE packages SET is_favorite = ? WHERE uid = ?", (new_val, uid))
    conn.commit()
    stats = get_stats(conn)
    conn.close()
    return {"uid": uid, "is_favorite": bool(new_val), "stats": stats}


def get_package_deps_detail(uid: str) -> dict[str, Any]:
    conn = get_conn()
    all_rows = {
        r["uid"]: r
        for r in conn.execute("SELECT uid, pkg_key, version, location, is_mounted, size_bytes, deps_json FROM packages")
    }
    conn.close()
    if uid not in all_rows:
        raise ValueError(f"Package not found: {uid}")

    by_key: dict[str, list[sqlite3.Row]] = {}
    for r in all_rows.values():
        by_key.setdefault(r["pkg_key"], []).append(r)
    for k in by_key:
        by_key[k].sort(key=lambda x: x["version"], reverse=True)

    active_deps: set[str] = set()
    vault_mounted: set[str] = set()
    vault_unmounted: set[str] = set()
    missing: set[str] = set()
    older: dict[str, int] = {}

    visited: set[str] = set()
    q: deque[str] = deque([uid])
    while q:
        u = q.popleft()
        if u in visited or u not in all_rows:
            continue
        visited.add(u)
        try:
            deps = json.loads(all_rows[u]["deps_json"])
        except Exception:
            deps = []
        for d in deps:
            parts = d.rsplit(".", 1)
            if len(parts) != 2 or "." not in parts[0]:
                continue
            pk, ver_str = parts[0].lower(), parts[1]
            cands = by_key.get(pk)
            if not cands:
                missing.add(d)
                continue
            best = cands[0]
            if ver_str.isdigit() and best["version"] < int(ver_str):
                older[d] = best["version"]
            if best["location"] == "active":
                active_deps.add(best["uid"])
            elif best["is_mounted"]:
                vault_mounted.add(best["uid"])
            else:
                vault_unmounted.add(best["uid"])
            if best["uid"] not in visited:
                q.append(best["uid"])

    lookup_uids = sorted(missing | set(older.keys()))
    hub_info = lookup_hub_packages(lookup_uids) if lookup_uids else {}

    missing_list = []
    for d in sorted(missing):
        hi = hub_info.get(d, {})
        missing_list.append({
            "dep": d,
            "on_hub": hi.get("on_hub"),
            "hub_url": hi.get("hub_url", _google_search_url(d)),
            "download_url": hi.get("download_url"),
            "hub_size_mb": hi.get("hub_size_mb"),
        })

    older_list = []
    for d, lmax in sorted(older.items()):
        hi = hub_info.get(d, {})
        older_list.append({
            "dep": d,
            "local_max": lmax,
            "on_hub": hi.get("on_hub"),
            "hub_url": hi.get("hub_url", _google_search_url(d)),
            "download_url": hi.get("download_url"),
            "hub_size_mb": hi.get("hub_size_mb"),
        })

    return {
        "uid": uid,
        "active": sorted(active_deps),
        "vault_mounted": sorted(vault_mounted),
        "vault_unmounted": sorted(vault_unmounted),
        "missing": missing_list,
        "older": older_list,
    }


def get_profile_deps_detail(rel_path: str) -> dict[str, Any]:
    norm = rel_path.replace("/", os.sep).replace("\\", os.sep)
    full = os.path.realpath(os.path.join(VAM_ROOT, norm))
    valid_path = False
    for base in PROFILE_DIRS:
        base_real = os.path.realpath(base)
        try:
            if (
                os.path.commonpath([base_real, full]) == base_real
                and os.path.isfile(full)
                and full.lower().endswith((".vap", ".json"))
            ):
                valid_path = True
                break
        except ValueError:
            continue
    if not valid_path:
        raise ValueError(f"Profile not found: {rel_path}")

    with open(full, "r", encoding="utf-8", errors="ignore") as f:
        txt = f.read()

    direct_refs: set[str] = set()
    for m in VAR_REF_RE.finditer(txt):
        ref = m.group(1).strip()
        parts = ref.rsplit(".", 1)
        if len(parts) == 2 and "." in parts[0]:
            direct_refs.add(ref)

    _, trigger_map = _load_cuam_trigger_map()
    cua_presets, cua_refs = _get_linked_cuam_info(txt, trigger_map)
    direct_refs.update(cua_refs)

    conn = get_conn()
    all_rows = {
        r["uid"]: r
        for r in conn.execute("SELECT uid, pkg_key, version, location, is_mounted, size_bytes, deps_json FROM packages")
    }
    conn.close()

    by_key: dict[str, list[sqlite3.Row]] = {}
    for r in all_rows.values():
        by_key.setdefault(r["pkg_key"], []).append(r)
    for k in by_key:
        by_key[k].sort(key=lambda x: x["version"], reverse=True)

    active_deps: set[str] = set()
    vault_mounted: set[str] = set()
    vault_unmounted: set[str] = set()
    missing: set[str] = set()
    older: dict[str, int] = {}

    visited: set[str] = set()
    q: deque[str] = deque()

    def _record_ref(dep_str: str) -> None:
        parts = dep_str.rsplit(".", 1)
        if len(parts) != 2 or "." not in parts[0]:
            return
        pk, ver_str = parts[0].lower(), parts[1]
        cands = by_key.get(pk)
        if not cands:
            missing.add(dep_str)
            return
        best = cands[0]
        if ver_str.isdigit() and best["version"] < int(ver_str):
            older[dep_str] = best["version"]
        if best["location"] == "active":
            active_deps.add(best["uid"])
        elif best["is_mounted"]:
            vault_mounted.add(best["uid"])
        else:
            vault_unmounted.add(best["uid"])
        if best["uid"] not in visited:
            q.append(best["uid"])

    for d in sorted(direct_refs):
        _record_ref(d)

    while q:
        u = q.popleft()
        if u in visited or u not in all_rows:
            continue
        visited.add(u)
        try:
            deps = json.loads(all_rows[u]["deps_json"])
        except Exception:
            deps = []
        for d in deps:
            _record_ref(d)

    lookup_uids = sorted(missing | set(older.keys()))
    hub_info = lookup_hub_packages(lookup_uids) if lookup_uids else {}

    missing_list = []
    for d in sorted(missing):
        hi = hub_info.get(d, {})
        missing_list.append({
            "dep": d,
            "on_hub": hi.get("on_hub"),
            "hub_url": hi.get("hub_url", _google_search_url(d)),
            "download_url": hi.get("download_url"),
            "hub_size_mb": hi.get("hub_size_mb"),
        })

    older_list = []
    for d, lmax in sorted(older.items()):
        hi = hub_info.get(d, {})
        older_list.append({
            "dep": d,
            "local_max": lmax,
            "on_hub": hi.get("on_hub"),
            "hub_url": hi.get("hub_url", _google_search_url(d)),
            "download_url": hi.get("download_url"),
            "hub_size_mb": hi.get("hub_size_mb"),
        })

    return {
        "rel_path": os.path.relpath(full, VAM_ROOT).replace("\\", "/"),
        "name": os.path.splitext(os.path.basename(full))[0],
        "direct_count": len(direct_refs),
        "cua_presets": cua_presets,
        "active": sorted(active_deps),
        "vault_mounted": sorted(vault_mounted),
        "vault_unmounted": sorted(vault_unmounted),
        "missing": missing_list,
        "older": older_list,
    }


def scan_maintenance() -> dict[str, Any]:
    groups: dict[str, list[dict[str, Any]]] = {}
    corrupt_files: list[dict[str, Any]] = []

    for base, loc in ((ACTIVE_DIR, "active"), (VAULT_DIR, "vault")):
        if not os.path.isdir(base):
            continue
        for fp, fn, rel, sz, mtime, _ in _walk_location(base, loc, skip_dir_name="_VaultMounted"):
            uid, creator, pkg_name, ver, pkg_key = parse_var_filename(fn)
            if sz == 0:
                corrupt_files.append({"uid": uid, "filename": fn, "location": loc, "rel_path": rel, "full_path": fp, "size_mb": 0.0, "reason": "0-byte empty file"})
                continue
            groups.setdefault(pkg_key, []).append({
                "uid": uid,
                "filename": fn,
                "location": loc,
                "rel_path": rel,
                "full_path": fp,
                "version": ver,
                "size_bytes": sz,
                "mtime": mtime,
                "is_copy": bool(re.search(r"\(\d+\)\.var$", fn)),
            })

    old_versions: list[dict[str, Any]] = []
    for pkg_key, items in groups.items():
        if len(items) <= 1:
            continue
        items.sort(key=lambda x: (-x["version"], x["is_copy"], -x["mtime"]))
        keep = items[0]
        for old in items[1:]:
            old_versions.append({
                "uid": old["uid"],
                "filename": old["filename"],
                "location": old["location"],
                "rel_path": old["rel_path"],
                "full_path": old["full_path"],
                "version": old["version"],
                "kept_uid": keep["uid"],
                "size_mb": round(old["size_bytes"] / (1024 ** 2), 2),
                "size_bytes": old["size_bytes"],
            })

    # Include known corrupt packages from DB
    conn = get_conn()
    db_corrupt = conn.execute("SELECT uid, location, rel_path, size_bytes FROM packages WHERE category = 'Corrupt'").fetchall()
    conn.close()
    seen_corrupt = {c["full_path"].lower() for c in corrupt_files}
    for r in db_corrupt:
        base = VAULT_DIR if r["location"] == "vault" else ACTIVE_DIR
        fp = os.path.join(base, r["rel_path"])
        if os.path.exists(fp) and fp.lower() not in seen_corrupt:
            corrupt_files.append({
                "uid": r["uid"],
                "filename": os.path.basename(fp),
                "location": r["location"],
                "rel_path": r["rel_path"],
                "full_path": fp,
                "size_mb": round(r["size_bytes"] / (1024 ** 2), 2),
                "reason": "Unreadable/corrupt zip archive",
            })

    old_versions.sort(key=lambda x: -x["size_bytes"])
    reclaim_gb = round(sum(x["size_bytes"] for x in old_versions) / (1024 ** 3), 2)
    return {
        "old_count": len(old_versions),
        "reclaim_gb": reclaim_gb,
        "old_versions": old_versions,
        "corrupt_count": len(corrupt_files),
        "corrupt_files": corrupt_files,
    }


def clean_old_versions() -> dict[str, Any]:
    scan = scan_maintenance()
    removed = 0
    reclaimed_bytes = 0
    errors: list[str] = []
    for item in scan["old_versions"]:
        fp = item["full_path"]
        mp = os.path.join(MOUNTED_DIR, item["filename"])
        if os.path.exists(mp):
            try:
                os.unlink(mp)
            except OSError:
                pass
        if os.path.exists(fp):
            if _send_to_recycle_bin(fp):
                removed += 1
                reclaimed_bytes += item["size_bytes"]
                dep = fp + ".depend.txt"
                if os.path.exists(dep):
                    _send_to_recycle_bin(dep)
            else:
                errors.append(f"Failed to recycle: {item['filename']}")
    stats = scan_all()
    return {"ok": True, "removed": removed, "reclaimed_gb": round(reclaimed_bytes / (1024 ** 3), 2), "errors": errors, "stats": stats}


def clean_corrupt_files() -> dict[str, Any]:
    scan = scan_maintenance()
    removed = 0
    errors: list[str] = []
    for item in scan["corrupt_files"]:
        fp = item["full_path"]
        if os.path.exists(fp):
            if _send_to_recycle_bin(fp):
                removed += 1
            else:
                errors.append(f"Failed to recycle: {item['filename']}")
    stats = scan_all()
    return {"ok": True, "removed": removed, "errors": errors, "stats": stats}


def refresh_thumbs(max_workers: int = 16) -> dict[str, Any]:
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT uid, location, rel_path, category
        FROM packages
        WHERE category IN ('Clothing', 'Hair', 'Look/Character')
          AND (thumb_entry IS NULL OR thumb_entry = '')
        """
    ).fetchall()

    def _worker(r: sqlite3.Row) -> tuple[str | None, str]:
        base = VAULT_DIR if r["location"] == "vault" else ACTIVE_DIR
        fp = os.path.join(base, r["rel_path"])
        try:
            with zipfile.ZipFile(fp, "r") as z:
                th = _pick_asset_thumb(z.namelist())
                return (th, r["uid"])
        except Exception:
            return (None, r["uid"])

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        results = list(ex.map(_worker, rows))

    updates = [(th, uid) for th, uid in results if th]
    if updates:
        conn.executemany("UPDATE packages SET thumb_entry = ? WHERE uid = ?", updates)
        conn.commit()
    conn.close()
    return {
        "checked": len(rows),
        "found_thumbs": len(updates),
    }


def move_category(category: str, target_location: str) -> dict[str, Any]:
    if category not in TOGGLEABLE_CATEGORIES:
        raise ValueError(f"Unsupported category: {category}")
    if target_location not in ("active", "vault"):
        raise ValueError(f"Invalid target_location: {target_location}")

    src_loc = "vault" if target_location == "active" else "active"
    src_base = VAULT_DIR if src_loc == "vault" else ACTIVE_DIR
    dst_base = ACTIVE_DIR if target_location == "active" else VAULT_DIR
    os.makedirs(dst_base, exist_ok=True)

    conn = get_conn()
    rows = conn.execute(
        "SELECT uid, rel_path, size_bytes, is_mounted FROM packages WHERE category = ? AND location = ?",
        (category, src_loc),
    ).fetchall()

    moved = 0
    moved_bytes = 0
    unmounted = 0
    skipped: list[str] = []
    errors: list[str] = []
    updates: list[tuple[str]] = []

    for row in rows:
        uid = row["uid"]
        rel = row["rel_path"]
        src = os.path.join(src_base, rel)
        dst = os.path.join(dst_base, rel)
        if not os.path.exists(src):
            skipped.append(f"{uid} (source missing)")
            continue
        if os.path.exists(dst):
            skipped.append(f"{uid} (dest exists)")
            continue

        # Safely unlink mounted hardlink first when moving vault -> active
        if target_location == "active":
            mounted_path = os.path.join(MOUNTED_DIR, os.path.basename(rel))
            if os.path.exists(mounted_path):
                try:
                    st = os.stat(mounted_path)
                    if st.st_nlink >= 2 and os.path.samefile(mounted_path, src):
                        os.unlink(mounted_path)
                        unmounted += 1
                    else:
                        skipped.append(f"{uid} (unsafe file in _VaultMounted)")
                        continue
                except Exception as e:
                    errors.append(f"{uid} (unmount): {e}")
                    continue

        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            moved += 1
            moved_bytes += row["size_bytes"]
            updates.append((uid,))
        except Exception as e:
            errors.append(f"{uid}: {e}")

    if updates:
        if target_location == "active":
            conn.executemany("UPDATE packages SET location = 'active', is_mounted = 0 WHERE uid = ?", updates)
        else:
            conn.executemany("UPDATE packages SET location = 'vault', is_mounted = 0 WHERE uid = ?", updates)
        conn.commit()
        invalidate_profiles_cache()

    stats = get_stats(conn)
    conn.close()
    return {
        "ok": True,
        "category": category,
        "target_location": target_location,
        "moved": moved,
        "moved_gb": round(moved_bytes / (1024 ** 3), 2),
        "unmounted": unmounted,
        "skipped_count": len(skipped),
        "skipped_sample": skipped[:10],
        "errors_count": len(errors),
        "errors_sample": errors[:10],
        "stats": stats,
    }


def set_package_tag(uid: str, tag: str) -> dict[str, Any]:
    if tag not in ("scene", "character"):
        raise ValueError(f"Invalid tag: {tag}")
    conn = get_conn()
    cur = conn.execute("UPDATE packages SET tag = ?, tag_locked = 1 WHERE uid = ?", (tag, uid))
    conn.commit()
    if cur.rowcount == 0:
        conn.close()
        raise ValueError(f"Package not found: {uid}")
    stats = get_stats(conn)
    conn.close()
    return {"uid": uid, "tag": tag, "stats": stats}


VALID_RECAT_TARGETS = (
    "scene",
    "character",
    "Clothing",
    "Hair",
    "Morphs",
    "Skin/Texture",
    "AssetBundle",
    "Other/Preset",
    "Audio",
    "Plugin/Script",
)


def set_packages_category(
    target: str,
    uids: list[str] | None = None,
    creator: str = "",
    only_current_tab: bool = False,
    source_tab: str = "",
    source_subcat: str = "",
) -> dict[str, Any]:
    if target not in VALID_RECAT_TARGETS:
        raise ValueError(f"Invalid target category: {target}")

    clean_uids = [str(u).strip() for u in (uids or []) if str(u).strip()]
    clean_creator = (creator or "").strip()

    conn = get_conn()
    if clean_uids:
        placeholders = ",".join("?" for _ in clean_uids)
        rows = conn.execute(
            f"SELECT uid, scenes_json FROM packages WHERE uid IN ({placeholders})",
            clean_uids,
        ).fetchall()
    elif clean_creator:
        where = ["location IN ('vault', 'active')", "LOWER(creator) = LOWER(?)"]
        params: list[Any] = [clean_creator]
        if only_current_tab:
            st = (source_tab or "all").strip().lower()
            sc = (source_subcat or "").strip()
            if st == "scene":
                where.extend(["category = 'Scene'", "tag = 'scene'"])
            elif st == "character":
                where.append("((category = 'Scene' AND tag = 'character') OR category = 'Look/Character')")
            elif st == "clothing":
                where.append("category = 'Clothing'")
            elif st == "hair":
                where.append("category = 'Hair'")
            elif st == "assets":
                if sc in OTHER_ASSET_CATEGORIES:
                    where.append("category = ?")
                    params.append(sc)
                else:
                    where.append("category IN ('Morphs','Skin/Texture','AssetBundle','Other/Preset','Audio')")
            elif st == "favorites":
                where.append("is_favorite = 1")
            else:
                where.append("category IN ('Scene', 'Look/Character')")
        rows = conn.execute(
            f"SELECT uid, scenes_json FROM packages WHERE {' AND '.join(where)}",
            params,
        ).fetchall()
    else:
        conn.close()
        raise ValueError("Must provide uids or creator")

    updates: list[tuple[str, str, int, str]] = []
    for r in rows:
        if target == "scene":
            updates.append(("Scene", "scene", 1, r["uid"]))
        elif target == "character":
            try:
                scenes = json.loads(r["scenes_json"] or "[]")
            except Exception:
                scenes = []
            new_cat = "Scene" if scenes else "Look/Character"
            updates.append((new_cat, "character", 1, r["uid"]))
        else:
            updates.append((target, "scene", 0, r["uid"]))

    if updates:
        conn.executemany(
            "UPDATE packages SET category = ?, tag = ?, tag_locked = ?, category_locked = 1 WHERE uid = ?",
            updates,
        )
        conn.commit()
        invalidate_profiles_cache()

    stats = get_stats(conn)
    conn.close()
    return {"updated": len(updates), "target": target, "stats": stats}


def vault_scenes() -> dict[str, Any]:
    os.makedirs(VAULT_DIR, exist_ok=True)
    conn = get_conn()
    rows = conn.execute(
        "SELECT uid, rel_path, size_bytes FROM packages WHERE location = 'active' AND category = 'Scene'"
    ).fetchall()

    moved = 0
    moved_bytes = 0
    skipped: list[str] = []
    errors: list[str] = []
    updates: list[tuple[str]] = []

    for row in rows:
        uid = row["uid"]
        rel = row["rel_path"]
        src = os.path.join(ACTIVE_DIR, rel)
        dst = os.path.join(VAULT_DIR, rel)
        if not os.path.exists(src):
            skipped.append(f"{uid} (source missing)")
            continue
        if os.path.exists(dst):
            skipped.append(f"{uid} (dest already exists)")
            continue
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            moved += 1
            moved_bytes += row["size_bytes"]
            updates.append((uid,))
        except Exception as e:
            errors.append(f"{uid}: {e}")

    if updates:
        conn.executemany("UPDATE packages SET location = 'vault' WHERE uid = ?", updates)
        conn.commit()
        invalidate_profiles_cache()

    stats = get_stats(conn)
    conn.close()
    return {
        "moved": moved,
        "moved_gb": round(moved_bytes / (1024 ** 3), 2),
        "skipped_count": len(skipped),
        "skipped_sample": skipped[:10],
        "errors_count": len(errors),
        "errors_sample": errors[:10],
        "stats": stats,
    }


def vault_all_assets() -> dict[str, Any]:
    os.makedirs(VAULT_DIR, exist_ok=True)
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT uid, rel_path, size_bytes, category
        FROM packages
        WHERE location = 'active'
          AND category NOT IN ('Core/Framework', 'Plugin/Script', 'Corrupt')
        """
    ).fetchall()

    moved = 0
    moved_bytes = 0
    skipped: list[str] = []
    errors: list[str] = []
    updates: list[tuple[str, str]] = []

    for row in rows:
        uid = row["uid"]
        rel = row["rel_path"]
        src = os.path.join(ACTIVE_DIR, rel)
        dst = os.path.join(VAULT_DIR, rel)
        if not os.path.exists(src):
            skipped.append(f"{uid} (source missing)")
            continue
        if os.path.exists(dst):
            skipped.append(f"{uid} (dest already exists)")
            continue
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            moved += 1
            moved_bytes += row["size_bytes"]
            if row["category"] == "Look/Character":
                updates.append(("character", uid))
            else:
                updates.append((None, uid))
        except Exception as e:
            errors.append(f"{uid}: {e}")

    if updates:
        char_uids = [(u,) for t, u in updates if t == "character"]
        other_uids = [(u,) for t, u in updates if t is None]
        if char_uids:
            conn.executemany("UPDATE packages SET location = 'vault', tag = 'character' WHERE uid = ?", char_uids)
        if other_uids:
            conn.executemany("UPDATE packages SET location = 'vault' WHERE uid = ?", other_uids)
        conn.commit()
        invalidate_profiles_cache()

    stats = get_stats(conn)
    conn.close()
    return {
        "moved": moved,
        "moved_gb": round(moved_bytes / (1024 ** 3), 2),
        "skipped_count": len(skipped),
        "skipped_sample": skipped[:10],
        "errors_count": len(errors),
        "errors_sample": errors[:10],
        "stats": stats,
    }


def _resolve_dep_row(conn: sqlite3.Connection, dep_uid: str, cache: dict[str, list[sqlite3.Row]]) -> sqlite3.Row | None:
    parts = dep_uid.rsplit(".", 1)
    if len(parts) != 2 or "." not in parts[0]:
        return None
    cp, ver_str = parts[0], parts[1]
    pkg_key = cp.lower()
    if pkg_key not in cache:
        cache[pkg_key] = conn.execute(
            "SELECT uid, version, location, rel_path, deps_json, is_mounted FROM packages WHERE pkg_key = ? ORDER BY version DESC",
            (pkg_key,),
        ).fetchall()
    candidates = cache[pkg_key]
    if not candidates:
        return None
    if ver_str.isdigit():
        req = int(ver_str)
        for c in candidates:
            if c["version"] == req:
                return c
        ge = [c for c in candidates if c["version"] >= req]
        if ge:
            return ge[-1]
    return candidates[0]


def mount_package(uid: str, conn: sqlite3.Connection | None = None) -> dict[str, Any]:
    os.makedirs(MOUNTED_DIR, exist_ok=True)
    own_conn = conn is None
    if own_conn:
        conn = get_conn()
    root_row = conn.execute(
        "SELECT uid, version, location, rel_path, deps_json, is_mounted FROM packages WHERE uid = ?",
        (uid,),
    ).fetchone()
    if root_row is None:
        if own_conn:
            conn.close()
        raise ValueError(f"Package not found in index: {uid}")

    pkg_cache: dict[str, list[sqlite3.Row]] = {}
    visited_uids: set[str] = set()
    queue: deque[sqlite3.Row] = deque([root_row])
    mounted_now: list[str] = []
    already_mounted: list[str] = []
    active_deps: list[str] = []
    missing_deps: list[str] = []
    mark_mounted: list[tuple[str]] = []

    while queue:
        row = queue.popleft()
        cur_uid = row["uid"]
        if cur_uid in visited_uids:
            continue
        visited_uids.add(cur_uid)

        if row["location"] == "vault":
            src = os.path.join(VAULT_DIR, row["rel_path"])
            dst = os.path.join(MOUNTED_DIR, os.path.basename(row["rel_path"]))
            if not os.path.exists(src):
                missing_deps.append(cur_uid)
            elif os.path.exists(dst):
                already_mounted.append(cur_uid)
                mark_mounted.append((cur_uid,))
            else:
                os.link(src, dst)
                mounted_now.append(cur_uid)
                mark_mounted.append((cur_uid,))
        else:
            if cur_uid != uid:
                active_deps.append(cur_uid)

        try:
            deps = json.loads(row["deps_json"])
        except Exception:
            deps = []
        for dep_uid in deps:
            dep_row = _resolve_dep_row(conn, dep_uid, pkg_cache)
            if dep_row is None:
                if dep_uid not in missing_deps:
                    missing_deps.append(dep_uid)
            elif dep_row["uid"] not in visited_uids:
                queue.append(dep_row)

    if mark_mounted:
        conn.executemany("UPDATE packages SET is_mounted = 1 WHERE uid = ?", mark_mounted)
        conn.commit()
    if own_conn:
        conn.close()
    return {
        "uid": uid,
        "mounted_now": mounted_now,
        "already_mounted": already_mounted,
        "active_deps_count": len(active_deps),
        "missing_deps": sorted(set(missing_deps)),
    }


def list_saved_profiles() -> dict[str, Any]:
    global _PROFILES_GRAPH_CACHE
    raw_profiles = _scan_raw_profile_files()
    cuam_mtime, _ = _load_cuam_trigger_map()
    profile_sig = tuple(sorted((p["rel_path"], p["mtime"], tuple(p.get("cua_presets") or ())) for p in raw_profiles))

    conn = get_conn()
    pkg_count, vault_count = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(CASE WHEN location = 'vault' THEN 1 ELSE 0 END), 0) FROM packages"
    ).fetchone()
    mounted_uids = {
        r["uid"] for r in conn.execute("SELECT uid FROM packages WHERE is_mounted = 1")
    }
    signature = (profile_sig, pkg_count, vault_count, cuam_mtime)

    with _CACHE_LOCK:
        cached = _PROFILES_GRAPH_CACHE if (_PROFILES_GRAPH_CACHE is not None and _PROFILES_GRAPH_CACHE[0] == signature) else None

    if cached is not None:
        conn.close()
        _, cached_profiles, all_vault_uids, size_map = cached
    else:
        all_rows = {
            r["uid"]: r
            for r in conn.execute("SELECT uid, pkg_key, version, location, size_bytes, deps_json FROM packages")
        }
        conn.close()

        by_key: dict[str, list[sqlite3.Row]] = {}
        for r in all_rows.values():
            by_key.setdefault(r["pkg_key"], []).append(r)
        for k in by_key:
            by_key[k].sort(key=lambda x: x["version"], reverse=True)

        trans_cache: dict[str, set[str]] = {}

        def get_transitive_vault(seed_uid: str) -> set[str]:
            if seed_uid in trans_cache:
                return trans_cache[seed_uid]
            needed: set[str] = set()
            q: deque[str] = deque([seed_uid])
            visited: set[str] = set()
            while q:
                u = q.popleft()
                if u in visited or u not in all_rows:
                    continue
                visited.add(u)
                row = all_rows[u]
                if row["location"] == "vault":
                    needed.add(u)
                try:
                    deps = json.loads(row["deps_json"])
                except Exception:
                    deps = []
                for d in deps:
                    parts = d.rsplit(".", 1)
                    if len(parts) == 2 and parts[0].lower() in by_key:
                        q.append(by_key[parts[0].lower()][0]["uid"])
            trans_cache[seed_uid] = needed
            return needed

        cached_profiles = []
        all_vault_set: set[str] = set()
        for p in raw_profiles:
            direct_vault_uids: list[str] = []
            seen_direct: set[str] = set()
            for pk in p["ref_keys"]:
                cands = by_key.get(pk)
                if not cands:
                    continue
                for c in cands:
                    if c["location"] == "vault" and c["uid"] not in seen_direct:
                        seen_direct.add(c["uid"])
                        direct_vault_uids.append(c["uid"])
                        break

            trans_vault: set[str] = set()
            for u in direct_vault_uids:
                trans_vault.update(get_transitive_vault(u))
            all_vault_set.update(trans_vault)

            cached_profiles.append(
                {
                    "rel_path": p["rel_path"],
                    "name": p["name"],
                    "filename": p["filename"],
                    "mtime": p["mtime"],
                    "thumb_rel": p["thumb_rel"],
                    "vault_uids": sorted(direct_vault_uids),
                    "trans_vault": tuple(sorted(trans_vault)),
                    "cua_presets": list(p.get("cua_presets") or []),
                    "has_cua_preset": bool(p.get("has_cua_preset")),
                }
            )

        all_vault_uids = sorted(all_vault_set)
        size_map = {u: all_rows[u]["size_bytes"] for u in all_vault_uids}
        with _CACHE_LOCK:
            _PROFILES_GRAPH_CACHE = (signature, cached_profiles, all_vault_uids, size_map)

    profiles: list[dict[str, Any]] = []
    all_unmounted_uids: set[str] = set()
    for cp in cached_profiles:
        tv = cp["trans_vault"]
        unmounted = [u for u in tv if u not in mounted_uids]
        all_unmounted_uids.update(unmounted)
        profiles.append(
            {
                "rel_path": cp["rel_path"],
                "name": cp["name"],
                "filename": cp["filename"],
                "mtime": cp["mtime"],
                "thumb_rel": cp["thumb_rel"],
                "vault_uids": cp["vault_uids"],
                "total_vault_deps": len(tv),
                "unmounted_vault_count": len(unmounted),
                "is_ready": len(unmounted) == 0,
                "cua_presets": list(cp.get("cua_presets") or []),
                "has_cua_preset": bool(cp.get("has_cua_preset")),
            }
        )

    return {
        "profiles": profiles,
        "all_vault_uids": all_vault_uids,
        "total_vault_deps": len(all_vault_uids),
        "total_vault_deps_gb": round(sum(size_map[u] for u in all_vault_uids) / (1024 ** 3), 2),
        "unmounted_vault_deps": len(all_unmounted_uids),
    }


def mount_profile(rel_path: str) -> dict[str, Any]:
    norm_rel = rel_path.replace("\\", "/")
    data = list_saved_profiles()
    target = next((p for p in data["profiles"] if p["rel_path"] == norm_rel), None)
    if not target:
        raise ValueError(f"Profile not found: {rel_path}")

    mounted_now: set[str] = set()
    already_mounted: set[str] = set()
    missing_deps: set[str] = set()
    conn = get_conn()
    try:
        for u in target["vault_uids"]:
            res = mount_package(u, conn=conn)
            mounted_now.update(res["mounted_now"])
            already_mounted.update(res["already_mounted"])
            missing_deps.update(res["missing_deps"])
    finally:
        conn.close()

    return {
        "profile": target["name"],
        "rel_path": norm_rel,
        "mounted_now": sorted(mounted_now),
        "already_mounted": sorted(already_mounted),
        "missing_deps": sorted(missing_deps),
    }


def mount_all_profiles() -> dict[str, Any]:
    data = list_saved_profiles()
    mounted_now: set[str] = set()
    already_mounted: set[str] = set()
    missing_deps: set[str] = set()

    conn = get_conn()
    try:
        for u in data["all_vault_uids"]:
            res = mount_package(u, conn=conn)
            mounted_now.update(res["mounted_now"])
            already_mounted.update(res["already_mounted"])
            missing_deps.update(res["missing_deps"])
    finally:
        conn.close()

    return {
        "profiles_count": len(data["profiles"]),
        "mounted_now_count": len(mounted_now),
        "already_mounted_count": len(already_mounted),
        "missing_deps_count": len(missing_deps),
        "missing_deps_sample": sorted(missing_deps)[:20],
    }


def unmount_package(uid: str, include_deps: bool = True) -> dict[str, Any]:
    """Safely unlink a single Vault package (and optionally its recursive Vault deps) from _VaultMounted."""
    clean_uid = (uid or "").strip()
    if not clean_uid:
        raise ValueError("Missing package uid.")

    conn = get_conn()
    try:
        root_row = conn.execute(
            "SELECT uid, version, location, rel_path, deps_json, is_mounted FROM packages WHERE uid = ?",
            (clean_uid,),
        ).fetchone()
        if root_row is None:
            raise ValueError(f"Package not found in index: {clean_uid}")

        target_vault_map: dict[str, str] = {}
        pkg_cache: dict[str, list[sqlite3.Row]] = {}
        visited: set[str] = set()
        queue: deque[sqlite3.Row] = deque([root_row])

        while queue:
            row = queue.popleft()
            cur_uid = row["uid"]
            if cur_uid in visited:
                continue
            visited.add(cur_uid)
            if row["location"] == "vault":
                target_vault_map[cur_uid] = row["rel_path"]
            if include_deps:
                try:
                    deps = json.loads(row["deps_json"])
                except Exception:
                    deps = []
                for dep_uid in deps:
                    dep_row = _resolve_dep_row(conn, dep_uid, pkg_cache)
                    if dep_row is not None and dep_row["uid"] not in visited:
                        queue.append(dep_row)

        unmounted: list[str] = []
        skipped_unsafe: list[str] = []
        errors: list[str] = []

        if os.path.isdir(MOUNTED_DIR):
            for t_uid, rel in target_vault_map.items():
                fn = os.path.basename(rel)
                mounted_path = os.path.join(MOUNTED_DIR, fn)
                if not os.path.exists(mounted_path):
                    continue
                vault_path = os.path.join(VAULT_DIR, rel)
                if not os.path.exists(vault_path):
                    skipped_unsafe.append(f"{fn} (vault file missing)")
                    continue
                try:
                    st = os.stat(mounted_path)
                    if st.st_nlink < 2 or not os.path.samefile(mounted_path, vault_path):
                        skipped_unsafe.append(f"{fn} (nlink={st.st_nlink}, not hardlink to vault)")
                        continue
                    os.unlink(mounted_path)
                    unmounted.append(t_uid)
                except Exception as e:
                    errors.append(f"{fn}: {e}")

        sync_mounted_flags(conn)
    finally:
        conn.close()

    return {
        "ok": True,
        "uid": clean_uid,
        "unmounted_count": len(unmounted),
        "unmounted": unmounted,
        "skipped_unsafe": skipped_unsafe,
        "errors": errors,
        "vam_running": is_vam_running(),
    }


def unmount_all() -> dict[str, Any]:
    conn = get_conn()
    vault_map = {
        row["uid"]: row["rel_path"]
        for row in conn.execute("SELECT uid, rel_path FROM packages WHERE location = 'vault'")
    }
    unmounted: list[str] = []
    skipped_unsafe: list[str] = []
    errors: list[str] = []

    if os.path.isdir(MOUNTED_DIR):
        for fn in os.listdir(MOUNTED_DIR):
            if not fn.lower().endswith(".var"):
                continue
            uid = fn[:-4]
            mounted_path = os.path.join(MOUNTED_DIR, fn)
            rel = vault_map.get(uid)
            if not rel:
                skipped_unsafe.append(f"{fn} (no vault entry)")
                continue
            vault_path = os.path.join(VAULT_DIR, rel)
            if not os.path.exists(vault_path):
                skipped_unsafe.append(f"{fn} (vault file missing)")
                continue
            try:
                st = os.stat(mounted_path)
                if st.st_nlink < 2 or not os.path.samefile(mounted_path, vault_path):
                    skipped_unsafe.append(f"{fn} (nlink={st.st_nlink}, not hardlink to vault)")
                    continue
                os.unlink(mounted_path)
                unmounted.append(uid)
            except Exception as e:
                errors.append(f"{fn}: {e}")

    sync_mounted_flags(conn)
    conn.close()
    return {
        "unmounted_count": len(unmounted),
        "skipped_unsafe": skipped_unsafe,
        "errors": errors,
    }


def restore_all() -> dict[str, Any]:
    unmount_res = unmount_all()
    if unmount_res["skipped_unsafe"] or unmount_res["errors"]:
        return {
            "ok": False,
            "error": "Refused to continue restore because some files in _VaultMounted could not be safely unmounted.",
            "unmount": unmount_res,
        }

    conn = get_conn()
    rows = conn.execute("SELECT uid, rel_path, size_bytes FROM packages WHERE location = 'vault'").fetchall()
    restored = 0
    restored_bytes = 0
    skipped: list[str] = []
    errors: list[str] = []
    updates: list[tuple[str]] = []

    for row in rows:
        uid = row["uid"]
        rel = row["rel_path"]
        src = os.path.join(VAULT_DIR, rel)
        dst = os.path.join(ACTIVE_DIR, rel)
        if not os.path.exists(src):
            skipped.append(f"{uid} (vault file missing)")
            continue
        if os.path.exists(dst):
            skipped.append(f"{uid} (active dest exists)")
            continue
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            restored += 1
            restored_bytes += row["size_bytes"]
            updates.append((uid,))
        except Exception as e:
            errors.append(f"{uid}: {e}")

    if updates:
        conn.executemany("UPDATE packages SET location = 'active', is_mounted = 0 WHERE uid = ?", updates)
        conn.commit()
        invalidate_profiles_cache()
    stats = get_stats(conn)
    conn.close()
    return {
        "ok": True,
        "unmounted": unmount_res["unmounted_count"],
        "restored": restored,
        "restored_gb": round(restored_bytes / (1024 ** 3), 2),
        "skipped": skipped[:20],
        "errors": errors[:20],
        "stats": stats,
    }


def _send_to_recycle_bin(path: str) -> bool:
    """Send a file to the Windows Recycle Bin via SHFileOperationW (no external deps)."""
    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", ctypes.c_void_p),
            ("wFunc", ctypes.c_uint),
            ("pFrom", ctypes.c_wchar_p),
            ("pTo", ctypes.c_wchar_p),
            ("fFlags", ctypes.c_ushort),
            ("fAnyOperationsAborted", ctypes.c_bool),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", ctypes.c_wchar_p),
        ]

    FO_DELETE = 3
    FOF_SILENT = 0x0004
    FOF_NOCONFIRMATION = 0x0010
    FOF_ALLOWUNDO = 0x0040
    FOF_NOERRORUI = 0x0400

    op = SHFILEOPSTRUCTW()
    op.wFunc = FO_DELETE
    op.pFrom = os.path.abspath(path) + "\0\0"
    op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
    res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return res == 0 and not op.fAnyOperationsAborted


# ---------------------------------------------------------------------------
# Universal Safe Delete (Windows Recycle Bin only + NTFS hardlink guard)
# ---------------------------------------------------------------------------

def _resolve_package_rows(
    conn: sqlite3.Connection,
    uids: list[str] | None = None,
    creator: str = "",
    only_current_tab: bool = False,
    source_tab: str = "",
    source_subcat: str = "",
) -> list[sqlite3.Row]:
    clean_uids = [str(u).strip() for u in (uids or []) if str(u).strip()]
    clean_creator = (creator or "").strip()
    cols = "uid, pkg_key, version, location, rel_path, size_bytes, is_mounted, scenes_json"
    if clean_uids:
        placeholders = ",".join("?" for _ in clean_uids)
        return conn.execute(
            f"SELECT {cols} FROM packages WHERE uid IN ({placeholders})",
            clean_uids,
        ).fetchall()
    if clean_creator:
        where = ["LOWER(creator) = LOWER(?)"]
        params: list[Any] = [clean_creator]
        if only_current_tab:
            st = (source_tab or "all").strip().lower()
            sc = (source_subcat or "").strip()
            if st == "scene":
                where.extend(["location IN ('vault', 'active')", "category = 'Scene'", "tag = 'scene'"])
            elif st == "character":
                where.append("location IN ('vault', 'active') AND ((category = 'Scene' AND tag = 'character') OR category = 'Look/Character')")
            elif st == "clothing":
                where.extend(["location IN ('vault', 'active')", "category = 'Clothing'"])
            elif st == "hair":
                where.extend(["location IN ('vault', 'active')", "category = 'Hair'"])
            elif st == "assets":
                where.append("location IN ('vault', 'active')")
                if sc in OTHER_ASSET_CATEGORIES:
                    where.append("category = ?")
                    params.append(sc)
                else:
                    where.append("category IN ('Morphs','Skin/Texture','AssetBundle','Other/Preset','Audio')")
            elif st == "favorites":
                where.append("is_favorite = 1")
            else:
                where.append("location IN ('vault', 'active') AND category IN ('Scene', 'Look/Character')")
        else:
            where.append("location IN ('vault', 'active')")
        return conn.execute(
            f"SELECT {cols} FROM packages WHERE {' AND '.join(where)}",
            params,
        ).fetchall()
    raise ValueError("Must provide uids or creator")


def preview_delete_packages(
    uids: list[str] | None = None,
    creator: str = "",
    only_current_tab: bool = False,
    source_tab: str = "",
    source_subcat: str = "",
) -> dict[str, Any]:
    conn = get_conn()
    try:
        rows = _resolve_package_rows(
            conn,
            uids=uids,
            creator=creator,
            only_current_tab=only_current_tab,
            source_tab=source_tab,
            source_subcat=source_subcat,
        )
        target_uids = {r["uid"] for r in rows}
        target_keys = {r["pkg_key"] for r in rows}
        total_bytes = sum(int(r["size_bytes"] or 0) for r in rows)
        mounted_count = sum(1 for r in rows if r["location"] == "vault" and r["is_mounted"])

        other_rows = conn.execute("SELECT uid, pkg_key, deps_json FROM packages").fetchall()
        surviving_keys: set[str] = set()
        for o in other_rows:
            if o["uid"] not in target_uids:
                surviving_keys.add(o["pkg_key"])
        doomed_keys = {k for k in target_keys if k not in surviving_keys}

        rev_deps: list[str] = []
        if doomed_keys:
            for o in other_rows:
                if o["uid"] in target_uids:
                    continue
                try:
                    deps = json.loads(o["deps_json"] or "[]")
                except Exception:
                    deps = []
                hit = False
                for d in deps:
                    if not isinstance(d, str) or "." not in d:
                        continue
                    pk = d.rsplit(".", 1)[0].lower()
                    if pk in doomed_keys:
                        hit = True
                        break
                if hit:
                    rev_deps.append(o["uid"])
        rev_deps.sort()
    finally:
        conn.close()

    return {
        "ok": True,
        "kind": "packages",
        "count": len(rows),
        "total_mb": round(total_bytes / (1024 ** 2), 1),
        "mounted_count": mounted_count,
        "vam_running": is_vam_running(),
        "sample_uids": sorted(target_uids)[:15],
        "reverse_deps_count": len(rev_deps),
        "reverse_deps_sample": rev_deps[:15],
    }


def delete_packages(
    uids: list[str] | None = None,
    creator: str = "",
    only_current_tab: bool = False,
    source_tab: str = "",
    source_subcat: str = "",
) -> dict[str, Any]:
    conn = get_conn()
    deleted_uids: list[str] = []
    unlinked_count = 0
    freed_bytes = 0
    errors: list[str] = []
    try:
        rows = _resolve_package_rows(
            conn,
            uids=uids,
            creator=creator,
            only_current_tab=only_current_tab,
            source_tab=source_tab,
            source_subcat=source_subcat,
        )
        for r in rows:
            uid = r["uid"]
            base = VAULT_DIR if r["location"] == "vault" else ACTIVE_DIR
            real_path = os.path.join(base, r["rel_path"])

            # Safely unlink NTFS hardlink in _VaultMounted if mounted
            if r["location"] == "vault" and r["is_mounted"]:
                mounted_path = os.path.join(MOUNTED_DIR, os.path.basename(r["rel_path"]))
                if os.path.isfile(real_path) and os.path.isfile(mounted_path):
                    try:
                        st = os.stat(mounted_path)
                        if st.st_nlink >= 2 and os.path.samefile(real_path, mounted_path):
                            os.unlink(mounted_path)
                            unlinked_count += 1
                    except Exception as e:
                        errors.append(f"{uid} (unlink): {e}")
                        continue

            if os.path.isfile(real_path):
                ok = _send_to_recycle_bin(real_path)
                if not ok:
                    errors.append(f"{uid}: failed to move to Recycle Bin")
                    continue

            conn.execute("DELETE FROM packages WHERE uid = ?", (uid,))
            deleted_uids.append(uid)
            freed_bytes += int(r["size_bytes"] or 0)
        conn.commit()
    finally:
        conn.close()

    if deleted_uids:
        invalidate_profiles_cache()

    return {
        "ok": True,
        "deleted_count": len(deleted_uids),
        "deleted_uids": deleted_uids,
        "unlinked_count": unlinked_count,
        "freed_mb": round(freed_bytes / (1024 ** 2), 1),
        "errors": errors[:20],
    }


def _collect_profile_delete_files(rel_path: str) -> dict[str, Any]:
    norm = (rel_path or "").replace("/", os.sep).replace("\\", os.sep)
    full = os.path.realpath(os.path.join(VAM_ROOT, norm))
    valid_path = False
    for base in PROFILE_DIRS:
        base_real = os.path.realpath(base)
        try:
            if (
                os.path.commonpath([base_real, full]) == base_real
                and os.path.isfile(full)
                and full.lower().endswith((".vap", ".json"))
            ):
                valid_path = True
                break
        except ValueError:
            continue
    if not valid_path:
        raise ValueError(f"Profile not found: {rel_path}")

    stem, _ = os.path.splitext(full)
    primary_abs: list[str] = []
    seen_abs: set[str] = set()

    def _add_primary(p: str) -> None:
        rp = os.path.realpath(p)
        key = os.path.normcase(rp)
        if os.path.isfile(rp) and key not in seen_abs:
            seen_abs.add(key)
            primary_abs.append(rp)

    _add_primary(full)
    for ext in IMAGE_EXTS:
        _add_primary(stem + ext)
        _add_primary(full + ext)

    cua_abs: list[str] = []

    def _add_cua(p: str) -> None:
        rp = os.path.realpath(p)
        key = os.path.normcase(rp)
        if os.path.isfile(rp) and key not in seen_abs:
            seen_abs.add(key)
            cua_abs.append(rp)

    try:
        with open(full, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
    except Exception:
        txt = ""

    if txt:
        _, trigger_map = _load_cuam_trigger_map()
        cua_presets, _ = _get_linked_cuam_info(txt, trigger_map)
        pdir = _cuam_presets_dir()
        ddir = _cuam_data_dir()
        for pn in cua_presets:
            opt_fp = os.path.join(ddir, f"options_VAMA_{pn}.json")
            if os.path.isfile(opt_fp):
                _add_cua(opt_fp)
            pfp = os.path.join(pdir, f"preset_{pn}.json")
            if os.path.isfile(pfp):
                _add_cua(pfp)
                for ext in (".jpg", ".jpeg", ".png"):
                    _add_cua(os.path.join(pdir, f"preset_{pn}{ext}"))

        morph_root = os.path.realpath(os.path.join(VAM_ROOT, "Custom", "Atom", "Person", "Morphs"))
        try:
            obj = json.loads(txt)
            if isinstance(obj, dict):
                for st in obj.get("storables") or []:
                    if isinstance(st, dict) and st.get("id") == "geometry":
                        for mo in st.get("morphs") or []:
                            if not isinstance(mo, dict):
                                continue
                            mu = str(mo.get("uid") or "").replace("\\", "/")
                            if "vama_triggers/" not in mu.lower() or not mu.lower().endswith(".vmi"):
                                continue
                            vmi_abs = os.path.realpath(os.path.join(VAM_ROOT, mu.replace("/", os.sep)))
                            try:
                                if os.path.commonpath([morph_root, vmi_abs]) == morph_root:
                                    _add_cua(vmi_abs)
                                    _add_cua(os.path.splitext(vmi_abs)[0] + ".vmb")
                            except ValueError:
                                continue
                        break
        except Exception:
            pass

    total_bytes = sum(os.path.getsize(p) for p in (primary_abs + cua_abs) if os.path.isfile(p))
    return {
        "ok": True,
        "kind": "profile",
        "name": os.path.splitext(os.path.basename(full))[0],
        "rel_path": os.path.relpath(full, VAM_ROOT).replace("\\", "/"),
        "primary_files": [os.path.relpath(p, VAM_ROOT).replace("\\", "/") for p in primary_abs],
        "cua_files": [os.path.relpath(p, VAM_ROOT).replace("\\", "/") for p in cua_abs],
        "primary_abs": primary_abs,
        "cua_abs": cua_abs,
        "total_kb": round(total_bytes / 1024, 1),
    }


def preview_delete_profile(rel_path: str) -> dict[str, Any]:
    info = _collect_profile_delete_files(rel_path)
    return {
        "ok": True,
        "kind": "profile",
        "name": info["name"],
        "rel_path": info["rel_path"],
        "primary_files": info["primary_files"],
        "cua_files": info["cua_files"],
        "total_kb": info["total_kb"],
        "vam_running": is_vam_running(),
    }


def delete_profile(rel_path: str, delete_cua_files: bool = True) -> dict[str, Any]:
    info = _collect_profile_delete_files(rel_path)
    targets = list(info["primary_abs"])
    if delete_cua_files:
        targets.extend(info["cua_abs"])

    deleted_files: list[str] = []
    errors: list[str] = []
    for fp in targets:
        if not os.path.isfile(fp):
            continue
        rel = os.path.relpath(fp, VAM_ROOT).replace("\\", "/")
        if _send_to_recycle_bin(fp):
            deleted_files.append(rel)
        else:
            errors.append(f"{rel}: failed to move to Recycle Bin")

    invalidate_profiles_cache()
    return {
        "ok": True,
        "deleted_count": len(deleted_files),
        "deleted_files": deleted_files,
        "errors": errors[:20],
    }


def delete_inbox_files(filenames: list[str] | None = None, delete_all: bool = False) -> dict[str, Any]:
    if not INBOX_DIR or not os.path.isdir(INBOX_DIR):
        return {"ok": True, "deleted_count": 0, "deleted_files": [], "errors": []}
    inbox_real = os.path.realpath(INBOX_DIR)
    targets: list[tuple[str, str]] = []
    errors: list[str] = []

    if delete_all:
        for fn in sorted(os.listdir(inbox_real)):
            if fn.lower().endswith(".var"):
                fp = os.path.realpath(os.path.join(inbox_real, fn))
                if os.path.isfile(fp):
                    try:
                        if os.path.commonpath([inbox_real, fp]) == inbox_real:
                            targets.append((fn, fp))
                    except ValueError:
                        continue
    else:
        for raw_fn in filenames or []:
            fn = str(raw_fn or "").strip()
            if not fn or os.path.basename(fn) != fn or ".." in fn or "/" in fn or "\\" in fn:
                errors.append(f"Invalid filename: {raw_fn}")
                continue
            fp = os.path.realpath(os.path.join(inbox_real, fn))
            try:
                if os.path.commonpath([inbox_real, fp]) != inbox_real or not os.path.isfile(fp):
                    errors.append(f"File not found in inbox: {fn}")
                    continue
            except ValueError:
                errors.append(f"Invalid path: {fn}")
                continue
            targets.append((fn, fp))

    deleted_files: list[str] = []
    for fn, fp in targets:
        if _send_to_recycle_bin(fp):
            deleted_files.append(fn)
        else:
            errors.append(f"{fn}: failed to move to Recycle Bin")

    return {
        "ok": True,
        "deleted_count": len(deleted_files),
        "deleted_files": deleted_files,
        "errors": errors[:20],
    }


def _google_search_url(dep_uid: str) -> str:
    if str(CONFIG.get("lang") or "") == "zh-CN":
        return f"https://cn.bing.com/search?q={quote(dep_uid + ' vam')}"
    return f"https://www.google.com/search?q={quote(dep_uid + ' vam')}"


def _hub_search_url(dep_uid: str) -> str:
    return _google_search_url(dep_uid)


def lookup_hub_packages(dep_uids: list[str], batch_size: int = 80, progress_cb=None) -> dict[str, dict[str, Any]]:
    """Batch-resolve package UIDs against the official VaM Hub findPackages API."""
    unique = sorted({d for d in dep_uids if d and "." in d})
    results: dict[str, dict[str, Any]] = {}
    if not unique:
        return results

    def _query_batch(batch: list[str]) -> dict[str, Any]:
        payload = json.dumps({
            "source": "VaM",
            "action": "findPackages",
            "packages": ",".join(batch),
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://hub.virtamate.com/citizenx/api.php",
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "VaMVaultManager/1.0"},
            method="POST",
        )
        with _open_url(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
        return data.get("packages", {}) if isinstance(data, dict) else {}

    for i in range(0, len(unique), batch_size):
        batch = unique[i : i + batch_size]
        try:
            pkgs = _query_batch(batch)
        except Exception:
            for d in batch:
                results[d] = {
                    "on_hub": None,
                    "hub_url": _google_search_url(d),
                    "download_url": None,
                    "hub_filename": None,
                    "hub_size_mb": None,
                }
            continue

        retry_latest_map: dict[str, list[str]] = {}
        for d in batch:
            info = pkgs.get(d) if isinstance(pkgs, dict) else None
            rid = str(info.get("resource_id", "")).strip() if isinstance(info, dict) else ""
            if rid and rid.lower() != "null":
                dl = str(info.get("downloadUrl", "")).strip()
                if not dl.startswith("http"):
                    dl = None
                fn = str(info.get("filename", "")).strip()
                if not fn or fn.lower() == "null":
                    fn = None
                sz_raw = str(info.get("file_size", "")).strip()
                sz_mb = round(int(sz_raw) / (1024 ** 2), 2) if sz_raw.isdigit() else None
                results[d] = {
                    "on_hub": True,
                    "hub_url": f"https://hub.virtamate.com/resources/{rid}/",
                    "download_url": dl,
                    "hub_filename": fn,
                    "hub_size_mb": sz_mb,
                }
            else:
                parts = d.rsplit(".", 1)
                if len(parts) == 2 and parts[1].isdigit():
                    latest_key = f"{parts[0]}.latest"
                    retry_latest_map.setdefault(latest_key, []).append(d)
                results[d] = {
                    "on_hub": False,
                    "hub_url": _google_search_url(d),
                    "download_url": None,
                    "hub_filename": None,
                    "hub_size_mb": None,
                }

        # Fallback: query .latest for pinned numeric versions not matched directly
        if retry_latest_map:
            try:
                latest_pkgs = _query_batch(sorted(retry_latest_map.keys()))
                for latest_key, orig_list in retry_latest_map.items():
                    info = latest_pkgs.get(latest_key) if isinstance(latest_pkgs, dict) else None
                    rid = str(info.get("resource_id", "")).strip() if isinstance(info, dict) else ""
                    if rid and rid.lower() != "null":
                        dl = str(info.get("downloadUrl", "")).strip()
                        if not dl.startswith("http"):
                            dl = None
                        fn = str(info.get("filename", "")).strip()
                        if not fn or fn.lower() == "null":
                            fn = None
                        sz_raw = str(info.get("file_size", "")).strip()
                        sz_mb = round(int(sz_raw) / (1024 ** 2), 2) if sz_raw.isdigit() else None
                        for d in orig_list:
                            results[d] = {
                                "on_hub": True,
                                "hub_url": f"https://hub.virtamate.com/resources/{rid}/",
                                "download_url": dl,
                                "hub_filename": fn,
                                "hub_size_mb": sz_mb,
                            }
            except Exception:
                pass

        if progress_cb:
            try:
                progress_cb(min(i + len(batch), len(unique)), len(unique))
            except Exception:
                pass

    return results


_DL_LOCK = threading.Lock()
_DL_STATE: dict[str, Any] = {
    "running": False,
    "cancel_requested": False,
    "total": 0,
    "done": 0,
    "current_dep": "",
    "current_filename": "",
    "current_bytes": 0,
    "current_total_bytes": 0,
    "succeeded": 0,
    "skipped": 0,
    "failed": 0,
    "errors": [],
    "downloaded_files": [],
    "finished_at": "",
}


def get_download_progress() -> dict[str, Any]:
    with _DL_LOCK:
        snap = dict(_DL_STATE)
        snap["errors"] = list(_DL_STATE["errors"])
        snap["downloaded_files"] = list(_DL_STATE["downloaded_files"])
        return snap


def cancel_hub_download() -> dict[str, Any]:
    with _DL_LOCK:
        running = bool(_DL_STATE["running"])
        if running:
            _DL_STATE["cancel_requested"] = True
    return {"ok": True, "running": running}


def _validate_hub_download_url(url: str) -> str:
    cleaned = (url or "").strip()
    parsed = urlparse(cleaned)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()
    if parsed.scheme.lower() != "https":
        raise ValueError(f"Unsupported download URL (must be https://): {cleaned}")
    if host == "hub.virtamate.com":
        return cleaned
    if host.endswith(".rsc.cdn77.org") and path.startswith("/internal_data/attachments/"):
        return cleaned
    raise ValueError(f"Unsupported download URL host ({host}): {cleaned}")


def _sanitize_var_filename(name: str) -> str:
    raw = (name or "").strip().strip('"').strip("'")
    raw = os.path.basename(raw.replace("\\", "/"))
    raw = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", raw).strip(" .")
    if not raw or ".." in raw or not raw.lower().endswith(".var"):
        raise ValueError(f"Invalid .var filename: {name!r}")
    stem = raw[:-4].strip(" .")
    if not stem:
        raise ValueError(f"Invalid .var filename: {name!r}")
    return raw


def _extract_cd_filename(cd_header: str) -> str:
    if not cd_header:
        return ""
    m_star = re.search(r"filename\*\s*=\s*UTF-8''([^;\r\n]+)", cd_header, re.I)
    if m_star:
        return unquote(m_star.group(1).strip().strip('"').strip("'"))
    m_quoted = re.search(r'filename\s*=\s*"([^"]+)"', cd_header, re.I)
    if m_quoted:
        return m_quoted.group(1).strip()
    m_plain = re.search(r"filename\s*=\s*([^;\r\n]+)", cd_header, re.I)
    if m_plain:
        return m_plain.group(1).strip().strip('"').strip("'")
    return ""


def _is_valid_zip_file(path: str) -> bool:
    try:
        return os.path.isfile(path) and os.path.getsize(path) > 0 and zipfile.is_zipfile(path)
    except OSError:
        return False


def download_hub_dep_to_inbox(
    dep: str = "",
    download_url: str = "",
    hub_filename: str = "",
    confirm_consent: bool = False,
    target_dir: str = "",
    progress_cb=None,
    cancel_check=None,
) -> dict[str, Any]:
    dep = (dep or "").strip()
    download_url = (download_url or "").strip()
    hub_filename = (hub_filename or "").strip()
    inbox_dir = (target_dir or INBOX_DIR).strip()
    if not inbox_dir:
        raise ValueError("Inbox directory is not configured.")

    if not CONFIG.get("vamhub_consent", False):
        if not confirm_consent:
            return {
                "ok": False,
                "needs_consent": True,
                "error": "VaM Hub 18+ Terms of Use consent is required before downloading.",
            }
        if not target_dir:
            configure_vam_root(vamhub_consent=True)

    if not download_url and dep:
        info = lookup_hub_packages([dep]).get(dep, {})
        download_url = str(info.get("download_url") or "").strip()
        if not hub_filename:
            hub_filename = str(info.get("hub_filename") or "").strip()
    if not download_url:
        return {"ok": False, "dep": dep, "error": f"No VaM Hub download URL found for {dep or 'package'}."}

    safe_url = _validate_hub_download_url(download_url)
    os.makedirs(inbox_dir, exist_ok=True)
    inbox_abs = os.path.abspath(inbox_dir)

    if hub_filename:
        try:
            early_fn = _sanitize_var_filename(hub_filename)
            early_fp = os.path.abspath(os.path.join(inbox_abs, early_fn))
            if os.path.commonpath([inbox_abs, early_fp]) == inbox_abs and _is_valid_zip_file(early_fp):
                return {
                    "ok": True,
                    "skipped": True,
                    "reason": "already_in_inbox",
                    "dep": dep,
                    "filename": early_fn,
                    "path": early_fp,
                    "size_mb": round(os.path.getsize(early_fp) / (1024 ** 2), 2),
                }
        except ValueError:
            pass

    req = urllib.request.Request(
        safe_url,
        headers={
            "User-Agent": "VaMVaultManager/1.0",
            "Cookie": "vamhubconsent=yes",
        },
    )

    tmp_path = ""
    try:
        with _open_url(req, timeout=30) as resp:
            final_url = resp.geturl() or ""
            if not final_url.lower().startswith("https://"):
                return {"ok": False, "dep": dep, "error": "Unexpected non-HTTPS redirect from VaM Hub."}

            cd_name = _extract_cd_filename(resp.headers.get("Content-Disposition") or "")
            fallback_name = f"{dep}.var" if dep and not dep.lower().endswith(".latest") else ""
            candidate = cd_name or hub_filename or fallback_name
            if not candidate:
                return {"ok": False, "dep": dep, "error": "Could not determine .var filename from VaM Hub response."}

            filename = _sanitize_var_filename(candidate)
            dst_path = os.path.abspath(os.path.join(inbox_abs, filename))
            if os.path.commonpath([inbox_abs, dst_path]) != inbox_abs:
                return {"ok": False, "dep": dep, "error": "Blocked unsafe destination path."}

            if _is_valid_zip_file(dst_path):
                return {
                    "ok": True,
                    "skipped": True,
                    "reason": "already_in_inbox",
                    "dep": dep,
                    "filename": filename,
                    "path": dst_path,
                    "size_mb": round(os.path.getsize(dst_path) / (1024 ** 2), 2),
                }

            cl_raw = str(resp.headers.get("Content-Length") or "").strip()
            total_bytes = int(cl_raw) if cl_raw.isdigit() else 0
            tmp_path = dst_path + ".downloading"
            downloaded_bytes = 0
            checked_magic = False

            with open(tmp_path, "wb") as out_f:
                while True:
                    if cancel_check and cancel_check():
                        out_f.close()
                        if os.path.exists(tmp_path):
                            os.remove(tmp_path)
                        tmp_path = ""
                        return {
                            "ok": False,
                            "cancelled": True,
                            "dep": dep,
                            "filename": filename,
                            "error": "Download cancelled.",
                        }
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    if not checked_magic:
                        if chunk[:4] not in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"):
                            out_f.close()
                            if os.path.exists(tmp_path):
                                os.remove(tmp_path)
                            tmp_path = ""
                            return {
                                "ok": False,
                                "dep": dep,
                                "error": "VaM Hub did not return a valid .var file (may require login or be unavailable — open VaM Hub Page to download manually).",
                            }
                        checked_magic = True
                    out_f.write(chunk)
                    downloaded_bytes += len(chunk)
                    if progress_cb:
                        progress_cb(downloaded_bytes, total_bytes, filename)

        if not _is_valid_zip_file(tmp_path):
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            tmp_path = ""
            return {"ok": False, "dep": dep, "error": "Downloaded file is not a valid .var archive."}

        os.replace(tmp_path, dst_path)
        tmp_path = ""
        return {
            "ok": True,
            "skipped": False,
            "dep": dep,
            "filename": filename,
            "path": dst_path,
            "size_mb": round(os.path.getsize(dst_path) / (1024 ** 2), 2),
        }
    except urllib.error.HTTPError as e:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        if e.code == 403:
            msg = "VaM Hub returned 403 Forbidden (login required, author restricted, or unavailable — open VaM Hub Page to download manually)."
        elif e.code == 404:
            msg = "VaM Hub returned 404 Not Found (file removed from Hub)."
        else:
            msg = f"HTTP Error {e.code}: {e.reason}"
        return {"ok": False, "dep": dep, "error": msg}
    except Exception as e:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        return {"ok": False, "dep": dep, "error": str(e)}


def start_batch_hub_download(items: list[dict[str, Any]], confirm_consent: bool = False) -> dict[str, Any]:
    if not is_configured() or not INBOX_DIR:
        return {"ok": False, "error": "Please configure a valid VaM folder first."}

    if not CONFIG.get("vamhub_consent", False):
        if not confirm_consent:
            return {
                "ok": False,
                "needs_consent": True,
                "error": "VaM Hub 18+ Terms of Use consent is required before downloading.",
            }
        configure_vam_root(vamhub_consent=True)

    deduped: list[dict[str, str]] = []
    seen: set[str] = set()
    for it in items:
        if not isinstance(it, dict):
            continue
        dep = str(it.get("dep") or "").strip()
        dl_url = str(it.get("download_url") or "").strip()
        fn = str(it.get("hub_filename") or "").strip()
        key = (dl_url or dep).lower()
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append({"dep": dep, "download_url": dl_url, "hub_filename": fn})

    if not deduped:
        return {"ok": False, "error": "No downloadable VaM Hub dependencies provided."}

    with _DL_LOCK:
        if _DL_STATE["running"]:
            return {"ok": False, "error": "A dependency download batch is already in progress."}
        _DL_STATE.update({
            "running": True,
            "cancel_requested": False,
            "total": len(deduped),
            "done": 0,
            "current_dep": "",
            "current_filename": "",
            "current_bytes": 0,
            "current_total_bytes": 0,
            "succeeded": 0,
            "skipped": 0,
            "failed": 0,
            "errors": [],
            "downloaded_files": [],
            "finished_at": "",
        })

    def _worker() -> None:
        try:
            for item in deduped:
                with _DL_LOCK:
                    if _DL_STATE["cancel_requested"]:
                        break
                    _DL_STATE["current_dep"] = item["dep"]
                    _DL_STATE["current_filename"] = item["hub_filename"]
                    _DL_STATE["current_bytes"] = 0
                    _DL_STATE["current_total_bytes"] = 0

                def _on_progress(cur_b: int, tot_b: int, fname: str) -> None:
                    with _DL_LOCK:
                        _DL_STATE["current_bytes"] = cur_b
                        _DL_STATE["current_total_bytes"] = tot_b
                        if fname:
                            _DL_STATE["current_filename"] = fname

                def _is_cancelled() -> bool:
                    with _DL_LOCK:
                        return bool(_DL_STATE["cancel_requested"])

                res = download_hub_dep_to_inbox(
                    dep=item["dep"],
                    download_url=item["download_url"],
                    hub_filename=item["hub_filename"],
                    confirm_consent=False,
                    progress_cb=_on_progress,
                    cancel_check=_is_cancelled,
                )

                with _DL_LOCK:
                    if res.get("cancelled"):
                        break
                    _DL_STATE["done"] += 1
                    if res.get("ok"):
                        if res.get("skipped"):
                            _DL_STATE["skipped"] += 1
                        else:
                            _DL_STATE["succeeded"] += 1
                            _DL_STATE["downloaded_files"].append(res.get("filename") or item["dep"])
                    else:
                        _DL_STATE["failed"] += 1
                        _DL_STATE["errors"].append(f"{item['dep'] or item['hub_filename']}: {res.get('error', 'Unknown error')}")
        finally:
            with _DL_LOCK:
                _DL_STATE["running"] = False
                _DL_STATE["current_dep"] = ""
                _DL_STATE["current_filename"] = ""
                _DL_STATE["current_bytes"] = 0
                _DL_STATE["current_total_bytes"] = 0
                _DL_STATE["finished_at"] = time.strftime("%H:%M:%S")

    threading.Thread(target=_worker, daemon=True).start()
    return {"ok": True, "started": True, "total": len(deduped)}


def _count_inbox_vars() -> int:
    if not os.path.isdir(INBOX_DIR):
        return 0
    cnt = 0
    for _, _, fns in os.walk(INBOX_DIR):
        for fn in fns:
            if fn.lower().endswith(".var"):
                cnt += 1
    return cnt


def check_inbox() -> dict[str, Any]:
    os.makedirs(INBOX_DIR, exist_ok=True)
    pending: list[dict[str, Any]] = []
    other_files: list[str] = []
    for dp, _, fns in os.walk(INBOX_DIR):
        for fn in fns:
            fp = os.path.join(dp, fn)
            rel = os.path.relpath(fp, INBOX_DIR).replace("\\", "/")
            if fn.lower().endswith(".var"):
                try:
                    st = os.stat(fp)
                    pending.append({
                        "filename": fn,
                        "rel_path": rel,
                        "size_mb": round(st.st_size / (1024 ** 2), 2),
                        "mtime": st.st_mtime,
                    })
                except OSError:
                    continue
            else:
                other_files.append(rel)

    pending.sort(key=lambda x: x["mtime"], reverse=True)
    last_report = None
    if os.path.isfile(LAST_INSTALL_REPORT_PATH):
        try:
            with open(LAST_INSTALL_REPORT_PATH, "r", encoding="utf-8") as f:
                last_report = json.load(f)
        except Exception:
            last_report = None

    return {
        "inbox_dir": INBOX_DIR,
        "pending_count": len(pending),
        "pending_mb": round(sum(x["size_mb"] for x in pending), 2),
        "pending": pending,
        "other_files": other_files[:20],
        "last_report": last_report,
    }


def _check_deps_for_uids(uids: list[str]) -> dict[str, Any]:
    conn = get_conn()
    all_rows = {
        r["uid"]: r
        for r in conn.execute("SELECT uid, pkg_key, version, location, deps_json FROM packages")
    }
    conn.close()

    by_key: dict[str, list[sqlite3.Row]] = {}
    for r in all_rows.values():
        by_key.setdefault(r["pkg_key"], []).append(r)
    for k in by_key:
        by_key[k].sort(key=lambda x: x["version"], reverse=True)

    per_mod: list[dict[str, Any]] = []
    master_missing: dict[str, set[str]] = {}
    master_older: dict[str, dict[str, Any]] = {}

    for root_uid in uids:
        if root_uid not in all_rows:
            continue
        missing: set[str] = set()
        older: dict[str, int] = {}
        visited: set[str] = set()
        q: deque[str] = deque([root_uid])
        while q:
            u = q.popleft()
            if u in visited or u not in all_rows:
                continue
            visited.add(u)
            r = all_rows[u]
            try:
                deps = json.loads(r["deps_json"])
            except Exception:
                deps = []
            for d in deps:
                parts = d.rsplit(".", 1)
                if len(parts) != 2 or "." not in parts[0]:
                    continue
                pk, ver_str = parts[0].lower(), parts[1]
                cands = by_key.get(pk)
                if not cands:
                    missing.add(d)
                    master_missing.setdefault(d, set()).add(root_uid)
                    continue
                best = cands[0]
                if ver_str.isdigit():
                    req = int(ver_str)
                    if best["version"] < req:
                        older[d] = best["version"]
                        entry = master_older.setdefault(
                            d,
                            {"dep": d, "local_max": best["version"], "required_by": set(), "hub_url": _hub_search_url(d)},
                        )
                        entry["required_by"].add(root_uid)
                if best["uid"] not in visited:
                    q.append(best["uid"])

        per_mod.append({
            "uid": root_uid,
            "missing": sorted(missing),
            "older": [{"dep": k, "local_max": v, "hub_url": _hub_search_url(k)} for k, v in sorted(older.items())],
        })

    all_lookup_uids = sorted(set(master_missing.keys()) | set(master_older.keys()))
    hub_info = lookup_hub_packages(all_lookup_uids)

    missing_list = []
    for d, reqs in sorted(master_missing.items()):
        hi = hub_info.get(d, {})
        missing_list.append({
            "dep": d,
            "required_by": sorted(reqs),
            "on_hub": hi.get("on_hub"),
            "hub_url": hi.get("hub_url", _google_search_url(d)),
            "download_url": hi.get("download_url"),
            "hub_filename": hi.get("hub_filename"),
            "hub_size_mb": hi.get("hub_size_mb"),
        })

    older_list = []
    for _, e in sorted(master_older.items()):
        d = e["dep"]
        hi = hub_info.get(d, {})
        older_list.append({
            "dep": d,
            "local_max": e["local_max"],
            "required_by": sorted(e["required_by"]),
            "on_hub": hi.get("on_hub"),
            "hub_url": hi.get("hub_url", _google_search_url(d)),
            "download_url": hi.get("download_url"),
            "hub_filename": hi.get("hub_filename"),
            "hub_size_mb": hi.get("hub_size_mb"),
        })

    return {
        "per_mod": per_mod,
        "missing_deps": missing_list,
        "older_deps": older_list,
    }


def install_inbox() -> dict[str, Any]:
    os.makedirs(INBOX_DIR, exist_ok=True)
    os.makedirs(ACTIVE_DIR, exist_ok=True)
    os.makedirs(VAULT_DIR, exist_ok=True)

    inbox_files: list[tuple[str, str]] = []
    for dp, _, fns in os.walk(INBOX_DIR):
        for fn in fns:
            if fn.lower().endswith(".var"):
                inbox_files.append((os.path.join(dp, fn), fn))

    if not inbox_files:
        return {
            "ok": True,
            "installed_count": 0,
            "installed": [],
            "replaced_old": [],
            "skipped": [],
            "errors": [],
            "missing_deps": [],
            "older_deps": [],
            "per_mod": [],
            "stats": get_stats(),
        }

    cur_stats = get_stats()
    cat_locs = cur_stats.get("category_locations", {})

    conn = get_conn()
    existing_by_key: dict[str, list[sqlite3.Row]] = {}
    for r in conn.execute("SELECT uid, pkg_key, version, location, rel_path FROM packages"):
        existing_by_key.setdefault(r["pkg_key"], []).append(r)
    for k in existing_by_key:
        existing_by_key[k].sort(key=lambda x: x["version"], reverse=True)
    conn.close()

    profile_ref_keys: set[str] = set()
    for p in _scan_raw_profile_files():
        profile_ref_keys.update(p["ref_keys"])

    installed: list[dict[str, Any]] = []
    replaced_old: list[str] = []
    skipped: list[str] = []
    errors: list[str] = []
    installed_uids: list[str] = []

    lang_code = str(CONFIG.get("lang") or "zh")
    is_en = lang_code == "en"
    is_cn = lang_code == "zh-CN"

    for src_fp, fn in inbox_files:
        uid, creator, pkg_name, ver, pkg_key = parse_var_filename(fn)
        category, _, _, tag, _ = inspect_var(src_fp, fn, profile_ref_keys)
        if category == "Corrupt":
            if is_en:
                errors.append(f"{fn}: Corrupt or unreadable .var archive (kept in Install_New_Mods).")
            elif is_cn:
                errors.append(f"{fn}: 损坏或无法读取的 .var 压缩包（已保留在 Install_New_Mods）")
            else:
                errors.append(f"{fn}: 損壞或無法讀取的 .var 壓縮檔（已保留在 Install_New_Mods）")
            continue

        existing_list = existing_by_key.get(pkg_key, [])
        if existing_list:
            top = existing_list[0]
            if top["version"] > ver:
                if is_en:
                    skipped.append(f"{fn}: Newer version already installed ({top['uid']}).")
                elif is_cn:
                    skipped.append(f"{fn}: 本地已有更新版本 {top['uid']}（已跳过）")
                else:
                    skipped.append(f"{fn}: 本地已有更新版本 {top['uid']}（已跳過）")
                continue
            if top["version"] == ver and top["uid"].lower() == uid.lower():
                if is_en:
                    skipped.append(f"{fn}: Same version already installed ({top['uid']}).")
                elif is_cn:
                    skipped.append(f"{fn}: 本地已经安装相同版本 {top['uid']}（已跳过）")
                else:
                    skipped.append(f"{fn}: 本地已經安裝相同版本 {top['uid']}（已跳過）")
                continue

        if category in ("Core/Framework", "Plugin/Script"):
            dest_loc = "active"
        elif category == "Scene":
            dest_loc = "vault"
        else:
            cinfo = cat_locs.get(category)
            if cinfo and cinfo["active_count"] > 0 and cinfo["vault_count"] == 0:
                dest_loc = "active"
            else:
                dest_loc = "vault"

        dest_base = ACTIVE_DIR if dest_loc == "active" else VAULT_DIR
        dest_dir = dest_base
        if existing_list and existing_list[0]["location"] == dest_loc:
            old_dir = os.path.dirname(os.path.join(dest_base, existing_list[0]["rel_path"]))
            if os.path.isdir(old_dir):
                dest_dir = old_dir

        dst_fp = os.path.join(dest_dir, fn)
        try:
            os.makedirs(dest_dir, exist_ok=True)
            shutil.move(src_fp, dst_fp)
        except Exception as e:
            if is_en:
                errors.append(f"{fn}: Move failed ({e}).")
            elif is_cn:
                errors.append(f"{fn}: 移动失败 ({e})")
            else:
                errors.append(f"{fn}: 搬移失敗 ({e})")
            continue

        for old in existing_list:
            if old["version"] < ver:
                old_base = ACTIVE_DIR if old["location"] == "active" else VAULT_DIR
                old_fp = os.path.join(old_base, old["rel_path"])
                old_fn = os.path.basename(old_fp)
                mp = os.path.join(MOUNTED_DIR, old_fn)
                if os.path.exists(mp):
                    try:
                        os.unlink(mp)
                    except OSError:
                        pass
                if os.path.exists(old_fp):
                    if _send_to_recycle_bin(old_fp):
                        replaced_old.append(old["uid"])

        installed.append({
            "uid": uid,
            "filename": fn,
            "category": category,
            "tag": tag,
            "location": dest_loc,
            "dest_path": dst_fp,
        })
        installed_uids.append(uid)

    stats = scan_all()
    dep_report = _check_deps_for_uids(installed_uids)

    report = {
        "ok": True,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "installed_count": len(installed),
        "installed": installed,
        "replaced_old": replaced_old,
        "skipped": skipped,
        "errors": errors,
        "missing_deps": dep_report["missing_deps"],
        "older_deps": dep_report["older_deps"],
        "per_mod": dep_report["per_mod"],
        "stats": stats,
    }
    try:
        with open(LAST_INSTALL_REPORT_PATH, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
    except Exception:
        pass
    return report


def get_library_deps_report() -> dict[str, Any] | None:
    if not os.path.isfile(LAST_LIBRARY_DEPS_REPORT_PATH):
        return None
    try:
        with open(LAST_LIBRARY_DEPS_REPORT_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


_LIB_DEPS_LOCK = threading.Lock()
_LIB_DEPS_PROGRESS: dict[str, Any] = {
    "running": False,
    "phase": "idle",
    "scope": "all",
    "done": 0,
    "total": 0,
    "missing_unique_count": 0,
    "older_unique_count": 0,
    "on_hub_count": 0,
    "error": "",
}


def get_lib_deps_progress() -> dict[str, Any]:
    with _LIB_DEPS_LOCK:
        return dict(_LIB_DEPS_PROGRESS)


def _set_lib_deps_progress(**kwargs: Any) -> None:
    with _LIB_DEPS_LOCK:
        _LIB_DEPS_PROGRESS.update(kwargs)


def scan_library_dependencies(scope: str = "all", progress_cb=None) -> dict[str, Any]:
    if scope not in ("all", "scenes", "profiles"):
        raise ValueError(f"Invalid scope: {scope}")

    conn = get_conn()
    all_rows = {
        r["uid"]: r
        for r in conn.execute("SELECT uid, pkg_key, version, location, category, deps_json FROM packages")
    }
    conn.close()

    by_key: dict[str, list[sqlite3.Row]] = {}
    parsed_deps: dict[str, list[str]] = {}
    for uid, r in all_rows.items():
        by_key.setdefault(r["pkg_key"], []).append(r)
        try:
            parsed_deps[uid] = json.loads(r["deps_json"])
        except Exception:
            parsed_deps[uid] = []
    for k in by_key:
        by_key[k].sort(key=lambda x: x["version"], reverse=True)

    missing_map: dict[str, set[str]] = {}
    older_map: dict[str, dict[str, Any]] = {}
    pkgs_with_issues: set[str] = set()
    total_checked = 0

    def _scan_root_uid(root_uid: str, label: str) -> None:
        visited: set[str] = set()
        q: deque[str] = deque([root_uid])
        has_issue = False
        while q:
            u = q.popleft()
            if u in visited or u not in all_rows:
                continue
            visited.add(u)
            for d in parsed_deps.get(u, []):
                parts = d.rsplit(".", 1)
                if len(parts) != 2 or "." not in parts[0]:
                    continue
                pk, ver_str = parts[0].lower(), parts[1]
                cands = by_key.get(pk)
                if not cands:
                    missing_map.setdefault(d, set()).add(label)
                    has_issue = True
                    continue
                best = cands[0]
                if ver_str.isdigit():
                    req = int(ver_str)
                    if best["version"] < req:
                        entry = older_map.setdefault(
                            d,
                            {"dep": d, "local_max": best["version"], "required_by": set()},
                        )
                        entry["required_by"].add(label)
                        has_issue = True
                if best["uid"] not in visited:
                    q.append(best["uid"])
        if has_issue:
            pkgs_with_issues.add(label)

    if scope == "all":
        target_uids = [u for u, r in all_rows.items() if r["category"] != "Corrupt"]
        total_checked = len(target_uids)
        if progress_cb:
            progress_cb("scanning", 0, total_checked)
        for idx, uid in enumerate(target_uids, 1):
            has_issue = False
            for d in parsed_deps.get(uid, []):
                parts = d.rsplit(".", 1)
                if len(parts) != 2 or "." not in parts[0]:
                    continue
                pk, ver_str = parts[0].lower(), parts[1]
                cands = by_key.get(pk)
                if not cands:
                    missing_map.setdefault(d, set()).add(uid)
                    has_issue = True
                elif ver_str.isdigit() and cands[0]["version"] < int(ver_str):
                    entry = older_map.setdefault(
                        d,
                        {"dep": d, "local_max": cands[0]["version"], "required_by": set()},
                    )
                    entry["required_by"].add(uid)
                    has_issue = True
            if has_issue:
                pkgs_with_issues.add(uid)
            if progress_cb and (idx % 100 == 0 or idx == total_checked):
                progress_cb("scanning", idx, total_checked)
    elif scope == "scenes":
        scene_uids = [u for u, r in all_rows.items() if r["category"] == "Scene"]
        total_checked = len(scene_uids)
        if progress_cb:
            progress_cb("scanning", 0, total_checked)
        for idx, uid in enumerate(scene_uids, 1):
            _scan_root_uid(uid, uid)
            if progress_cb and (idx % 50 == 0 or idx == total_checked):
                progress_cb("scanning", idx, total_checked)
    else:
        raw_profiles = _scan_raw_profile_files()
        total_checked = len(raw_profiles)
        if progress_cb:
            progress_cb("scanning", 0, total_checked)
        for idx, p in enumerate(raw_profiles, 1):
            label = p["name"]
            has_issue = False
            for pk in p["ref_keys"]:
                cands = by_key.get(pk)
                if not cands:
                    missing_map.setdefault(f"{pk}.latest", set()).add(label)
                    has_issue = True
                else:
                    _scan_root_uid(cands[0]["uid"], label)
            if has_issue:
                pkgs_with_issues.add(label)
            if progress_cb and (idx % 20 == 0 or idx == total_checked):
                progress_cb("scanning", idx, total_checked)

    all_lookup_uids = sorted(set(missing_map.keys()) | set(older_map.keys()))
    if progress_cb:
        progress_cb("hub_lookup", 0, len(all_lookup_uids))
    hub_info = lookup_hub_packages(
        all_lookup_uids,
        progress_cb=(lambda d, tot: progress_cb("hub_lookup", d, tot)) if progress_cb else None,
    )

    missing_list = []
    for d, reqs in missing_map.items():
        hi = hub_info.get(d, {})
        missing_list.append({
            "dep": d,
            "required_by_count": len(reqs),
            "required_by_sample": sorted(reqs)[:8],
            "on_hub": hi.get("on_hub"),
            "hub_url": hi.get("hub_url", _google_search_url(d)),
            "download_url": hi.get("download_url"),
            "hub_filename": hi.get("hub_filename"),
            "hub_size_mb": hi.get("hub_size_mb"),
        })
    missing_list.sort(key=lambda x: (-x["required_by_count"], x["dep"].lower()))

    older_list = []
    for e in older_map.values():
        d = e["dep"]
        hi = hub_info.get(d, {})
        older_list.append({
            "dep": d,
            "local_max": e["local_max"],
            "required_by_count": len(e["required_by"]),
            "required_by_sample": sorted(e["required_by"])[:8],
            "on_hub": hi.get("on_hub"),
            "hub_url": hi.get("hub_url", _google_search_url(d)),
            "download_url": hi.get("download_url"),
            "hub_filename": hi.get("hub_filename"),
            "hub_size_mb": hi.get("hub_size_mb"),
        })
    older_list.sort(key=lambda x: (-x["required_by_count"], x["dep"].lower()))

    on_hub_count = sum(1 for x in missing_list if x.get("on_hub") is True) + sum(1 for x in older_list if x.get("on_hub") is True)

    report = {
        "ok": True,
        "scope": scope,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_checked": total_checked,
        "packages_with_issues": len(pkgs_with_issues),
        "missing_unique_count": len(missing_list),
        "older_unique_count": len(older_list),
        "on_hub_count": on_hub_count,
        "missing_deps": missing_list,
        "older_deps": older_list,
    }
    tmp_path = LAST_LIBRARY_DEPS_REPORT_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False)
    os.replace(tmp_path, LAST_LIBRARY_DEPS_REPORT_PATH)
    return report


def start_library_deps_scan_async(scope: str = "all") -> dict[str, Any]:
    if scope not in ("all", "scenes", "profiles"):
        return {"ok": False, "error": f"Invalid scope: {scope}"}
    with _LIB_DEPS_LOCK:
        if _LIB_DEPS_PROGRESS.get("running"):
            return {"ok": True, "started": False, "already_running": True}
        _LIB_DEPS_PROGRESS.update(
            running=True,
            phase="scanning",
            scope=scope,
            done=0,
            total=0,
            missing_unique_count=0,
            older_unique_count=0,
            on_hub_count=0,
            error="",
        )

    def _worker() -> None:
        try:
            rep = scan_library_dependencies(
                scope,
                progress_cb=lambda phase, done, total: _set_lib_deps_progress(
                    phase=phase, done=done, total=total
                ),
            )
            _set_lib_deps_progress(
                running=False,
                phase="done",
                missing_unique_count=int(rep.get("missing_unique_count") or 0),
                older_unique_count=int(rep.get("older_unique_count") or 0),
                on_hub_count=int(rep.get("on_hub_count") or 0),
                error="",
            )
        except Exception as e:
            _set_lib_deps_progress(running=False, phase="error", error=str(e))

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return {"ok": True, "started": True}


def get_stats(conn: sqlite3.Connection | None = None) -> dict[str, Any]:
    close = False
    if conn is None:
        conn = get_conn()
        close = True

    active_cnt, active_bytes = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM packages WHERE location = 'active'"
    ).fetchone()
    active_vaultable_cnt, active_vaultable_bytes = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM packages WHERE location = 'active' AND category NOT IN ('Core/Framework', 'Plugin/Script', 'Corrupt')"
    ).fetchone()
    active_scene_cnt, active_scene_bytes = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM packages WHERE location = 'active' AND category = 'Scene'"
    ).fetchone()
    active_core_cnt, active_core_bytes = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM packages WHERE location = 'active' AND category IN ('Core/Framework', 'Plugin/Script')"
    ).fetchone()
    vault_cnt, vault_bytes = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM packages WHERE location = 'vault'"
    ).fetchone()
    vault_scene_cnt = conn.execute(
        "SELECT COUNT(*) FROM packages WHERE location IN ('vault', 'active') AND category = 'Scene' AND tag = 'scene'"
    ).fetchone()[0]
    vault_char_cnt = conn.execute(
        "SELECT COUNT(*) FROM packages WHERE location IN ('vault', 'active') AND ((category = 'Scene' AND tag = 'character') OR category = 'Look/Character')"
    ).fetchone()[0]
    vault_clothing_cnt = conn.execute(
        "SELECT COUNT(*) FROM packages WHERE location IN ('vault', 'active') AND category = 'Clothing'"
    ).fetchone()[0]
    vault_hair_cnt = conn.execute(
        "SELECT COUNT(*) FROM packages WHERE location IN ('vault', 'active') AND category = 'Hair'"
    ).fetchone()[0]
    vault_other_assets_cnt = conn.execute(
        "SELECT COUNT(*) FROM packages WHERE location IN ('vault', 'active') AND category IN ('Morphs','Skin/Texture','AssetBundle','Other/Preset','Audio')"
    ).fetchone()[0]
    favorites_cnt = conn.execute(
        "SELECT COUNT(*) FROM packages WHERE is_favorite = 1"
    ).fetchone()[0]
    vault_browseable_cnt = vault_scene_cnt + vault_char_cnt
    vault_assets_cnt = max(0, vault_cnt - vault_browseable_cnt)
    mounted_cnt, mounted_bytes = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM packages WHERE is_mounted = 1"
    ).fetchone()
    cats = {
        r["category"]: {"count": r["cnt"], "gb": round(r["sz"] / (1024 ** 3), 2)}
        for r in conn.execute(
            "SELECT category, COUNT(*) AS cnt, COALESCE(SUM(size_bytes), 0) AS sz FROM packages GROUP BY category ORDER BY sz DESC"
        )
    }
    cat_locs: dict[str, dict[str, Any]] = {}
    for tc in TOGGLEABLE_CATEGORIES:
        cat_locs[tc] = {"active_count": 0, "active_gb": 0.0, "vault_count": 0, "vault_gb": 0.0}
    for r in conn.execute(
        "SELECT category, location, COUNT(*) AS cnt, COALESCE(SUM(size_bytes), 0) AS sz FROM packages GROUP BY category, location"
    ):
        c = r["category"]
        if c in cat_locs:
            if r["location"] == "active":
                cat_locs[c]["active_count"] = r["cnt"]
                cat_locs[c]["active_gb"] = round(r["sz"] / (1024 ** 3), 2)
            elif r["location"] == "vault":
                cat_locs[c]["vault_count"] = r["cnt"]
                cat_locs[c]["vault_gb"] = round(r["sz"] / (1024 ** 3), 2)

    if close:
        conn.close()

    bridge_status = None
    if os.path.exists(STATUS_PATH):
        try:
            with open(STATUS_PATH, "r", encoding="utf-8") as f:
                bridge_status = json.load(f)
        except Exception:
            bridge_status = {"status": "unreadable"}

    saved_profiles_count = _count_profile_files()
    inbox_count = _count_inbox_vars()
    cfg_status = get_config_status()

    return {
        "active_count": active_cnt,
        "active_gb": round(active_bytes / (1024 ** 3), 2),
        "active_vaultable_count": active_vaultable_cnt,
        "active_vaultable_gb": round(active_vaultable_bytes / (1024 ** 3), 2),
        "active_scene_count": active_scene_cnt,
        "active_scene_gb": round(active_scene_bytes / (1024 ** 3), 2),
        "active_core_count": active_core_cnt,
        "active_core_gb": round(active_core_bytes / (1024 ** 3), 2),
        "vault_count": vault_cnt,
        "vault_gb": round(vault_bytes / (1024 ** 3), 2),
        "vault_scene_count": vault_scene_cnt,
        "vault_character_count": vault_char_cnt,
        "vault_clothing_count": vault_clothing_cnt,
        "vault_hair_count": vault_hair_cnt,
        "vault_other_assets_count": vault_other_assets_cnt,
        "favorites_count": favorites_cnt,
        "vault_browseable_count": vault_browseable_cnt,
        "vault_assets_count": vault_assets_cnt,
        "saved_profiles_count": saved_profiles_count,
        "inbox_count": inbox_count,
        "mounted_count": mounted_cnt,
        "mounted_gb": round(mounted_bytes / (1024 ** 3), 2),
        "categories": cats,
        "category_locations": cat_locs,
        "bridge": bridge_status,
        "is_configured": is_configured(),
        "vam_root": VAM_ROOT,
        "vault_dir": VAULT_DIR,
        "inbox_dir": INBOX_DIR,
        "theme": str(CONFIG.get("theme", "dark")),
        "ui_scale": str(CONFIG.get("ui_scale", "md")),
        "view_mode": str(CONFIG.get("view_mode", "md")),
        "is_ntfs": cfg_status["is_ntfs"],
        "plugin_installed": cfg_status["plugin_installed"],
        "bookmark_installed": cfg_status["bookmark_installed"],
        "scan_progress": get_scan_progress(),
        "auto_offload_on_vam_exit": bool(CONFIG.get("auto_offload_on_vam_exit", False)),
        "tutorial_seen": bool(CONFIG.get("tutorial_seen", False)),
        "onboarding_vault_skipped": bool(CONFIG.get("onboarding_vault_skipped", False)),
        "lang": str(CONFIG.get("lang", "zh")),
    }


# ---------------------------------------------------------------------------
# Scene -> Preset Extractor (Offline .vap + Hybrid CUAManager Auto-Trigger)
# ---------------------------------------------------------------------------

APPEARANCE_CORE_STORABLE_IDS = {
    "geometry",
    "rescaleObject",
    "skin",
    "textures",
    "irises",
    "sclera",
    "lacrimals",
    "teeth",
    "tongue",
    "mouth",
    "FemaleEyelashes",
    "MaleEyelashes",
    "BendFix",
    "FemaleAnatomy",
    "FemaleAnatomyAlt",
    "MaleAnatomy",
    "MaleGenitalia",
    "BreastControl",
    "BreastInOut",
    "BreastPhysicsMesh",
    "GluteControl",
    "GluteInOut",
    "LowerPhysicsMesh",
    "SoftBodyPhysicsEnabler",
    "EyelidControl",
    "AutoJawMouthMorph",
    "AutoExpressions",
    "FemaleAutoGenitalia",
    "AutoColliderFemaleAutoColliders",
}

_SELF_REF_RE = re.compile(r"(?i)(?<![A-Za-z0-9_.-])SELF:[/\\]")
_ITEM_STORABLE_HINTS = ("Material", "Sim", "WrapControl", "ItemControl", ":plugin#")

_EXTRACT_LOCK = threading.Lock()
_EXTRACT_STATE: dict[str, Any] = {
    "running": False,
    "phase": "idle",
    "message": "",
    "error": "",
    "result": None,
    "uid": "",
    "preset_name": "",
}


def get_extract_preset_progress() -> dict[str, Any]:
    with _EXTRACT_LOCK:
        return dict(_EXTRACT_STATE)


def _set_extract_progress(**kwargs: Any) -> None:
    with _EXTRACT_LOCK:
        _EXTRACT_STATE.update(kwargs)


def _rewrite_self_refs(obj: Any, source_uid: str) -> Any:
    if not source_uid:
        return obj
    if isinstance(obj, str):
        return _SELF_REF_RE.sub(lambda m: f"{source_uid}:/", obj)
    if isinstance(obj, list):
        return [_rewrite_self_refs(x, source_uid) for x in obj]
    if isinstance(obj, dict):
        return {k: _rewrite_self_refs(v, source_uid) for k, v in obj.items()}
    return obj


def _sanitize_preset_name(name: str) -> str:
    s = str(name or "").strip()
    if s.lower().startswith("preset_") and len(s) > 7:
        s = s[7:].strip()
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    if len(s) > 80:
        s = s[:80].strip(" .")
    return s or "Extracted"


def _detect_person_gender(geometry: dict[str, Any]) -> str:
    ch = str(geometry.get("character") or "").lower()
    if "male" in ch and "female" not in ch:
        return "male"
    return "female"


def _cuam_presets_dir() -> str:
    return os.path.join(VAM_ROOT, "Custom", "Scripts", "Blazedust", "CUAManager", "presets") if VAM_ROOT else ""


def _cuam_data_dir() -> str:
    return os.path.join(VAM_ROOT, "Saves", "PluginData", "Blazedust", "CUAManager") if VAM_ROOT else ""


def _load_cuam_trigger_map() -> tuple[float, dict[str, str]]:
    """Scan Blazedust CUAManager options_*.json files -> (max_mtime, {morph_lower: preset_name})."""
    if not VAM_ROOT:
        return 0.0, {}
    trigger_map: dict[str, str] = {}
    max_mtime = 0.0
    dirs = [_cuam_data_dir(), _cuam_presets_dir()]
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        try:
            entries = os.listdir(d)
        except OSError:
            continue
        for fn in entries:
            fl = fn.lower()
            if not (fl.startswith("options_") and fl.endswith(".json")):
                continue
            fp = os.path.join(d, fn)
            try:
                st = os.stat(fp)
                if st.st_mtime > max_mtime:
                    max_mtime = st.st_mtime
                with open(fp, "r", encoding="utf-8-sig", errors="ignore") as f:
                    data = json.load(f)
            except Exception:
                continue
            loaders = data.get("autoMorphLoaders") if isinstance(data, dict) else None
            if not isinstance(loaders, list):
                continue
            for item in loaders:
                if not isinstance(item, dict):
                    continue
                morph_name = str(item.get("id") or "").strip()
                preset_name = str(item.get("preset") or "").strip()
                ptype = str(item.get("type") or "CUAMPreset").strip()
                if morph_name and preset_name and ptype in ("", "CUAMPreset"):
                    trigger_map[morph_name.lower()] = preset_name
    return max_mtime, trigger_map


def _get_linked_cuam_info(profile_txt: str, trigger_map: dict[str, str]) -> tuple[list[str], set[str]]:
    """Find CUAManager presets triggered by a profile's morphs and collect their .var refs."""
    if not profile_txt or not trigger_map:
        return [], set()
    txt_low = profile_txt.lower()
    candidate_keys = [k for k in trigger_map.keys() if k in txt_low]
    if not candidate_keys:
        return [], set()

    matched_presets: list[str] = []
    seen_presets: set[str] = set()
    try:
        obj = json.loads(profile_txt)
        morph_names: set[str] = set()
        if isinstance(obj, dict):
            for st in obj.get("storables") or []:
                if isinstance(st, dict) and st.get("id") == "geometry":
                    for mo in st.get("morphs") or []:
                        if not isinstance(mo, dict):
                            continue
                        mn = str(mo.get("name") or "").strip().lower()
                        if mn:
                            morph_names.add(mn)
                        mu = str(mo.get("uid") or "").strip()
                        if mu:
                            stem = os.path.splitext(os.path.basename(mu.replace("\\", "/")))[0].lower()
                            if stem:
                                morph_names.add(stem)
                    break
        for k in candidate_keys:
            if k in morph_names:
                pn = trigger_map[k]
                if pn not in seen_presets:
                    seen_presets.add(pn)
                    matched_presets.append(pn)
    except Exception:
        for k in candidate_keys:
            pn = trigger_map[k]
            if pn not in seen_presets:
                seen_presets.add(pn)
                matched_presets.append(pn)

    if not matched_presets:
        return [], set()

    pdir = _cuam_presets_dir()
    var_refs: set[str] = set()
    for pn in matched_presets:
        pfp = os.path.join(pdir, f"preset_{pn}.json")
        if not os.path.isfile(pfp):
            continue
        try:
            with open(pfp, "r", encoding="utf-8", errors="ignore") as f:
                ptxt = f.read()
        except Exception:
            continue
        for m in VAR_REF_RE.finditer(ptxt):
            ref = m.group(1).strip()
            parts = ref.rsplit(".", 1)
            if len(parts) == 2 and "." in parts[0]:
                var_refs.add(ref)
    return matched_presets, var_refs


def _find_package_file(uid: str) -> tuple[str, dict[str, Any]]:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT uid, location, rel_path, thumb_entry, pkg_name, creator FROM packages WHERE uid = ?",
            (uid,),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        raise ValueError(f"Package not found in index: {uid}")
    base = ACTIVE_DIR if row["location"] == "active" else VAULT_DIR
    fp = os.path.join(base, row["rel_path"])
    if not os.path.isfile(fp):
        raise ValueError(f"Package file missing on disk: {fp}")
    return fp, dict(row)


def _load_scene_from_var(uid: str, scene_path: str) -> tuple[dict[str, Any], bytes | None, str]:
    fp, row = _find_package_file(uid)
    norm_target = scene_path.replace("\\", "/").lstrip("/")
    norm_low = norm_target.lower()
    with zipfile.ZipFile(fp, "r") as zf:
        names = zf.namelist()
        target_name = None
        for n in names:
            if n.replace("\\", "/").lower() == norm_low:
                target_name = n
                break
        if not target_name:
            raise ValueError(f"Scene entry not found inside {uid}: {scene_path}")
        raw = zf.read(target_name)
        scene_data = json.loads(raw.decode("utf-8-sig", errors="replace"))

        thumb_bytes: bytes | None = None
        thumb_ext = ".jpg"
        stem = os.path.splitext(target_name.replace("\\", "/"))[0].lower()
        name_map = {n.replace("\\", "/").lower(): n for n in names}
        thumb_candidates = [stem + ext for ext in (".jpg", ".jpeg", ".png")]
        if row.get("thumb_entry"):
            thumb_candidates.append(str(row["thumb_entry"]).replace("\\", "/").lower())
        for cand in thumb_candidates:
            real_name = name_map.get(cand)
            if real_name:
                try:
                    thumb_bytes = zf.read(real_name)
                    ext = os.path.splitext(real_name)[1].lower()
                    thumb_ext = ext if ext in (".jpg", ".jpeg", ".png") else ".jpg"
                    break
                except Exception:
                    pass
    return scene_data, thumb_bytes, thumb_ext


def _extract_item_prefixes(items: list[Any]) -> set[str]:
    prefixes: set[str] = set()
    for it in items:
        if not isinstance(it, dict):
            continue
        if str(it.get("enabled", "true")).lower() == "false":
            continue
        internal_id = str(it.get("internalId") or "").strip()
        item_id = str(it.get("id") or "").strip()
        if internal_id:
            prefixes.add(internal_id.lower())
            prefixes.add(internal_id.replace(" ", "").lower())
            if ":" in internal_id:
                tail = internal_id.split(":", 1)[1].strip()
                if tail:
                    prefixes.add(tail.lower())
        if item_id and ":/" not in item_id:
            prefixes.add(item_id.lower())
            prefixes.add(item_id.replace(" ", "").lower())
        if "geoshell" in internal_id.lower() or "geoshell" in item_id.lower():
            prefixes.add("geoshell")
    return {p for p in prefixes if len(p) >= 2}


def _storable_matches_prefixes(sid: str, prefixes: set[str]) -> bool:
    if not sid or not prefixes:
        return False
    sl = sid.lower()
    sl_nospace = sl.replace(" ", "")
    for p in prefixes:
        if sl.startswith(p) or sl_nospace.startswith(p.replace(" ", "")):
            return True
    return False


def _build_vap_from_person(
    person_atom: dict[str, Any],
    source_uid: str,
    include_clothing: bool = True,
    trigger_morph_entry: dict[str, str] | None = None,
) -> dict[str, Any]:
    raw_storables = copy.deepcopy(person_atom.get("storables") or [])
    geom = next((s for s in raw_storables if isinstance(s, dict) and s.get("id") == "geometry"), None)
    hair_items = list(geom.get("hair") or []) if isinstance(geom, dict) else []
    clothing_items = list(geom.get("clothing") or []) if isinstance(geom, dict) else []

    hair_prefixes = _extract_item_prefixes(hair_items)
    clothing_prefixes = _extract_item_prefixes(clothing_items)

    if isinstance(geom, dict):
        if not include_clothing:
            geom["clothing"] = []
        if trigger_morph_entry:
            morphs = geom.setdefault("morphs", [])
            if not isinstance(morphs, list):
                morphs = []
                geom["morphs"] = morphs
            t_uid = str(trigger_morph_entry.get("uid") or "").strip()
            t_name = str(trigger_morph_entry.get("name") or "").strip()
            updated = False
            for mo in morphs:
                if not isinstance(mo, dict):
                    continue
                if (t_uid and mo.get("uid") == t_uid) or (t_name and mo.get("name") == t_name):
                    mo["value"] = "1"
                    if t_uid:
                        mo["uid"] = t_uid
                    if t_name:
                        mo["name"] = t_name
                    updated = True
                    break
            if not updated:
                morphs.append({"uid": t_uid, "name": t_name, "value": "1"})

    out_storables: list[dict[str, Any]] = []
    for st in raw_storables:
        if not isinstance(st, dict):
            continue
        sid = str(st.get("id") or "")
        if not sid:
            continue
        if sid in APPEARANCE_CORE_STORABLE_IDS:
            out_storables.append(st)
            continue
        if sid == "PluginManager" or sid.startswith("plugin#"):
            continue
        if sid.endswith("Control") and not sid.endswith(("WrapControl", "ItemControl")):
            continue
        if include_clothing:
            if _storable_matches_prefixes(sid, hair_prefixes | clothing_prefixes) or any(
                h in sid for h in _ITEM_STORABLE_HINTS
            ):
                out_storables.append(st)
        else:
            if _storable_matches_prefixes(sid, hair_prefixes):
                out_storables.append(st)

    vap_obj = {
        "setUnlistedParamsToDefault": "true",
        "storables": out_storables,
    }
    return _rewrite_self_refs(vap_obj, source_uid)


def _create_vama_trigger_morph(morph_id: str, gender: str) -> tuple[str, str]:
    safe_gender = "male" if str(gender).lower() == "male" else "female"
    safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", morph_id).strip("_") or "VAMA_CUA_Trigger"
    rel_dir = f"Custom/Atom/Person/Morphs/{safe_gender}/VAMA_Triggers"
    abs_dir = os.path.join(VAM_ROOT, rel_dir.replace("/", os.sep))
    os.makedirs(abs_dir, exist_ok=True)
    vmb_path = os.path.join(abs_dir, f"{safe_id}.vmb")
    vmi_path = os.path.join(abs_dir, f"{safe_id}.vmi")
    with open(vmb_path, "wb") as f:
        f.write(b"\x00\x00\x00\x00")
    vmi_obj = {
        "id": safe_id,
        "displayName": safe_id,
        "group": "VAMA_Triggers",
        "region": "Empty",
        "min": "0",
        "max": "1",
        "numDeltas": "0",
        "isPoseControl": "false",
        "formulas": [
            {
                "targetType": "RotationX",
                "target": "rSmallToe4",
                "multiplier": "0.0",
            }
        ],
    }
    with open(vmi_path, "w", encoding="utf-8") as f:
        json.dump(vmi_obj, f, indent=3, ensure_ascii=False)
    return f"{rel_dir}/{safe_id}.vmi", safe_id


def _save_thumb_as_jpeg(dst_jpg_path: str, thumb_bytes: bytes, thumb_ext: str) -> str:
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(thumb_bytes)).convert("RGB")
        im.save(dst_jpg_path, format="JPEG", quality=92)
        return dst_jpg_path
    except Exception:
        base, _ = os.path.splitext(dst_jpg_path)
        fallback = base + (thumb_ext if thumb_ext in (".jpg", ".jpeg", ".png") else ".jpg")
        with open(fallback, "wb") as f:
            f.write(thumb_bytes)
        return fallback


def _write_cuam_preset_and_trigger(
    preset_name: str,
    items: list[Any],
    source_uid: str,
    trigger_morph_name: str,
    thumb_bytes: bytes | None = None,
    thumb_ext: str = ".jpg",
) -> dict[str, str]:
    pdir = _cuam_presets_dir()
    ddir = _cuam_data_dir()
    os.makedirs(pdir, exist_ok=True)
    os.makedirs(ddir, exist_ok=True)

    rewritten_items = _rewrite_self_refs(items, source_uid)
    preset_obj = {
        "id": preset_name,
        "type": "linkedAsset",
        "items": rewritten_items,
    }
    preset_fp = os.path.join(pdir, f"preset_{preset_name}.json")
    with open(preset_fp, "w", encoding="utf-8") as f:
        json.dump(preset_obj, f, indent=3, ensure_ascii=False)

    if thumb_bytes:
        _save_thumb_as_jpeg(os.path.join(pdir, f"preset_{preset_name}.jpg"), thumb_bytes, thumb_ext)

    trigger_obj = {
        "autoMorphLoaders": [
            {
                "id": trigger_morph_name,
                "personUid": "",
                "preset": preset_name,
                "type": "CUAMPreset",
            }
        ],
        "includedAtomTypes": "CustomUnityAsset",
    }
    trigger_fp = os.path.join(ddir, f"options_VAMA_{preset_name}.json")
    with open(trigger_fp, "w", encoding="utf-8") as f:
        json.dump(trigger_obj, f, indent=3, ensure_ascii=False)

    return {
        "cuam_preset_rel_path": os.path.relpath(preset_fp, VAM_ROOT).replace("\\", "/"),
        "cuam_trigger_rel_path": os.path.relpath(trigger_fp, VAM_ROOT).replace("\\", "/"),
    }


def _save_vap_and_thumb(
    preset_name: str,
    vap_obj: dict[str, Any],
    thumb_bytes: bytes | None,
    thumb_ext: str,
    overwrite: bool = False,
) -> tuple[str, str | None]:
    app_dir = os.path.join(VAM_ROOT, "Custom", "Atom", "Person", "Appearance")
    os.makedirs(app_dir, exist_ok=True)
    vap_fp = os.path.join(app_dir, f"Preset_{preset_name}.vap")
    if os.path.isfile(vap_fp) and not overwrite:
        raise FileExistsError(f"Preset already exists: Preset_{preset_name}.vap")
    with open(vap_fp, "w", encoding="utf-8") as f:
        json.dump(vap_obj, f, indent=3, ensure_ascii=False)

    thumb_rel: str | None = None
    if thumb_bytes:
        thumb_target = os.path.splitext(vap_fp)[0] + ".jpg"
        saved_thumb = _save_thumb_as_jpeg(thumb_target, thumb_bytes, thumb_ext)
        thumb_rel = os.path.relpath(saved_thumb, VAM_ROOT).replace("\\", "/")

    invalidate_profiles_cache()
    return os.path.relpath(vap_fp, VAM_ROOT).replace("\\", "/"), thumb_rel


_VAM_BONE_PARENTS: dict[str, str | None] = {
    "hip": None,
    "pelvis": "hip",
    "abdomen": "hip",
    "abdomen2": "abdomen",
    "chest": "abdomen2",
    "neck": "chest",
    "head": "neck",
    "rEye": "head",
    "lEye": "head",
    "upperJaw": "head",
    "lowerJaw": "head",
    "tongueBase": "lowerJaw",
    "tongue01": "tongueBase",
    "tongue02": "tongue01",
    "tongue03": "tongue02",
    "tongue04": "tongue03",
    "tongue05": "tongue04",
    "tongueTip": "tongue05",
    "rPectoral": "chest",
    "rNipple": "rPectoral",
    "lPectoral": "chest",
    "lNipple": "lPectoral",
    "RGlute": "pelvis",
    "LGlute": "pelvis",
    "Gen1": "pelvis",
    "Gen2": "Gen1",
    "Gen3": "Gen2",
    "Testes": "pelvis",
}
for _side in ("r", "l"):
    _VAM_BONE_PARENTS.update({
        f"{_side}Collar": "chest",
        f"{_side}Shldr": f"{_side}Collar",
        f"{_side}ForeArm": f"{_side}Shldr",
        f"{_side}Hand": f"{_side}ForeArm",
        f"{_side}Carpal1": f"{_side}Hand",
        f"{_side}Carpal2": f"{_side}Hand",
        f"{_side}Thumb1": f"{_side}Hand",
        f"{_side}Thumb2": f"{_side}Thumb1",
        f"{_side}Thumb3": f"{_side}Thumb2",
        f"{_side}Index1": f"{_side}Carpal1",
        f"{_side}Index2": f"{_side}Index1",
        f"{_side}Index3": f"{_side}Index2",
        f"{_side}Mid1": f"{_side}Carpal1",
        f"{_side}Mid2": f"{_side}Mid1",
        f"{_side}Mid3": f"{_side}Mid2",
        f"{_side}Ring1": f"{_side}Carpal2",
        f"{_side}Ring2": f"{_side}Ring1",
        f"{_side}Ring3": f"{_side}Ring2",
        f"{_side}Pinky1": f"{_side}Carpal2",
        f"{_side}Pinky2": f"{_side}Pinky1",
        f"{_side}Pinky3": f"{_side}Pinky2",
        f"{_side}Thigh": "pelvis",
        f"{_side}Shin": f"{_side}Thigh",
        f"{_side}Foot": f"{_side}Shin",
        f"{_side}Toe": f"{_side}Foot",
        f"{_side}BigToe": f"{_side}Toe",
        f"{_side}SmallToe1": f"{_side}Toe",
        f"{_side}SmallToe2": f"{_side}Toe",
        f"{_side}SmallToe3": f"{_side}Toe",
        f"{_side}SmallToe4": f"{_side}Toe",
    })


def _vec3_from_dict(d: Any) -> tuple[float, float, float]:
    if not isinstance(d, dict):
        return (0.0, 0.0, 0.0)
    try:
        return (float(d.get("x", 0.0)), float(d.get("y", 0.0)), float(d.get("z", 0.0)))
    except (TypeError, ValueError):
        return (0.0, 0.0, 0.0)


def _unity_euler_to_quat(ex: float, ey: float, ez: float) -> tuple[float, float, float, float]:
    """Unity Quaternion.Euler(x, y, z): intrinsic YXZ (q = qy * qx * qz)."""
    rx = math.radians(ex) * 0.5
    ry = math.radians(ey) * 0.5
    rz = math.radians(ez) * 0.5
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    qx = cy * sx * cz + sy * cx * sz
    qy = sy * cx * cz - cy * sx * sz
    qz = cy * cx * sz - sy * sx * cz
    qw = cy * cx * cz + sy * sx * sz
    return (qx, qy, qz, qw)


def _quat_mul(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def _quat_conj(q: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    return (-q[0], -q[1], -q[2], q[3])


def _quat_rot(q: tuple[float, float, float, float], v: tuple[float, float, float]) -> tuple[float, float, float]:
    qx, qy, qz, qw = q
    vx, vy, vz = v
    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)
    return (
        vx + qw * tx + (qy * tz - qz * ty),
        vy + qw * ty + (qz * tx - qx * tz),
        vz + qw * tz + (qx * ty - qy * tx),
    )


def _quat_to_unity_euler(q: tuple[float, float, float, float]) -> tuple[float, float, float]:
    """Exact inverse of Unity Quaternion.Euler(x, y, z) normalized to [0, 360)."""
    qx, qy, qz, qw = q
    norm = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if norm > 0.0:
        qx, qy, qz, qw = qx / norm, qy / norm, qz / norm, qw / norm
    # Matrix elements for R = Ry * Rx * Rz:
    # r12 = -sin(x), r02 = sin(y)*cos(x), r22 = cos(y)*cos(x)
    # r10 = sin(z)*cos(x), r11 = cos(z)*cos(x)
    r12 = 2.0 * (qy * qz - qw * qx)
    sin_x = max(-1.0, min(1.0, -r12))
    rx = math.asin(sin_x)
    if abs(math.cos(rx)) > 1e-6:
        r02 = 2.0 * (qx * qz + qw * qy)
        r22 = 1.0 - 2.0 * (qx * qx + qy * qy)
        r10 = 2.0 * (qx * qy + qw * qz)
        r11 = 1.0 - 2.0 * (qx * qx + qz * qz)
        ry = math.atan2(r02, r22)
        rz = math.atan2(r10, r11)
    else:
        r20 = 2.0 * (qx * qz - qw * qy)
        r00 = 1.0 - 2.0 * (qy * qy + qz * qz)
        ry = math.atan2(-r20, r00)
        rz = 0.0
    ex = math.degrees(rx) % 360.0
    ey = math.degrees(ry) % 360.0
    ez = math.degrees(rz) % 360.0
    return (ex, ey, ez)


def _is_parent_linked_cua(cua_atom: dict[str, Any], person_id: str) -> tuple[bool, str]:
    if not isinstance(cua_atom, dict) or cua_atom.get("type") != "CustomUnityAsset":
        return False, ""
    if str(cua_atom.get("on", "true")).lower() == "false":
        return False, ""
    ctrl = next((s for s in (cua_atom.get("storables") or []) if isinstance(s, dict) and s.get("id") == "control"), None)
    if not isinstance(ctrl, dict):
        return False, ""
    link_to = str(ctrl.get("linkTo") or "").strip()
    if not link_to.startswith(f"{person_id}:"):
        return False, ""
    pos_state = str(ctrl.get("positionState") or "").strip()
    rot_state = str(ctrl.get("rotationState") or "").strip()
    if pos_state != "ParentLink" and rot_state != "ParentLink":
        return False, ""
    rb_name = link_to.rsplit(":", 1)[1].strip()
    return (bool(rb_name), rb_name)


def _compute_person_rb_world_transform(
    person_atom: dict[str, Any],
    rb_name: str,
) -> tuple[tuple[float, float, float], tuple[float, float, float, float], float]:
    st_map = {
        str(s.get("id")): s
        for s in (person_atom.get("storables") or [])
        if isinstance(s, dict) and s.get("id")
    }
    try:
        scale = float((st_map.get("rescaleObject") or {}).get("scale", 1.0))
        if scale <= 0.0:
            scale = 1.0
    except (TypeError, ValueError):
        scale = 1.0

    root_ctrl = st_map.get("control") or {}
    root_pos = _vec3_from_dict(person_atom.get("containerPosition") or root_ctrl.get("position"))
    root_rot_v = _vec3_from_dict(person_atom.get("containerRotation") or root_ctrl.get("rotation"))
    root_rot = _unity_euler_to_quat(*root_rot_v)

    if rb_name == "control":
        return root_pos, root_rot, scale

    target_bone = rb_name
    if target_bone.endswith("Control") and target_bone in st_map:
        cst = st_map[target_bone]
        if isinstance(cst.get("position"), dict) and isinstance(cst.get("rotation"), dict):
            return _vec3_from_dict(cst["position"]), _unity_euler_to_quat(*_vec3_from_dict(cst["rotation"])), scale
        if isinstance(cst.get("localPosition"), dict):
            lp = _vec3_from_dict(cst["localPosition"])
            lr = _unity_euler_to_quat(*_vec3_from_dict(cst.get("localRotation")))
            dp = _quat_rot(root_rot, (lp[0] * scale, lp[1] * scale, lp[2] * scale))
            return (root_pos[0] + dp[0], root_pos[1] + dp[1], root_pos[2] + dp[2]), _quat_mul(root_rot, lr), scale
        target_bone = target_bone[:-7]

    if target_bone not in _VAM_BONE_PARENTS:
        return root_pos, root_rot, scale

    chain: list[str] = []
    cur: str | None = target_bone
    while cur is not None:
        chain.append(cur)
        cur = _VAM_BONE_PARENTS.get(cur)
    chain.reverse()

    hip = st_map.get("hip") or {}
    if isinstance(hip.get("rootPosition"), dict):
        pos = _vec3_from_dict(hip["rootPosition"])
        rot = _unity_euler_to_quat(*_vec3_from_dict(hip.get("rootRotation")))
    else:
        pos = root_pos
        rot = root_rot

    for bname in chain[1:]:
        bs = st_map.get(bname) or {}
        lp = _vec3_from_dict(bs.get("position"))
        lr = _unity_euler_to_quat(*_vec3_from_dict(bs.get("rotation")))
        dp = _quat_rot(rot, (lp[0] * scale, lp[1] * scale, lp[2] * scale))
        pos = (pos[0] + dp[0], pos[1] + dp[1], pos[2] + dp[2])
        rot = _quat_mul(rot, lr)

    return pos, rot, scale


def _build_cuam_items_offline(
    scene_data: dict[str, Any],
    person_atom: dict[str, Any],
    source_uid: str,
) -> list[dict[str, Any]]:
    person_id = str(person_atom.get("id") or "Person")
    items: list[dict[str, Any]] = []
    for atom in scene_data.get("atoms") or []:
        ok, link_rb = _is_parent_linked_cua(atom, person_id)
        if not ok:
            continue
        rb_pos, rb_rot, scale = _compute_person_rb_world_transform(person_atom, link_rb)
        raw_storables = copy.deepcopy(atom.get("storables") or [])
        ctrl = next((s for s in raw_storables if isinstance(s, dict) and s.get("id") == "control"), {})
        cua_pos = _vec3_from_dict(atom.get("containerPosition") or ctrl.get("position"))
        cua_rot_v = _vec3_from_dict(atom.get("containerRotation") or ctrl.get("rotation"))
        cua_rot = _unity_euler_to_quat(*cua_rot_v)

        diff = (
            (cua_pos[0] - rb_pos[0]) / scale,
            (cua_pos[1] - rb_pos[1]) / scale,
            (cua_pos[2] - rb_pos[2]) / scale,
        )
        local_pos = _quat_rot(_quat_conj(rb_rot), diff)
        rel_q = _quat_mul(_quat_conj(cua_rot), rb_rot)
        local_rot = _quat_to_unity_euler(rel_q)

        cuab_link = {
            "id": "cuabLinkTo",
            "linkTo": link_rb,
            "posx": f"{local_pos[0]:.6f}",
            "posy": f"{local_pos[1]:.6f}",
            "posz": f"{local_pos[2]:.6f}",
            "rotx": f"{local_rot[0]:.5f}",
            "roty": f"{local_rot[1]:.5f}",
            "rotz": f"{local_rot[2]:.5f}",
        }
        raw_storables.append(cuab_link)
        items.append({
            "cua": str(atom.get("id") or "CustomUnityAsset"),
            "atoms": [
                {
                    "type": "CustomUnityAsset",
                    "setUnlistedParamsToDefault": "true",
                    "collisionEnabled": str(atom.get("collisionEnabled", "true")).lower(),
                    "storables": raw_storables,
                }
            ],
        })
    return _rewrite_self_refs(items, source_uid)


def inspect_scene_persons(uid: str, scene_path: str) -> dict[str, Any]:
    scene_data, _, _ = _load_scene_from_var(uid, scene_path)
    atoms = scene_data.get("atoms") or []
    persons: list[dict[str, Any]] = []
    cuas = [a for a in atoms if isinstance(a, dict) and a.get("type") == "CustomUnityAsset"]

    for a in atoms:
        if not isinstance(a, dict) or a.get("type") != "Person":
            continue
        atom_id = str(a.get("id") or "Person")
        storables = a.get("storables") or []
        geom = next((s for s in storables if isinstance(s, dict) and s.get("id") == "geometry"), {})
        if not isinstance(geom, dict):
            geom = {}
        gender = _detect_person_gender(geom)
        hair_list = [h for h in (geom.get("hair") or []) if isinstance(h, dict) and str(h.get("enabled", "true")).lower() != "false"]
        cloth_list = [c for c in (geom.get("clothing") or []) if isinstance(c, dict) and str(c.get("enabled", "true")).lower() != "false"]
        morph_list = [m for m in (geom.get("morphs") or []) if isinstance(m, dict)]

        custom_morphs: list[dict[str, Any]] = []
        for mo in morph_list:
            mu = str(mo.get("uid") or "")
            mn = str(mo.get("name") or "").strip()
            if not mn:
                continue
            try:
                val = float(mo.get("value", 0))
            except (TypeError, ValueError):
                continue
            if abs(val) < 1e-4:
                continue
            if ":/" in mu or mu.lower().startswith("custom/"):
                custom_morphs.append({"name": mn, "uid": mu, "value": round(val, 4)})
        custom_morphs.sort(key=lambda x: abs(x["value"]), reverse=True)

        linked_cuas: list[dict[str, str]] = []
        for c in cuas:
            ok_cua, link_rb = _is_parent_linked_cua(c, atom_id)
            if not ok_cua:
                continue
            c_st = c.get("storables") or []
            ctrl = next((s for s in c_st if isinstance(s, dict) and s.get("id") == "control"), {})
            asset = next((s for s in c_st if isinstance(s, dict) and s.get("id") == "asset"), {})
            link_to = str(ctrl.get("linkTo") or "") if isinstance(ctrl, dict) else ""
            asset_url = str(asset.get("assetUrl") or "") if isinstance(asset, dict) else ""
            linked_cuas.append({
                "id": str(c.get("id") or "CustomUnityAsset"),
                "link_to": link_to,
                "link_rb": link_rb,
                "position_state": str(ctrl.get("positionState") or ""),
                "asset_name": os.path.basename(asset_url.replace("\\", "/")) if asset_url else "",
            })

        pm = next((s for s in storables if isinstance(s, dict) and s.get("id") == "PluginManager"), {})
        plugins_dict = pm.get("plugins") if isinstance(pm, dict) else None
        person_plugins = [
            os.path.basename(str(v).replace("\\", "/"))
            for v in (plugins_dict.values() if isinstance(plugins_dict, dict) else [])
            if v
        ]

        persons.append({
            "atom_id": atom_id,
            "character": str(geom.get("character") or ""),
            "gender": gender,
            "clothing_count": len(cloth_list),
            "hair_count": len(hair_list),
            "morph_count": len(morph_list),
            "custom_morphs": custom_morphs[:50],
            "linked_cuas": linked_cuas,
            "person_plugins": person_plugins,
        })

    cuam_status = "missing"
    conn = get_conn()
    try:
        rows = conn.execute("SELECT location, is_mounted FROM packages WHERE LOWER(pkg_key) LIKE '%cuamanager%'").fetchall()
        for r in rows:
            if r["location"] == "active" or r["is_mounted"]:
                cuam_status = "active"
                break
            cuam_status = "vault"
    finally:
        conn.close()

    stem = os.path.splitext(os.path.basename(scene_path.replace("\\", "/")))[0]
    suggested = _sanitize_preset_name(stem or uid)
    return {
        "ok": True,
        "uid": uid,
        "scene_path": scene_path,
        "suggested_name": suggested,
        "persons": persons,
        "cuamanager_status": cuam_status,
        "vam_running": is_vam_running(),
    }


def extract_scene_preset_offline(
    uid: str,
    scene_path: str,
    person_id: str,
    preset_name: str,
    include_clothing: bool = True,
    overwrite: bool = False,
) -> dict[str, Any]:
    clean_name = _sanitize_preset_name(preset_name)
    scene_data, thumb_bytes, thumb_ext = _load_scene_from_var(uid, scene_path)
    atoms = scene_data.get("atoms") or []
    person = next((a for a in atoms if isinstance(a, dict) and a.get("type") == "Person" and a.get("id") == person_id), None)
    if not person:
        person = next((a for a in atoms if isinstance(a, dict) and a.get("type") == "Person"), None)
    if not person:
        raise ValueError("No Person atom found in selected scene.")

    vap_obj = _build_vap_from_person(person, uid, include_clothing=include_clothing)
    vap_rel, thumb_rel = _save_vap_and_thumb(clean_name, vap_obj, thumb_bytes, thumb_ext, overwrite=overwrite)
    return {
        "ok": True,
        "mode": "offline",
        "preset_name": clean_name,
        "vap_rel_path": vap_rel,
        "thumb_rel_path": thumb_rel,
        "storables_count": len(vap_obj["storables"]),
    }


def extract_scene_preset_cua_offline(
    uid: str,
    scene_path: str,
    person_id: str,
    preset_name: str,
    include_clothing: bool = True,
    trigger_mode: str = "auto",
    trigger_morph_name: str = "",
    overwrite: bool = False,
) -> dict[str, Any]:
    clean_name = _sanitize_preset_name(preset_name)
    app_dir = os.path.join(VAM_ROOT, "Custom", "Atom", "Person", "Appearance")
    vap_fp = os.path.join(app_dir, f"Preset_{clean_name}.vap")
    if os.path.isfile(vap_fp) and not overwrite:
        raise FileExistsError(f"Preset already exists: Preset_{clean_name}.vap")

    scene_data, thumb_bytes, thumb_ext = _load_scene_from_var(uid, scene_path)
    atoms = scene_data.get("atoms") or []
    person = next((a for a in atoms if isinstance(a, dict) and a.get("type") == "Person" and a.get("id") == person_id), None)
    if not person:
        person = next((a for a in atoms if isinstance(a, dict) and a.get("type") == "Person"), None)
    if not person:
        raise ValueError("No Person atom found in selected scene.")

    geom = next((s for s in (person.get("storables") or []) if isinstance(s, dict) and s.get("id") == "geometry"), {})
    gender = _detect_person_gender(geom if isinstance(geom, dict) else {})
    cua_items = _build_cuam_items_offline(scene_data, person, uid)

    trigger_morph_entry: dict[str, str] | None = None
    morph_rel_path: str | None = None
    final_trigger_name = ""

    if trigger_mode == "existing" and str(trigger_morph_name or "").strip():
        final_trigger_name = str(trigger_morph_name).strip()
    else:
        morph_id = "VAMA_CUA_" + re.sub(r"[^A-Za-z0-9_]+", "_", clean_name).strip("_")
        if not morph_id or morph_id == "VAMA_CUA_":
            morph_id = f"VAMA_CUA_{int(time.time())}"
        morph_rel_path, final_trigger_name = _create_vama_trigger_morph(morph_id, gender)
        trigger_morph_entry = {"uid": morph_rel_path, "name": final_trigger_name}

    vap_obj = _build_vap_from_person(
        person,
        uid,
        include_clothing=include_clothing,
        trigger_morph_entry=trigger_morph_entry,
    )
    vap_rel, thumb_rel = _save_vap_and_thumb(clean_name, vap_obj, thumb_bytes, thumb_ext, overwrite=overwrite)
    cuam_paths = _write_cuam_preset_and_trigger(
        clean_name,
        cua_items,
        uid,
        final_trigger_name,
        thumb_bytes=thumb_bytes,
        thumb_ext=thumb_ext,
    )
    invalidate_profiles_cache()
    return {
        "ok": True,
        "mode": "cua_offline",
        "preset_name": clean_name,
        "vap_rel_path": vap_rel,
        "thumb_rel_path": thumb_rel,
        "storables_count": len(vap_obj["storables"]),
        "cua_count": len(cua_items),
        "cuam_preset_rel_path": cuam_paths["cuam_preset_rel_path"],
        "cuam_trigger_rel_path": cuam_paths["cuam_trigger_rel_path"],
        "trigger_morph_name": final_trigger_name,
        "trigger_morph_rel_path": morph_rel_path,
        "offloaded_count": 0,
    }


def _unmount_specific_uids(uids: list[str]) -> int:
    if not uids:
        return 0
    unmounted = 0
    conn = get_conn()
    try:
        for u in uids:
            row = conn.execute(
                "SELECT uid, rel_path, location, is_mounted FROM packages WHERE uid = ?",
                (u,),
            ).fetchone()
            if not row or row["location"] != "vault" or not row["is_mounted"]:
                continue
            src = os.path.join(VAULT_DIR, row["rel_path"])
            dst = os.path.join(MOUNTED_DIR, os.path.basename(row["rel_path"]))
            if os.path.isfile(src) and os.path.isfile(dst):
                try:
                    st = os.stat(dst)
                    if st.st_nlink >= 2 and os.path.samefile(src, dst):
                        os.unlink(dst)
                        conn.execute("UPDATE packages SET is_mounted = 0 WHERE uid = ?", (u,))
                        unmounted += 1
                except Exception:
                    pass
        conn.commit()
    finally:
        conn.close()
    return unmounted


def start_extract_scene_preset_with_cua(
    uid: str,
    scene_path: str,
    person_id: str,
    preset_name: str,
    include_clothing: bool = True,
    trigger_mode: str = "auto",
    trigger_morph_name: str = "",
    auto_offload_after: bool = True,
    overwrite: bool = False,
    write_cmd_fn: Any = None,
    op_lock: threading.Lock | None = None,
) -> dict[str, Any]:
    with _EXTRACT_LOCK:
        if _EXTRACT_STATE.get("running"):
            return {"ok": False, "error": "Another CUA preset extraction is already running."}

    clean_name = _sanitize_preset_name(preset_name)
    app_dir = os.path.join(VAM_ROOT, "Custom", "Atom", "Person", "Appearance")
    vap_fp = os.path.join(app_dir, f"Preset_{clean_name}.vap")
    if os.path.isfile(vap_fp) and not overwrite:
        raise FileExistsError(f"Preset already exists: Preset_{clean_name}.vap")

    if not is_vam_running():
        return {"ok": True, "vam_not_running": True}

    _set_extract_progress(
        running=True,
        phase="mounting",
        message="Mounting scene dependencies...",
        error="",
        result=None,
        uid=uid,
        preset_name=clean_name,
    )

    def _worker() -> None:
        mounted_now: list[str] = []
        try:
            scene_data, thumb_bytes, thumb_ext = _load_scene_from_var(uid, scene_path)
            atoms = scene_data.get("atoms") or []
            person = next((a for a in atoms if isinstance(a, dict) and a.get("type") == "Person" and a.get("id") == person_id), None)
            if not person:
                person = next((a for a in atoms if isinstance(a, dict) and a.get("type") == "Person"), None)
            if not person:
                raise ValueError("No Person atom found in selected scene.")

            geom = next((s for s in (person.get("storables") or []) if isinstance(s, dict) and s.get("id") == "geometry"), {})
            gender = _detect_person_gender(geom if isinstance(geom, dict) else {})

            if op_lock is not None:
                with op_lock:
                    mres = mount_package(uid)
            else:
                mres = mount_package(uid)
            mounted_now = list(mres.get("mounted_now") or [])

            os.makedirs(IPC_DIR, exist_ok=True)
            if CUA_EXTRACT_RESULT_PATH and os.path.isfile(CUA_EXTRACT_RESULT_PATH):
                try:
                    os.remove(CUA_EXTRACT_RESULT_PATH)
                except OSError:
                    pass

            req_id = f"cua_{int(time.time() * 1000)}"
            scene_ref = f"{uid}:/{scene_path.replace(chr(92), '/')}"
            _set_extract_progress(phase="loading_scene", message="Loading scene in VaM and capturing CUA bone transforms...")
            write_cmd_fn("extract_cua", uid=uid, scene=scene_ref, extra={"person_id": str(person.get("id") or ""), "req_id": req_id})

            deadline = time.time() + 50.0
            cua_payload: dict[str, Any] | None = None
            while time.time() < deadline:
                if CUA_EXTRACT_RESULT_PATH and os.path.isfile(CUA_EXTRACT_RESULT_PATH):
                    try:
                        with open(CUA_EXTRACT_RESULT_PATH, "r", encoding="utf-8-sig") as f:
                            data = json.load(f)
                        if isinstance(data, dict) and str(data.get("req_id") or "") == req_id:
                            cua_payload = data
                            break
                    except Exception:
                        pass
                if time.time() > (deadline - 38.0):
                    _set_extract_progress(phase="capturing_cua", message="Waiting for VaMVaultBridge CUA capture result...")
                time.sleep(0.35)

            if cua_payload is None:
                raise TimeoutError(
                    "Timed out waiting for VaMVaultBridge CUA capture. "
                    "Please click 'Integrate with VaM' to update VaMVaultBridge.cs and reload the plugin in VaM."
                )
            if str(cua_payload.get("ok", "false")).lower() != "true" and cua_payload.get("ok") is not True:
                raise RuntimeError(str(cua_payload.get("error") or "VaMVaultBridge CUA extraction failed."))

            cua_items = cua_payload.get("items") or []
            trigger_morph_entry: dict[str, str] | None = None
            morph_rel_path: str | None = None
            final_trigger_name = ""

            if trigger_mode == "existing" and str(trigger_morph_name or "").strip():
                final_trigger_name = str(trigger_morph_name).strip()
            else:
                morph_id = "VAMA_CUA_" + re.sub(r"[^A-Za-z0-9_]+", "_", clean_name).strip("_")
                if not morph_id or morph_id == "VAMA_CUA_":
                    morph_id = f"VAMA_CUA_{int(time.time())}"
                morph_rel_path, final_trigger_name = _create_vama_trigger_morph(morph_id, gender)
                trigger_morph_entry = {"uid": morph_rel_path, "name": final_trigger_name}

            vap_obj = _build_vap_from_person(
                person,
                uid,
                include_clothing=include_clothing,
                trigger_morph_entry=trigger_morph_entry,
            )
            vap_rel, thumb_rel = _save_vap_and_thumb(clean_name, vap_obj, thumb_bytes, thumb_ext, overwrite=overwrite)
            cuam_paths = _write_cuam_preset_and_trigger(
                clean_name,
                cua_items,
                uid,
                final_trigger_name,
                thumb_bytes=thumb_bytes,
                thumb_ext=thumb_ext,
            )
            invalidate_profiles_cache()

            offloaded_count = 0
            if auto_offload_after and mounted_now:
                if op_lock is not None:
                    with op_lock:
                        offloaded_count = _unmount_specific_uids(mounted_now)
                else:
                    offloaded_count = _unmount_specific_uids(mounted_now)

            _set_extract_progress(
                running=False,
                phase="done",
                message="Extraction complete.",
                error="",
                result={
                    "ok": True,
                    "mode": "cua",
                    "preset_name": clean_name,
                    "vap_rel_path": vap_rel,
                    "thumb_rel_path": thumb_rel,
                    "cua_count": len(cua_items),
                    "cuam_preset_rel_path": cuam_paths["cuam_preset_rel_path"],
                    "cuam_trigger_rel_path": cuam_paths["cuam_trigger_rel_path"],
                    "trigger_morph_name": final_trigger_name,
                    "trigger_morph_rel_path": morph_rel_path,
                    "offloaded_count": offloaded_count,
                },
            )
        except Exception as e:
            _set_extract_progress(running=False, phase="error", error=str(e), message=str(e))

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return {"ok": True, "async": True, "preset_name": clean_name}


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("Usage: vault_manager.py [scan|stats|refresh-tags|profiles-stats|vault-scenes|mount <uid>|unmount-all|restore-all]")
        return 1
    cmd = argv[1].lower()
    if cmd == "scan":
        print(json.dumps(scan_all(), indent=2, ensure_ascii=False))
    elif cmd == "stats":
        print(json.dumps(get_stats(), indent=2, ensure_ascii=False))
    elif cmd == "refresh-tags":
        print(json.dumps(refresh_tags(), indent=2, ensure_ascii=False))
    elif cmd == "refresh-thumbs":
        print(json.dumps(refresh_thumbs(), indent=2, ensure_ascii=False))
    elif cmd == "move-category" and len(argv) >= 4:
        print(json.dumps(move_category(argv[2], argv[3]), indent=2, ensure_ascii=False))
    elif cmd == "check-inbox":
        print(json.dumps(check_inbox(), indent=2, ensure_ascii=False))
    elif cmd == "install-inbox":
        print(json.dumps(install_inbox(), indent=2, ensure_ascii=False))
    elif cmd == "scan-deps":
        scope = argv[2].lower() if len(argv) >= 3 else "all"
        r = scan_library_dependencies(scope)
        print(json.dumps({
            "scope": r["scope"],
            "timestamp": r["timestamp"],
            "total_checked": r["total_checked"],
            "packages_with_issues": r["packages_with_issues"],
            "missing_unique_count": r["missing_unique_count"],
            "older_unique_count": r["older_unique_count"],
            "top_missing": r["missing_deps"][:10],
            "top_older": r["older_deps"][:10],
        }, indent=2, ensure_ascii=False))
    elif cmd == "profiles-stats":
        d = list_saved_profiles()
        print(json.dumps({
            "profiles_count": len(d["profiles"]),
            "total_vault_deps": d["total_vault_deps"],
            "total_vault_deps_gb": d["total_vault_deps_gb"],
            "unmounted_vault_deps": d["unmounted_vault_deps"],
            "with_thumb": sum(1 for p in d["profiles"] if p["thumb_rel"]),
            "sample_thumbs": [p["thumb_rel"] for p in d["profiles"] if p["thumb_rel"]][:5],
        }, indent=2, ensure_ascii=False))
    elif cmd == "vault-scenes":
        print(json.dumps(vault_scenes(), indent=2, ensure_ascii=False))
    elif cmd == "vault-assets":
        print(json.dumps(vault_all_assets(), indent=2, ensure_ascii=False))
    elif cmd == "mount" and len(argv) >= 3:
        print(json.dumps(mount_package(argv[2]), indent=2, ensure_ascii=False))
    elif cmd == "unmount-all":
        print(json.dumps(unmount_all(), indent=2, ensure_ascii=False))
    elif cmd == "restore-all":
        print(json.dumps(restore_all(), indent=2, ensure_ascii=False))
    else:
        print(f"Unknown command: {cmd}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
