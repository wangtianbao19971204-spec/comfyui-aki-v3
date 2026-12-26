# 已知问题与验收边界

此页按 **ComfyUI 0.42.0+ MOSS-First 现行边界** 与 **0.33 / UAP 历史验收记录** 两部分分层维护；历史收据保留原始现场事实，不互相覆盖，也不把静态检查或历史 PID 当作当前实时通过证明。

---

## 第一部分：ComfyUI 0.42.0+ MOSS-First 现行边界（2026-11 ~ 2026-12）

- **单机/隔离验证边界**：2026-12-26 MOSS-First 重构覆盖 4 档 `profiles.json`、独立 `comfyui-lora-manager`、原生 Subgraph 工作流（`MOSS_模块化生产_v1.json` / `MOSS_指令编辑_v1.json`）、`ComfyUI-MOSS-27B-Planner`、`rgthree` Subgraph 补丁、只读提示词库浏览器 `prompt_library_server.py`（8788）、数据库 v2 契约、在线单热备/健康审计/异盘冷备工具与 8 套新回归单测；源码测试通过不自动等同于生产服务重启或 GPU 批量出图验收。
- **独立插件与历史 Workbench 互斥**：`ComfyUI-Unified-Prompt-Workbench` 内嵌了一份历史 `comfyui-lora-manager`；现行 4 档配置严禁将 Workbench 与独立 `comfyui-lora-manager` 同时启用，否则路由、侧车缓存与前端补全会发生冲突。历史 `comfyui-easy-use` 已从全部 profile 移除。
- **本地 27B 规划器显存接力与视觉投影器**：`ComfyUI-MOSS-27B-Planner` 在 32 GB 显存上需与 MOSS 采样互斥驻留（默认先卸载 ComfyUI 显存、生成后即关闭 `llama-server.exe`）；`_resolve_mmproj` 对未识别的纯文本 GGUF 返回 `None` 而不静默错挂其他模型的 `mmproj`，若接入参考图且未匹配到对应 `mmproj` 会显式报错提示选择。
- **在线数据库解耦与旧快照边界**：实时 `library.sqlite3`（schema v2，含 `library_journal`）与 `userdatas_zh_CN_tags.db`（16 表 / 15 索引 / 33 触发器）已演进超出 2026-10-05 的 `snapshot/library/` v1 分片；`database/contract.json` v2 将二者标为 `snapshot_mode: "external"`（同时保留对 v1 历史 11 表 `tags` 快照的兼容校验）。严禁用历史 SQL 分片反向覆盖在线数据库；热备与冷备依赖 `scripts/backup_online_dbs.py` 与 `scripts/cold_archive_cross_disk.ps1`。
- **只读提示词服务（8788）与知识站（8787）**：`prompt_library_server.py` 严格只读（`mode=ro` + `PRAGMA query_only=ON`），不提供在线编辑、写回或缩略图即时生成；缺失缩略图回落到原预览图。
- **已清空 Krea2 / Anima 权重**：运行区 Krea2 与 Anima/Qwen 权重已清理，`snapshot/inventory/model_sources.json` 如实记录其 `observed_present: false` 并保留历史捕获条目；历史 UAP / Krea2 / Anima 工作流若在现机直接运行会因底模或 LoRA 缺席而报错，保留仅供追溯，不代表当前可无缺运行。
- **绘世启动守卫依赖 `main.py` 前 30 行**：上游升级 ComfyUI 本体时容易覆盖 `ComfyUI/main.py` 顶部的 `AKI_HUISHI_PROFILE` / `apply_gui_profile` 钩子，现已由 `tests/test_huishi_main_guard.py` 守卫，但每次升级本体后仍须核验实际启动链。
- **丝袜纹理插件上游测试差异**：2026-10-31 同步上游 `c38be2fe` 后，作者新增的 `tests/test_glint_position.py` 在本机 numpy 2.3.2 / scipy 1.17.0 下有 11 项几何阈值断言落入保守回退分支（不抛错、不影响出图，见[同步说明](technical/changes/runtime-stocking-texture/2026-10-31-upstream-oil-gloss.md)）。
- **本机依赖缺口（沿用）**：`triton` 缺失使 `ComfyUI-RMBG` 的 `SAM3Segment` 未注册（日常 `BiRefNet_lite` 抠图不受影响）；部分第三方插件在冷机首次导入时仍可能尝试 `pip install`，裸机迁移前须先预装依赖。

---

## 第二部分：ComfyUI 0.33 / UAP 历史验收边界（2026-10 归档参考）

以下保留 2026-10 基线与 2026-10-07 ~ 10-14 UAP 阶段验收记录，供追溯旧流程与历史收据使用。

- 当时动漫配色 UI 已通过三主题、三尺寸、常用/完整工作台与选择器的有边界验收；这是 UI 结果，不是图像质量证明。
- 真实推理验收曾完成 12/12 后端执行；其中 ext05 裁剪回贴存在背景矩形/横带，ext07 扩图存在接缝与地面过渡问题，尚未完成无缝画质修复。
- 2026-10-07 [最终验收](receipts/final_workflow_acceptance_20261007.json)：初轮 Krea2 生产／完整与编辑三例后端成功却全黑；同服务清除模型和执行缓存后三次相同闭包补测有效。原因仍限于运行状态关联，未定位具体缓存层，尚未认证混合模型稳定性。A1 背向样例没有脸／眼独立效果；A29 手阶段同时改变脚区；裁剪融合与扩图接缝也未完成画质修复。不能据后端 15/15 成功宣称全工作流通过。
- 单个中性样例和种子的通过不保证跨场景、多种子、任意 LoRA、并发或大批量可靠。
- 后续[未通过项核验](receipts/workflow_failure_verification_20261007.json)共 24 次后端成功、73 张指定输出（包含空蒙版），不表示全项画质通过。Krea2 三组显存对照结果逐像素相同，初轮黑图未复现，根因未知；A29 手部误动脚已定位为 YOLO 检测框误纳裸脚区，尚未修复；05 裁剪边缘融合质量未认证，07 扩图竖接缝仍在 VAE 解码前出现。
- 2026-10-07 新页面检查发现 Impact-Pack 手动 SAM 编辑器仍静态引用 `extensions/core/clipspace.js`，当时前端 1.49.6 对此地址返回 404；影响旧手动编辑 UI，不等同于后端 Detailer/SAM 推理失败。
- VNCCS 姿势节点在创建／恢复页面时会自动刷新在线仓库元数据并写 `PoseLibrary/repositories.user.json`；保留现场同步状态，不用 Git 冻结件覆盖。
- raw Tag 与 `codex-*` 资料的主题消费者契约仍有独立维护范围；不要利用相似正文自动跨身份合并。
- 2026-10-06 隔离冷启动（物化新树 + 备用端口 + 25 个历史生产插件）5/5 模块、76 节点、1,939 节点类型、队列 0/0，见[隔离启动收据](receipts/isolated_boot_20261006.json)；仍不代表新机器完整冷装或 GPU 画质验收。
- 2026-10-11 历史 Anima / Krea2 擦线与分支模式表记录：
  - `LoadImage` 仅从 alpha 通道生成 MASK（`1 - alpha`），无 alpha 的 RGB 遮罩导致合成空操作，须使用带透明区的 RGBA 遮罩（如编辑器保存的 `clipspace-painted-masked-*.png`，长期使用建议复制到稳定 `input/` 路径）。
  - 旧 UAP 切分支时 `extra.uap_workbench.branches[].modes` 优先于节点自身 `mode`，且 `DazzleSwitch` 在 `priority` 模式下对静音输入会静默回退不报错。
- 2026-10-14 整套工作流复验（见[整套审计收据](receipts/full_suite_audit_20261014.json)）：43 次生产实跑（含 9 次 warm）+ 6 个控制图闭包用例，验证了 a1/a29/k2 的 `control → erase → reclosed` 往返与手/脸/眼命中与 no-hit；部分引导仍有红色伪影，独立 04 过曝、05 边缘融合、07 扩图接缝仍是画质限制。

对应历史原始 UI/工作流/推理收据保存在 `snapshot/evidence/`。
