# 2026-12-26 · MOSS-First 重构：合入 `source_update_flow` 增量工具与同步文档

- **改了什么**：从历史未合分支 `feature/codex-source-update-20261101` 精准回流 `snapshot/runtime/benchmark_reports/source_update_flow/` 16 个受审查脚本与测试，并合并 `docs/site-sync-20261031` 同步记录。
- **为什么**：收口长期游离于 `main` 之外的资料导入增量门禁与同步收据，保持单一开发主线。
- **验证与限制**：`scripts/technical_catalog.py check`、`scripts/snapshot.py verify` 与全仓 775 项单测通过；未执行真实外站联网抓取。
- **回滚依赖**：可按本次分支提交或 `F:\ComfyUI-backup\20261226-01\maintenance-pre-refactor.bundle` 回退。
