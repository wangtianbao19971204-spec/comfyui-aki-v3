# 项目地图与源码归属

ComfyUI 相关修改的唯一开发入口是 `maintenance/comfyui/`，本机为 `G:\ComfyUI-aki-v3\maintenance\comfyui`。本体（当前 **ComfyUI 0.42.0**）、插件、MOSS 工作流、数据库契约与维护工具都从主仓对应文件开发和提交。

## 仓内结构

| 目录 | 管理内容 |
|---|---|
| [snapshot/runtime/](../snapshot/runtime/) | ComfyUI 0.42.0 本体、插件、MOSS/后处理工作流及运行／训练工具源码 |
| [snapshot/library/](../snapshot/library/) | 历史提示词、Tag、SQL 分片与随机模板检查点（实时在线库已外置解耦） |
| [snapshot/inventory/](../snapshot/inventory/)、[manifest.json](../snapshot/manifest.json) | 外部模型来源（绑定 `MOSS_模块化生产_v1.json`）、环境与媒体登记；引用不等于资源备份 |
| [database/](../database/) | 数据库契约 v2（`schema/v1` + `schema/v2`、`fixtures/v2`、`contract.py`、`migrations/index.json`） |
| [scripts/](../scripts/)、[.githooks/](../.githooks/) | 主仓维护、校验、在线单热备、每周审计、异盘冷备、发布与提交检查 |
| [tests/](../tests/)、[examples/](../examples/) | 隔离回归单元测试（含 8 套 MOSS-First 防回归测试）与公开格式／标注示例 |
| [governance/](../governance/)、[docs/](README.md) | 归属登记、版本约定、保留政策、退休路径表、技术说明与验收收据 |

## 源码与正式流程入口

下表路径相对运行根；其唯一维护副本为 `snapshot/runtime/<相对路径>`。

| 范围 | 路径或入口 |
|---|---|
| 本体与启动守卫 | `ComfyUI/`（0.42.0，[main.py](../snapshot/runtime/ComfyUI/main.py) 前 30 行保留绘世 `AKI_HUISHI_PROFILE` 守卫）；见[装配与启动](technical/runtime/core.md) |
| MOSS-First 主流程与构建器 | [MOSS_模块化生产_v1.json](../snapshot/runtime/ComfyUI/user/default/workflows/MOSS_模块化生产_v1.json)、[MOSS_指令编辑_v1.json](../snapshot/runtime/ComfyUI/user/default/workflows/MOSS_指令编辑_v1.json)、[build_moss_modular_workflow.py](../snapshot/runtime/production_tools/build_moss_modular_workflow.py)；见[MOSS 架构](technical/runtime/moss.md) |
| 本地 27B 布局规划器 | `ComfyUI/custom_nodes/ComfyUI-MOSS-27B-Planner/`（`nodes.py` + `tools/llama.cpp/`）；见[MOSS 架构](technical/runtime/moss.md) |
| 独立 LoRA Manager 与 rgthree | `ComfyUI/custom_nodes/comfyui-lora-manager/`、`ComfyUI/custom_nodes/rgthree-comfy/`（含 Subgraph `LiteGraph.ALWAYS` 补丁）；与历史 Workbench 严格互斥 |
| 独立只读提示词库服务（8788） | [prompt_library_server.py](../snapshot/runtime/production_tools/prompt_library_server.py)（`mode=ro` + `PRAGMA query_only=ON`，配合 8787 知识站） |
| 4 档启动白名单与入口 | [profiles.json](../snapshot/runtime/production_tools/profiles.json)（`production` / `moss-minimal` / `diagnostic` / `maintenance`）、[launch.py](../snapshot/runtime/production_tools/launch.py)、运行根启动 CMD |
| 丝袜纹理、网页桥接与 PixAI | [丝袜纹理修复](../snapshot/runtime/ComfyUI/user/default/workflows/生产扩展_丝袜纹理修复.json)、[网页接入](technical/runtime/browser-import.md)、[PixAI](technical/runtime/pixai.md) |
| 历史工作台（已停用 UAP 工作流） | `ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/`（仍供 `library-*` 与 DB 契约测试引用，不与独立 `comfyui-lora-manager` 同配启用）；UAP/Anima/Krea2 工作流与脚本已于 2026-12-26 清理 |
| 数据集与训练（已退休） | `character_lora_forge/`、`anima_lora_forge/` 及 6 个 Krea2/Anima 插件已于 2026-12-26 移出主仓源码；历史文字档案保留于 [docs/technical/archive/](technical/archive/README.md)，说明见[训练工具（已退休）](technical/training/README.md) |
| 独立服务与运维工具 | `qwen21_lab/`、`tools/`、`remote_llm_guard/`；主仓 `scripts/backup_online_dbs.py`、`scripts/weekly_health_audit.py`、`scripts/cold_archive_cross_disk.ps1` |

## 在线数据库与历史 Git 检查点

生产在线数据库已独立解耦于仓外（默认 `G:\ComfyUI-local\online-dbs\` 及运行区/AppData 各自归口，详见[数据库维护约定](DATABASE.md)），覆盖五大运行数据群：

1. **提示词库与 WeiLin 四库**：`library.sqlite3`（5 表含 `library_journal`，WAL + `synchronous=FULL`）、`userdatas_zh_CN_tags.db`（16 表 / 15 索引 / 33 触发器）、`userdatas_zh_CN_danbooru.db`（3 表）、`userdatas_zh_CN_history.db`（3 表），均纳入 `database/contract.json` v2 契约。
2. **Gallery 词典库**：`tags_cache.db`（FTS5 规范导出 `gallery_fts5_v1`）。
3. **ComfyUI 本体运行库**：`ComfyUI/user/comfyui.db`。
4. **网页导入收件箱**：`G:\ComfyUI-local\mutable-data\browser-import\inbox.sqlite3`。
5. **LoRA Manager 缓存库群**：7 个 SQLite 缓存库及非密统计文件 `lora_manager_stats.json`（排除 `settings.json` 与凭据）。

`snapshot/library/` 保留 2026-10-05 验收的逻辑文本/SQL 历史检查点，用于可逆验证与历史追溯；**在线库早于或晚于检查点均以实时现场为准，绝不用旧检查点覆盖在线库**。日常采用“本地单份校验热备（`scripts/backup_online_dbs.py`）+ 异盘冷备（`scripts/cold_archive_cross_disk.ps1`）”。

## 运行区与仓外私有资料

运行区 `G:\ComfyUI-aki-v3` 是部署目标。完整实例由已部署的主仓文件，以及私密配置、模型／LoRA、预览媒体、依赖环境和最新在线数据库共同组成；分支、主线与部署范围分别登记。

仓外根 `G:\ComfyUI-local` 保管私密配置、在线数据库与单热备（`db-backups-latest`）、机器清单、旧 Git 原件、回滚与冷备索引。路径引用不是备份，clone 不等于完成还原或冷启动。

边界和操作见[工作区](WORKSPACE.md)、[仓外状态](EXTERNAL_STATE.md)、[资源与示例](EXTERNAL_ASSETS.md)、[数据库契约](DATABASE.md)。历史追溯见[旧 Git](history/README.md)和[技术原件](technical/archive/README.md)；按功能查找[技术总索引](technical/README.md)，当前限制查[已知问题](KNOWN_ISSUES.md)。
