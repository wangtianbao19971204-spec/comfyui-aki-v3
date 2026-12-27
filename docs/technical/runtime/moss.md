# MOSS-First 模块化生图、27B 布局规划与独立提示词库服务

文档修订：2026-12-27。

## 职责与实现

本功能覆盖 ComfyUI 0.42.0+ 现行 **MOSS-First** 生产主链路，完全脱离历史 UAP 外壳与内置旧 Workbench：

- **原生 Subgraph 模块化工作流**：
  - [MOSS_模块化生产_v1.json](../../../snapshot/runtime/ComfyUI/user/default/workflows/MOSS_模块化生产_v1.json)：由 [build_moss_modular_workflow.py](../../../snapshot/runtime/production_tools/build_moss_modular_workflow.py) 生成，采用 ComfyUI 0.42.0 原生 `definitions.subgraphs` 封装 6 个可开关功能模块，画布顶层保留 `CreateBoundingBoxes` + `MOSSImageLayoutPrompt` 实时可视化调框、`Fast Groups Muter (rgthree)` 六路模块开关（`开关-01`..`开关-06`），以及仅连 MODEL、断开 CLIP 的独立 LoRA 链。
  - [MOSS_指令编辑_v1.json](../../../snapshot/runtime/ComfyUI/user/default/workflows/MOSS_指令编辑_v1.json)：基于 `MOSS Image SFT BF16` + `MOSS Image Edit LoRA` 的纯原生指令编辑流程。
- **本地 GGUF 27B/8B 布局规划器**：
  - [ComfyUI-MOSS-27B-Planner/\_\_init\_\_.py](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-MOSS-27B-Planner/__init__.py) 与 [nodes.py](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-MOSS-27B-Planner/nodes.py)：按需拉起本地 `tools/llama.cpp/llama-server.exe`（默认先卸载 ComfyUI 显存、生成完 JSON 后立即关闭服务归还 100% 显存），提供 `sanitize_layout_payload`（跳过非法元素后保持 `character_boxes` 与元素索引严格对齐）与 `_resolve_mmproj`（未匹配模型不静默错挂无关 `mmproj`）。
- **独立插件装配与 Subgraph 补丁**：
  - 4 档白名单 [profiles.json](../../../snapshot/runtime/production_tools/profiles.json)（`production` / `moss-minimal` / `diagnostic` / `maintenance`），生产启用独立 [comfyui-lora-manager](../../../snapshot/runtime/ComfyUI/custom_nodes/comfyui-lora-manager/web/comfyui/autocomplete.js)（零 `/prompt_selector/` 与 `/library` 死端点）并严禁与历史 Workbench 共存。
  - [rgthree-comfy/web/comfyui/utils.js](../../../snapshot/runtime/ComfyUI/custom_nodes/rgthree-comfy/web/comfyui/utils.js) 与 [src_web/comfyui/utils.ts](../../../snapshot/runtime/ComfyUI/custom_nodes/rgthree-comfy/src_web/comfyui/utils.ts) 同步包含 `mode === LiteGraph.ALWAYS` Subgraph 递归恢复保护。
- **独立只读提示词库浏览器（端口 8788）**：
  - [prompt_library_server.py](../../../snapshot/runtime/production_tools/prompt_library_server.py)：零 `prompt_selector` / `dao` / `comfy` / `torch` 导入，强制 `mode=ro` URI 与 `PRAGMA query_only = ON`，直接只读检索外置 `library.sqlite3`、`userdatas_zh_CN_tags.db`、`tag_search.v1.db` 以及独立 Danbooru 中英标签库 `danbooru_tags.sqlite`（优先 `DANBOORU_TAGS_DB` / 同目录 / `G:\ComfyUI-local\projects\danbooru-tags-zh\exports\danbooru_tags.sqlite`，缺失时兼容旧 `userdatas_zh_CN_danbooru.db`），配合本地知识站（8787）形成双站零耦合查阅体验。

## 数据与模型边界

- **核心模型绑定**：[model_sources.py](../../../scripts/model_sources.py) 与 [model_sources.json](../../../snapshot/inventory/model_sources.json) 绑定 `MOSS_模块化生产_v1.json`，登记 6 个现存 MOSS 核心权重（`MOSS Image Base/SFT BF16`、`MOSS Cat Tower v2.0 BF16`、`Qwen3.5 9B BF16/W4A8-GPTQ`、`Flux2 VAE FP32`）的实测完整 SHA-256 及 27B GGUF / `OmniSR_X4_DIV2K` / `BiRefNet_lite` / `pixai-tagger-v1.0` 引用。实际权重文件保持仓外。
- **在线数据库解耦**：提示词与 Tag 数据库外置管理（支持环境变量 `WEILIN_USER_DATA_DIR`），契约与双层备份规范见 [docs/DATABASE.md](../../DATABASE.md)。

## 验证与限制

- **隔离单元测试**：
  - [test_moss_27b_planner.py](../../../tests/test_moss_27b_planner.py)（`sanitize_layout_payload` 索引对齐、边界钳制、`_resolve_mmproj` 不错挂）
  - [test_prompt_library_server.py](../../../tests/test_prompt_library_server.py)（AST 零禁导检查、`mode=ro` + `query_only` 写拒绝与临时 SQLite 查询）
  - [test_paths_and_skills.py](../../../tests/test_paths_and_skills.py)（MOSS 工作流与丝袜工作流合法 JSON 及零 UAP 污染）
  - [test_rgthree_subgraph_patch.py](../../../tests/test_rgthree_subgraph_patch.py)（JS 与 TS 源码同步包含 `mode === LiteGraph.ALWAYS`）
  - [test_lora_manager_endpoints.py](../../../tests/test_lora_manager_endpoints.py)（独立 LoRA Manager 零死端点）
  - [test_launch_and_profiles.py](../../../tests/test_launch_and_profiles.py)（4 档配置、零 `comfyui-easy-use`、Workbench 与独立 LoRA Manager 互斥）
- **已知限制**：上述单测与契约门禁验证结构、只读语义与代码不变量，不替代真实 RTX GPU 采样画质验收或 27B `llama-server.exe` 端到端显存压测；8788 只读服务不提供在线写入或缩略图即时生成。

## 更新记录

- 2026-12-27：`prompt_library_server.py`（8788）接入独立仓外 `danbooru_tags.sqlite`（`mode=ro` + `PRAGMA query_only=ON`，支持 `DANBOORU_TAGS_DB` 覆写并兼容旧 `userdatas_zh_CN_danbooru.db`），补齐 `--open` 启动器参数支持，补充隔离单测 `test_readonly_danbooru_zh_sqlite_fallback_and_write_guard` 与 `test_cli_accepts_open_flag_for_launcher_cmd`。
- 2026-12-26：建立 MOSS-First 独立技术档案并登记至 `docs/technical/catalog.json`；汇总 2026-12-01~02 原生 Subgraph 工作流 / 27B 规划器与 2026-12-26 架构重构、数据库 v2 契约、单热备+异盘冷备及 8 套回归单测。详见[本次变更记录](../changes/runtime-moss/2026-12-26-moss-first-refactor.md)。
