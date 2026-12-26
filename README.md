# Aki ComfyUI · MOSS-First 工作台

这是一套基于 **ComfyUI 0.42.0+ 的 MOSS-First 本地动漫图像生成、模块化排版与提示词知识库工作环境**。它以原生 Subgraph 模块化 MOSS 工作流为核心，结合独立 LoRA Manager、可选本地 27B GGUF 布局规划器、双本地只读知识站（8787 / 8788）和 SQLite 权威提示词库，统一支撑日常生图、指令编辑、后处理与跨机维护。

这个仓库保存我们维护的 ComfyUI 本体、插件、MOSS 与后处理工作流、数据库 v2 契约、历史资料检查点和维护工具，供日常开发、换机迁移和隔离验收使用。

## 能用它做什么

| 功能 | 用途与详情 |
|---|---|
| MOSS-First 模块化生图与编辑 | 基于 ComfyUI 0.42.0 原生 Subgraph 的 `MOSS_模块化生产_v1.json`（含 `rgthree` 六路模块开关与画框排版）及 `MOSS_指令编辑_v1.json`，零 UAP 外壳污染；[MOSS 架构说明](docs/technical/runtime/moss.md) |
| 本地 27B 布局规划与显存接力 | `ComfyUI-MOSS-27B-Planner` 按需拉起本地 `llama-server.exe`，生成 0–1000 布局 JSON 后自动释放显存再交回 MOSS 采样；[MOSS 架构说明](docs/technical/runtime/moss.md) |
| 独立 SQLite 提示词库与双知识站 | `library.sqlite3`（WAL + `synchronous=FULL`）与 `userdatas_zh_CN_tags.db`（16 表 / 33 触发器）解耦在仓外，配合独立只读浏览器（`8788`：`prompt_library_server.py`）与本地知识站（`8787`）零依赖检索；[数据库契约 v2](docs/DATABASE.md) |
| 独立 LoRA Manager 与模型清单 | 4 档插件白名单（`production` / `moss-minimal` / `diagnostic` / `maintenance`），与历史 Workbench 严格互斥，覆盖现存 MOSS 核心权重与 126+ MOSS LoRA；[模型与来源说明](docs/technical/runtime/models.md) |
| 后处理、网页导入与历史工具 | 丝袜纹理修复（独立工作流）、PixAI 标签反推、RMBG 抠图、OmniSR 超分及五站网页提示词桥接；[工作流说明](docs/technical/runtime/workflows.md) · [网页导入](docs/technical/runtime/browser-import.md) |

## 第一次怎么拉取

准备 **Git for Windows** 和带 `sqlite3` 的 **Python 3.10+（建议 3.11 及以上）**。仓库当前私有，先取得访问权限，首次访问时按 Git 的提示登录有权限的 GitHub 账号。

在准备保存项目的父目录打开 PowerShell，路径尽量短，例如 `C:\c`。下面会新建 `comfyui` 目录，该目录须尚不存在：

```powershell
git clone -c core.longpaths=true --branch main -- https://github.com/wangtianbao19971204-spec/comfyui-aki-v3.git .\comfyui
if ($LASTEXITCODE -ne 0) { throw '拉取失败，请检查网络与仓库权限，并保留错误输出' }
Set-Location -LiteralPath .\comfyui
```

首次拉取建议预留至少 **4 GB** 仓库空间；检出文件包含历史资料分片，模型、图片和运行依赖的空间另算。出现 `Repository not found`／404 时，先检查账号权限；不要把令牌写进下载地址。

拉取后，在仓库根目录选择本机 Python 并检查文件与契约是否完整：

```powershell
$comfyPython = (Get-Command python -CommandType Application -ErrorAction Stop).Source
& $comfyPython -X utf8 -B -c "import sys, sqlite3; assert sys.version_info >= (3, 10); print(sys.executable, sys.version.split()[0])"
if ($LASTEXITCODE -ne 0) { throw '请按开始使用指南选择有效的 Python' }
& $comfyPython -X utf8 -B scripts\maintain.py status
if ($LASTEXITCODE -ne 0) { throw '仓库状态检查失败' }
& $comfyPython -X utf8 -B scripts\snapshot.py verify
if ($LASTEXITCODE -ne 0) { throw '快照校验失败，请保留输出检查' }
& $comfyPython -X utf8 -B database\tools\contract.py check --against-snapshot
if ($LASTEXITCODE -ne 0) { throw '数据库契约 v2 校验失败' }
& $comfyPython -X utf8 -B scripts\model_sources.py check
if ($LASTEXITCODE -ne 0) { throw '模型来源清单校验失败' }
```

`verify` 返回 `pass: true` 表示清单管理的文件完整。Python 找不到、长路径、提交检查和后续更新的方法见[开始使用](docs/GETTING_STARTED.md)。

## 拉取后怎么运行

**Git 保存源码、数据库契约和历史文字检查点；完整运行实例还需要自己的环境与仓外资源。** 模型／LoRA 权重、实时在线 SQLite 库、预览原图、认证配置和 Python／CUDA 环境不随 Git 上传。

1. 按[恢复指南](docs/RESTORE.md)把源码还原到全新运行目录。`snapshot/runtime/` 是维护副本，不直接在其中启动 ComfyUI。
2. 按[模型来源清单](docs/MODEL_SOURCES.md)补齐 MOSS 核心底模（`MOSS Image Base/SFT`、`MOSS Cat Tower`）、`Qwen3.5 9B` 文本编码器、`Flux2 VAE` 与所需 LoRA／工具权重；按[外部资源说明](docs/EXTERNAL_ASSETS.md)准备预览媒体。
3. 准备独立在线数据库目录（经 `WEILIN_USER_DATA_DIR` 或默认仓外根配置，遵循“本地单份校验热备 + 异盘冷备”），可单独启动 8788 只读提示词浏览服务 `prompt_library_server.py` 与 8787 知识站；在独立端口、隔离数据下完成验收后再切换正式使用。

详细安装边界、0.42.0+ 现行限制与历史 0.33/UAP 遗留记录见[恢复指南](docs/RESTORE.md)和[已知问题](docs/KNOWN_ISSUES.md)。

## 文件放在哪里

```text
comfyui/
├─ snapshot/
│  ├─ runtime/       ComfyUI 0.42.0 本体、插件、MOSS/后处理工作流及运行工具源码
│  ├─ library/       历史提示词、Tag、SQL 检查点与随机模板（在线库已外置解耦）
│  ├─ inventory/     模型来源（绑定 MOSS_模块化生产_v1）、环境与媒体登记
│  └─ evidence/      历史验收记录
├─ database/         数据库契约 v2（schema/v1+v2、虚构 fixtures/v2、contract.py）
├─ scripts/          主仓维护、校验、热备、健康审计与异盘冷备工具
├─ tests/            维护工具与 MOSS-First 防回归隔离单元测试
├─ examples/         配置、外部资源及标注格式示例
├─ docs/             使用、恢复、维护、数据库和技术接手档案
├─ governance/       版本、保留政策与退休路径登记
├─ .githooks/        本地提交和上传检查
├─ .github/          GitHub 检查配置
├─ AGENTS.md         AI 与维护者的共同规则
└─ CHANGELOG.md      更新记录
```

具体源码位置与各目录自述见[项目地图](docs/PROJECT_MAP.md)、[快照说明](docs/SNAPSHOT.md)和[文档导航](docs/README.md)。

## 后续更新与维护

代码、插件、工作流、数据库契约与文档维护都从这个主 Git 开始：本地分支修改 → 测试与检查 → 上传分支并创建 PR → 用户允许合并 → 同步本地 `main`。具体命令见[日常维护](docs/MAINTENANCE.md)；Git 更新与运行目录部署分别处理。

接手开发或交给 AI 维护时，先读 [AGENTS.md](AGENTS.md)，再按[技术目录](docs/technical/README.md)查实现、测试、示例和对应更新记录。公开范围与第三方许可见[安全说明](docs/SECURITY.md)。
