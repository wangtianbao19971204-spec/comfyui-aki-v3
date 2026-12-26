# 2026-12-26 移除已退休 Anima 与 Krea2 启动入口

- **改了什么**：移除 `snapshot/runtime/启动_ComfyUI_Anima.cmd` 与 `snapshot/runtime/启动_ComfyUI_Krea2.cmd`，更新 `docs/technical/catalog.json` 中 `runtime-independent-services` 的 `implementation` 清单与 `docs/technical/runtime/independent-services.md`，并在 `governance/retired-runtime-paths.json` 登记退休前缀。
- **为什么**：`profiles.json` 已收敛为 4 档 MOSS-First 配置，不再保留 `anima` 与 `krea` 专属启动器。
- **验证什么**：`snapshot.py verify`、`technical_catalog.py check --staged --enforce-changes`、`unittest discover -s tests`、`security_guard.py --staged`。
- **未验证什么**：不触发任何启动脚本或服务重启。
- **回滚依赖**：两个旧 CMD 内容保留于 Git 提交历史。
