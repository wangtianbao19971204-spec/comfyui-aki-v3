# 2026-12-26 MOSS-First 快照、备份状态 v2 与治理规则更新

## 改了什么

- `scripts/library_sql.py`：支持 `LIBRARY_SCHEMA_VERSIONS = {'1', '2'}` 与 `library_journal(seq, at, op, prompt_id, category_id, before, after)` 精确列校验，兼容 v1 4 表与 v2 5 表提示词库摘要。
- `scripts/snapshot.py`：升级 `health()` 先检查 `/system_stats` 与 `/queue`，仅在 `profiles.json['production']` 含 Workbench 时请求 `/unified-workbench/status`（否则记录 `mode: moss-standalone`）；给旧 `STATE.json` 增加可选保护；支持 `WEILIN_USER_DATA_DIR`、`capture(..., library_mode='inline'|'external')` 与可选 `governance/retired-runtime-paths.json`。
- `scripts/backup_status.py` 与 `governance/retention-policy.json`：保留 `schema == 1` 零回归并新增 `schema == 2` 双层单热备 + 异盘冷备回执验签；同步 `mutable_databases.retention` 口径至 2026-11-10 政策。
- 新增 `governance/retired-runtime-paths.json` 并在 `catalog.json` 登记 `scripts/backup_online_dbs.py`、`scripts/weekly_health_audit.py`、`scripts/cold_archive_cross_disk.ps1`。
- `scripts/backup_online_dbs.py` 与 `scripts/weekly_health_audit.py`：优先探测已迁至 `G:\ComfyUI-local\online-dbs\prompt_library\gallery_tags_cache.db` 的画廊标签缓存库，旧 Workbench 路径作为兼容回退。

## 验证与限制

- `test_library_sql.py`、`test_snapshot.py`、`test_snapshot_cache.py`、`test_snapshot_library_store.py`、`test_backup_status.py`、`test_maintain.py`、`test_technical_catalog.py` 全部通过。
- 本轮不改写 `snapshot/library/` 历史分片，也不执行生产部署或定时备份任务。
