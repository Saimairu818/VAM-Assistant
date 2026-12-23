# VAM Assistant

> [English](README.md) | **繁體中文**

一款輕量、開源的 **Virt-A-Mate (VaM)** 桌面與網頁管理工具，透過 **0-byte NTFS Hardlink** 讓 `AddonPackages` 維持極簡輕巧。按需掛載場景、角色與已儲存人物及其完整依賴，支援透過官方 VaM Hub API 掃描與一鍵下載缺少的依賴，並可於獨立桌面視窗或 VaM VR 內建瀏覽器中直接操作。

## 主要功能

### 桌面應用程式與 VR 瀏覽器整合
- **獨立 Windows 應用程式（`VAM-Assistant-v1.2.0.exe`）**：以無邊框 Edge/Chrome `--app=` 視窗開啟，內建單一執行個體保護與 Windows 系統匣選單（**Open VAM Assistant**、**Open Install_New_Mods Folder**、**Offload All Mounted**、**Quit VAM Assistant**）。
- **啟動 VaM 與 Session Plugin Preset 編輯器**：動態掃描遊戲目錄 `.bat` 啟動檔（包含自訂腳本如 VirtualDesktop）與 `Custom\PluginPresets\*.vap`，透過 VAMA 啟動遊戲時自動注入 `VaMVaultBridge.cs`，並可透過靜態 `.cs`/`.cslist` 解析以類 VaM 控制項（開關、滑桿、HSV 調色盤、下拉選單）編輯插件設定。
- **自動檢查更新與更新日誌**：每次開啟時自動檢查 GitHub Releases 是否有新版本（亦可於 **⚙️ 設定 → ⚙️ 功能設定** 手動檢查），更新後首次開啟會自動彈出更新日誌。
- **自動本機連接埠備援**：若預設連接埠 `8765` 被佔用，會自動切換至可用連接埠（`8765` → `8766–8785` → `18765–18785` → 作業系統隨機埠），並自動同步更新 VaM 瀏覽器書籤。
- **VR 遊戲內支援**：內含符合 VaM 沙盒安全的 `VaMVaultBridge.cs` Session 插件與自動同步的 `browse_sites.json` 書籤。網頁介面嚴格相容 ES2017，可流暢運作於 VaM 內建的舊版 Chromium 瀏覽器。

### 2 步首次設定與 12 步互動教學導覽
- **引導式首次設定**：內建原生資料夾選擇器；若將程式放置於 VaM 遊戲目錄內（例如 `D:\Games\VAM`），將自動偵測路徑。
- **兩段式 Onboarding 引導**：第 1 步先整合 VaM 插件與瀏覽器書籤，完成後解鎖第 2 步（自訂 Vault／收件匣路徑、關閉 VaM 時自動卸載，以及選擇 **📦 全部歸檔** 或 **🎬 僅歸檔場景**）。
- **12 步聚光燈互動導覽**：逐一高亮每個按鈕並說明用途，隨時可透過 **❓ 教學** 或 **⚙️ 設定 → 🎨 介面設定** 重新觀看。

### NTFS Hardlink Vault 與可搬移資料夾
- **按需掛載**：將大型 `.var` 套件歸檔至 Vault，僅在遊玩時以 0-byte 硬連結掛載至 `AddonPackages`，不額外佔用磁碟空間。
- **自由搬移資料夾**：隨時可於 **⚙️ 設定 → ⚙️ 功能設定** 搬移 Vault（須與 `VaM.exe` 位於同一 NTFS 磁碟機）或 `Install_New_Mods` 收件匣。
- **自動卸載與快速重新整理**：支援偵測 `VaM.exe` 關閉後自動卸載，並提供標題列 **⟳ 重新整理** 按鈕快速執行增量掃描。

### 智慧分類、批次修改與已儲存人物
- **結構化分類器 + SQLite WAL 索引**：以作者無關的結構分析快速分類為場景、角色、服裝、頭髮與其他資產。
- **批次重新分類**：點擊 **☑️ 批次分類** 即可依「多選項目」或「依作者」修改分類，修改後將自動鎖定（`category_locked`），避免日後重新掃描覆蓋。
- **已儲存人物與我的最愛**：透過 **⭐ 已儲存人物** 分頁一鍵掛載所有人物依賴（**⚡ 一鍵掛載全部人物依賴並重新掃描**），並支援 **❤️ 我的最愛** 快速存取。
- **圖片檢視燈箱**：點擊任意縮圖或人物肖像即可放大檢視（支援 1:1 縮放切換、多場景圖庫切換與鍵盤快捷鍵 `Esc`、`←`、`→`）。
- **依賴詳情檢查**：點擊任意套件或已儲存人物的 **ℹ️** 按鈕，即可檢視完整依賴樹、可折疊清單與 VaM Hub 連結。

### 新 Mod 收件匣與全庫依賴掃描
- **原生多選搬移至收件匣**：點擊 **📦 選擇 .var 並搬移** 即可選取下載好的 `.var` 檔案直接移入 `Install_New_Mods`，免去手動拖放。
- **自動分類與回收**：自動將新安裝套件歸入常駐／Vault，將舊版本移至 Windows 資源回收桶，並支援 Unicode／CJK 中文套件引用解析。
- **一鍵從 VaM Hub 下載至 Inbox**：可直接下載單一缺少／過舊的 VaM Hub 依賴，或點擊 **⬇️ 一鍵下載全部 Hub 依賴至 Inbox** 背景批次下載至 `Install_New_Mods`，具備即時進度條、取消下載、首次 18+ 使用條款確認與原子 `.var` ZIP 完整性驗證。
- **全庫依賴掃描**：開啟 **🔍 全庫依賴** 批次查詢官方 VaM Hub `findPackages` API，提供直接下載、VaM Hub 頁面與 Google 搜尋連結。

### 獨立維護面板與雙分頁設定
- **維護與類別管理面板**：獨立的 **🧰 維護／管理** 介面，整合舊版 `.var` 清理工具、損壞／0-byte 檔案掃描器與類別常駐／歸檔管理。
- **雙分頁設定**：分為 **⚙️ 功能設定**（VaM 路徑、整合插件、搬移資料夾、自動卸載）與 **🎨 介面設定**（深色／淺色／跟隨系統主題、4 段介面縮放、4 種檢視模式：清單／小／中／大，以及重新觀看導覽）。
- **完整雙語介面**：提供 100% 同步的 **繁體中文／English** 雙語介面，切換語言時即時重新渲染卡片與面板內容。

## 安全性與隱私保證

- **NTFS Hardlink 安全防護**：解除掛載前必先驗證 `st_nlink >= 2` 且 `os.path.samefile` 確認指向 Vault 正本，絕不誤刪原始檔案。
- **僅送入資源回收桶**：被取代的舊版、重複與損壞 `.var` 檔案一律移至 Windows 資源回收桶（`SHFileOperationW`），絕不永久刪除。
- **純本機運作與零遙測**：伺服器僅監聽 `127.0.0.1` 且不含任何遙測；唯一的對外連線為執行依賴掃描／下載時對官方 VaM Hub API 的請求。

## 快速上手（一般使用者）

1. 前往 GitHub **Releases** 頁面下載 **`VAM-Assistant-v1.2.0.exe`** 並執行（放置於 VaM 資料夾內可自動偵測路徑）。
2. 選擇您的 VaM 資料夾（包含 `VaM.exe`），點擊 **💾 儲存並驗證**。
3. 依序完成 2 步首次設定：
   - **步驟 1**：點擊 **🔌 整合插件與書籤** 安裝 Session 插件與 VR 瀏覽器書籤。
   - **步驟 2**：確認 Vault／收件匣路徑與自動卸載選項，接著選擇 **📦 全部歸檔** 或 **🎬 僅歸檔場景**。
4. **在 VaM 啟用 `VaMVaultBridge.cs`（擇一方式）**：
   - **方式 A（推薦）**：點擊 VAM Assistant 頂部 **🎮 啟動 VaM**，選擇 `.bat` 啟動檔並勾選 **啟動時自動載入 VaMVaultBridge.cs** 後啟動遊戲。
   - **方式 B（手動）**：進入 VaM → **Main Menu → Session Plugins → Add Plugin → Select File → `Custom/Scripts/VaMVaultBridge/VaMVaultBridge.cs` → Save As Default**（並確認 **User Preferences → Security → Enable Plugins** 已開啟）。
5. 選用（VR）：開啟 VaM 內建 **Web Browser** 並點擊 **VAM Assistant** 書籤（連接埠會自動同步）。

## 於 VaM 目錄建立的資料夾結構

- `AddonPackages\` — 常駐核心套件與目前掛載的 NTFS Hardlink。
- `AddonPackages_Vault\` — 歸檔的 `.var` 檔案庫（可於設定中自訂，須與 VaM 同磁碟機）。
- `Install_New_Mods\` — 新下載 `.var` Mod 的安裝收件匣（可於設定中自訂）。
- `VaMVaultManager\` — 本機執行資料（`vault.db`、快取、依賴掃描報告）。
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

**編譯獨立 `.exe` 執行檔**（輸出 `dist\VAM-Assistant-v1.2.0.exe`，可用 `-Version` 指定版本）：

```powershell
python -m pip install -r requirements-build.txt
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

**打包原始碼發佈壓縮檔**：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1
```

**執行煙霧測試**（30 項自動化檢查：ES2017 相容性、中英 I18N 同步、連接埠備援、版本比較、檢查更新 API、VaM Hub 下載 URL／檔名／條款防護、圖示與 API 端點）：

```powershell
python tests\test_smoke.py
```

## 專案結構

- `src/vault_manager.py` — NTFS Hardlink Vault 引擎、SQLite WAL 索引器、收件匣安裝器、依賴掃描與下載引擎、結構化分類器與維護工具。
- `src/server.py` — 零相依性 `ThreadingHTTPServer`、自動連接埠備援、`VaM.exe` 關閉監測與原生資料夾／檔案選擇器。
- `src/desktop_app.py` — 獨立桌面啟動器（單一執行個體檢查、Edge/Chrome `--app=` 視窗、`pystray` 系統匣圖示）。
- `src/web/index.html` — 單一檔案、ES2017 相容的雙語網頁介面。
- `plugin/VaMVaultBridge.cs` — 符合沙盒安全的 VaM `MVRScript` Session 插件。
- `scripts/` — `Start_VAM_Assistant.bat`、`deploy_plugin.ps1`、`build_exe.ps1`、`build_release.ps1`。
- `tests/test_smoke.py` — 自動化相容性與 API 端點煙霧測試。
- `config.json` — 可分享的預設設定範本。
- `GEMINI.md` & `.agents/` — 提供給使用 Google Antigravity 或類似 AI 開發工具的專案開發規則與手冊。

## 授權條款

由 **Saimairu** 使用 **Google Antigravity** 開發 · [MIT](LICENSE)
