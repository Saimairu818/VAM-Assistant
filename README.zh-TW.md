# VAM Assistant

> [English](README.md) | **繁體中文** | [简体中文](README.zh-CN.md)

一款輕量、開源的 **Virt-A-Mate (VaM)** Mod 載入器與桌面管理工具，透過 **0-byte NTFS Hardlink** 讓 `AddonPackages` 維持極簡輕巧。支援按需掛載場景、角色與已儲存 Preset 及其依賴（包含遊戲運行中熱切換）、預載 Session Preset 啟動遊戲、直接掃描並下載 VaM Hub 依賴，並可於獨立桌面視窗或 VaM VR 內建瀏覽器中直接操作。

## 核心特色

- **自動分類服裝、場景與角色** — 自動將 `.var` 套件結構化分類為 **服裝、場景、角色／人物、頭髮、Morphs 與其他資產**，並支援批次重新分類與鎖定，避免日後重掃覆蓋。
- **0-Byte 掛載與卸載（Mount & Offload）系統** — 將大型 `.var` 檔案庫歸檔於同一 NTFS 磁碟機，僅將所需檔案以 0-byte 硬連結掛載至 `AddonPackages`。支援單一套件卸載（附遊戲運行中警告）、全部卸載，以及關閉 VaM 時自動卸載。
- **支援遊戲運行中熱切換場景與即時掛載依賴** — 透過 `VaMVaultBridge.cs` 橋接插件，在 VaM 運行期間即可從桌面程式或 VR 內建瀏覽器即時掛載依賴並熱切換場景。
- **掃描現有 Preset 並一鍵掛載外觀與依賴** — 自動掃描既有的已儲存人物 Preset／Look，識別所需的外觀套件與全部依賴並一鍵掛載。
- **於應用程式預載 Session Preset 並啟動遊戲** — 可選擇任意 `.bat` 啟動檔（含自訂腳本如 VirtualDesktop）與預載 `Custom\PluginPresets\*.vap` Session Preset 啟動 VaM，自動注入 `VaMVaultBridge.cs`，並提供類 VaM 視覺化插件設定與 `Keybindings.cslist` 快捷鍵編輯器。
- **依賴掃描與一鍵直接下載** — 針對單一套件、已儲存人物或全庫對接官方 VaM Hub API 掃描依賴，並一鍵將缺少或過舊的依賴直接下載至 `Install_New_Mods`（含即時進度條、取消下載與 ZIP 完整性驗證）。
- **一鍵自動更新與雙語 VR 介面** — 獨立 Windows 應用程式（`VAM-Assistant-v1.3.0.exe`），內建一鍵自動下載替換更新、系統匣整合、完整 **繁體中文／English** 雙語支援，並嚴格相容 VaM 內建舊版 VR Chromium 瀏覽器（ES2017）。
- **從場景匯出角色 Preset（支援離線 ParentLink CUA 與 CUAManager 自動觸發）** — 免開 VaM 直接從 `.var` 場景秒抽 `.vap` 外觀與 VaM 相容縮圖（`Preset_<名稱>.jpg`），自動改寫 `SELF:/` 引用、支援多人物選擇與去衫純外型模式；自動以正向運動學計算 `ParentLink` CUA 偏移、寫入零衝突 `options_VAMA_<名稱>.json` 與 0-Delta 觸發 Morph（保留 `VaMVaultBridge.cs` 即時擷取備用），並將 CUA 依賴連動至已儲存人物。
- **全站安全刪除至 Windows 資源回收筒** — 支援刪除單一 `.var` 套件、批次多選或依作者刪除、刪除已儲存人物（可選連同清理關聯 CUA 預設／觸發／空 Morph）與待安裝 Inbox 檔案；一律送入 Windows 資源回收筒（`SHFileOperationW`），並附帶 NTFS 硬連結安全解除與反向依賴警告。

## 開發中功能（WIP）

- **(WIP) 類 Illusion 角色卡製作（支援匯入與匯出角色 Preset）** — 製作可分享的類 Illusion 角色卡（內嵌 Preset 資料的圖片），讓匯入與匯出角色 Preset 更直覺方便。

<details>
<summary><strong>更多進階功能與細節</strong></summary>

- **可摺疊左側選單與主題化關閉視窗**：品牌 Logo 與版本資訊置頂、置中可摺疊狀態列（`常駐`、`已歸檔`、`已掛載`、`橋接`）、分隔線外側浮動 `<` / `>` 收合按鈕、底部 `中 | EN` 分段切換鈕、紅色結束按鈕，以及跟隨深色／淺色主題的關閉確認視窗（**關閉並停止伺服器**、**保留在系統匣**、**取消**）。
- **未開遊戲智慧跳轉**：當 VaM 尚未啟動時，於場景或角色卡片點擊 **▶ 遊玩** 會自動跳轉至獨立全頁 **🎮 啟動 VaM** 頁面。
- **新 Mod 收件匣（Inbox）**：原生多選搬移 `.var` 至 `Install_New_Mods`、自動歸類至常駐／Vault、舊版移至 Windows 資源回收桶，並支援 Unicode／CJK 套件引用解析。
- **已儲存人物、我的最愛與燈箱檢視**：一鍵 **⚡ 一鍵掛載全部人物依賴並重新掃描**、**❤️ 我的最愛**、高解析 **圖片檢視燈箱**（1:1 縮放、多場景切換、快捷鍵 `Esc`/`←`/`→`）與可折疊 **ℹ️ 依賴詳情檢查**。
- **2 步首次設定與 13 步聚光燈導覽**：原生資料夾選擇器並支援自動偵測 VaM 路徑、兩段式引導流程，以及可隨時重播的互動教學。
- **維護工具與雙分頁設定**：舊版重複 `.var` 清理、損壞／0-byte 掃描、類別常駐／歸檔管理、可自由搬移 Vault／收件匣資料夾、深色／淺色／跟隨系統主題、4 段介面縮放與 4 種檢視模式（清單／小／中／大）。
- **自動本機連接埠備援**：預設埠 `8765` 被佔用時自動切換可用連接埠（`8765` → `8766–8785` → `18765–18785` → 作業系統隨機埠），並自動同步更新 VaM 的 `browse_sites.json` 書籤。

</details>

## 安全性與隱私保證

- **NTFS Hardlink 安全防護**：解除掛載前必先驗證 `st_nlink >= 2` 且 `os.path.samefile` 確認指向 Vault 正本，絕不誤刪原始檔案。
- **僅送入資源回收桶**：被取代的舊版、重複與損壞 `.var` 檔案一律移至 Windows 資源回收桶（`SHFileOperationW`），絕不永久刪除。
- **純本機運作與零遙測**：伺服器僅監聽 `127.0.0.1` 且不含任何遙測；僅有的對外連線為官方 VaM Hub API（依賴掃描與下載）及 GitHub Releases API（檢查更新與已驗證的 `.exe` 自動更新）。

## 快速上手（一般使用者）

1. 前往 GitHub **Releases** 頁面下載 **`VAM-Assistant-v1.3.0.exe`** 並執行（放置於 VaM 資料夾內可自動偵測路徑）。
2. 選擇您的 VaM 資料夾（包含 `VaM.exe`），點擊 **💾 儲存並驗證**。
3. 依序完成 2 步首次設定：
   - **步驟 1**：點擊 **🔌 整合插件與書籤** 安裝 Session 插件與 VR 瀏覽器書籤。
   - **步驟 2**：確認 Vault／收件匣路徑與自動卸載選項，接著選擇 **📦 全部歸檔** 或 **🎬 僅歸檔場景**。
4. **在 VaM 啟用 `VaMVaultBridge.cs`（擇一方式）**：
   - **方式 A（推薦）**：點擊 VAM Assistant 右上角 **🎮 啟動 VaM**，選擇 `.bat` 啟動檔並勾選 **啟動時自動載入 VaMVaultBridge.cs** 後啟動遊戲。
   - **方式 B（手動）**：進入 VaM → **Main Menu → Session Plugins → Add Plugin → Select File → `Custom/Scripts/VaMVaultBridge/VaMVaultBridge.cs` → Save As Default**（並確認 **User Preferences → Security → Enable Plugins** 已開啟）。
5. 選用（VR）：開啟 VaM 內建 **Web Browser** 並點擊 **VAM Assistant** 書籤（連接埠會自動同步）。

## 於 VaM 目錄建立的資料夾結構

- `AddonPackages\` — 常駐核心套件與目前掛載的 NTFS Hardlink。
- `AddonPackages_Vault\` — 歸檔的 `.var` 檔案庫（可於設定中自訂，須與 VaM 同磁碟機）。
- `Install_New_Mods\` — 新下載 `.var` Mod 的安裝收件匣（可於設定中自訂）。
- `VaMVaultManager\` — 本機執行資料（`vault.db`、快取、依賴掃描報告、Preset 與 Keybindings 備份）。
- `config.local.json` — 本機個人設定檔（與開源預設範本 `config.json` 分離）。

## 系統需求

- **Windows 10 / 11**
- **NTFS 磁碟機**（Vault 資料夾必須與 `VaM.exe` 位於同一 NTFS 磁碟機以支援硬連結）
- **Python 3.10+** *（僅在從原始碼執行或自行編譯時需要）*

## 從原始碼執行

**零相依性網頁伺服器模式**（於瀏覽器開啟）：

```powershell
python src\server.py
```

**桌面應用程式模式**（無邊框視窗 + 系統匣圖示）：

```powershell
python -m pip install -r requirements-build.txt
python src\desktop_app.py
```

## 建置與測試

**編譯獨立 `.exe` 執行檔**（輸出 `dist\VAM-Assistant-v1.3.0.exe`，可用 `-Version` 指定版本）：

```powershell
python -m pip install -r requirements-build.txt
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

**打包原始碼發佈壓縮檔**：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1
```

**執行煙霧測試**（35 項自動化檢查：ES2017 相容性、372/372 中英 I18N 同步、連接埠備援、版本比較、VaM Hub 下載防護、真實 PowerShell 自動更新替換與自刪測試、`unmount_package` 硬連結安全防護、`POST /api/play` 跳頁測試、圖示與 API 端點）：

```powershell
python tests\test_smoke.py
```

## 專案結構

- `src/vault_manager.py` — NTFS Hardlink Vault 引擎、SQLite WAL 索引器、收件匣安裝器、依賴掃描與下載引擎、自動更新器、啟動器／Preset／Keybindings 編輯器、結構化分類器與維護工具。
- `src/server.py` — 零相依性 `ThreadingHTTPServer`、自動連接埠備援、`VaM.exe` 關閉監測、主題化關閉確認視窗與原生資料夾／檔案選擇器。
- `src/desktop_app.py` — 獨立桌面啟動器（單一執行個體檢查、Edge/Chrome `--app=` 視窗、`pystray` 系統匣圖示）。
- `src/web/index.html` — 單一檔案、ES2017 相容的雙語網頁介面。
- `plugin/VaMVaultBridge.cs` — 符合沙盒安全的 VaM `MVRScript` Session 插件。
- `scripts/` — `Start_VAM_Assistant.bat`、`deploy_plugin.ps1`、`build_exe.ps1`、`build_release.ps1`。
- `tests/test_smoke.py` — 自動化相容性、安全防護、自動更新器與 API 端點煙霧測試。
- `config.json` — 可分享的預設設定範本。
- `GEMINI.md` & `.agents/` — 提供給使用 Google Antigravity 或類似 AI 開發工具的專案開發規則與手冊。

## 授權條款

由 **Saimairu** 使用 **Google Antigravity** 開發 · [MIT](LICENSE)
