# 工作台 UI、主题与交互

文档修订：2026-12-26。


2026-10-11 更新：原 `anima_control.js` 曾给 UAP 2.9B 提供参考图、四种控制方式、强度和最终预览；高级区保留擦线、分辨率、时段、权重与子图入口。直接编辑子图原节点，异步上传检查当前图/分支/节点身份。擦线旁路同时静音内部输出节点，保存原 mode 后再恢复，防止不用擦线仍读遮罩/导出图片。原生菜单 API 导出及保存重载已在独立 CPU 页面核验；原控件测试 `test_anima_control.cjs` 的范围与限制见 [收据](../../receipts/anima_control_simple_20261011.json)。后续 GPU 实测补齐最终预览目标与原生输出缓存刷新，已按限定范围部署并重启；见 [GPU/部署收据](../../receipts/anima_control_gpu_deployment_20261011.json)。深度模式建议关闭擦线，原默认值保留。

## 代码入口

统一包 `web/` 是外层工作台唯一实现。主要入口：[workbench_shell.js](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/web/workbench_shell.js)、[canvas_write.js](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/web/canvas_write.js)（原单体 `workbench.js` 与 `anima_control.js` 已退休拆分）。主题/图标为 [ui_theme.js](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/web/ui_theme.js)、[ui_identity.js](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/web/ui_identity.js)、[anime.css](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/web/anime.css)。

交互按职责拆分：`modal_focus.js` 处理弹窗焦点，`prompt_target.js` 与 [uap_daily_controls.js](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/modules/ComfyUI-Danbooru-Gallery-V50-GalleryOnly/js/quick_group_navigation/uap_daily_controls.js) 解析真实提示词目标，`pending_prompts.js` 管理待采用内容，`prompt_optimizer.js` 对接已有优化服务，`run_controls.js` 与 `runtime_controls.js` 管理提交反馈、底模快切与运行状态，`control_switches.js`、`control_panel.js` 与 `uap_erase_ui_v2.js` 管理一键控制与擦线，`uap_selfcheck.js` 与 [uap_rewrite_guard.py](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/scripts/uap_rewrite_guard.py) 执行画布写入门禁与自检，`refinement_controls.js` 编辑原节点的细化参数。不要在 UI 再造一份隐形参数状态。

## 交互契约

常用/完整工作台共用真实工作流；窄屏切换输入/结果，进入子图隐藏父导航，返回恢复。生成输入与无下游草稿分开，后者必须明确采用。关闭分支里编辑参数不能自动启用分支。队列回执、执行结束、缓存复用和检测命中是不同状态，不能虚构命中/重绘统计。

提示词优化依赖 prompt-assistant 的配置/请求/取消服务；其没有在用画布节点不代表可移除。模型配套和任务目标校验还由 [工作流档案](workflows.md)说明。

## 验证与限制

基础回归：原 `test_uap_navigation.cjs`、`test_uap_daily_controls.cjs`、`test_uap_compact_widgets.cjs`、`test_uap_standalone_suite.cjs` 与 `test_control_switches.cjs` 随 UAP/Krea2 工作流于 2026-12-26 移除（历史记录保留于 Git 提交历史）。历史 [动漫 UI 交付](../../../snapshot/evidence/20261005_workbench_anime_polish/REPORT.txt)与 [工作流交互交付](../../../snapshot/evidence/20261005_workflow_product_repair/REPORT.txt)分别记录具体覆盖。

修改后用全新页面核对实际 served 文件和磁盘 SHA，检查主题、窄屏、键盘、焦点与提示词保持性。模拟 composition/事件不是物理 IME；浏览器拦截入队不等于 GPU 推理，历史测试数量不是今天自动通过的证明。

## 更新记录

- 2026-12-26：清理已退休的 UAP/Krea2/Anima 布局与验收脚本（`UAP统一工作台说明.md`、`layout_uap_workbench.py`、`tighten_uap_widgets.py`、`arrange_uap_daily_controls.py`、`test_uap_*.cjs`、`test_control_switches.cjs`）；保留 `ComfyUI-Unified-Prompt-Workbench/` 源码目录供 `library-*` 与数据库契约测试引用。详见 [清理说明](../changes/runtime-workbench/2026-12-26-retire-krea2-anima-uap.md)。

- 2026-11-15：升级 `repair_workflow.js` 为 8 个对等独立轻量 UAP 工作流统一提供 `@workflow:<id>` 原生多标签互跳菜单及 `@main` 退休无损回退；在 `uap_daily_controls.js` 为所有含启用 `LoadImage` 的独立流程新增「输入图片」下拉选择与「上传图片」控件；在 `task_activity.js` 与 `runtime_controls.js` 支持纯反推工作流默认激活「提示词反推」页签、「运行当前反推任务」直接入队及 `#1233` 草稿框追加；在 `uap_erase_ui_v2.js`、`workbench_shell.js` 对 `depthControl: false` 的精简 Krea2 抑制缺失控制回退报错卡片与擦线按钮（已完成运行区热部署及 8 流程实页切换与 GPU 核验）。详见[本轮说明](../changes/runtime-workflows/2026-11-15-uap-standalone-workflow-suite.md)。

- 2026-11-15：按独立轻量方案将 `MOSS_精简生产_v1.json` 接入 UAP 外壳（`@workflow:moss` ↔ `@main` 原生多标签无损互跳，`UAP统一生产工作台_v2.json` 零改动）；工作台、常用控制台与提示词检查器完整适配 `Unet Loader (LoraManager)`、`Prompt (LoraManager)`、`EmptyFlux2LatentImage`（MOSS 16 倍数预设）及 `type = moss_image` 说明，排除 `Lora Loader (LoraManager)` 的 `text` 误入提示词目标，开放跨体系显存 `/free` 按钮，并建立 Krea2 ↔ MOSS 底模/编码器/VAE/LoRA 双向防混用与 MOSS `clipStrength = 0` 默认锁定（已完成限定部署与 40 步真实 MOSS GPU 出图核验）。详见[本轮说明](../changes/runtime-workbench/2026-11-15-moss-uap-standalone-isolation.md)。

- 2026-11-15：修复 UAP 常用控制台与工作台内嵌控制在 Krea2 / 指令编辑分支下主正向提示词缺失问题（支持沿输入连线回溯上游 `CR Prompt Text.prompt`、排除 `ShowText|pysssss` 等只读节点、优先绑定 `[00W-1]` / `[00W-1N]`，兼容 `WeiLinPromptUI` 与 `Krea2EditGroundedEncode` 及 V3 `COMBO` `/object_info`）；增强 `runtime_controls.js` 底模目录前缀家族拦截（禁用异构 `moss\` 底模）；同步阶段 1~3.2 前端（`canvas_write.js`、`uap_erase_ui_v2.js`、`uap_selfcheck.js`、`uap_rewrite_guard.py`）并退休旧单体 `workbench.js` / `anima_control.js`；实机全按钮与 Krea2 四条 GPU 链路点检同步修复「待用列表 · 组合预览」`openPending` 空引用竞态、`run_controls.js` 在 ComfyUI `0.42.0` `/jobs` API 下 `item.id` 中断识别及 `uap_daily_controls.js` 嵌套 `mount()` 释放状态恢复。详见[本轮说明](../changes/runtime-workbench/2026-11-15-krea2-uap-prompt-and-workflow-sync.md)。

- 2026-10-25：提示词库改 SQLite 权威存储（WAL + `synchronous=FULL`），读模型/API/语义不变，data.json 降级为按需导出快照；单条编辑只提交 1 行 + revision 小事务（**中位 1.59 ms**，原 ~1033 ms 且不再随库增长），批量事务化并事务前 backup；后台自动导出/备份 + 行级 journal + `store-status` 告警；迁移 8.81 s/逐字段 equal，启动加载 2.17–2.71 s；`UW_LIBRARY_STORE=json|sqlite` 灰度；snapshot/restore 将 library DB 纳入 SQL dump。测试 188 OK/1 skip，详见[说明](../changes/runtime-workbench/2026-10-25-library-store-sqlite.md)。本轮未部署生产。

- 2026-10-25：工作台交互第二轮：Tag 子串搜索/自动补全走 trigram FTS 缓存库（q=hair 178→18.6 ms、complete 168.6→19.5 ms、空结果 326→3.9 ms；1–2 字符仍回退旧 LIKE）；正文编辑后走单行增量 index patch，保存后首次 index 3.0–3.5 s→<0.1 s、prompts 1.1 s→0.13 s，不再触发整库 warm。Tag 语义 165 组 query 逐字段 0 mismatch、编辑后结构与全量重建 ALL EQUAL；测试 156 OK/1 skip，详见[第二轮说明](../changes/runtime-workbench/2026-10-25-interaction-round2.md)。本轮未部署生产。

- 2026-10-24：工作台交互延迟优化：单条提示词编辑保存复用已解析缓存并跳过整库 warm（3.9–5.2 s→0.8–0.9 s，可补丁写后首次 index 0 ms）；Tag 面板加表达式索引/派生表并按真实缓存键预热默认视图（shape 首次 508→6.5 ms、q 搜索 189→11.5 ms）；缩略图管线 1.64×、16 张首屏 3.14×。测试 138 OK/1 skip，完整数据与边界见[交互延迟优化](../changes/runtime-workbench/2026-10-24-workbench-interaction-latency.md)。本轮未部署生产。

- 2026-10-24：词库与 Tag 预热移出插件导入期：派生 `_semantic` 按 `id+binding` 持久化（msgpack+zstd），热启动只重算变更行；Tag 目录树按 revision 缓存落盘，并删除 5 次与真实请求缓存键不符的 `page()` 全表预热。单测与隔离 A/B 见[启动期零重活与派生语义缓存](../changes/runtime-workbench/2026-10-24-startup-warmup-cache.md)。本轮未部署生产。

- 2026-10-14：新增 UAP 与独立 01/02/03 共用的「控制与擦线」开关；自动启用控制来源，直接打开原生蒙版编辑器，空选区提示，并保持切分支/重载状态。操作与验证边界见[本轮说明](../changes/runtime-workbench/2026-10-14-control-one-click.md)。

- 2026-10-11：主工作台与修复页的任务选择器均将丝袜纹理修复排在 2× / 4× 放大之后，提示先精修、放大，再导入最终尺寸图片补纹理。仅调整入口顺序和说明，工作流切换与运行参数保持；验证和部署记录见[工作流说明](workflows.md)。

- 2026-10-10：新增独立修复入口、专用控制台及任务类型。两处选择器共用 `web/repair_workflow.js`，实际打开独立图并保留旧标签状态；修复页隐藏无关提示词任务。详见[独立修复流程](../changes/runtime-workflows/2026-10-10-stocking-repair.md)。

- 2026-10-07：最终隔离回归修复测试中退休插件目录与单条 import 假设，统一读取主仓 modules；导航 fixture 补现行阶段/控件契约，常用控制台调用真实共享写入 helper。融合测试保留 LoRA 零 CLIP/锁、异步提示词与过期目标校验，并覆盖 UAP 零/多目标拒绝、唯一目标成功、普通广播及禁用目标保持。测试修复不部署界面或修改正式工作流，来源网页、物理 IME 与 GPU 仍须独立验收。

- 2026-10-06：经用户明确请求，将网页桥接、UAP 清理与维护保护共 11 文件部署到运行区，保留启动参数重载后端。真实收件、正负方向采用/序列化/撤销、新版 UAP 实页加载与三份执行源码摘要通过；五模块就绪、队列为空、保护范围与数据库逻辑内容保持。Chrome 油猴安装、五站当前网页 GM 发送及生产整页刷新仍为单独边界，见[运行区部署收据](../../receipts/browser_live_deployment_20261006.json)。

- 2026-10-06：随网页桥接迁移，现行 UAP v2 和权威模板清理图内旧接收部件，网页提示词经工作台待采用区处理；保留 PixAI 反推及原参数，见[工作流专项说明](workflows.md)。

- 2026-10-06：新增独立网页临时来源及页面接收器，正负稿保留原文、编辑和既有目标复核/撤销；服务暂存与领取确认另见 [网页桥接](browser-import.md)。本次候选不等于线上已安装/部署，验证边界以该功能收据为准。

- 2026-10-05：补入 [主题交互测试](../archive/benchmark_reports/2026-10-04_part_refinement_pipeline/runs/20261005_workbench_anime_polish/test_candidate.cjs)与 [浏览器回执](../archive/benchmark_reports/2026-10-04_part_refinement_pipeline/runs/20261005_workbench_anime_polish/browser_acceptance.json)；[M9 测量实现](../archive/benchmark_reports/2026-10-02_workbench_hourly/runs/20261002_214157/browser_measurement.js)、[生命周期采集](../archive/benchmark_reports/2026-10-02_workbench_hourly/runs/20261002_214157/lifecycle_collector.js)及 [历史浏览器验收](../archive/benchmark_reports/2026-10-02_workbench_hourly/runs/20261003_015012_R1_autonomous/UI_FINAL_ACCEPTANCE.json)用于接手。未携带的基线、fixture、浏览器轨迹仍依赖仓外原件，不把本轮归档叫作重新 UI/物理 IME 验收。

- 2026-10-05：保留彩色动漫主题、轻量图标和布局；登记常用参数、任务状态、弹窗及结果交互的真实实现与验收边界。


## 2026-10-10 丝袜修复入口提示

修复面板补充完整双腿选区、袜口／足部／遮挡修边、摩尔纹深度要求与试验性油光的使用提示。只改说明，导航、编辑器按钮、运行拦截和现有参数保持；工作台相关回归及实际双输出复验见[工作流更新](../changes/runtime-workflows/2026-10-10-upstream-effects.md)。本轮未部署生产。
