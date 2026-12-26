# 数据库维护：五大运行数据群、契约 v2 与双层备份

本页是仓库关于数据库结构契约、在线存储边界与备份治理的**唯一权威说明**。技术目录 [docs/technical/operations/database.md](technical/operations/database.md) 与之保持单一归口，不另起平行口径。

用户允许本仓库保留历史真实提示词资料检查点（`snapshot/library/`）；实时在线 SQLite 权威库已独立解耦至仓外，由 `database/` 维护可读结构契约 v2 与隔离安全测试入口，绝不将在线 DB/WAL/SHM 二进制提交到 Git，也不用历史 SQL 分片反向覆盖在线库。

## 一、五大运行数据群

完整本地实例包含五类在线 SQLite 数据群，按职责与隐私级别分治管理：

| 群组 | 核心文件 | 归属与角色 | 契约 / 维护工具 |
|---|---|---|---|
| 1. 提示词权威库与 WeiLin 三库 | `library.sqlite3`、`userdatas_zh_CN_tags.db`、`userdatas_zh_CN_danbooru.db`、`userdatas_zh_CN_history.db`（及派生 `tag_search.v1.db`） | 提示词正文、分类顺序、行级日志 `library_journal`、Tag 树/收藏/主题/搜索触发器、Danbooru 译文与历史；通过 `WEILIN_USER_DATA_DIR` / `G:\ComfyUI-local\online-dbs\prompt_library` 外置解耦，由独立只读服务 `8788`（`prompt_library_server.py`）提供零依赖浏览 | `database/contract.json` **v2**、`scripts/library_sql.py`、`scripts/backup_online_dbs.py` |
| 2. Gallery 辅助词典库 | `tags_cache.db` | 热词、译文、官方别名、同步元信息与导入历史（含 FTS5 外部内容虚表 `hot_tags_fts`） | `scripts/library_sql.py`（`gallery_fts5_v1`）、`scripts/backup_online_dbs.py` |
| 3. ComfyUI 本体运行库 | `ComfyUI/user/comfyui.db` | ComfyUI 0.42.0 本体运行元数据 | `scripts/backup_online_dbs.py`、`scripts/weekly_health_audit.py` |
| 4. 网页提示词导入收件箱 | `G:\ComfyUI-local\mutable-data\browser-import\inbox.sqlite3` | 五站油猴脚本到工作台的有界待采用收件队列 | `database/browser-import/schema.sql`、`scripts/backup_online_dbs.py` |
| 5. LoRA Manager 缓存库群 | `model/comfyui.sqlite`、`model_update/comfyui.sqlite`、`recipe/comfyui.sqlite`、`downloaded_versions.sqlite`、`download_queue.sqlite`、`tag_fts.sqlite`、`recipe_fts.sqlite` + 非密统计 `lora_manager_stats.json` | 独立 `comfyui-lora-manager` 模型索引、下载记录与全文检索缓存（严格排除 `settings.json`、`backups/*.zip`、`private-config/*`） | `scripts/backup_online_dbs.py`、`scripts/weekly_health_audit.py` |

## 二、数据库契约 v2（4 库 / 27 表 / 18 索引 / 33 触发器）

`database/contract.json` 已升级至 `contract_version: 2`、`baseline_version: 2`（迁移登记 `0002_moss_first_v2_20261226`），保留 `database/schema/v1/` 不可变历史基线，并新增 `database/schema/v2/` 与全虚构 `database/fixtures/v2/`：

| 逻辑键 | 文件名 | v2 结构规模 | `snapshot_mode` | 校验策略 |
|---|---|---|---|---|
| `danbooru` | `userdatas_zh_CN_danbooru.db` | 3 表 | `snapshot` | 校验 v2 DDL、虚构 fixture 与 2026-10-05 快照 SQL DDL 一致 |
| `history` | `userdatas_zh_CN_history.db` | 3 表 | `snapshot` | 校验 v2 DDL、虚构 fixture 与 2026-10-05 快照 SQL DDL 一致 |
| `tags` | `userdatas_zh_CN_tags.db` | **16 表、15 索引、33 触发器**（新增 `collections` / `themes` / `read_meta` / `search_journal` / `search_meta` 与对应触发器） | `external` | 校验 v2 16 表 DDL + 全触发器 fixture，同时在 `--against-snapshot` 下额外核验历史 2026-10-05 11 表 `v1` 快照基线 |
| `library` | `library.sqlite3` | **5 表、3 索引**（`library_meta`、`categories`、`category_orders`、`prompts`、`library_journal`） | `external` | 校验 v2 5 表 DDL + 虚构 fixture（且满足 `scripts/library_sql.py` `schema_version='2'` 语义校验） |

`scripts/library_sql.py` 同步支持 `LIBRARY_SCHEMA_VERSIONS = frozenset({'1', '2'})` 与 `library_journal(seq, at, op, prompt_id, category_id, before, after)` 精确列校验（v1 4 表快照与 v2 5 表权威库双向兼容）。

## 三、不触碰生产的隔离检查

在仓库根使用 Python 3.10+（SQLite 须支持 JSON 函数）：

```powershell
python -X utf8 -B database/tools/contract.py check
python -X utf8 -B database/tools/contract.py check --against-snapshot
python -X utf8 -B database/tools/contract.py init --name empty-v2
python -X utf8 -B database/tools/contract.py init --name example-v2 --fixtures
python -X utf8 -B database/tools/contract.py verify --name example-v2
python -X utf8 -B -m unittest discover -s tests -p test_database_contract.py -v
```

`init` 只能在被 Git 忽略的 `local/database-checks/<name>/` 下创建全新隔离目录，拒绝绝对路径、父级穿越、符号链接/目录联接与覆盖。`--against-snapshot` 仅流式验证 SQL 分片哈希与 DDL，绝不执行生产 INSERT。虚构样例库不得直接覆盖任何在线数据库。

## 四、双层保护：本地单份校验热备 + 异盘冷备

对齐 2026-11-10 用户保留政策与 `governance/retention-policy.json`：

1. **本地单份校验热备（`scripts/backup_online_dbs.py`）**：
   - 默认 `--dry-run` 只输出计划；`--apply` 通过 SQLite Online Backup API（源库仅用 `mode=ro`，**禁止对在线源库加 `immutable=1`**）原子落盘到仓外 `G:\ComfyUI-local\db-backups-latest\`，逐库执行 `PRAGMA integrity_check` 与 `quick_check`，写出 `latest_receipt.json`（`schema: 2`、`kind: "online-db-hot-backup"`），严格排除 `settings.json`、`backups/*.zip`、`private-config/*`。
   - `library_store.py` 进程内自动备份同步改为 `BACKUP_RETAIN = 1`、跳过 `writes_since_backup == 0` 的空转备份，并在 `close()` 时执行 `PRAGMA wal_checkpoint(TRUNCATE)` 归零 WAL。
2. **异盘冷备与回执核验（`scripts/cold_archive_cross_disk.ps1` + `scripts/backup_status.py`）**：
   - `cold_archive_cross_disk.ps1` 默认 `-Mode Plan`；`-Mode Apply` 先经 CIM 确认源/目标物理 `DiskIndex` 不同，再用 `robocopy /E /COPY:DAT /XJ` 拷贝并核对逐文件数量与字节。
   - `scripts/backup_status.py` 新增 `schema == 2` 验证分支（完全保留 `schema == 1`），核验 `batch_id`、`main_git`、`backup_root`、`source_disk_index != target_disk_index`、`hot_backup_receipt_sha256`、`git_bundle` 存在与大小及全部 SQLite `integrity_check == 'ok'`，并在 `maintain.py status` 中展示双层热备 + 异盘冷备状态。
3. **每周只读健康审计（`scripts/weekly_health_audit.py`）**：只读检查各盘剩余空间、WAL 体积阈值（16 MiB）、全部 SQLite `quick_check`（`?mode=ro&immutable=1`）、ReparsePoint、8188/8787/8788 端口与 C/G 双库脑裂风险。

## 五、Gallery 辅助词典与后续演进边界

- Gallery `tags_cache.db` 以 `gallery_fts5_v1` 规范 SQL 存于 `snapshot/library/sql/gallery_tags_cache.db/`，由 `scripts/library_sql.py` 与 `tests/test_library_sql.py` 校验（恢复时从内容表重建派生 FTS5 shadow）。
- 未来任何表/索引/触发器变更均先在主 Git 新增有序迁移记录（不得重写 `v1`/`v2` 已发布基线），在隔离副本验收后再安排停服或安静窗口执行。严禁直接拷贝运行中 `.db`、删除活动 WAL/SHM 或把私密凭据写入公开 fixture/SQL/收据。
