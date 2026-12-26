# VAM Assistant

> [English](README.md) | [繁體中文](README.zh-TW.md) | **简体中文**

一款轻量、开源的 **Virt-A-Mate (VaM)** Mod 加载器与桌面管理工具，通过 **0-byte NTFS 硬链接** 让 `AddonPackages` 保持极简轻巧。支持按需挂载场景、角色与已保存预设及其依赖（含游戏运行中热切换）、预载 Session Preset 启动游戏、直接扫描并下载 VaM Hub 依赖，并可在独立桌面窗口或 VaM VR 内置浏览器中直接操作。

## 核心特色

- **自动分类服装、场景与角色** — 自动将 `.var` 资源包结构化分类为 **服装、场景、角色／人物、头发、Morphs 与其他资产**，并支持批量重新分类与锁定，避免日后重新扫描时覆盖。
- **0-Byte 挂载与卸载（Mount & Offload）系统** — 将大型 `.var` 资源库归档于同一 NTFS 驱动器，仅将所需文件以 0-byte 硬链接挂载至 `AddonPackages`。支持单个资源包卸载（附游戏运行中警告）、全部卸载，以及关闭 VaM 时自动卸载。
- **支持游戏运行中热切换场景与即时挂载依赖** — 通过 `VaMVaultBridge.cs` 桥接插件，在 VaM 运行期间即可从桌面程序或 VR 内置浏览器即时挂载依赖并热切换场景。
- **扫描现有 Preset 并一键挂载外观与依赖** — 自动扫描既有的已保存人物预设／Look，识别所需的外观资源包与全部依赖并一键挂载。
- **在应用中预载 Session Preset 并启动游戏** — 可选择任意 `.bat` 启动脚本（含自定义脚本如 VirtualDesktop）与预载 `Custom\PluginPresets\*.vap` Session Preset 启动 VaM，自动注入 `VaMVaultBridge.cs`，并提供类 VaM 可视化插件设置与 `Keybindings.cslist` 快捷键编辑器。
- **依赖扫描与一键直接下载** — 针对单个资源包、已保存人物或全库对接官方 VaM Hub API 扫描依赖，并一键将缺失或过旧的依赖直接下载至 `Install_New_Mods`（含实时进度条、取消下载与 ZIP 完整性校验）。
- **一键自动更新与三语 VR 界面** — 独立 Windows 应用（`VAM-Assistant-v1.3.1.exe`），内置一键自动下载替换更新、系统托盘集成、完整 **简体中文／繁體中文／English** 三语支持，并严格兼容 VaM 内置旧版 VR Chromium 浏览器（ES2017）。
- **从场景导出角色 Preset（支持离线 ParentLink CUA 与 CUAManager 自动触发）** — 免开 VaM 直接从 `.var` 场景秒抽 `.vap` 外观与 VaM 兼容缩略图（`Preset_<名称>.jpg`），自动改写 `SELF:/` 引用、支持多人物选择与去衣纯外型模式；自动通过正向运动学计算 `ParentLink` CUA 偏移、写入零冲突 `options_VAMA_<名称>.json` 与 0-Delta 触发 Morph（保留 `VaMVaultBridge.cs` 实时捕获备用），并将 CUA 依赖联动至已保存人物。
- **全站安全删除至 Windows 回收站** — 支持删除单个 `.var` 资源包、批量多选或按作者删除、删除已保存人物（可选连同清理关联 CUA 预设／触发／空 Morph）与待安装 Inbox 文件；一律移入 Windows 回收站（`SHFileOperationW`），并附带 NTFS 硬链接安全解除与反向依赖警告。

## 开发中功能（WIP）

- **(WIP) 类 Illusion 角色卡制作（支持导入与导出角色 Preset）** — 制作可分享的类 Illusion 角色卡（内嵌 Preset 数据的图片），让导入与导出角色 Preset 更直观方便。

<details>
<summary><strong>更多进阶功能与细节</strong></summary>

- **可折叠左侧菜单与主题化关闭窗口**：品牌 Logo 与版本信息置顶、居中可折叠状态栏（`常驻`、`已归档`、`已挂载`、`桥接`）、分隔线外侧浮动 `<` / `>` 收起按钮、底部 `繁 | 简 | EN` 分段切换按钮、红色退出按钮，以及跟随深色／浅色主题的关闭确认窗口（**关闭并停止服务器**、**保留在系统托盘**、**取消**）。
- **未开游戏智能跳转**：当 VaM 尚未启动时，在场景或角色卡片点击 **▶ 游玩** 会自动跳转至独立全页 **🎮 启动 VaM** 页面。
- **新 Mod 收件箱（Inbox）**：原生多选移动 `.var` 至 `Install_New_Mods`、自动归类至常驻／Vault、旧版移至 Windows 回收站，并支持 Unicode／CJK 资源包引用解析。
- **已保存人物、收藏夹与灯箱查看**：一键 **⚡ 一键挂载全部人物依赖并重新扫描**、**❤️ 我的收藏**、高分辨率 **图片查看灯箱**（1:1 缩放、多场景切换、快捷键 `Esc`/`←`/`→`）与可折叠 **ℹ️ 依赖详情检查**。
- **2 步首次设置与 13 步聚光灯导览**：原生文件夹选择器并支持自动检测 VaM 路径、两段式引导流程，以及可随时重播的互动教学。
- **维护工具与双标签设置**：旧版重复 `.var` 清理、损坏／0-byte 扫描、类别常驻／归档管理、可自由移动 Vault／收件箱文件夹、深色／浅色／跟随系统主题、4 档界面缩放与 4 种视图模式（列表／小／中／大）。
- **自动本地端口备用**：默认端口 `8765` 被占用时自动切换可用端口（`8765` → `8766–8785` → `18765–18785` → 系统随机端口），并自动同步更新 VaM 的 `browse_sites.json` 书签。

</details>

## 中国大陆用户网络与代理说明

- **离线核心功能完全可用**：Vault 硬链接管理、场景／角色分类与热切换、Preset 扫描、Session Preset 与 Keybindings 编辑、启动 VaM、维护清理等全部核心功能均为纯本地运行，无需任何网络即可正常使用。
- **必应搜索替代**：切换为 **简体中文** 后，缺少依赖时的搜索按钮会自动使用 **`cn.bing.com`（必应搜索）**，无需科学上网即可直接打开。
- **HTTP 代理支持（用于 VaM Hub 与 GitHub 更新）**：默认自动跟随 Windows 系统代理；如需手动指定本地代理（如 Clash / v2rayN），可在 **⚙️ 设置 → ⚙️ 功能设置** 中填写 **网络代理**（例如 `http://127.0.0.1:7890`）。同时，应用内 `127.0.0.1` 健康检查已自动绕过系统代理，不会被代理软件误劫持。

## 安全性与隐私保证

- **NTFS 硬链接安全防护**：卸载前必先校验 `st_nlink >= 2` 且 `os.path.samefile` 确认指向 Vault 正本，绝不误删原始文件。
- **仅移入回收站**：被取代的旧版、重复与损坏 `.var` 文件一律移至 Windows 回收站（`SHFileOperationW`），绝不永久删除。
- **纯本地运行与零遥测**：服务器仅监听 `127.0.0.1` 且不含任何遥测；仅有的外网请求为官方 VaM Hub API（依赖扫描与下载）及 GitHub Releases API（检查更新与已验证的 `.exe` 自动更新）。

## 快速上手（普通用户）

1. 前往 GitHub **Releases** 页面下载 **`VAM-Assistant-v1.3.1.exe`** 并运行（放置在 VaM 文件夹内可自动检测路径）。
2. 选择您的 VaM 文件夹（包含 `VaM.exe`），点击 **💾 保存并验证**。
3. 依次完成 2 步首次设置：
   - **步骤 1**：点击 **🔌 整合插件与书签** 安装 Session 插件与 VR 浏览器书签。
   - **步骤 2**：确认 Vault／收件箱路径与自动卸载选项，接着选择 **📦 全部归档** 或 **🎬 仅归档场景**。
4. **在 VaM 启用 `VaMVaultBridge.cs`（任选一种方式）**：
   - **方式 A（推荐）**：点击 VAM Assistant 右上角 **🎮 启动 VaM**，选择 `.bat` 启动文件并勾选 **启动时自动加载 VaMVaultBridge.cs** 后启动游戏。
   - **方式 B（手动）**：进入 VaM → **Main Menu → Session Plugins → Add Plugin → Select File → `Custom/Scripts/VaMVaultBridge/VaMVaultBridge.cs` → Save As Default**（并确认 **User Preferences → Security → Enable Plugins** 已开启）。
5. 可选（VR）：打开 VaM 内置 **Web Browser** 并点击 **VAM Assistant** 书签（端口会自动同步）。

## 在 VaM 目录创建的文件夹结构

- `AddonPackages\` — 常驻核心资源包与当前挂载的 NTFS 硬链接。
- `AddonPackages_Vault\` — 归档的 `.var` 资源库（可在设置中自定义，须与 VaM 位于同一 NTFS 驱动器）。
- `Install_New_Mods\` — 新下载 `.var` Mod 的安装收件箱（可在设置中自定义）。
- `VaMVaultManager\` — 本地运行数据（`vault.db`、缓存、依赖扫描报告、Preset 与 Keybindings 备份）。
- `config.local.json` — 本地个人配置文件（与开源默认模板 `config.json` 分离）。

## 系统要求

- **Windows 10 / 11**
- **NTFS 驱动器**（Vault 文件夹必须与 `VaM.exe` 位于同一 NTFS 驱动器以支持硬链接）
- **Python 3.10+** *（仅在从源代码运行或自行编译时需要）*

## 从源代码运行

**零依赖网页服务器模式**（在浏览器中打开）：

```powershell
python src\server.py
```

**桌面应用模式**（无边框窗口 + 系统托盘图标）：

```powershell
python -m pip install -r requirements-build.txt
python src\desktop_app.py
```

## 构建与测试

**编译独立 `.exe` 可执行文件**（输出 `dist\VAM-Assistant-v1.3.1.exe`，可用 `-Version` 指定版本）：

```powershell
python -m pip install -r requirements-build.txt
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

**打包源代码发布压缩包**：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1
```

**运行冒烟测试**：

```powershell
python tests\test_smoke.py
```

## 项目结构

- `src/vault_manager.py` — NTFS 硬链接 Vault 引擎、SQLite WAL 索引器、收件箱安装器、依赖扫描与下载引擎、自动更新器、启动器／Preset／Keybindings 编辑器、结构化分类器与维护工具。
- `src/server.py` — 零依赖 `ThreadingHTTPServer`、自动端口备用、`VaM.exe` 关闭监测、主题化关闭确认窗口与原生文件夹／文件选择器。
- `src/desktop_app.py` — 独立桌面启动器（单实例检查、Edge/Chrome `--app=` 窗口、`pystray` 系统托盘图标）。
- `src/web/index.html` — 单文件、ES2017 兼容的三语网页界面。
- `plugin/VaMVaultBridge.cs` — 符合沙盒安全的 VaM `MVRScript` Session 插件。
- `scripts/` — `Start_VAM_Assistant.bat`、`deploy_plugin.ps1`、`build_exe.ps1`、`build_release.ps1`。
- `tests/test_smoke.py` — 自动化兼容性、安全防护、自动更新器、多语言与 API 端点冒烟测试。
- `config.json` — 可分享的默认配置模板。
- `GEMINI.md` & `.agents/` — 提供给使用 Google Antigravity 或类似 AI 开发工具的项目开发规则与手册。

## 开源协议

由 **Saimairu** 使用 **Google Antigravity** 开发 · [MIT](LICENSE)
