# 丝袜纹理节点与引导编辑

文档修订：2026-11-15。

## 当前上游同步（2026-10-31，导出更新 2026-11-15）

当前 pin 为 `c38be2fe1d3f0b9d768edc78f1ee35ebf6118186`，较 `204a1b8` 前进 5 个提交：油光高光路径稳定化（新增 `_glint_position`／`_oily_absorption`）、导出新增「仅纹理」的 Linear Light 层、界面大小 100–175%、引导导出按写入时的撤销令牌标记已保存且区域名唯一、会话格式升到 2。31 份上游依赖仍按 Git 原始 blob 保存，MIT 原件不变；本地适配继续独立维护。使用与本轮实际验收见[油光路径与仅纹理导出同步](../changes/runtime-stocking-texture/2026-10-31-upstream-oil-gloss.md)及[收据](../../receipts/stocking_upstream_sync_20261031.json)。2026-11-15 同步更新独立插件导出白名单（补入 `test_upstream_rendering.py`、`test_upstream_studio.py`、`test_highlight_update.py`）与两份公开说明模板，用于导出更新独立公开仓 `stocking-texture-comfyui`。

本地适配两处，节点接口与工作流不变：`guide_fields.solve_v` 改为返回 `None` 后，`engine.solve_geometry` 用去掉隔开线重解一次来区分「隔开线遮住走向约束」与「本就没有可用走向」，保留原提示；完整编辑器接入界面大小，取值由 `studio_store.UI_SCALES` 约束，`studio_assets.page` 写入 `<html style="--k: …">`，`studio_api` 新增 `POST /api/ui-scale`（非法值 400 且不改已存偏好，其它方法 405）。引导导出改用 `export.export` 的 `saved` 令牌。两份新原件位于 Git 忽略的 `custom_nodes/` 下，须显式 `git add -f` 纳入。

新增回归入口为 `tests/test_studio.py` 的界面大小与仅纹理断言、`tests/test_nodes.py` 的无走向不误报隔开线断言，以及 `tests/test_request_contract.py` 的新路由登记。作者自带测试 568 通过、52 跳过、11 失败，失败全部在其新增 `test_glint_position.py` 的接轨断言（本机 numpy／scipy 低于作者固定版本，走保守分支返回原路径，不影响出图）。

## 上一轮上游同步（2026-10-25）

该轮 pin 为 `204a1b8e36dabb0ca11aa3720113be17877fa245`，较 `bcc4e89` 前进 3 个提交：亮点改为默认关闭的总开关并折叠其滑杆，「标出问题」移到纹理减弱面板，预设下拉隐藏空的占位项，服务端钉住 `.js`／`.json`／`.css` 的 MIME 以压过 Windows HKCR 覆盖。29 份上游依赖仍按 Git 原始 blob 保存，MIT 原件不变；本地适配继续独立维护。

本地适配三处，节点接口与工作流不变：原渲染节点继续以三个亮点滑杆为唯一开关（参数内固定开启）；PSD 手绘亮点层同样固定开启；`studio_store.clean_look` 只在缺少 `sparkle_on` 键时按「有亮点量即开启」迁移旧草稿与旧预设，键存在时尊重开关。使用与验收见[亮点开关同步](../changes/runtime-stocking-texture/2026-10-25-upstream-sparkle-switch.md)及[收据](../../receipts/stocking_upstream_sync_20261025.json)。

新增回归入口为 `tests/test_studio.py` 的旧数据迁移断言。`test_nodes.py`、`test_upstream_rendering.py`、`parity_matrix.py`、`compare_upstream.py`、`feature_acceptance.py` 的亮点用例改为显式开启开关，并新增关闭对照；否则开关上线后这些用例会静默空转。

## 上一轮高光与走向同步（2026-10-16）

当前 pin 为 `bcc4e89d7319ca59f521dd1c5557db457cde6d92`，较 `e6aeaeb` 前进 13 个提交。新增默认关闭的高光粒子、默认开启的纹理减弱开关、手绘走向中心线平滑，以及摩尔纹面积从鼓起顶部向外展开的调整。本地同步逐层渐隐参数和带种子的粒子随机场，并保留严格写入校验及损坏已存纹理设置的恢复能力。schema 2、现有节点接口、工作流、UAP 次序与用户资料均保留，使用与验收见[高光与走向同步](../changes/runtime-stocking-texture/2026-10-16-highlights-and-guides.md)及[收据](../../receipts/stocking_highlights_sync_20261016.json)。

新增回归入口为 `tests/test_highlight_update.py`。默认高光关闭，不会自动给旧工程增加高光；纹理减弱保持原先的抗混叠渐隐。上游曾尝试后撤回的通用白丝高光支持不属于本次新增能力。

## 上一轮多层同步（2026-10-14）

当前 pin 为 `e6aeaebd0410301f4db61034db1b1c592eeb57d4`，相对上一 pin 前进 11 个提交。完整编辑器接入最多四层纹理、每层独立参数、自动 100%／独立份额、浏览器预设文件导入导出及独立纹理撤销历史。29 份上游依赖仍按 Git 原始 blob 保存，MIT 原件不变；本地适配继续独立维护。使用与本轮实际验收见[多层纹理同步](../changes/runtime-stocking-texture/2026-10-14-upstream-multilayer.md)及[收据](../../receipts/stocking_upstream_sync_20261014.json)。

新回归入口为 `tests/test_upstream_rendering.py` 和 `tests/test_upstream_studio.py`。本地额外修复首层独立份额的上游缓存遗漏，并在参数裁剪前拒绝非有限值；旧 schema 2、现有素材与用户预设保持。此更新没有新增 PSD 纹理参数保存，上游相关尝试已撤回。

## 上一轮固定来源恢复与边界（2026-10-14）

该轮恢复的上游固定为 `e72a262bd917924bc82d45f19992344f2680a303`，恢复来源见该轮变更说明；[UPSTREAM.json](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/UPSTREAM.json) 已随该轮同步更新为文首的新 pin 与逐文件 SHA256。29 份原始依赖置于 `upstream/stocking/`，MIT 许可原件保存在 [upstream/LICENSE](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/upstream/LICENSE)；`vendor/` 现仅保留本地命名空间与 i18n 适配。原始 `server.py` 随固定来源保存，但不启动上游服务器。后续固定来源核对使用 [sync_upstream.py](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/sync_upstream.py)，不使用旧历史脚本覆盖运行区。

该轮从主维护仓固定提交 `e29e7741eabe9b235ba907483969a073de3f9a8d` 接纳插件 78 个文件 blob；来源为[维护 PR #16](https://github.com/wangtianbao19971204-spec/comfyui-aki-v3/pull/16)，该轮核验时仍为 open、未合并。恢复范围为 13 份修改、34 份新增及 19 份旧 vendor 文件退休，旧来源保留在主 Git 历史。该版本包含 Issue #3 的 `seams`／`snap` 校验和透传、ping 派生版本与草稿／导出保留保护，详见 [Issue #3 固定源码接纳与漂移修复](../changes/runtime-stocking-texture/2026-10-14-issue3-source-recovery.md)。

新增合同入口为 [test_issue3.py](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/tests/test_issue3.py)、[test_request_contract.py](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/tests/test_request_contract.py) 和 [test_retention.py](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/tests/test_retention.py)。该轮 CPU 完整集收集 78 项，其中 76 项通过、2 项显式 CUDA 验收跳过；前端 17 项通过，导出合同 6 项通过，独立修复工作流 CJS 回归通过。原作者另有 52 项依赖私有样图的测试跳过，不能计为通过；作者演示逐项页面及图片矩阵仍须独立验收。

独立插件导出使用 [导出说明模板](../../../snapshot/runtime/production_tools/stocking_independent_README.md)，上游投稿沿用 [投稿模板](../../../snapshot/runtime/production_tools/stocking_upstream_README.md)。导出器核对原始依赖与许可，并分别记录当前依赖 pin 和既有 `f74c8ac` 展示素材来源；工作流继续保持“先放大、后纹理修复”。该次源码恢复阶段仅接纳维护源码并同步目录／文档，没有写运行区、重启或生图；历史部署、GPU 与页面收据不替代该阶段验收。当前多层同步的 GPU、实页及生产验收以文首链接和该轮收据为准。

## 既有设备与效果记录（2026-10-10—11）

完整编辑器新增默认 GPU 的 CPU/GPU 设置，覆盖 SAM、深度和走向求解；离开或关闭最后一个活跃编辑器后清空专用模型与图像特征缓存，推理中离开则在本轮结束后回收。GPU 求解保留作者算法与 CPU 回退，使用独立显存池。依赖、调度、内存回收与验收边界见 [设备设置与模型释放](../changes/runtime-stocking-texture/2026-10-11-device-and-release.md)。

此前 SAM 点选与内置深度的 GPU 优化已于 2026-10-11 合并并部署到正式 8188 实例，完成真实页面点选与深度检查；仍沿用完整 FP32、CPU 模型缓存和最多四份图像特征缓存。历史速度、误差和调度边界见 [GPU 点选优化](../changes/runtime-stocking-texture/2026-10-10-gpu-selection.md)。本轮设备选择及离开卸载的生产状态单独记录。

2026-10-10 效果更新时固定上游为 `f74c8ac0190ec43b2cdfcb13db86f35a83283311`，接入作者新增摩尔纹和新版油光。旧工作流默认关闭摩尔纹；开启且强度非零时需要深度，导出与节点执行均检查就绪状态。旧渲染节点新增三个末尾可选输入，油光传递求解器的遮挡连接；完整编辑器继续复用原版界面。见[新版效果与展示复核](../changes/runtime-stocking-texture/2026-10-10-upstream-effects.md)及[本轮收据](../../receipts/stocking_texture_upstream_refresh_20261010.json)。**该次效果更新未部署生产。**

展示复核纠正了旧局部选区不完整、交叉处分区过直的问题；这些旧图仅保留为功能回归输入，不作为 fork 展示成果。用户随后要求更新公开图片，三张完整选区对照经再次复核后纳入精确发布清单；维护仓只保存摘要与导出规则，实际图片留在仓外并作为 fork 展示制品导出。见[展示发布说明](../changes/runtime-stocking-texture/2026-10-10-reviewed-showcase.md)。像素与原版一致不代表选区正确或视觉效果合格。

原独立软件的完整功能清单、逐项验证及主机适配差异见[全部功能验收](../changes/runtime-stocking-texture/2026-10-10-complete-acceptance.md)。新增[独立修复工作流](../changes/runtime-workflows/2026-10-10-stocking-repair.md)，无需向已有图插节点。

弯腿真实操作、作者演示逐项映射及上游投稿导出边界见[弯腿与上游投稿验收](../changes/runtime-stocking-texture/2026-10-10-bend-upstream.md)。本次只新增验收/导出工具，不代表再次生产部署。

公开 fork 的中英首页、作者归属、改动/测试入口及展示设置范围见 [fork 首页说明](../changes/runtime-stocking-texture/2026-10-10-fork-presentation.md)。文档由主仓模板导出，原版说明完整保留。

## 完整编辑器扩展（2026-10-10）

以下记录 2026-10-10 的扩展与限定验收。当时新增 `StockingTextureStudio`（丝袜纹理 · 完整编辑器），保留原有引导／渲染节点和工作流；当时固定上游更新至 `6c0c620d1bfa6a2c2691cb2313e928d9c7244ee5`，新“线圈”也加入原渲染节点。完整编辑器复用该提交的 Document、PSD 与静态界面，独立文档实例通过 ComfyUI 的同源 `/stocking_texture/studio` 路由接入，不启动原桌面服务器或安装器。

唯一适配实现为插件内 `studio.py`、`studio_api.py`、`studio_assets.py`、`studio_store.py`、`studio_models.py`、`studio_nodes.py` 和 `web/stocking_studio.js`。原版代码和静态资产逐文件 SHA 保存于 `UPSTREAM.json`。本地 i18n 适配改为请求作用域，PSD 同时识别中英文层名。新增范围涵盖线圈、预设保存／覆盖／删除／撤销载入、SAM 小中大、画笔／橡皮、拆分／合并／贴线、镜像、擦除自动墙、PSD 合成图及引导往返／手绘亮点层、内置深度、实时整体／分屏／100%／200%／问题图及求解横纹、双语和草稿恢复。

工作流保存 schema 2 注释与压缩位蒙版，原图和深度为 `input/stocking_studio/assets` 下 SHA256 命名的不可变素材；预设、草稿和导出在当前 ComfyUI 用户的 `stocking_texture` 目录。导出通过浏览器下载，不能传入任意服务器文件路径。编辑自动存草稿，只有“应用到节点”修改工作流；文档、预设和像素资料均不进入 Git。最多 4 个同时打开的编辑器、每图最多 2400 万像素／32 部位。完整编辑器单图处理，原节点继续支持批量／软 MASK。

SAM 使用现有 ViT-B；深度固定为官方 Depth Anything V2 Small HF 的 `5426e4f0f36572d16453bbda7a8389317b1bef99`。模型路径通过 ComfyUI 的 `sams`、`stocking_texture` 模型目录解析，不在导入时加载模型或联网，代码不会自动下载。以下是最初 CPU 版本的历史验收，现行 GPU/CPU 缓存策略见文首：40 项 Python 合同和 17 项前端回归通过；三张真实图（白丝弯腿、黑丝交叉腿、近黑站姿）的实际 SAM 三档候选与独立原版完全相同，深度最大误差为 0。完整编辑器启用实际深度、关闭暗部适配时，三图 × 六样式整图／裁剪／缩略及裁剪问题图共 18 例逐像素相同。旧两节点六样式另跑 117 例真实输入和 912 例颜色／姿势控制。隔离实页已实测点选、笔刷／橡皮撤销、求解、线圈、预设保存／载入／撤销载入、100%／200%／问题预览、应用确认、工作流保存重载执行和 PSD 下载重开。该轮已完成限定生产部署与实页验收，见[完整编辑器收据](../../receipts/stocking_texture_studio_20261010.json)：33 个插件路径与 3 个深度文件写入，51 个插件文件哈希一致，原启动器重启后 5 模块／76 节点就绪。生产页完成 4 次执行；应用后的 3 份成品与实时预览逐像素一致，实际变化 104798 像素。正常工作流列表重新打开通过。部署前保留 5 份一致数据库副本，重启后的逻辑内容一致；既有工作流未覆盖，WAL 运行变化保留。隔离进程已清理。

## 原有两节点的职责与来源

在成图上求解受用户引导的织物坐标并叠加纹理，与底模无关。唯一实现为 [插件目录](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/)，[nodes.py](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/nodes.py) 负责节点／张量与临时预览，[engine.py](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/engine.py) 负责 JSON、区域、同步求解和渲染，[前端](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/web/stocking_texture.js) 负责各节点独立的模态编辑器。

初版上游提交为 `ad4cc92de86021f20bedcf9de5b27ec0ae574184`，当时八个 `vendor/*.py` 原样保存；当前已迁移到文首所述 `upstream/stocking/` 布局，来源及哈希见 [UPSTREAM.json](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/UPSTREAM.json)。`vendor/i18n.py` 是本地无状态格式化适配，非上游原件。保留 MIT 版权／许可，不携带作者示例图、模型或安装器。

## 节点与数据契约

| 节点 | 输入 | 输出 |
|---|---|---|
| `StockingTextureGuides` | IMAGE、guides_json、可选 MASK | 原图、部位 MASK、规范引导 STRING；临时预览 UI |
| `StockingTextureRender` | IMAGE、guides_json、样式／参数／seed、可选 MASK 与 depth IMAGE | 成品 IMAGE、RGBA 透明图层 IMAGE、图层透明度 MASK、问题标记 IMAGE、说明 STRING |

IMAGE 为 `[B,H,W,3/4]`、MASK 为 `[B,H,W]`，float 0–1。外接 MASK 与 depth 可广播单张，否则批次数一致；不自动缩放。MASK 的 1 是覆盖，图层透明度的 1 是不透明；LoadImage 的反向 alpha 需按用途显式反转。成品保留输入第四通道，透明图层固定 RGBA，可直接接 SaveImage。PNG 的 8 位保存有量化误差，节点内 float 图层叠到 RGB 底图的复合误差验收上限为 1e-7。对于非不透明 RGBA 底图，source-over 会提高 alpha，复合后须恢复原图 alpha；处理说明也明确此边界。

引导 schema 1 见[虚构样例](../../../examples/stocking-texture/guides.example.json)：原图像素坐标、参考宽高、最多 32 个唯一部位，部位名称、多边形、所属走向线，以及全局隔开线。空 0×0 文档在执行时绑定图像；已有文档尺寸不符拒绝，不静默缩放。最多 50000 点／4 MiB，有限坐标且在图像内。后来部位拥有重叠区域；多边形为空使用外接 MASK，多边形与外接 MASK 相交。无部位、部位既无多边形也无外接 MASK、无有效走向或未引导分离区域保持原图并给说明。

前端编辑的是多边形和 polyline，不把原图／像素蒙版数组塞进工作流。保存写真实 STRING widget，取消不改节点，撤销／重做在面板内；节点删除关闭面板，新预览使旧面板不可保存。持久化引导可在无浏览器的 API 工作流中执行。预览仅看批量首图，引导应用于整批。

## 算法与资源边界

同步调用上游 `guide_fields.solve_region`，保留遮挡填补、部位重叠、手动隔开线与可选深度自动隔开线。颜色排除沿用上游 Lab 稳健统计。使用 `look.Scene` 与 `knit/tiles/oily` 渲染六样式，按节点 seed 生成局部随机场；不用上游固定全局 seed，也不创建 Document 后台线程。

保持输入原始 float RGB，仅叠加原算法 uint8 结果的增量，并将增量限制在有效覆盖内，避免整张图量化或让亮点越过零 MASK。外接软 MASK 统一作用于最终增量，织纹和亮点都渐弱，不进入上游亮点 alpha>0.5 的二值门限。图层颜色和 alpha 从最终 float 增量计算。隔开线移除全部走向采样时，该部位透传并给调整说明。每个渲染节点最多缓存一份求解结果，变更图像、引导、蒙版、深度或颜色／墙设置失效；改密度、强度和 seed 不必重做坐标求解。batch 逐图执行。

基础仅需现有 NumPy、SciPy、OpenCV、Pillow、contourpy 与 ComfyUI Torch。无自动安装、联网、模型下载或额外监听端口。可选 depth 是相对近度，近亮原样、近暗转 1-x；不隐含任意模型的原始度量深度契约。按深度亮点／自动墙缺 depth 时明确报错。这些原有节点不含 SAM、PSD 与像素笔刷；需要这些功能时使用本轮完整编辑器。

引导节点仅将原图首帧与外接蒙版预览写入 ComfyUI temp 的 UUID 文件，交给 ComfyUI 临时资源生命周期；不写生产图库、资料库、用户配置或 input。PNG 不嵌入引导，workflow JSON／API prompt 保留引导。节点执行不修改 UAP、白名单或已有工作流；生产白名单的授权启用另见部署记录。

## 测试与隔离验收

[CPU 合同测试](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/tests/test_nodes.py) 覆盖六样式、区域外逐像素保持、透明图层复合、空输入透传、确定性／缓存、RGBA／批量、软 MASK、多区归属、深度方向、隔开线、编辑预览和非法输入，以及上游原件哈希。

[前端回归](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/tests/test_editor.cjs) 覆盖引导模型、保存与节点生命周期。使用方法及完整 API 例见[样例导航](../../../examples/stocking-texture/README.md)。在主仓运行：

```powershell
& ..\..\python\python.exe -X utf8 -B -m unittest discover -s snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/tests -p test_nodes.py -v
node snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/tests/test_editor.cjs
```

2026-10-09 初版隔离验收从 seal 后快照物化新树，运行区 Python 以 CPU、独立端口、独立 user/temp/数据库和仅本插件白名单启动；使用合成布料区域，不访问真实提示词库或加载模型。实页需要检查打开／圈选／走向／保存、工作流保存往返和执行结果；登记实际收据后才报告通过。

2026-10-09 实际收据见 [stocking_texture_20261009.json](../../receipts/stocking_texture_20261009.json)：13 项 Python 合同与 10 项前端回归通过；ComfyUI 0.33.0／前端 1.49.6 的隔离 CPU API 跑通五样式，区域外变化为零，RGBA 图层保存正确，PNG 复合最大误差 0.9922/255，重复结果相同。真实页面验证新增／改名部位、圈选、手画走向、撤销重做、缩放、保存和取消；工作流保存、关闭、重新加载后两个部位及走向仍在，编辑后的引导多次执行成功。最终前端保存使用 `widget.element`，保留旧版本兼容；刷新后再验保存且没有新增控制台错误。

隔离树的首次物化收据仅证明初始快照；后续精确插件覆盖由最终逐文件 SHA 核对证明。原始工作流、截图、API／身份与清理收据留在仓外，本收据仅保存摘要和哈希。验收结束前核对测试进程身份和空队列，仅停止本次临时服务。真实插画画质和所有画布操作组合尚未验收。

## 部署与限制

初版已按用户“部署生产后实测验收”的授权部署到运行区及 production 白名单。随后 24 例 API 与实页复测发现近黑袜默认三种织纹逐像素无变化，故初版画质验收失败，不能用接口成功代替有效纹理。2026-10-10 修复已完成限定部署，见 [修复验收收据](../../receipts/stocking_texture_fix_20261010.json)：9 个插件文件更新、26 文件与主仓哈希一致，77 个范围外受保护文件未改，保留 5 个数据库一致副本。通过原绘世启动器重新加载，启动参数值和父进程关系保持；生产工作台 5 模块／76 节点就绪。回滚仅处理同批明确插件源码，不覆盖用户引导、工作流、输出或数据库。

2026-10-10 用户随后明确要求“部署生产后实测验收”，当时部署候选限定为本插件 23 文件及 production_tools/profiles.json 的 production 新增项。原绘世启动器停止／启动用于保持进程管理关系；部署前保留当前哈希、队列／服务身份、一致数据库备份及同批回滚材料，真实验收完成后另登记现场结果。原图和已有工作流不覆盖，媒体留在仓外。

2026-10-25 亮点开关同步已部署运行区：空队列下按保存的进程身份停止旧实例，写回 16 份插件文件（10 份产品源码、6 份测试），其余文件哈希不变，再以原启动参数重启为新 PID，约 40 秒就绪、stderr 为空。两张现场渲染证明亮点开关仍改变像素、纹理照常覆盖，节点必需输入仍为 14 项。部署前原文件保存在仓外回滚目录；在线数据库、工作流与提示词未替换。浏览器点击操作与画质评审不在本轮，见[同步收据](../../receipts/stocking_upstream_sync_20261025.json)。

油光保持试验标识；抗摩尔纹是局部频率减弱与多级贴图过滤，不保证任意输入或后续缩放零摩尔纹。合成样例／接口成功不代表真实插画跨姿态画质通过。

## 更新记录

- 2026-10-31（油光路径与仅纹理导出）：上游固定提交前进到 `c38be2fe`，新增油光高光路径稳定化、导出「仅纹理」Linear Light 层、界面大小 100–175%、引导导出按写入令牌标记已保存、区域名唯一与会话格式 2。本地适配改为在求解失败时做一次无隔开线重解以区分两种 `None` 成因，并把界面大小接进完整编辑器；引导导出透传 `saved` 令牌。插件 124 项 Python、17 项前端、6 项导出合同通过；38 组夹具、912 个渲染用例与固定上游逐像素一致；隔离 CPU 实例 8288 上完成真实出图、实页界面大小与仅纹理导出验收，未触碰 8188 生产实例。详见[本轮说明](../changes/runtime-stocking-texture/2026-10-31-upstream-oil-gloss.md)。

- 2026-10-10（完整编辑器）：新增六样式原版界面与独立文档、SAM／深度离线推理、PSD、预设和像素编辑。适配浏览器文件下载与 ComfyUI 工作流；流式 JSON 有界读取、会话数量串行检查、预览绑定输入哈希、父节点确认后才更新草稿基线。实页发现嵌入 iframe 的表单限制导致预设按钮无反应，补齐编辑器所需表单能力后保存／载入复验成功；问题覆盖图按原版先缩放掩码再合成。草稿身份摘要规范化整数浮点数与对象键顺序，避免浏览器 JSON 往返丢失草稿恢复关系。模型身份见插件 MODEL_SOURCES.json，样例见 studio.workflow.json。

- 2026-10-10（扩展对照）：新增颜色／姿势及真实 SaveImage 验收工具。修正 float 增量相加后在整数色阶下方舍入、被 SaveImage 截断少一级的问题；完整覆盖像素改由上游 uint8/255 加原输入的亚 8 位残差构成，软蒙版仍只混合一次。新增灰阶渐变回归（修复前加濑风 51 个通道值不符）及保存截断断言，20 项 CPU 合同通过。功能差异、820 组离线检查和在线验收范围见下节；原版私有 PSD、内置 SAM／深度模型未实跑。

- 2026-10-10：对照固定提交完整 `Document → fields/coverage → look.Scene → export` 和 `static/look.js`。修复移植时漏掉的手动强度关闭自动联动；新建节点恢复亮部亮点 100%，已保存的 0 保留。深度亮点仍默认 0，因 ComfyUI 没有隐式深度模型。坐标恢复原工具“float32 求解结果装入 float64 全图”的精度次序，避免少量亮色像素在相位计算后相差 1 个色阶。新增可关闭的暗部适配与实际强度／8 位无变化诊断；见下节。

- 2026-10-09：新增独立引导编辑与五样式渲染，接入可选 MASK／depth、固定 seed、单节点缓存和透明图层；固定上游来源，增加合同／前端回归与虚构样例。修复隔开线移除全部走向采样和软 MASK 下亮点消失的边界，明确 RGBA 复合限制；完成合成 API 与实页编辑／工作流保存往返验收，随后按授权部署；近黑真实图验收未通过。

## 近黑无效果修复与原版对照

旧默认在亮度约 19/255 的固定输入上，选中／求解 20323 像素，但暗部乘性衰减与 shader 内部 uint8 舍入使三种织纹全部消失。原工具同参数也复现；不是通道反转、蒙版接线或求解丢失。原工具默认亮点可留下少量变化，却不能代替有方向的织纹。

[rendering.py](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/rendering.py) 独立适配调用固定 shader 的 `dark` 参数，将三种织纹的暗部平滑衰减区间从 0.03–0.30 改为 0–0.12。保持频率抑制、贴图滤波、颜色、覆盖和亮点顺序，不修改八份上游原件，不做全局 monkey patch。中亮度和浅色输入（局部 HSV 明度 ≥0.30）不变；纯黑乘性纹理仍为零。`dark_adapt` 是末尾新增 optional BOOLEAN，默认 true，旧工作流无需补端口；false 回到原版路径。加濑风和油光沿用原版。

[compare_upstream.py](../../../snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Stocking-Texture/tests/compare_upstream.py) 以独立上游源码、指定原图及引导、新建证据目录为参数，实际创建上游 Document，执行原求解与 Scene；不启动其服务器或深度模型。第二轮黑袜与亮布各 35 例：几何／覆盖一致，兼容模式五样式×亮点开关与上游有效区域逐像素一致；黑袜关闭亮点时，适配后细线／针织／斜单线分别有 13698／14506／10477 像素变化，原版均为 0。强度／密度复测含零强度与强制重算，区域外零变化，float 图层复合误差 <1e-7。19 项 CPU 合同、11 项前端回归覆盖近黑、纯黑、亮色、颜色、过密抑制、显式亮点关闭和手动联动。原作者私有 PSD 夹具未获得，未声称跑过其全部测试。

此测试只认证指定插画和控制样本。默认暗部效果克制；推荐 100% 局部观察，按图调整密度／手动强度，不能以变化像素数量单独断言所有画质通过。原始媒体、失败轮次和逐例输出留在仓外验收包；提交只携带摘要／哈希。

最终 CPU 隔离和生产实例各跑 14 组固定图 API 用例及 1 个加载／保存基准；对应结果逐像素一致，区域外变化 0，PNG 图层复合最大误差 0.9922/255。实页分别执行 2／3 次，验证手动强度联动、保存及隔离页刷新往返。生产界面中重新输入相同数字不会触发值变更回调；实际改变数值会关闭自动强度，API 仍须显式关闭。新建独立验收工作流供查看，旧工作流未改。测试不运行扩散模型。原有 ComfyApp 初始化／Vite 错误仍存在，未将全前端标为无错误。

## 扩展前的功能差异与历史对照（保留验收边界）

本节记录本轮完整编辑器开发之前的差异；“未实现”只代表当时的两节点版，现行功能与测试以文首为准。当时结论是核心织纹可对照复现，完整应用功能尚未等价。审核原版固定提交的 README、`document.py`、`server.py`、`static/app.js`、`static/look.js`、`export.py`、`psd_io.py`、`session.py` 及当前节点／编辑器。静态存在性与实测分别标记，不把原版示例截图当作本插件实测。

2026-10-10 在线复查还发现上游最新提交为 `6c0c620d1bfa6a2c2691cb2313e928d9c7244ee5`，比固定移植提交多 1 个提交（上游记录 2026-10-09 15:01:42 UTC）。新增第六种“线圈”样式、按透肤程度混合线圈与颗粒，以及本机参数预设保存／载入／覆盖／删除／撤销载入。当时插件均未实现；工作流保存不等于原版跨图片预设管理。没有自动升级 vendored 固定来源，也没有把新增样式归入五样式通过结论。已下载精确新版并核对 Document、求解、coverage、walls、oily、export 六个核心文件仍逐字节相同；既有五样式另做真实输入补充对照。

| 功能 | 插件状态 | 差异或条件 |
|---|---|---|
| 五种样式、密度、倾斜、自动／手动强度 | 已实现并对照 | 同图同几何同参数下有效覆盖内一致，油光仍为试验 |
| 最新版第六种“线圈”、按透肤度混合颗粒 | 未移植 | 不能用现有“针织”冒充“线圈” |
| 最新版参数预设管理／撤销载入 | 未移植 | 可保存工作流，但没有原版独立预设库 |
| 引导坐标求解、手动隔开线、遮挡连续性 | 已实现并对照 | 按图手动画引导；不会识别新姿势自动调整 |
| 颜色排除、过密淡出、问题显示 | 已实现并对照 | 问题图输出到节点；没有原版画布实时叠加 |
| 亮部、均匀、深度亮点 | 已实现；深度需外接 | 原版默认深度／亮部 100 且联动，插件深度默认 0 且独立滑块 |
| 深度自动隔开线 | 外接深度算法已对照 | 无内置 Depth Anything 推理；小图可漏检，手动隔开线仍需要 |
| 蒙版选区 | 部分替代 | 多边形／外接 MASK；无 SAM 小中大点选、局部像素画笔／橡皮 |
| 多部位、重叠归属、命名、删除 | 已实现 | 原版走向按像素多数归属并用 hint 打破平手；插件明确属于所选部位，跨部位乱画不保证一致 |
| 切开、沿线稿吸附、自动分割、合并 | 未实现 | 需手动分别圈选，不能一键复制原流程 |
| 左右镜像引导 | 未实现 | 需分别绘制 |
| 擦除自动墙 | 未实现 | 可关自动墙并使用手动隔开线，不能逐段擦除 |
| 撤销／重做 | 部分实现 | 编辑面板内有效；不复刻原应用跨步骤历史 |
| 原图／效果分屏、实时参数渲染、100%／200% 细节窗 | 未实现原版体验 | 引导画布可缩放；结果需执行后查看 |
| 求解后的等值线实时预览 | 未实现 | 当前面板显示手画引导，不显示原版求解横纹 |
| PNG／JPEG 输入、成品 PNG | ComfyUI 替代并实测 | 经 LoadImage／SaveImage；float／RGBA 为插件扩展契约 |
| 透明纹理 PNG | 已实现复合输出 | float 图层可复合；RGBA PNG 字节与原版向上取整 alpha 算法不保证相同 |
| PSD 合成图读取、引导 PSD 导入／导出 | 未实现 | workflow JSON 不能直接打开原版 PSD |
| PSD 手绘亮点层 | 未实现 | 当前没有 sparkle_painted 输入 |
| 自动保存／重开恢复 | 部分替代 | 引导存工作流 JSON，原图外置；未保存面板／原版 session 不可互换 |
| 中／英文切换、独立安装器与模型管理 | 未移植 | 节点为中文，依托现有 ComfyUI 环境 |
| batch、软 MASK、可选 seed、暗部适配 | 插件扩展 | 不应将扩展后的默认结果声称为原版默认结果 |

`parity_matrix.py` 用独立下载的上游 Document worker、coverage、Scene 与节点引擎比较，不只比较 vendored 函数。38 组合成输入包含白／灰／黑／近黑／纯黑／红／蓝／紫 × 直线、屈折、交叉、遮挡四种几何，以及颜色排除开关、深度墙阴性／阳性对照；3 张原尺寸现有插画为白色屈腿、黑色交叉腿、近黑正面站姿。各输入运行五样式 × 亮点开关 × 暗部适配开关，共 820 组，并逐组重算检查确定性和 float 图层复合。

兼容模式共 410 组有效区域内的实际 SaveImage 截断像素与上游完全一致，坐标／覆盖误差为 0，插件选区外变化为 0。326 组整图一致，其余 84 组非有效区域最大差异为 3/255：上游油光的 float 转 uint8 可在范围外少一级；加濑风或亮点也可能在未激活像素产生变化，插件保留范围保护。不能把“有效区一致”写成“整图一致”。

密度 65、自动强度、关闭亮点的细线样式：白图实际强度 40%，57933 像素改变；交叉黑图 100%，原版 196118、暗部适配 204910 像素改变；近黑站姿原版 0、适配 15461 像素改变。局部原尺寸及等倍最近邻放大检查可见方向织纹，未调亮度／对比度。保守内圈蒙版用于算法比较，不声称已完整描边或完成最终美术修饰。真实红蓝紫丝袜、大量人物、极端透视、广泛手／头发遮挡尚未画质验收。

白色合成布料自动强度 45–50%，灰色 70–75%；纯黑无基础织纹符合乘性算法负例。深度墙阳性对照检测 856 像素墙、3420 像素断开区，高频减弱从 1334 降至 57；256×384 小图阴性对照两端都漏检，未用此例冒充深度识别成功。深度图是固定数值控制，没有下载或调用深度模型。

`api_parity.py` 用完成的离线输出作参考，在隔离／生产服务执行真实 LoadImage → Render → SaveImage，覆盖五样式兼容模式、适配亮点和强制重算。两端各 21 组全部通过，对应 PNG 逐像素一致；8 位透明层复合最大误差 1.0471/255，float 最大误差 5.96e-8。已限定部署 6 个插件文件，28 个插件文件匹配封存源，82 个其他受保护文件未变；保留 5 个 SQLite 一致副本，经原启动器重启，工作台 5 模块／76 节点就绪，无模型执行。见[扩展验收收据](../../receipts/stocking_texture_parity_20261010.json)。新版上游既有五样式在 3 张真实图的亮点开／关共 30 组也与固定版本整图一致；新增线圈／预设仍为明确缺项。原始媒体、逐例参数、引导和输出留在仓外，Git 只保留测试工具、技术说明和摘要。
