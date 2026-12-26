# 2026-12-26 · MOSS-First 重构：0.42.0 核心保住 27 行守卫与环境变量防脑裂

- **改了什么**：
  - 将 ComfyUI `0.42.0` 核心源码合入 `snapshot/runtime/ComfyUI/`，并强制保留 `ComfyUI/main.py` 顶部 27 行 `AKI_HUISHI_PROFILE` 受控启动守卫（防止合并 `upgrade/comfyui-core-042-20261114` 时零冲突静默覆盖）。
  - `production_tools/huishi_adapter/runtime_start.py`：在 `apply_gui_profile()` 校验通过返回前通过 `environ.setdefault` 注入 `LORA_MANAGER_SETTINGS_DIR`、`UW_LIBRARY_STORE=sqlite`、`WEILIN_USER_DATA_DIR`，失败路径保持零修改。
  - 更新 `tests/test_huishi_runtime.py`（16/16 通过）并新增 `tests/test_huishi_main_guard.py`。
- **为什么**：避免绘世启动器、命令行 `launch.py` 与开机自启 VBS 在 C 盘 `AppData` 与 G 盘 `online-dbs` 之间产生双写脑裂。
- **验证与限制**：单元测试通过；部署运行区 `runtime_start.py` 时须同步刷新 `production_tools/huishi_adapter/entry.local.json` 的 `runtime_start_sha256` 并实测绘世启动。
- **回滚依赖**：保留原 `entry.local.json` 备份与 `G:\ComfyUI-local\validation\huishi-launcher-20261008\` 日志父目录。
