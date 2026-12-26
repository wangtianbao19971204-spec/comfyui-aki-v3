# 2026-12-26 清理已退休 Krea2 / Anima 插件与训练 Forge 快照

- **改了什么**：移除 `snapshot/runtime/anima_lora_forge/`（820 文件）、`snapshot/runtime/character_lora_forge/`（32 文件）、6 个已退休自定义节点（`ComfyUI-Anima-2.9B-loraPatch`、`ComfyUI-Anima-LLLite`、`ComfyUI-Anima-LoRA-ControlNet-Patch`、`comfyui-anima-tools`、`comfyui-krea2-controlnet`、`comfyui-krea2edit`，共 39 文件），以及 `production_tools/` 下 10 个仅面向 Krea2/Anima 控制的维护脚本。
- **为什么**：使主仓 `maintenance/comfyui` 收敛为纯 MOSS-First 代码基线，保留 ComfyUI 0.42.0 上游核心与 `ComfyUI-Unified-Prompt-Workbench/`（供 `library-*` 与 DB 契约测试引用）。
- **验证什么**：待统一跑通 `project.py seal`、`snapshot.py verify`、`database/tools/contract.py check --against-snapshot`、`technical_catalog.py check --staged --enforce-changes`、`model_sources.py check`、`unittest discover -s tests` 与 `security_guard.py --staged`。
- **未验证什么**：本次仅清理主仓源码与本地目录，不操作运行区、不启动服务或提交 GPU 任务。
- **回滚依赖**：历史源码与收据保留于 Git 提交历史、`docs/technical/archive/` 与 `docs/receipts/`；`snapshot/manifest.json` 通过 `project.py seal` 记录 `removed_sources`。
