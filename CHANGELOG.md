# 变更记录

## Unreleased

- 2026-12-26：完成 **MOSS-First 架构重构与治理升级**：
  - **运行时与工作台解耦**：`profiles.json` 收敛为 4 档（`production` / `moss-minimal` / `diagnostic` / `maintenance`），生产切为独立 `comfyui-lora-manager`（清理 `/prompt_selector/` 与 `/library` 死端点），移除退休的 `comfyui-easy-use`，禁止 Workbench 与独立 LoRA Manager 共存；加固 `ComfyUI-MOSS-27B-Planner`（`sanitize_layout_payload` 跳过非法项后 `character_boxes` 对齐、`_resolve_mmproj` 不静默错挂）与 `rgthree-comfy` Subgraph `LiteGraph.ALWAYS` 补丁；新增严格只读独立提示词库浏览器 `prompt_library_server.py`（8788，`mode=ro` + `PRAGMA query_only=ON`，零插件/torch 依赖）。
  - **数据治理与双层备份**：`library_store.py` 默认 `BACKUP_RETAIN=1`、跳过 `writes_since_backup==0` 空转备份、退出归零 WAL；新增在线库单热备 `scripts/backup_online_dbs.py`、每周只读健康审计 `scripts/weekly_health_audit.py` 与异盘冷备 `scripts/cold_archive_cross_disk.ps1`；升级 `scripts/library_sql.py` 支持 schema v2 及 `library_journal`、升级 `database/` 契约至 v2（4 库 27 表 18 索引 33 触发器，兼容 `--against-snapshot` 外部模式与 v1 历史快照校验）、升级 `scripts/backup_status.py` 支持 schema v2 双层热备+异盘冷备回执验签，并更新 `governance/retention-policy.json`。
  - **快照与模型清单对齐**：`scripts/snapshot.py` 适配无 Workbench 的 MOSS-standalone `/system_stats` 健康检查、保护缺失的旧 `STATE.json`、支持 `WEILIN_USER_DATA_DIR`、`--library-mode external` 与 `governance/retired-runtime-paths.json`；`scripts/model_sources.py` 主工作流改绑 `MOSS_模块化生产_v1.json`，补录 6 个实测完整 SHA-256 的现存 MOSS 非 LoRA 核心权重，将 123 个已清空 Krea2/旧权重翻为 `observed_present=false` 并重新渲染 `docs/MODEL_SOURCES.md`。
  - **文档与测试**：新增技术档案[MOSS-First 架构](docs/technical/runtime/moss.md)与[本次变更说明](docs/technical/changes/runtime-moss/2026-12-26-moss-first-refactor.md)，同步更新全部核心文档与 `catalog.json`，新增 8 套防回归单元测试。未自动执行生产部署或重启。
- 2026-12-01 ~ 2026-12-02：引入原生 ComfyUI 0.42.0 Subgraph 架构的 `MOSS_模块化生产_v1.json`（构建器 `production_tools/build_moss_modular_workflow.py`）、`MOSS_指令编辑_v1.json` 与本地 GGUF 布局规划插件 `ComfyUI-MOSS-27B-Planner`（支持 27B/8B 模型 + 自动显存接力释放），并通过 `rgthree` 六路模块开关管理可选子图。
- 2026-11-18：导入下载的 Krea2 底模 `Krea2 Cat Tower` v2.0 (Raw) FP8 到 `diffusion_models/krea2/图像生成`（`UNETLoader`），完整 SHA 与 Civitai 确切版本一致，卡片、加载器枚举与预览通过，现网 5 个 Krea2 底模、v1.0 未动；入口为新增的单文件工具 `scripts/import_downloaded_model.py`。见[技术说明](docs/technical/changes/runtime-models/2026-11-18-krea2-cattower-v2-import.md)与[收据](docs/receipts/model_import_20261118.json)。
- 2026-11-18：LoRA 目录回到与运行区一致：命名规则增加 MOSS 家族（`Moss__` 前缀、`moss/<用途>`），补登记 2026-11-14 部署遗留的 136 个权重（MOSS 117、Krea2 19），导入新下载 9 个（全 MOSS：画风与画师 8、服装与配饰 1），并把 247 条运行区已不存在的记录标为删除（Anima／Qwen 系列引用 2026-10-24 授权删除回执）。现网 241 个用户 LoRA（Krea2 115、MOSS 126）、5 个 Krea2 底模；9 个新项完整 SHA 与 Civitai 确切版本一致，卡片与 `LoraLoader` 枚举通过，未做 GPU 推理或全库重扫。见[技术说明](docs/technical/changes/runtime-models/2026-11-18-lora-batch-and-presence-reconcile.md)与[收据](docs/receipts/lora_batch_20261118.json)。
- 2026-11-15（PR #41 ~ #43）：合入三项主线更新——① PR #41：同步五分支精简 UAP 与独立 `Krea2_精简生产_v1.json`、修复 `#1233` 提示词目标与 JoyCaption 显存/中断保护（`tests/test_olm_joycaption_vram_interrupt.py`）；② PR #42：新增独立轻量 `MOSS_精简生产_v1.json` 与 Krea2 ↔ MOSS 双向 LoRA 家族隔离；③ PR #43：将日常工作流拉齐为 8 个对等独立轻量工作流并独立拆分 `工具_图片反推_提示词提取.json`。详见[workflows.md](docs/technical/runtime/workflows.md)与对应 `docs/technical/changes/` 记录。
- 2026-11-14：ComfyUI 本体升级至 **0.42.0**（保留绘世 `main.py` 受控启动守卫），首次纳入 MOSS 生产工作流与 LoRA Manager 节点菜单浏览/空输入自动展开改进，并完成 0.42.0 快照验证。
- 2026-10-31（PR #37 与全站资料同步）：① 丝袜纹理插件同步上游至 `c38be2fe`（油光高光路径稳定化、仅纹理导出、100–175% 界面缩放），经隔离与生产实机核验，见[说明](docs/technical/changes/runtime-stocking-texture/2026-10-31-upstream-oil-gloss.md)与[收据](docs/receipts/stocking_upstream_sync_20261031.json)；② 以 NovelAI 提示词站发布版 `r-e75e0d77a17fc5e27211` 对在线 `library.sqlite3`（+2,130 提示词、分类 612→649）与 `userdatas_zh_CN_tags.db`（+12,645 Tag）完成差量同步与 21,807 张预览校验，见[说明](docs/technical/changes/runtime-workbench/2026-10-31-library-site-sync.md)。
- 2026-10-25：丝袜纹理同步作者 `204a1b8`：亮点改为默认关闭的总开关并折叠滑杆、预设下拉隐藏空占位项、静态资源钉住 MIME。本地节点与手绘亮点层保持开启，旧草稿／预设仅在缺少 `sparkle_on` 键时按亮点量迁移；节点接口、schema 2 与工作流不变。插件 120 项（2 项真实 CUDA 跳过）、前端 17、导出 6、维护仓 703 通过；已按授权部署运行区，两张现场渲染证明开关与纹理仍生效。见[同步与部署](docs/technical/changes/runtime-stocking-texture/2026-10-25-upstream-sparkle-switch.md)与[收据](docs/receipts/stocking_upstream_sync_20261025.json)。

- 2026-10-25：提示词库改 SQLite 权威存储（WAL + `synchronous=FULL`，读模型/API 不变、data.json 降级为按需导出）：单条编辑 1.59 ms 中位（原 ~1033 ms 且 O(库)），批量事务化+事务前 backup，后台自动导出/备份+行级 journal+`store-status` 告警；迁移 8.81 s 逐字段 equal、启动加载 2.17–2.71 s；`UW_LIBRARY_STORE=json|sqlite` 灰度；snapshot/restore 纳入 library DB SQL dump；Tag 池写连接升 synchronous=FULL。测试 203 OK/1 skip（含 O(1) patch、编辑尖峰与退出 flush 修复），见[说明](docs/technical/changes/runtime-workbench/2026-10-25-library-store-sqlite.md)。未部署生产。

- 2026-10-25：工作台交互第二轮：Tag 子串搜索/自动补全改用 trigram FTS 缓存库（q=hair 178→18.6 ms、complete 168.6→19.5 ms、空结果 326→3.9 ms；1–2 字符仍回退旧 LIKE）；正文编辑后单行增量刷新 index，保存后首次 index 3.0–3.5 s→<0.1 s、prompts 1.1 s→0.13 s。Tag 语义 165 组 query 逐字段一致、编辑后结构与全量重建 ALL EQUAL；测试 156 OK/1 skip，见[说明](docs/technical/changes/runtime-workbench/2026-10-25-interaction-round2.md)。未部署生产。

- 2026-10-24：工作台交互延迟优化：单条提示词保存 3.9–5.2 s→0.8–0.9 s（复用解析缓存/备份节流/可补丁写跳过整库 warm）；Tag 首次筛选与搜索加表达式索引/派生表并修正默认视图预热（shape 508→6.5 ms、q 189→11.5 ms）；缩略图管线 1.64×、16 张首屏 3.14×；新增离线缩略图预生成维护工具。测试 138 OK/1 skip，见[说明](docs/technical/changes/runtime-workbench/2026-10-24-workbench-interaction-latency.md)。未部署生产。

- 2026-10-24：统一包启动期零重活与派生语义缓存：词库解析与预热移出插件导入期，派生语义按 `id+binding` 持久化、热启动只重算变更行；Tag 目录树按 revision 落盘并删除无效全表预热。单测 99 OK，隔离 A/B 与边界见[本轮说明](docs/technical/changes/runtime-workbench/2026-10-24-startup-warmup-cache.md)。未部署生产。

- 2026-10-19：CI 拆成快检与增量历史门禁。`--all-history --cache-file … --incremental` 以 Git 对象身份复用已核验内容判决，新对象仍完整扫描，`.part` 与 `snapshot/manifest.json` 每次读取以保留跨片检查，另跑 `git fsck --connectivity-only`；缓存只由成功的推送运行写入，PR 只还原，每周定时任务与正式发布仍是无缓存全扫。本机同一 refs 冷扫 1012 秒、增量热扫 21.7 秒。见[技术说明](docs/technical/changes/operations-source-of-truth/2026-10-19-incremental-history-gate.md)与[收据](docs/receipts/security_incremental_ci_20261019.json)。

- 2026-10-19：导入 9 个新下载 LoRA（Anima 7、Krea2 2），按已审查用途表落位为画风与画师 3、角色与人物 5、服装与配饰 1，当前 322 个用户 LoRA。9 项完整 SHA 全部匹配 Civitai 确切版本文件，卡片、`LoraLoader` 枚举与 9 张预览通过，原有 329 条缓存行保持；按用户确认在核验后移走下载原件，同批 4 个重复件保留。未做 GPU 推理，见[收据](docs/receipts/lora_download_import_20261019.json)。

- 2026-10-16：丝袜纹理同步作者 `bcc4e89`，接入高光粒子、纹理减弱开关、走向线平滑和新版摩尔纹面积；适配暗部渲染与带种子粒子随机场，保留工作流和用户资料。见[适配与验收](docs/technical/changes/runtime-stocking-texture/2026-10-16-highlights-and-guides.md)。

- 2026-10-14：丝袜纹理同步作者 `e6aeaeb`，新增四层融合、自动 100%／独立份额、浏览器预设文件交换和独立纹理撤销；修复首层份额缓存与非有限值输入，保留旧工作流及用户资料。见[同步与验收](docs/technical/changes/runtime-stocking-texture/2026-10-14-upstream-multilayer.md)。

- 2026-10-14：UAP 三种生产分支与独立 01/02/03 增加「控制与擦线」按钮，自动接通控制来源并检查实际擦线选区，无需换线；详见[操作与验收](docs/technical/changes/runtime-workbench/2026-10-14-control-one-click.md)。

- 2026-10-13：修复独立 Krea2 03 和模板的控制来源／擦线未进入编码器问题，保留用户模型与采样参数。17 项回归、23 次隔离实际执行通过；随后仅两份 03 部署到现用实例，中性输入现场两例通过，擦线在实际蒙版外零变化并改变最终图。Turbo 与 A1 画质限制仍保留。见[修复记录](docs/technical/changes/runtime-workflows/2026-10-13-standalone-krea2-control-routing.md)与[部署收据](docs/receipts/control_erase_deployment_20261013.json)。

- 2026-10-11：原版 Anima 接入简化的姿态与构图控制台，主图 24→9 节点，保持原版参数和其他分支；源码、CPU 路由与实页往返验收通过，原版 GPU 和生产部署待执行。见[原版控制说明](docs/technical/changes/runtime-workflows/2026-10-11-anima-original-control.md)。

- 2026-10-11：丝袜纹理修复入口移到 2× / 4× 放大之后，并同步修复页和模板的操作提示，建议按最终输出尺寸补纹理；见[工作流说明](docs/technical/runtime/workflows.md)。

- 2026-10-11：丝袜完整编辑器增加默认 GPU 的 CPU/GPU 设置及 GPU 走向求解；关闭或离开后回收 SAM、深度和图像特征缓存，保留草稿，修复两种模型同时冷加载时的初始化冲突。见[设备设置与模型释放](docs/technical/changes/runtime-stocking-texture/2026-10-11-device-and-release.md)。

- 2026-10-10：自用丝袜独立工作流补充完整选区和新版效果的操作提示，完整双腿工程通过油光、摩尔纹与保存重载三次隔离执行，成品／透明层保持；见[更新说明](docs/technical/changes/runtime-workflows/2026-10-10-upstream-effects.md)。未部署生产。

- 2026-10-10：按用户要求精简丝袜 fork 中英简介，新增三张完整选区／真实输出对照的精确发布清单与导出校验；原作者说明及署名保留。运行算法与工作流未变，见[展示发布说明](docs/technical/changes/runtime-stocking-texture/2026-10-10-reviewed-showcase.md)。

- 2026-10-10：丝袜纹理来源更新至作者 `f74c8ac`，接入默认关闭的摩尔纹、深度就绪检查和新版油光遮挡连接；旧工作流参数兼容。修正展示说明，局部选区回归图不作为成品展示，完整选区候选留在仓外。测试与隔离实页范围见[更新记录](docs/technical/changes/runtime-stocking-texture/2026-10-10-upstream-effects.md)；本轮未部署生产。

- 2026-10-09：新增独立丝袜纹理引导编辑／渲染节点，复用固定 MIT 算法、五样式、可选蒙版／深度和透明图层；支持工作流引导持久化及 CPU 隔离验收，未部署生产。见[技术说明](docs/technical/runtime/stocking-texture.md)。

- 2026-10-09：新增 LoRA 日常增量导入入口；本批 3 新增分类移入并登记来源，12 重复原件保留，旧缓存身份及个人字段保持。完整摘要与在线卡片／加载器通过，无重启；仅提交清单与工具。见[快速流程](docs/technical/runtime/lora-quick-import.md)。

- 2026-10-09：适配原绘世图形界面与唯一主仓：恢复真实本体版本读取，保留 GUI 参数及自动打开浏览器选择，增加 opt-in 生产插件参数、源码／Git／进程保护、自动依赖维护延后及精确 7 文件候选／回滚包。隔离原界面和无服务启动／停止链通过；用户授权后已部署，原 GUI 启动、5 模块工作台实页及空队列通过现场验收，原版与回滚保留。管理范围与未测限制见[绘世说明](docs/technical/runtime/huishi-launcher.md)。

- 2026-10-08：检查 12 个新下载 LoRA，按现行家族／用途规范导入 11 项并补齐 11 张静图预览，ABP_ART 同摘要重复件不重复导入。来源、确切文件、完整 SHA、AutoV3 和触发词已登记；当前 306 用户 LoRA。停服期间完成隔离副本、单项持久缓存与离线加载器核验，原 295 项和个人字段保持；在线 UI／GPU 未测试，下载原件暂留。见[收据](docs/receipts/lora_download_import_20261008.json)。

- 2026-10-07：9 个新下载 LoRA 按统一家族／用途命名并导入运行区，来源页、确切版本／文件 ID、上游原名、完整 SHA 和触发词已登记；当前 295 用户 LoRA（292 常规、3 排除）。保留旧权重、侧车、收藏／备注／排除、4 个自训成品和正式图，只提交文字清单与说明，权重及缓存外置；没有下载、重启或 GPU 推理。实际验收及 GYARI 原作者用途限制见[导入收据](docs/receipts/lora_download_import_20261007.json)。

- 2026-10-07：继续修复九个新 LoRA 的预览获取失败：客户端恢复官方 Civitai API，缺图优先用已登记精确版本并核验身份／完整文件摘要；有图缓存继续保留，无图响应允许下次重新查询。九项官方来源全部可查，现有规范名称及个人字段不随补图改变；验证及部署范围见[来源查询说明](docs/technical/changes/runtime-models/2026-10-07-preview-source-resolution.md)。

- 2026-10-07：修复 LoRA 顶部“获取”跳过已有来源但缺预览的问题；独立补图保留规范名称与个人字段，失败进入清单，缓存可恢复。上传显示具体错误并补齐卡片刷新／切页保护，预览保存加强旧图与权重保护。隔离验证与未部署边界见[预览说明](docs/technical/changes/runtime-models/2026-10-07-preview-fetch.md)。

- 2026-10-07：再次核验线上／本地当前文件和可达历史，补齐 22 份模型架构 YAML、训练器采样 TXT、WanVideo 架构 JSON、五份提示词助手文字和 12 份旧技术／QA 原件，共 41 项、2,015,322 字节。新增精确发现、路径／链接／凭据边界及原字节还原测试，修正安全说明中的旧上传状态；图库、鉴权、权重、环境及最新在线数据仍分层外置。证据与未部署边界见[复核说明](docs/technical/changes/operations-source-of-truth/2026-10-07-completeness-recheck.md)。

- 2026-10-07：重写首页为工作台用途、主要功能、可复制的 main 拉取／首次校验和运行准备步骤，补私有仓访问、空间与资源边界。接手与恢复页区分在线 Git 和离线 bundle，维护测试给出独立 venv 创建方法；文档规范明确首页不能只做链接导航。仅修改说明，不安装模型、改运行环境或部署。

- 2026-10-07：按实际线上取消日志将完整维护 CI 的任务时限从 30 调至 60 分钟，给大型历史扫描留出执行时间；全部检查保留，取消／超时不计通过，最终验收后合并。

- 2026-10-07：首次实际 GitHub CI 发现新环境未安装 Pillow，补固定最小维护测试依赖和安装指引；保持全部维护测试／完整性／凭据检查，复验通过后再合并本轮 PR。未安装或改动本机运行环境。

- 2026-10-07：整理首页、项目地图和各维护目录的简短中文自述，新增快照导航与文档维护规范，详情连接既有功能说明、实现、测试和示例。维护工具补用途及写入范围的文件头说明；GitHub 检查增加手动触发入口，原门禁保留。用户授权本轮 PR #1 合并并同步主线，验收与线上实际结果存仓外收据；不改快照载荷、私有资料或运行部署，不自动递增版本／标签。

- 2026-10-07：补 Git + 仓外私有状态的完整实例定义、可替换根路径的公开计划及实例记录示例；真实配置、权重、图片、缓存和最新数据库不上传。用户核对内容后要求两端一致，首次 main 基线、内容补齐分支及四维护标签按精确 refs 核验；分支通过 PR 等用户允许合并，上传/克隆/CI 实际结果另存仓外收据，不自动部署或递增维护版本。

- 2026-10-07：按用户约定采用本地主仓分支开发与验收、GitHub 分支上传/PR、用户允许合并流程；登记实际私仓目的地与首次空仓初始化边界，同步维护路由。版本准备适配显式 release 分支，正式标签保持合并后干净 main 门禁。相关说明见[日常维护](docs/MAINTENANCE.md)和[版本规则](docs/VERSIONING.md)；本轮不首次上传、合并、改变实际版本/标签或部署应用。

- 2026-10-07：完成未通过项核验，24 次真实后端成功；Krea2 三组显存对照及原顺序复跑均有效，初轮黑图未复现，OOM 根因未证实。手误动脚定位为 YOLO 误检，脸眼独立正例通过；裁剪结构通过但无缝融合未认证，扩图接缝和旧 SAM 编辑器仍未通过，区域四分支仅验证 no-hit 透传。正式图／源码／用户参数未改，三库及四成品保全，15 评估检查点两处仍缺失；本轮 QA 文件精确归档，旧失败与历史保留，见[补充收据](docs/receipts/workflow_failure_verification_20261007.json)。本地记录，不部署、不上传或递增版本。

- 2026-10-07：完成最终全流程验收与受保护 Git 清理，修复唯一 LoRA 目标广播、七个工作流引用字段、lean 范围及隔离回归夹具，精确部署 27 文件；19 套回归和另 59 项原生验收工具检查通过。23 现行图结构与依赖通过，15 次后端成功；初轮三例 Krea2 黑图经缓存清理补测恢复，扩图／裁剪／细化隔离与旧 SAM 编辑 UI 仍有未通过项。三库逻辑与正式 UAP 原摘要保持，后台姿势库元数据刷新单列；6 件可重建字节码可恢复移出、历史与回滚材料保留，见[最终验收](docs/receipts/final_workflow_acceptance_20261007.json)。不上传、加版本或打标签。

- 2026-10-07：运行区 306 个权重完成统一家族／用途分类及来源身份命名（286 LoRA、19 图像底模、1 SAM），迁移 690 件配套并同步 41 个主仓引用文件、5 个运行配置；保留下载原名、历史 inventory 与 4 个自训成品，不恢复 15 个已删评估项。新增可核验的命名／迁移工具、现行 `current_path` 契约、来源格式样例与换机指引；摘要、个人字段和缓存验收范围见[标准化收据](docs/receipts/model_standardization_20261007.json)，未下载权重、重启服务或提交 GPU 任务。

- 2026-10-07：直接执行精确评估检查点清理，15 项在运行／训练两处均已移除，侧车及 6 份别名一并清理，共 51 个文件路径；4 个成品及发布副本摘要不变，没有新增评估权重备份。来源清单同步 15 个缺失状态与 380 项现存资源／286 个现存 LoRA，换机不恢复已删条目，见[验收收据](docs/receipts/model_checkpoint_cleanup_20261007.json)。

- 2026-10-07：按用户要求准备不保留地删除 15 个评估 checkpoint，两处文件、侧车及 6 个同检查点别名共 51 路径；保护 4 个成品，登记不迁移意图并提供默认预览的手动工具。执行环境先后阻止批量／单文件删除，实际文件全在，不宣称清理完成，见[清理收据](docs/receipts/model_checkpoint_cleanup_20261007.json)。

- 2026-10-07：纠正自训 LoRA 数量表述：19 是文件路径数，含 4 个成品使用版本及 15 个训练评估检查点，实际 17 份不同内容；两组成品／检查点为完全相同文件。补真实完整 SHA、训练输出／发布记录与单项身份，迁移按成品和评估用途分别保留；见[复核收据](docs/receipts/model_source_recount_20261007.json)。未删除或更改任何权重。

- 2026-10-07：为换机／他人取得主仓补模型与 LoRA 的公开下载来源、确切版本／文件身份、原名／本地名和配套备注；覆盖 384 权重及 11 特殊配套，保留本地训练文件（4 个成品版本及 15 个评估文件）与历史转换的原件备份边界。初轮 15 项完整本机 SHA 与上游元数据匹配，当前 UAP v2 的 23 项静态依赖均找到候选；旧 T5 词表保持来源待核，Civitai 当前下载可用性未确认。增加离线来源校验、易读表生成、样例与 CI；未下载／更换模型或修改运行实例，初轮检查点见[来源收据](docs/receipts/model_sources_20261007.json)，成品／检查点口径见[后续复核](docs/receipts/model_source_recount_20261007.json)。

- 现行 UAP v2 与权威模板移除三处旧网页接收器及专用预览，保留 PixAI 反推接口和用户参数；补结构门禁并封闭旧布局重建覆盖入口。2026-10-06 经明确请求，与轻量桥接共 11 文件部署到运行区；保留参数重载后端，真实工作台接收/采用/撤销、执行源码摘要和新版 UAP 实页加载通过。油猴内脚本替换与五站当前网页发送仍需独立验收，见 [部署收据](docs/receipts/browser_live_deployment_20261006.json)。

- 2026-10-06：接收用户从实际油猴提供的 v2.8 五站脚本，制作保留原名称/namespace 的轻量 2.9；小按钮按当前作品发送，收窄详情缓存并保留正负原文与权重。接入工作台待采用、仓外有界收件和服务级领取/确认；新增格式样例、数据库契约、安装更新与回退指引。160 项隔离检查通过，实际本机 HTTP/前端模块的隔离页面已核对接收、正负采用、序列化、撤销与刷新；未将此称为真实外站/用户 Chrome 已安装或生产部署。证据见 `docs/receipts/browser_bridge_20261006.json`。

- 2026-10-06：补首次接手与后续更新指南：他机 Python/hooks、Windows 长路径、完整性检查、`fetch`/`ff-only` 与本地改动保护、离线 bundle 和外部资源边界；修复恢复链接与解释器命令。独立全新克隆的 9,319 文件字节、Git 对象、快照、技术目录和真实 hook 检查通过。当前无在线远端，未验证互联网拉取或他机 GPU 冷装；不部署、不加版本/标签、不上传，见 `docs/receipts/pull_audit_20261006.json`。

- 2026-10-06：再次确保唯一开发 Git 与完整实例边界，补 `.git` 文件/链接、裸仓、缺失根和遍历错误的拒绝检查；为 17 项功能登记 28 个示例入口并将治理/资料/样例更新纳入说明门禁。补多图片/缓存/训练标注样例，刷新已漂移的仓外 365 项登记并新备份 18 小配置；347 项大资源/数据仍仅引用。公开边界说明保留的提示词、上游作者/媒体与机器路径，不把规则零命中称为绝对无隐私。未改运行实例、未启动服务、未上传或加版本；证据见 `docs/receipts/reassurance_20261006.json`。

- 2026-10-06：完成依赖告警复核（7 条均为元数据层，实测导入正常）与一次隔离冷启动：物化新树后以备用端口加载 25 个生产插件，5/5 模块、76 节点、1,939 节点类型、队列 0/0，运行区零改动。同时登记导入期自动装包、启动期联网与 `triton`/SAM3 缺口；未改生产、未重启服务、未安装依赖、未递增版本。证据见 `docs/receipts/isolated_boot_20261006.json`。

- 2026-10-06：确认主仓为唯一开发 Git（运行根仅 1 个 `.git`、29 个退休标记无残留、仓外 61 裸仓与 7 验证克隆仅作档案）；全历史凭证扫描 81,188 对象 / 7.53 GB 零命中。新增只读 `scripts/workspace_audit.py` 统计机器路径暴露（196 处 / 127 文件，非凭证，不输出正文、不改归档），并补 `qwen21_lab`、`tools/`、启动脚本的技术说明与示例覆盖清单。未启动服务、未改生产、未上传。证据见 `docs/receipts/workspace_audit_20261006.json`。

- 2026-10-05：维护状态接入仓外手动备份索引，核对回执链及副本存在/大小，显示备份时点与当前提交/未提交修改覆盖；缺失或损坏不冒称通过。保持不读取私密配置/数据库正文、不重算有效载荷哈希、不自动备份/清理，不改生产或递增维护版本。

- 当前六份主资料与三库经过现场原件／一致备份全量核对，逻辑内容完整。补齐 900 份插件源码／支持文件（154,834,239 字节）、Gallery 词库／翻译／别名历史 SQL（20,134,434 字节）、两份随机模板和两份旧独立选择器资料检查点。旧资料不合并，图片／模型／鉴权／环境继续外置。

- 修正后续捕获／导入精确路径规则，增加规范 FTS5 SQL 与隔离恢复门禁，保留原行身份和业务结构。源 Gallery 索引陈旧时显式登记恢复重建策略，不改在线库；原始私有备份保留。完整验证与边界见 [收据](docs/receipts/github_content_reconciliation_20261007.json)。普通提交不递增版本，不首次上传或合并。
## 0.2.0 · 2026-10-05 · 日常维护与完整源码交付

本地发行身份以 `comfyui-v0.2.0` annotated tag 为准，说明及回滚摘要见 `docs/releases/comfyui-v0.2.0.json`。交付包和全新目录还原须另核随包 `delivery.json`，标签本身不表示打包、生产部署或 GitHub 上传完成。

- 2026-10-05：刷新现行接手与恢复入口，修正 Anima 补丁进行态表述；交付采用版本化 bundle 与随包回执，按新 clone 的隔离还原判定通过，保留旧包和原始历史证据。
- 2026-10-05：补齐 25 份原字节构建配置、默认配置、WASM、许可证/补丁和训练配套，修正特殊后缀收录并增加漏收测试；11 份支撑资源及 Gallery 缓存库只补仓外登记。运行原件、工作流、在线数据库和模型不变；补源批次当时未创建发行标签，本版再统一冻结。
- 2026-10-05：收敛首页为状态、功能、维护、恢复四个入口；增加 `maintain.py` 状态、主线历史和暂存快检。独立本地缓存只复用干净对象内容扫描，每次仍核对真实字节、路径和分片边界，正式发布继续全历史扫描。
- 2026-10-05：明确备份与保留规则，但不自动备份、删历史或改动运行环境；实际异盘目标及恢复验收尚未配置。日常沿用功能现行说明和短更新记录，不新增平行文档体系。
- 2026-10-05：纳入独立 Anima 任务交接的强度对照文档与收据，补登记第三份证据，核对 3 张输出 SHA。结论限于该任务所列模型、组合、提示词和单 seed 样本；本维护任务不重跑推理，也不改工作流强度。

## 0.1.0 · 2026-10-05 · 技术覆盖与可持续维护

维护包编号独立于 ComfyUI 本体和插件；本地发行身份以 `comfyui-v0.1.0` annotated tag 为准，说明及回滚摘要见 `docs/releases/comfyui-v0.1.0.json`。不表示已经推送 GitHub 或生成新的离线 bundle。

- 建立“总入口—领域—功能—实现/测试—历史证据”分层技术档案及机器目录，覆盖现有 16 项功能；源码变更要求附对应日期式技术说明。
- 重新核验旧 benchmark 的实际实现覆盖，补齐经逐文件审核的导入、预览、分类等技术参考；私密数据、旧候选副本及缺失 fixture 保持明确外部边界，不宣称全部可离线重演。
- 增加独立维护包版本计数、显式 SemVer 自动递增准备、本地标签完整门禁和回滚摘要契约；本体/插件/模型版本不变，普通开发不自动打标签或推送。
- “私有仓”明确为普通仓外资料区，不是第二开发 Git、自动加密仓或异地备份。现有运行数据比 Git 检查点更新时保持现场数据。
- 接收独立 Anima 2.9B LoRA Patch 任务的 7 份上游源码、三档白名单与固定参数 A/B 回执；限定核验 8 份部署文件，不改工作流默认强度，不套用旧包验收。
- pre-commit 接入暂存区功能说明检查，pre-push/CI 核验可移植接手目录；18 份训练触发词误报按精确路径/整文件 SHA 审核，仅允许该条通用规则，其他凭证检查继续生效。
- 补入 445 份历史技术原件（5,095,734 字节）和 11 份现行训练器外层脚本/说明；快照扩展为 8,499 项，仓外组合计划扩展为 353 项，原件不删、不运行历史脚本。
- 完整维护回归 317/317 通过；本轮现场变化与验收边界见 docs/ACCEPTANCE_TECHNICAL.md，不用旧快照覆盖活动数据库。
- 接收独立任务追加的原版 Anima/2.9B 对照收据，5 份输出 SHA 匹配；保留单组实测边界，不修改工作流参数或替它重新推理。

## 2026-10-05 · 唯一维护工作区 / public-v3

- 补迁 3,168 份维护源码，覆盖已安装插件、两套 Forge、训练依赖、Qwen Lab 和维护入口；不复活现场已删除文件。
- 再接入 25 个仓的全部 11,440 个本地可得提交（22 个 reflog-only）、25 个聚合入口和 241 个标签；与此前本体/工作台历史共同归于 main。
- 29 处运行区 Git 元数据可恢复归档；6 个历史目录仓外归档并保留旧路径兼容 junction。不存在删除模型、预览、运行资料或在线数据库的操作。
- 18 份配置逐字节私有备份，297 项配置/资源/数据组合清单；当前可变数据仍以应用现场为准，目录引用不等于资源备份。
- 部署 9 份安全文件及运行根维护路由：远端启动配置仓外读取，WeiLin 旧注释 token 清理，AlekPet 公开示例移除凭证值；没有远端调用、服务重启或推理任务。
- 新增恢复性归档、生产保护、完整历史/名称凭证检查；工具 179 项回归、8,481 项快照与数据库契约通过。最终交付与限制见 docs/ACCEPTANCE_WORKSPACE.md。

## 2026-10-05 · 统一主仓 / public-v2

- 统一今后的本体、插件、工作流、提示词库和数据库开发入口；运行目录仅作部署目标，旧两个 Git 保留现场原状。
- 补齐旧本体 10,844 提交（包含 293 reflog-only）与工作台 2 提交；原图私有备份，公开图仅对确认凭证精确脱敏并保留映射。
- 删除主源码副本两文件的旧 GitCode token，移除一个只含模型名的机器缓存；不修改运行插件，不变更真实提示词正文或库数据。
- 增加源码 seal/只读部署计划、三库结构契约与迁移入口、模型和预览格式示例、完整 index/历史凭证门禁、hooks 和 CI。
- 本轮是仓库整合与发布准备，不是线上部署、新环境 GPU 验收或 GitHub 上传。

## 2026-10-05 · maintenance-v1

- 建立独立 `comfyui` 本地维护仓，不改变现有 ComfyUI 和统一包的 Git 历史。
- 捕获本体、当前 production 配置的插件代码、工作流、子图与维护入口。
- 将权威提示词 JSON 和三个数据库转为可核验、可离线还原的 Git 友好分片。
- 建立模型、预览媒体、软件依赖、上游修订、工作流模型引用与排除配置清单。
- 加入只读采集、差异检查、版本接纳、完整性校验、离线还原和 bundle 打包工具。
- 保留当前已验收的彩色动漫 UI；不变更工作流、数据内容、模型或运行服务。
