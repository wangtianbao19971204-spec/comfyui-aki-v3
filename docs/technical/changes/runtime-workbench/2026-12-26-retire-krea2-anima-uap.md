# 2026-12-26 清理已退休 UAP 工作台脚本与旧测试

- **改了什么**：移除 `snapshot/runtime/production_tools/` 下的 `UAP统一工作台说明.md`、`layout_uap_workbench.py`、`tighten_uap_widgets.py`、`arrange_uap_daily_controls.py`、`test_uap_compact_widgets.cjs`、`test_uap_daily_controls.cjs`、`test_uap_navigation.cjs`、`test_uap_standalone_suite.cjs`、`test_control_switches.cjs`，并同步更新 `docs/technical/catalog.json`（移除死路径，示例改指 `MOSS_模块化生产_v1.json` 与 `workbench.md`）与 `docs/technical/runtime/workbench.md`。
- **为什么**：UAP 工作流与 Krea2/Anima 模板已退休清理，对应布局/测试脚本失去依赖目标；保留 `ComfyUI-Unified-Prompt-Workbench/` 目录供既有 `library-*` 与数据库契约测试引用。
- **验证什么**：见全仓门禁检查（`snapshot.py verify`、`technical_catalog.py check --staged --enforce-changes`、`unittest discover -s tests`、`security_guard.py --staged`）。
- **未验证什么**：不涉及前端实页或 GPU 验证。
- **回滚依赖**：原脚本与工作流均保留于 Git 历史提交中。
