# 2026-12-26 · MOSS-First 重构：收敛 4 档装配、独立 LoRA Manager 与 8788 只读伴生站

- **改了什么**：
  - `production_tools/profiles.json` 收敛为 4 档（`production` 12 轻量插件、`moss-minimal` 2 插件、`diagnostic`、`maintenance`），正式从生产白名单移除重型 `ComfyUI-Unified-Prompt-Workbench` 与 `comfyui-easy-use` 等非 MOSS 依赖。
  - `snapshot/runtime/ComfyUI/custom_nodes/comfyui-lora-manager/` 确立为顶层独立版权威，合入 `onFocus`/`allowEmptyBrowse` 空栏浏览补丁，清除 `autocomplete.js` 与 `lora-manager-widgets.js` 中全部 6 处失效 `/library` / `/prompt_selector/` 死端点，新增 `LORA_MANAGER_CIVITAI_DB_DIR` 环境变量支持。
  - 新建零侵入纯只读伴生站 `production_tools/prompt_library_server.py`（`127.0.0.1:8788`，严禁导入 `prompt_selector.py`/`dao.py`，强制 SQLite `mode=ro` + `PRAGMA query_only=ON`）。
- **为什么**：在去 UAP、精简 MOSS 主线冷启动的同时，零写风险地保留 32.7 万条提示词、31.1 万 Tag 与 17.4 万预览图的浏览检索能力。
- **验证与限制**：新增 `test_lora_manager_endpoints.py`、`test_launch_and_profiles.py`、`test_prompt_library_server.py` 与更新后的 `validate_profiles.py`/`test_moss_workflow.cjs` 全部通过；实机 8188/8788 联调在 Phase 3/5 验收。
- **回滚依赖**：历史 Workbench 代码与原配置在主仓前置提交及 Disk 0 冷备完整保留。
