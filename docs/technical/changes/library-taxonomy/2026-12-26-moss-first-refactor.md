# 2026-12-26 · MOSS-First 重构：`library_store.py` 单备份与退出 WAL 归零修复

- **改了什么**：
  - `prompt_selector/library_store.py`：`BACKUP_RETAIN` 默认值由 `5` 对齐至 `1`（落实 2026-11-10 单备份政策）；修复 `retain=1` 跳过清理的 `if retain > 1:` off-by-one 缺陷为 `if retain >= 1:` 并解决同秒备份随机名排序误删新文件的竞态；`AutoMaintenance._tick()` 与 `_final_work()` 仅在存在实际写入（`writes_since_backup > 0` / `dirty`）时才触发备份。
  - `prompt_selector/prompt_selector.py`：`_library_store_shutdown()` 移除 `maintenance.shutdown()` 后提前 `return`，并在末尾显式调用 `_LIBRARY_STORE_STATE["instance"].close()` 触发 `PRAGMA wal_checkpoint(TRUNCATE)`。
- **为什么**：消除闲置空转每 30 分钟刷盘 796 MiB 副本（1.6 GB/h 写放大）与退出后 `library.sqlite3-wal` 长期悬挂 5.23 MiB（758 事务未落盘）的运维隐患。
- **验证与限制**：新增 `tests/test_library_store_fixes.py`（4 项单测通过）；运行区生产库已完成 Backup API 校验热备与 WAL 归零（`651` 分类 / `327,046` 条）。未在旧 Workbench 在线编辑 UI 下跑长时压力测试。
- **回滚依赖**：依赖主仓本提交前版本及 `F:\ComfyUI-backup\20261226-01\db-backups-latest\library.sqlite3`。
