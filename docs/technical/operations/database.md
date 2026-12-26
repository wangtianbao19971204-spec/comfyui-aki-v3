# 资料库结构、导出与迁移

文档修订：2026-12-26。

> **单一权威说明**：五大运行数据群、契约 v2 结构清单、隔离命令与双层备份规范统一维护在 [docs/DATABASE.md](../../DATABASE.md)，本页仅登记技术目录对应的实现、测试与边界索引，不再重复维护第二套口径。

## 实现与数据

- 契约与工具：[contract.json](../../../database/contract.json)（`contract_version: 2`、`baseline_version: 2`，覆盖 `danbooru` / `history` / `tags` / `library` 四库 27 表 / 18 索引 / 33 触发器）、[contract.py](../../../database/tools/contract.py)、[migrations/index.json](../../../database/migrations/index.json)（`0001_baseline_20261005` + `0002_moss_first_v2_20261226`）。
- 结构与虚构样例：`database/schema/v1/`（历史不可变基线）、`database/schema/v2/`（含 16 表 `tags` 与 5 表 `library`）、`database/fixtures/v2/`（全虚构干净记录）。
- 逻辑 SQL 与备份工具：[library_sql.py](../../../scripts/library_sql.py)（支持 `schema_version` `'1'`/`'2'` 与 `library_journal`）、[backup_online_dbs.py](../../../scripts/backup_online_dbs.py)（单热备）、[backup_status.py](../../../scripts/backup_status.py)（schema v1/v2 回执验签）。
- 历史文本/SQL 检查点保留在 `snapshot/library/`；在线实时数据库外置解耦，始终以在线现场为准。

## 未来开发

结构、索引或触发器演进须在主 Git 新增迁移版本（不覆写已发布 `v1`/`v2` 基线），同步更新 `database/contract.json`、虚构 fixture 与专项测试。当前契约工具不提供自动在线升级器。

## 验证与限制

- 隔离与快照校验：`python -X utf8 -B database/tools/contract.py check --against-snapshot` 与 [test_database_contract.py](../../../tests/test_database_contract.py)。
- SQL/存储保护：[test_library_sql.py](../../../tests/test_library_sql.py)、[test_library_store_fixes.py](../../../tests/test_library_store_fixes.py)、[test_backup_status.py](../../../tests/test_backup_status.py)、[workspace_guard.py](../../../scripts/workspace_guard.py)。
- 限制：虚构 fixture 仅验证 DDL 与触发器正确性，不等同于生产数据迁移验收；在线库读取须显式关闭连接，禁止在线替换 DB/WAL/SHM。

## 更新记录

- 2026-12-26：数据库契约升级至 v2（4 库 27 表 18 索引 33 触发器，支持 `snapshot_mode: external` 与 v1 `tags` 快照兼容校验）；`library_sql.py` 补齐 `schema_version='2'` 与 `library_journal` 精确列校验；收束本页指向单一权威 [docs/DATABASE.md](../../DATABASE.md) 消除双口径漂移。
- 2026-10-05：保留三库实际数据导出和契约/fixture，明确未来迁移入口与在线数据优先边界。
