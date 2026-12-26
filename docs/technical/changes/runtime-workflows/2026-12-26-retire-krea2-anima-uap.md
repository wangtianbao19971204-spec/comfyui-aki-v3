# 2026-12-26 清理已退休 Krea2 / Anima / UAP 工作流、模板与验收脚本

- **改了什么**：
  - 移除 `snapshot/runtime/ComfyUI/user/default/workflows/` 下 16 份 Krea2/Anima/UAP 工作流（`Anima_推荐版_*` 3、`Krea2_*` 3、`▶▷Krea2-高清生图优化流(整合).json`、`UAP统一生产工作台_v1/v2.json`、`生产套件_01/02/03_*`、`生产扩展_04/05/07/10_*`）。
  - 移除 `snapshot/runtime/production_tools/templates/` 下 9 份对应模板。
  - 移除 `merge_unified_workflow.py`、`validate_uap_workflow.py`、`build_uap_standalone_suite.py`、`simplify_anima_control.py`、`connect_standalone_krea2_control.py`、`test_uap_browser_retirement.py`、`tests/test_anima_control_workflow.py`、`tests/test_standalone_krea2_control_workflow.py`、`tests/fixtures/anima_control_before.json`、`tests/fixtures/krea2_control_before.json`。
  - 保留 `MOSS_模块化生产_v1.json`、`MOSS_指令编辑_v1.json`、`MOSS_精简生产_v1.json`、`生产扩展_丝袜纹理修复.json`、`工具_图片反推_提示词提取.json`、`生产扩展_06/08/09_*`、`生产套件_99_释放模型显存_v2.json` 及 7 份仅蒙版检测/实验工作流。
- **为什么**：收束主仓为纯 MOSS-First 工作流体系，消除指向已删插件与模型的过期模板和失效测试。
- **验证什么**：`technical_catalog.py`、`snapshot.py verify`、`model_sources.py check`、`unittest discover -s tests`、`security_guard.py --staged`。
- **未验证什么**：未改动运行区，不重启服务或运行 GPU。
- **回滚依赖**：历史工作流和脚本留在 Git 提交历史；`docs/receipts/` 与 `docs/technical/archive/` 保持原样。
