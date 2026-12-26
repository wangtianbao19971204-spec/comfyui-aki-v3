# ComfyUI 唯一主 Git 路由

这份规则只适用于 ComfyUI 相关工作，不管理此机器的其他项目。版本化原件在 `maintenance/comfyui/governance/RUNTIME_AGENTS.md`。

- **唯一开发与提交入口：本运行根下的 `maintenance/comfyui`。** 本机绝对路径为 `G:\ComfyUI-aki-v3\maintenance\comfyui`。
- 当前运行基线已演进为 **MOSS-First（ComfyUI 0.42.0+）** 架构：日常主工作流为 `MOSS_模块化生产_v1.json` 与 `MOSS_指令编辑_v1.json`，生产插件采用 4 档白名单（`production` / `moss-minimal` / `diagnostic` / `maintenance`），独立 `comfyui-lora-manager` 与历史 `ComfyUI-Unified-Prompt-Workbench` 严禁在同一配置共存。
- 收到任何 ComfyUI 本体、插件、工作流/子图、界面、提示词库、数据库、导入器、模型加载或维护工具修改请求，先进入该主仓，读其 AGENTS、README、PROJECT_MAP 与对应专项说明。
- 从主仓 `docs/technical/README.md` 和 `catalog.json` 查找功能的唯一实现、测试、数据边界与更新记录；功能改动须同提交更新对应技术说明。历史 `docs/technical/archive` 只作参考，不直接重跑旧发布脚本。
- 维护包版本、更新日志、本地标签和回滚引用按主仓 `docs/VERSIONING.md` 执行；普通保存/提交不自动加版本。并行修改先协调共享清单与 Git index/refs 写入窗口。
- 日常流程固定为：本地主仓独立分支开发 → 相关测试与必要隔离验收通过 → 推送分支到 `https://github.com/wangtianbao19971204-spec/comfyui-aki-v3` → 创建目标为 `main` 的 PR → 用户允许合并。用户已持续授权通过门禁后的日常分支上传和 PR 创建；助手不自行合并、开启自动合并或直推日常修改到 `main`。2026-10-07 用户核对内容后要求两端一致，首次基线按已有 main 初始化，补齐分支通过 PR 等用户允许合并；详见主仓 `docs/MAINTENANCE.md`。
- 源码在主仓 `snapshot/runtime/`；数据库结构契约（v2，涵盖 `danbooru`/`history`/`tags`/`library` 四库）与迁移登记在 `database/`；历史文本/SQL 检查点保留在 `snapshot/library/`。在线实时 SQLite 权威库已独立解耦至仓外（默认经 `WEILIN_USER_DATA_DIR` / `G:\ComfyUI-local\online-dbs\` 管理，并可通过独立只读服务 `8788` 与 MOSS 知识站 `8787` 浏览）；模型权重与预览原图不入 Git，仅维护清单、格式样例和放置说明。
- 运行区旧 Git 退休到仓外私有档案；不要在运行根、本体、插件或训练依赖目录重新 init/提交/拉取覆盖。上游更新也先在主 Git 评审和验证。旧历史、dirty 原件与映射必须保留，不能当废物清除。
- 运行目录是部署目标，不是另一个开发分支。修复先在主 Git 做，验证后按明确部署范围写回；保留当前哈希、队列/服务身份、数据库一致备份与回滚。主仓中的修改不得自动冒充线上已生效。
- 本地实际使用环境由主 Git 部署文件与仓外私密配置/模型/预览/最新在线数据库共同组成。仓外根本机为 `G:\ComfyUI-local`；详见主仓 `docs/WORKSPACE.md`、`docs/EXTERNAL_STATE.md` 与 `docs/DATABASE.md`。可变数据库实行“本地单份校验热备 + 异盘冷备”，外部引用不是资源备份，旧资料导出也不是可覆盖在线库的授权。
- 真实提示词可保留；API key、Cookie、令牌、认证配置、插件缓存、私钥不得加入任何公开文件或历史。不得输出密钥原值；不能公开复制运行根、`maintenance`、仓外根、原始 `.git`、旧克隆或私有 bundle。
- 日常分支上传授权不包括重启、清队列、生图、模型下载、在线数据库替换、公开仓库或生产部署。只读诊断可在运行区进行；当前用户请求的部署仍须遵守主仓的保护与验收流程。远端分支保护未实际核验前，不宣称 GitHub 已强制阻止直推或自动合并。
