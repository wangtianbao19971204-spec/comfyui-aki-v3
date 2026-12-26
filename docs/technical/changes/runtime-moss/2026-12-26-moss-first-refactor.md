# 2026-12-26 MOSS-First 架构重构、数据库契约 v2 与全量防回归加固

## 改了什么

1. **MOSS-First 运行装配与核心插件加固**：
   - `production_tools/profiles.json` 收敛为 4 档（`production` / `moss-minimal` / `diagnostic` / `maintenance`），移除已退休的 `comfyui-easy-use`，生产切至独立 `comfyui-lora-manager` 并与历史 Workbench 严格互斥。
   - `ComfyUI-MOSS-27B-Planner/nodes.py` 修复 `sanitize_layout_payload` 跳过非法项后 `character_boxes` 错位、修复 `_resolve_mmproj` 不再静默错挂不匹配的 `mmproj`、加固 `llama-server.exe` 生命周期与日志清理。
   - `rgthree-comfy` 的 `web/comfyui/utils.js` 与 `src_web/comfyui/utils.ts` 同步保留 Subgraph `mode === LiteGraph.ALWAYS` 递归保护；独立 `comfyui-lora-manager/web/comfyui/autocomplete.js` 清理 `/prompt_selector/` 与 `/library` 死端点。
   - 新增独立严格只读提示词库浏览器 `production_tools/prompt_library_server.py`（8788，`mode=ro` + `PRAGMA query_only = ON`，零 `prompt_selector`/`dao`/`comfy`/`torch` 依赖）。
2. **数据库契约 v2、单热备与异盘冷备治理**：
   - `scripts/library_sql.py` 扩展支持 `LIBRARY_SCHEMA_VERSIONS = {'1', '2'}` 与 `library_journal(seq, at, op, prompt_id, category_id, before, after)`，同时兼容 v1 4 表与 v2 5 表校验。
   - `database/` 升级至 v2 契约（`database/schema/v2/` 4 库 27 表 18 索引 33 触发器 + 全虚构 `database/fixtures/v2/` + `database/migrations/index.json` `0002_moss_first_v2_20261226`），`database/tools/contract.py` 支持 v1/v2、`.sqlite3` 命名与 `snapshot_mode: "external"`（同时核验 2026-10-05 历史 11 表 `tags` v1 快照）。
   - `library_store.py` 改为 `BACKUP_RETAIN = 1`、跳过 `writes_since_backup == 0` 的空转备份、`close()` 归零 WAL；新增 `scripts/backup_online_dbs.py`、`scripts/weekly_health_audit.py`、`scripts/cold_archive_cross_disk.ps1`；升级 `scripts/backup_status.py` 支持 schema v2 双层热备+异盘冷备回执验签并更新 `governance/retention-policy.json`。
3. **快照、模型目录与文档治理**：
   - `scripts/snapshot.py` 升级为 `/system_stats` + `/queue` 先行健康检查（无 Workbench 时标注 `mode: moss-standalone`）、为旧 `STATE.json` 补可选保护、支持 `WEILIN_USER_DATA_DIR`、`library_mode='inline'|'external'` 与 `governance/retired-runtime-paths.json`。
   - `scripts/model_sources.py` 主工作流绑定切换至 `MOSS_模块化生产_v1.json`；`snapshot/inventory/model_sources.json` 补齐 6 个实测完整 SHA-256 的现存 MOSS 非 LoRA 核心权重，将 123 个已清空 Krea2/旧权重翻为 `observed_present=false`，并重渲染 `docs/MODEL_SOURCES.md`。
   - 新增 `docs/technical/runtime/moss.md` 与 `catalog.json` `runtime-moss` 功能登记，同步更新 `README.md`、`CHANGELOG.md`、`AGENTS.md`、`governance/RUNTIME_AGENTS.md`、`docs/PROJECT_MAP.md`、`docs/KNOWN_ISSUES.md`、`docs/DATABASE.md` 及相关技术页，修复 `core.md`/`models.md` 既有错字。
4. **8 套防回归单元测试**：新增 `test_moss_27b_planner.py`、`test_library_store_fixes.py`、`test_rgthree_subgraph_patch.py`、`test_huishi_main_guard.py`、`test_paths_and_skills.py`、`test_lora_manager_endpoints.py`、`test_launch_and_profiles.py`、`test_prompt_library_server.py`。

## 为什么

运行主线已从 0.33 + UAP 演进至 ComfyUI 0.42.0 + MOSS-First 原生 Subgraph 与外置只读知识库；此前契约、文档、模型清单、备份校验与单测仍停留在旧 UAP / 三库 v1 口径，且存在备份留存膨胀、规划器边界错位与历史死端点隐患。本轮一次收口为统一可验证的 MOSS-First 维护基线。

## 验证

- `database/tools/contract.py check --against-snapshot`：v2 4 库（`danbooru`/`history` 快照一致，`tags` v2 16 表 + 历史 v1 11 表兼容一致，`library` v2 5 表一致）全部 PASS。
- `scripts/model_sources.py render` 与 `check`：583 资产（198 现存 / 385 缺失 / 8 主工作流关联 / 0 缺失引用）PASS。
- `scripts/technical_catalog.py check`：21 项功能目录、实现、测试、示例与相对链接全部 PASS。
- 隔离单元测试：原有与新增 8 套回归单测（`test_database_contract.py`、`test_backup_status.py`、`test_library_sql.py`、`test_snapshot*.py`、`test_model_sources.py`、`test_maintain.py` 及 8 套新单测）全部通过。

## 未验证 / 限制

- 本次重构在独立维护分支完成，**未自动部署运行区、未重启 8188/8788 服务、未执行端到端 RTX GPU 出图或 27B 实机显存压测**。
- `snapshot/library/` 历史分片本阶段保留不动，待后续单独评审再决定是否归档瘦身。

## 回滚依赖

- 代码层面可按独立 Git 分支完整回退；主仓未修改任何在线数据库、模型权重或运行区生产文件。
