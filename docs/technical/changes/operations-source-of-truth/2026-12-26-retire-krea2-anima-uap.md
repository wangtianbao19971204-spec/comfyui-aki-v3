# 2026-12-26 同步退休前缀、支持文件契约与目录清单

- **改了什么**：
  - 移除 `scripts/anima_control_cpu_acceptance.py` 及 `local/` 下 5 个已退休临时目录（`anima-original-control`、`anima-pr19-merge`、`krea2-pose-control`、`standalone_krea2_routing_fix`、`backups/20261005_133017_anima29_lorapatch`，共 51 文件，不入 Git）。
  - 更新 `governance/retired-runtime-paths.json`：登记 10 条已退休运行时前缀（`anima_lora_forge/`、`character_lora_forge/`、6 个已退休自定义节点及 2 个旧启动 CMD），防止未来 `snapshot.py capture` 重新摄入。
  - 更新 `governance/runtime-support.json`：从 `public_sources` 移除 6 项已退休 `anima_lora_forge/` 文件（49 → 43），同步更新 `tests/test_source_support.py` 断言，并为 `tests/test_source_support.py` 与 `tests/test_registered_sources.py` 中沿用 `anima_lora_forge/` 合成夹具的捕获单测隔离 mock `snapshot.retired_runtime_paths`。
  - 更新 `docs/technical/catalog.json`：移除 `training-data-forge`、`training-lora-forge`、`training-anima-compat`（21 → 18 项现行功能），保留 `docs/technical/archive/` 与 `governance/technical-archive.json` 原样；更新 `docs/technical/README.md`、`docs/PROJECT_MAP.md`、`docs/SNAPSHOT.md`、`docs/README.md` 与 `docs/technical/training/*.md`。
  - 重新执行 `scripts/project.py seal` 刷新 `snapshot/manifest.json`（不改 `metadata_files`、`snapshot/library/` 与 `snapshot/inventory/`）。
- **为什么**：确保主仓治理登记、支持契约、目录校验和快照清单与纯 MOSS-First 源码树完全一致。
- **验证什么**：待执行 `snapshot.py verify`、`database/tools/contract.py check --against-snapshot`、`technical_catalog.py check --staged --enforce-changes`、`model_sources.py check`、`unittest discover -s tests`、`security_guard.py --staged`。
- **未验证什么**：不执行线上部署、运行区删除或数据库改动；`governance/technical-archive.json`、`docs/technical/archive/` 与 `docs/receipts/` 均原样保留。
- **回滚依赖**：历史快照记录在 `local/source-seals/` 与 Git 历史中。
