"""Generate the pure-native ComfyUI 0.42.0 modular Subgraph workflow for MOSS-Image.

Output:
    ComfyUI/user/default/workflows/MOSS_模块化生产_v1.json

Design principles:
- Zero UAP shell metadata or extensions.
- Native ComfyUI 0.42.0 `definitions.subgraphs` for modular functional blocks.
- Built-in `CreateBoundingBoxes` + `MOSSImageLayoutPrompt` on root canvas for live box editing.
- Optional local 27B/8B GGUF planner (`ComfyUI-MOSS-27B-Planner`) with automatic VRAM handoff.
- Standalone `Unet Loader (LoraManager)` + `Lora Loader (LoraManager)` (model-only, CLIP disconnected)
  plus JSON-safe trigger-word injection inside `MOSS 采样与解码`.
- Top `Fast Groups Muter (rgthree)` switchboard toggling 6 modular blocks (`开关-01` .. `开关-06`).
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_OUT = ROOT / "ComfyUI" / "user" / "default" / "workflows" / "MOSS_模块化生产_v1.json"
INPUT_DIR = ROOT / "ComfyUI" / "input"

NS = uuid.UUID("7f3c8d1a-4b2e-5f90-a1c3-202612010001")

# Default verified model assets on this machine
DEFAULT_UNET = r"moss\图像生成\Moss__MOSS Image__Base__BF16__cv3409868__f3301907.safetensors"
DEFAULT_CLIP = "Moss__Qwen3.5 9B Text Encoder__v1__BF16__sha__7E6E9F08D598.safetensors"
DEFAULT_VAE = "Moss__Flux2 VAE__v1__FP32__cv3409867__f3301980.safetensors"
DEFAULT_LLM = "Huihui-Qwen3.8-27B-abliterated-Q8_0.gguf"
DEFAULT_UPSCALE = "OmniSR_X4_DIV2K.safetensors"
DEFAULT_RMBG = "BiRefNet_lite"
DEFAULT_TAGGER = "pixai-tagger-v1.0"
DEFAULT_NEG = "nsfw, worst quality, bad anatomy, watermark, jpeg artifact"


def stable_uuid(key: str) -> str:
    return str(uuid.uuid5(NS, key))


def pick_default_input_image() -> str:
    preferred = "00_placeholder_transparent_mask_1024x1497.png"
    if (INPUT_DIR / preferred).is_file():
        return preferred
    if INPUT_DIR.is_dir():
        for p in sorted(INPUT_DIR.iterdir()):
            if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                return p.name
    return preferred


class SubgraphBuilder:
    """Helper to construct schema-valid ComfyUI 0.42.0 subgraph definitions and root instances."""

    def __init__(self, key: str, name: str) -> None:
        self.id = stable_uuid(f"sg:{key}")
        self.key = key
        self.name = name
        self.nodes: list[dict[str, Any]] = []
        self.links: list[dict[str, Any]] = []
        self.inputs: list[dict[str, Any]] = []
        self.outputs: list[dict[str, Any]] = []
        self.groups: list[dict[str, Any]] = []
        self._input_meta: list[dict[str, Any]] = []
        self._next_node_id = 1
        self._next_link_id = 1

    def add_node(
        self,
        node_type: str,
        pos: list[int],
        size: list[int],
        inputs: list[dict[str, Any]] | None = None,
        outputs: list[dict[str, Any]] | None = None,
        widgets_values: list[Any] | None = None,
        title: str | None = None,
        properties: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        nid = self._next_node_id
        self._next_node_id += 1
        node: dict[str, Any] = {
            "id": nid,
            "type": node_type,
            "pos": pos,
            "size": size,
            "flags": {},
            "order": nid - 1,
            "mode": 0,
            "inputs": inputs or [],
            "outputs": outputs or [],
            "properties": properties if properties is not None else {"Node name for S&R": node_type},
        }
        if title:
            node["title"] = title
        if widgets_values is not None:
            node["widgets_values"] = widgets_values
        self.nodes.append(node)
        return node

    def _find_node(self, node_id: int) -> dict[str, Any]:
        for n in self.nodes:
            if n["id"] == node_id:
                return n
        raise KeyError(f"Internal node {node_id} not found in subgraph {self.name}")

    def connect(
        self,
        origin_id: int,
        origin_slot: int,
        target_id: int,
        target_slot: int,
        link_type: str,
    ) -> int:
        lid = self._next_link_id
        self._next_link_id += 1
        self.links.append(
            {
                "id": lid,
                "origin_id": origin_id,
                "origin_slot": origin_slot,
                "target_id": target_id,
                "target_slot": target_slot,
                "type": link_type,
            }
        )
        if origin_id == -10:
            self.inputs[origin_slot]["linkIds"].append(lid)
        else:
            orig = self._find_node(origin_id)
            out_slot = orig["outputs"][origin_slot]
            if out_slot.get("links") is None:
                out_slot["links"] = []
            out_slot["links"].append(lid)

        if target_id == -20:
            self.outputs[target_slot]["linkIds"].append(lid)
        else:
            tgt = self._find_node(target_id)
            tgt["inputs"][target_slot]["link"] = lid
        return lid

    def add_input(
        self,
        name: str,
        slot_type: str,
        *,
        label: str | None = None,
        is_widget: bool = False,
        default_value: Any = None,
        optional: bool = False,
    ) -> int:
        idx = len(self.inputs)
        entry: dict[str, Any] = {
            "id": stable_uuid(f"sg:{self.key}:in:{idx}:{name}"),
            "name": name,
            "type": slot_type,
            "linkIds": [],
            "pos": [-420, -100 + idx * 24],
        }
        if label:
            entry["label"] = label
        self.inputs.append(entry)
        self._input_meta.append(
            {
                "name": name,
                "type": slot_type,
                "label": label,
                "is_widget": is_widget,
                "default_value": default_value,
                "optional": optional,
            }
        )
        return idx

    def add_output(self, name: str, slot_type: str, *, label: str | None = None) -> int:
        idx = len(self.outputs)
        entry: dict[str, Any] = {
            "id": stable_uuid(f"sg:{self.key}:out:{idx}:{name}"),
            "name": name,
            "type": slot_type,
            "linkIds": [],
            "localized_name": name,
            "pos": [1400, 40 + idx * 24],
        }
        if label:
            entry["label"] = label
        self.outputs.append(entry)
        return idx

    def to_definition(self) -> dict[str, Any]:
        in_h = max(80, 48 + len(self.inputs) * 24)
        out_h = max(68, 44 + len(self.outputs) * 24)
        return {
            "id": self.id,
            "version": 1,
            "state": {
                "lastGroupId": len(self.groups),
                "lastNodeId": self._next_node_id - 1,
                "lastLinkId": self._next_link_id - 1,
                "lastRerouteId": 0,
            },
            "revision": 0,
            "config": {},
            "name": self.name,
            "inputNode": {"id": -10, "bounding": [-600, -120, 180, in_h]},
            "outputNode": {"id": -20, "bounding": [1380, 16, 150, out_h]},
            "inputs": self.inputs,
            "outputs": self.outputs,
            "widgets": [],
            "nodes": self.nodes,
            "groups": self.groups,
            "links": self.links,
            "extra": {},
        }

    def make_root_node(
        self,
        node_id: int,
        pos: list[int],
        size: list[int],
        *,
        order: int = 0,
        mode: int = 0,
        color: str | None = None,
        bgcolor: str | None = None,
    ) -> dict[str, Any]:
        root_inputs: list[dict[str, Any]] = []
        widgets_values: list[Any] = []
        widgets_values_named: dict[str, Any] = {}
        for meta in self._input_meta:
            slot: dict[str, Any] = {
                "name": meta["name"],
                "type": meta["type"],
                "link": None,
            }
            if meta["label"]:
                slot["label"] = meta["label"]
            if meta["optional"] and not meta["is_widget"]:
                slot["shape"] = 7
            if meta["is_widget"]:
                slot["widget"] = {"name": meta["name"]}
                widgets_values.append(meta["default_value"])
                widgets_values_named[meta["name"]] = meta["default_value"]
            root_inputs.append(slot)

        root_outputs: list[dict[str, Any]] = []
        for out in self.outputs:
            o: dict[str, Any] = {
                "name": out["name"],
                "type": out["type"],
                "links": [],
            }
            if out.get("label"):
                o["label"] = out["label"]
            root_outputs.append(o)

        node: dict[str, Any] = {
            "id": node_id,
            "type": self.id,
            "pos": pos,
            "size": size,
            "flags": {},
            "order": order,
            "mode": mode,
            "inputs": root_inputs,
            "outputs": root_outputs,
            "properties": {"previewExposures": []},
            "widgets_values": widgets_values,
            "widgets_values_named": widgets_values_named,
        }
        if color:
            node["color"] = color
        if bgcolor:
            node["bgcolor"] = bgcolor
        return node


def build_sg_27b_planner() -> SubgraphBuilder:
    sg = SubgraphBuilder("moss_27b_planner", "27B 布局规划（可选本地大模型）")
    # Subgraph inputs: 0..13
    s_w = sg.add_input("width", "INT", label="画布宽", is_widget=True, default_value=864)
    s_h = sg.add_input("height", "INT", label="画布高", is_widget=True, default_value=1152)
    s_ref = sg.add_input("reference_image", "IMAGE", label="参考图（可选）", is_widget=False, optional=True)
    s_en = sg.add_input("enabled", "BOOLEAN", label="启用 27B 规划", is_widget=True, default_value=True)
    s_idea = sg.add_input("user_idea", "STRING", label="画面构想（中/英）", is_widget=True, default_value="")
    s_mode = sg.add_input("mode", "COMBO", label="输出模式", is_widget=True, default_value="layout_json")
    s_model = sg.add_input("model_gguf", "COMBO", label="本地 GGUF 模型", is_widget=True, default_value=DEFAULT_LLM)
    s_mm = sg.add_input("mmproj_gguf", "COMBO", label="视觉投影 mmproj", is_widget=True, default_value="auto")
    s_temp = sg.add_input("temperature", "FLOAT", label="采样温度", is_widget=True, default_value=0.4)
    s_max = sg.add_input("max_tokens", "INT", label="最大 Token", is_widget=True, default_value=2048)
    s_seed = sg.add_input("seed", "INT", label="规划种子（固定防重跑）", is_widget=True, default_value=42)
    s_ub = sg.add_input("unload_comfy_vram_before", "BOOLEAN", label="运行前卸载 Comfy 显存", is_widget=True, default_value=True)
    s_ua = sg.add_input("unload_llm_after", "BOOLEAN", label="运行后关闭 27B 还显存", is_widget=True, default_value=True)
    s_ext = sg.add_input("extra_instruction", "STRING", label="附加要求（画风/文案等）", is_widget=True, default_value="")

    o_sum = sg.add_output("summary_prompt", "STRING", label="全局提示词")
    o_box = sg.add_output("bboxes_json", "STRING", label="0-1000 框 JSON")
    o_chr = sg.add_output("character_boxes", "STRING", label="人物框编号")
    o_dbg = sg.add_output("debug_json", "STRING", label="27B 调试信息")

    n_planner = sg.add_node(
        "MOSS27BLayoutPlanner",
        pos=[120, -40],
        size=[460, 560],
        inputs=[
            {"localized_name": "reference_image", "name": "reference_image", "shape": 7, "type": "IMAGE", "link": None},
            {"localized_name": "enabled", "name": "enabled", "type": "BOOLEAN", "widget": {"name": "enabled"}, "link": None},
            {"localized_name": "user_idea", "name": "user_idea", "type": "STRING", "widget": {"name": "user_idea"}, "link": None},
            {"localized_name": "mode", "name": "mode", "type": "COMBO", "widget": {"name": "mode"}, "link": None},
            {"localized_name": "width", "name": "width", "type": "INT", "widget": {"name": "width"}, "link": None},
            {"localized_name": "height", "name": "height", "type": "INT", "widget": {"name": "height"}, "link": None},
            {"localized_name": "model_gguf", "name": "model_gguf", "type": "COMBO", "widget": {"name": "model_gguf"}, "link": None},
            {"localized_name": "mmproj_gguf", "name": "mmproj_gguf", "type": "COMBO", "widget": {"name": "mmproj_gguf"}, "link": None},
            {"localized_name": "temperature", "name": "temperature", "type": "FLOAT", "widget": {"name": "temperature"}, "link": None},
            {"localized_name": "max_tokens", "name": "max_tokens", "type": "INT", "widget": {"name": "max_tokens"}, "link": None},
            {"localized_name": "seed", "name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"localized_name": "unload_comfy_vram_before", "name": "unload_comfy_vram_before", "type": "BOOLEAN", "widget": {"name": "unload_comfy_vram_before"}, "link": None},
            {"localized_name": "unload_llm_after", "name": "unload_llm_after", "type": "BOOLEAN", "widget": {"name": "unload_llm_after"}, "link": None},
            {"localized_name": "extra_instruction", "name": "extra_instruction", "type": "STRING", "widget": {"name": "extra_instruction"}, "link": None},
        ],
        outputs=[
            {"localized_name": "summary_prompt", "name": "summary_prompt", "type": "STRING", "slot_index": 0, "links": []},
            {"localized_name": "bboxes_json", "name": "bboxes_json", "type": "STRING", "slot_index": 1, "links": []},
            {"localized_name": "character_boxes", "name": "character_boxes", "type": "STRING", "slot_index": 2, "links": []},
            {"localized_name": "debug_json", "name": "debug_json", "type": "STRING", "slot_index": 3, "links": []},
        ],
        widgets_values=[True, "", "layout_json", 864, 1152, DEFAULT_LLM, "auto", 0.4, 2048, 42, True, True, ""],
    )

    pid = n_planner["id"]
    sg.connect(-10, s_ref, pid, 0, "IMAGE")
    sg.connect(-10, s_en, pid, 1, "BOOLEAN")
    sg.connect(-10, s_idea, pid, 2, "STRING")
    sg.connect(-10, s_mode, pid, 3, "COMBO")
    sg.connect(-10, s_w, pid, 4, "INT")
    sg.connect(-10, s_h, pid, 5, "INT")
    sg.connect(-10, s_model, pid, 6, "COMBO")
    sg.connect(-10, s_mm, pid, 7, "COMBO")
    sg.connect(-10, s_temp, pid, 8, "FLOAT")
    sg.connect(-10, s_max, pid, 9, "INT")
    sg.connect(-10, s_seed, pid, 10, "INT")
    sg.connect(-10, s_ub, pid, 11, "BOOLEAN")
    sg.connect(-10, s_ua, pid, 12, "BOOLEAN")
    sg.connect(-10, s_ext, pid, 13, "STRING")

    sg.connect(pid, 0, -20, o_sum, "STRING")
    sg.connect(pid, 1, -20, o_box, "STRING")
    sg.connect(pid, 2, -20, o_chr, "STRING")
    sg.connect(pid, 3, -20, o_dbg, "STRING")
    return sg


def build_sg_layout_compile() -> SubgraphBuilder:
    sg = SubgraphBuilder("moss_layout_compile", "布局提示词编译（合流 + MOSS JSON）")
    s_el = sg.add_input("element", "ARRAY", label="画框元素 (elements)", is_widget=False)
    s_w = sg.add_input("width", "INT", label="画布宽", is_widget=True, default_value=864)
    s_h = sg.add_input("height", "INT", label="画布高", is_widget=True, default_value=1152)
    s_psum = sg.add_input("planner_summary", "STRING", label="27B 全局提示词（可选）", is_widget=False, optional=True)
    s_pchr = sg.add_input("planner_character_boxes", "STRING", label="27B 人物框编号（可选）", is_widget=False, optional=True)
    s_mp = sg.add_input(
        "manual_prompt",
        "STRING",
        label="手写正向 / 全局提示词",
        is_widget=True,
        default_value="High quality anime illustration, crisp clean lines, atmospheric lighting, rich details",
    )
    s_mchr = sg.add_input("manual_character_boxes", "STRING", label="手动人物框编号（如 1, 2）", is_widget=True, default_value="")
    s_src = sg.add_input("prompt_source", "COMBO", label="27B 与手写合流方式", is_widget=True, default_value="auto_planner_first")
    s_use = sg.add_input("use_layout", "BOOLEAN", label="启用画框编译（关=纯文本）", is_widget=True, default_value=True)

    o_final = sg.add_output("final_prompt", "STRING", label="最终提示词 / JSON")

    n_merge = sg.add_node(
        "MOSSPromptMerge",
        pos=[80, -40],
        size=[380, 260],
        inputs=[
            {"localized_name": "planner_summary", "name": "planner_summary", "shape": 7, "type": "STRING", "link": None},
            {"localized_name": "planner_character_boxes", "name": "planner_character_boxes", "shape": 7, "type": "STRING", "link": None},
            {"localized_name": "manual_prompt", "name": "manual_prompt", "type": "STRING", "widget": {"name": "manual_prompt"}, "link": None},
            {"localized_name": "manual_character_boxes", "name": "manual_character_boxes", "type": "STRING", "widget": {"name": "manual_character_boxes"}, "link": None},
            {"localized_name": "prompt_source", "name": "prompt_source", "type": "COMBO", "widget": {"name": "prompt_source"}, "link": None},
        ],
        outputs=[
            {"localized_name": "effective_prompt", "name": "effective_prompt", "type": "STRING", "slot_index": 0, "links": []},
            {"localized_name": "effective_character_boxes", "name": "effective_character_boxes", "type": "STRING", "slot_index": 1, "links": []},
        ],
        widgets_values=[
            "High quality anime illustration, crisp clean lines, atmospheric lighting, rich details",
            "",
            "auto_planner_first",
        ],
    )

    n_layout = sg.add_node(
        "MOSSImageLayoutPrompt",
        pos=[540, -60],
        size=[400, 280],
        inputs=[
            {"localized_name": "element", "name": "element", "type": "ARRAY", "link": None},
            {"localized_name": "prompt", "name": "prompt", "type": "STRING", "widget": {"name": "prompt"}, "link": None},
            {"localized_name": "width", "name": "width", "type": "INT", "widget": {"name": "width"}, "link": None},
            {"localized_name": "height", "name": "height", "type": "INT", "widget": {"name": "height"}, "link": None},
            {"localized_name": "character_boxes", "name": "character_boxes", "type": "STRING", "widget": {"name": "character_boxes"}, "link": None},
        ],
        outputs=[
            {"localized_name": "prompt", "name": "prompt", "type": "STRING", "slot_index": 0, "links": []},
        ],
        widgets_values=["", 864, 1152, ""],
    )

    n_switch = sg.add_node(
        "MOSSLayoutSwitch",
        pos=[1000, -20],
        size=[300, 140],
        inputs=[
            {"localized_name": "plain_prompt", "name": "plain_prompt", "type": "STRING", "link": None},
            {"localized_name": "layout_prompt", "name": "layout_prompt", "shape": 7, "type": "STRING", "link": None},
            {"localized_name": "use_layout", "name": "use_layout", "type": "BOOLEAN", "widget": {"name": "use_layout"}, "link": None},
        ],
        outputs=[
            {"localized_name": "final_prompt", "name": "final_prompt", "type": "STRING", "slot_index": 0, "links": []},
        ],
        widgets_values=[True],
    )

    sg.connect(-10, s_psum, n_merge["id"], 0, "STRING")
    sg.connect(-10, s_pchr, n_merge["id"], 1, "STRING")
    sg.connect(-10, s_mp, n_merge["id"], 2, "STRING")
    sg.connect(-10, s_mchr, n_merge["id"], 3, "STRING")
    sg.connect(-10, s_src, n_merge["id"], 4, "COMBO")

    sg.connect(-10, s_el, n_layout["id"], 0, "ARRAY")
    sg.connect(n_merge["id"], 0, n_layout["id"], 1, "STRING")
    sg.connect(-10, s_w, n_layout["id"], 2, "INT")
    sg.connect(-10, s_h, n_layout["id"], 3, "INT")
    sg.connect(n_merge["id"], 1, n_layout["id"], 4, "STRING")

    sg.connect(n_merge["id"], 0, n_switch["id"], 0, "STRING")
    sg.connect(n_layout["id"], 0, n_switch["id"], 1, "STRING")
    sg.connect(-10, s_use, n_switch["id"], 2, "BOOLEAN")

    sg.connect(n_switch["id"], 0, -20, o_final, "STRING")
    return sg


def build_sg_moss_core() -> SubgraphBuilder:
    sg = SubgraphBuilder("moss_sampler_core", "MOSS 采样与解码（编码 + SLG + 采样 + VAE）")
    s_model = sg.add_input("model", "MODEL", label="MOSS 模型 (已叠 LoRA)", is_widget=False)
    s_prompt = sg.add_input("prompt", "STRING", label="正向提示词 / Layout JSON", is_widget=False)
    s_tw = sg.add_input("trigger_words", "STRING", label="LoRA 触发词（JSON 安全注入）", is_widget=False, optional=True)
    s_w = sg.add_input("width", "INT", label="宽度", is_widget=True, default_value=864)
    s_h = sg.add_input("height", "INT", label="高度", is_widget=True, default_value=1152)
    s_clip = sg.add_input("clip_name", "COMBO", label="文本编码器 (Qwen3.5-9B)", is_widget=True, default_value=DEFAULT_CLIP)
    s_vae = sg.add_input("vae_name", "COMBO", label="VAE (Flux2)", is_widget=True, default_value=DEFAULT_VAE)
    s_neg = sg.add_input("text", "STRING", label="反向提示词", is_widget=True, default_value=DEFAULT_NEG)
    s_seed = sg.add_input("seed", "INT", label="随机种子", is_widget=True, default_value=0)
    s_steps = sg.add_input("steps", "INT", label="采样步数", is_widget=True, default_value=40)
    s_cfg = sg.add_input("cfg", "FLOAT", label="CFG 引导", is_widget=True, default_value=3.0)
    s_samp = sg.add_input("sampler_name", "COMBO", label="采样器", is_widget=True, default_value="euler")
    s_sch = sg.add_input("scheduler", "COMBO", label="调度器", is_widget=True, default_value="simple")
    s_slg = sg.add_input("switch", "BOOLEAN", label="开启 SLG（层22, 写实推荐/二次元可关）", is_widget=True, default_value=False)
    s_off = sg.add_input("offload_model", "BOOLEAN", label="生图后释放显存", is_widget=True, default_value=False)

    o_img = sg.add_output("IMAGE", "IMAGE", label="生成图像")

    n_clip = sg.add_node(
        "CLIPLoader",
        pos=[0, -140],
        size=[360, 120],
        inputs=[
            {"localized_name": "clip_name", "name": "clip_name", "type": "COMBO", "widget": {"name": "clip_name"}, "link": None},
        ],
        outputs=[{"localized_name": "CLIP", "name": "CLIP", "type": "CLIP", "slot_index": 0, "links": []}],
        widgets_values=[DEFAULT_CLIP, "moss_image", "default"],
    )

    n_vae = sg.add_node(
        "VAELoader",
        pos=[0, 20],
        size=[360, 80],
        inputs=[
            {"localized_name": "vae_name", "name": "vae_name", "type": "COMBO", "widget": {"name": "vae_name"}, "link": None},
        ],
        outputs=[{"localized_name": "VAE", "name": "VAE", "type": "VAE", "slot_index": 0, "links": []}],
        widgets_values=[DEFAULT_VAE],
    )

    n_inject = sg.add_node(
        "MOSSInjectTriggerWords",
        pos=[0, 150],
        size=[360, 90],
        inputs=[
            {"localized_name": "prompt", "name": "prompt", "type": "STRING", "link": None},
            {"localized_name": "trigger_words", "name": "trigger_words", "shape": 7, "type": "STRING", "link": None},
        ],
        outputs=[{"localized_name": "prompt", "name": "prompt", "type": "STRING", "slot_index": 0, "links": []}],
        widgets_values=[],
    )

    n_pos = sg.add_node(
        "Prompt (LoraManager)",
        pos=[430, -140],
        size=[360, 180],
        inputs=[
            {"localized_name": "clip", "name": "clip", "type": "CLIP", "link": None},
            {"localized_name": "text", "name": "text", "type": "AUTOCOMPLETE_TEXT_PROMPT,STRING", "widget": {"name": "text"}, "link": None},
        ],
        outputs=[
            {"localized_name": "CONDITIONING", "name": "CONDITIONING", "type": "CONDITIONING", "slot_index": 0, "links": []},
            {"localized_name": "PROMPT", "name": "PROMPT", "type": "STRING", "slot_index": 1, "links": []},
        ],
        widgets_values=[""],
    )

    n_neg = sg.add_node(
        "CLIPTextEncode",
        pos=[430, 90],
        size=[360, 160],
        title="反向提示词编码",
        inputs=[
            {"localized_name": "clip", "name": "clip", "type": "CLIP", "link": None},
            {"localized_name": "text", "name": "text", "type": "STRING", "widget": {"name": "text"}, "link": None},
        ],
        outputs=[{"localized_name": "CONDITIONING", "name": "CONDITIONING", "type": "CONDITIONING", "slot_index": 0, "links": []}],
        widgets_values=[DEFAULT_NEG],
    )

    n_lat = sg.add_node(
        "EmptyFlux2LatentImage",
        pos=[430, 300],
        size=[320, 120],
        inputs=[
            {"localized_name": "width", "name": "width", "type": "INT", "widget": {"name": "width"}, "link": None},
            {"localized_name": "height", "name": "height", "type": "INT", "widget": {"name": "height"}, "link": None},
        ],
        outputs=[{"localized_name": "LATENT", "name": "LATENT", "type": "LATENT", "slot_index": 0, "links": []}],
        widgets_values=[864, 1152, 1],
    )

    n_slg = sg.add_node(
        "SkipLayerGuidanceDiTSimple",
        pos=[0, 290],
        size=[340, 140],
        inputs=[
            {"localized_name": "model", "name": "model", "type": "MODEL", "link": None},
        ],
        outputs=[{"localized_name": "MODEL", "name": "MODEL", "type": "MODEL", "slot_index": 0, "links": []}],
        widgets_values=["", "22", 0.0, 0.5],
    )

    n_slg_sw = sg.add_node(
        "ComfySwitchNode",
        pos=[430, 460],
        size=[320, 110],
        title="SLG 开关",
        inputs=[
            {"localized_name": "on_false", "name": "on_false", "shape": 7, "type": "MODEL", "link": None},
            {"localized_name": "on_true", "name": "on_true", "shape": 7, "type": "MODEL", "link": None},
            {"localized_name": "switch", "name": "switch", "type": "BOOLEAN", "widget": {"name": "switch"}, "link": None},
        ],
        outputs=[{"localized_name": "output", "name": "output", "type": "MODEL", "slot_index": 0, "links": []}],
        widgets_values=[False],
    )

    n_ks = sg.add_node(
        "KSampler",
        pos=[860, -40],
        size=[320, 280],
        inputs=[
            {"localized_name": "model", "name": "model", "type": "MODEL", "link": None},
            {"localized_name": "positive", "name": "positive", "type": "CONDITIONING", "link": None},
            {"localized_name": "negative", "name": "negative", "type": "CONDITIONING", "link": None},
            {"localized_name": "latent_image", "name": "latent_image", "type": "LATENT", "link": None},
            {"localized_name": "seed", "name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"localized_name": "steps", "name": "steps", "type": "INT", "widget": {"name": "steps"}, "link": None},
            {"localized_name": "cfg", "name": "cfg", "type": "FLOAT", "widget": {"name": "cfg"}, "link": None},
            {"localized_name": "sampler_name", "name": "sampler_name", "type": "COMBO", "widget": {"name": "sampler_name"}, "link": None},
            {"localized_name": "scheduler", "name": "scheduler", "type": "COMBO", "widget": {"name": "scheduler"}, "link": None},
        ],
        outputs=[{"localized_name": "LATENT", "name": "LATENT", "type": "LATENT", "slot_index": 0, "links": []}],
        widgets_values=[0, "randomize", 40, 3.0, "euler", "simple", 1.0],
    )

    n_dec = sg.add_node(
        "VAEDecode",
        pos=[1020, 290],
        size=[220, 60],
        inputs=[
            {"localized_name": "samples", "name": "samples", "type": "LATENT", "link": None},
            {"localized_name": "vae", "name": "vae", "type": "VAE", "link": None},
        ],
        outputs=[{"localized_name": "IMAGE", "name": "IMAGE", "type": "IMAGE", "slot_index": 0, "links": []}],
        widgets_values=None,
    )

    n_vram = sg.add_node(
        "VRAMCleanup",
        pos=[1020, 400],
        size=[260, 100],
        inputs=[
            {"localized_name": "anything", "name": "anything", "shape": 7, "type": "*", "link": None},
            {"localized_name": "offload_model", "name": "offload_model", "type": "BOOLEAN", "widget": {"name": "offload_model"}, "link": None},
        ],
        outputs=[{"localized_name": "output", "name": "output", "type": "*", "slot_index": 0, "links": []}],
        widgets_values=[False, False],
    )

    # Wiring inside MOSS core
    sg.connect(-10, s_clip, n_clip["id"], 0, "COMBO")
    sg.connect(-10, s_vae, n_vae["id"], 0, "COMBO")
    sg.connect(-10, s_prompt, n_inject["id"], 0, "STRING")
    sg.connect(-10, s_tw, n_inject["id"], 1, "STRING")

    sg.connect(n_clip["id"], 0, n_pos["id"], 0, "CLIP")
    sg.connect(n_inject["id"], 0, n_pos["id"], 1, "STRING")

    sg.connect(n_clip["id"], 0, n_neg["id"], 0, "CLIP")
    sg.connect(-10, s_neg, n_neg["id"], 1, "STRING")

    sg.connect(-10, s_w, n_lat["id"], 0, "INT")
    sg.connect(-10, s_h, n_lat["id"], 1, "INT")

    sg.connect(-10, s_model, n_slg["id"], 0, "MODEL")
    sg.connect(-10, s_model, n_slg_sw["id"], 0, "MODEL")
    sg.connect(n_slg["id"], 0, n_slg_sw["id"], 1, "MODEL")
    sg.connect(-10, s_slg, n_slg_sw["id"], 2, "BOOLEAN")

    sg.connect(n_slg_sw["id"], 0, n_ks["id"], 0, "MODEL")
    sg.connect(n_pos["id"], 0, n_ks["id"], 1, "CONDITIONING")
    sg.connect(n_neg["id"], 0, n_ks["id"], 2, "CONDITIONING")
    sg.connect(n_lat["id"], 0, n_ks["id"], 3, "LATENT")
    sg.connect(-10, s_seed, n_ks["id"], 4, "INT")
    sg.connect(-10, s_steps, n_ks["id"], 5, "INT")
    sg.connect(-10, s_cfg, n_ks["id"], 6, "FLOAT")
    sg.connect(-10, s_samp, n_ks["id"], 7, "COMBO")
    sg.connect(-10, s_sch, n_ks["id"], 8, "COMBO")

    sg.connect(n_ks["id"], 0, n_dec["id"], 0, "LATENT")
    sg.connect(n_vae["id"], 0, n_dec["id"], 1, "VAE")

    sg.connect(n_dec["id"], 0, n_vram["id"], 0, "IMAGE")
    sg.connect(-10, s_off, n_vram["id"], 1, "BOOLEAN")
    sg.connect(n_vram["id"], 0, -20, o_img, "IMAGE")
    return sg


def build_sg_upscale() -> SubgraphBuilder:
    sg = SubgraphBuilder("moss_post_upscale", "超分放大（OmniSR 2× / 4×）")
    s_img = sg.add_input("image", "IMAGE", label="输入图像", is_widget=False)
    s_mod = sg.add_input("model_name", "COMBO", label="超分模型 (×4)", is_widget=True, default_value=DEFAULT_UPSCALE)
    s_sc = sg.add_input("scale_by", "FLOAT", label="二次缩放 (0.5=2×, 1.0=4×)", is_widget=True, default_value=0.5)
    s_pre = sg.add_input("filename_prefix", "STRING", label="保存前缀", is_widget=True, default_value="MOSS_Upscale/upscale")

    o_img = sg.add_output("IMAGE", "IMAGE", label="超分结果")

    n_ld = sg.add_node(
        "UpscaleModelLoader",
        pos=[80, -20],
        size=[320, 80],
        inputs=[{"localized_name": "model_name", "name": "model_name", "type": "COMBO", "widget": {"name": "model_name"}, "link": None}],
        outputs=[{"localized_name": "UPSCALE_MODEL", "name": "UPSCALE_MODEL", "type": "UPSCALE_MODEL", "slot_index": 0, "links": []}],
        widgets_values=[DEFAULT_UPSCALE],
    )
    n_up = sg.add_node(
        "ImageUpscaleWithModel",
        pos=[460, -20],
        size=[260, 70],
        inputs=[
            {"localized_name": "upscale_model", "name": "upscale_model", "type": "UPSCALE_MODEL", "link": None},
            {"localized_name": "image", "name": "image", "type": "IMAGE", "link": None},
        ],
        outputs=[{"localized_name": "IMAGE", "name": "IMAGE", "type": "IMAGE", "slot_index": 0, "links": []}],
        widgets_values=None,
    )
    n_sc = sg.add_node(
        "ImageScaleBy",
        pos=[780, -20],
        size=[260, 100],
        inputs=[
            {"localized_name": "image", "name": "image", "type": "IMAGE", "link": None},
            {"localized_name": "scale_by", "name": "scale_by", "type": "FLOAT", "widget": {"name": "scale_by"}, "link": None},
        ],
        outputs=[{"localized_name": "IMAGE", "name": "IMAGE", "type": "IMAGE", "slot_index": 0, "links": []}],
        widgets_values=["lanczos", 0.5],
    )
    n_sv = sg.add_node(
        "SaveImage",
        pos=[1090, -20],
        size=[260, 220],
        inputs=[
            {"localized_name": "images", "name": "images", "type": "IMAGE", "link": None},
            {"localized_name": "filename_prefix", "name": "filename_prefix", "type": "STRING", "widget": {"name": "filename_prefix"}, "link": None},
        ],
        outputs=[{"localized_name": "images", "name": "images", "type": "IMAGE", "slot_index": 0, "links": []}],
        widgets_values=["MOSS_Upscale/upscale"],
    )

    sg.connect(-10, s_mod, n_ld["id"], 0, "COMBO")
    sg.connect(n_ld["id"], 0, n_up["id"], 0, "UPSCALE_MODEL")
    sg.connect(-10, s_img, n_up["id"], 1, "IMAGE")
    sg.connect(n_up["id"], 0, n_sc["id"], 0, "IMAGE")
    sg.connect(-10, s_sc, n_sc["id"], 1, "FLOAT")
    sg.connect(n_sc["id"], 0, n_sv["id"], 0, "IMAGE")
    sg.connect(-10, s_pre, n_sv["id"], 1, "STRING")
    sg.connect(n_sc["id"], 0, -20, o_img, "IMAGE")
    return sg


def build_sg_rmbg() -> SubgraphBuilder:
    sg = SubgraphBuilder("moss_post_rmbg", "透明抠图（BiRefNet）")
    s_img = sg.add_input("image", "IMAGE", label="输入图像", is_widget=False)
    s_mod = sg.add_input("model", "COMBO", label="BiRefNet 模型", is_widget=True, default_value=DEFAULT_RMBG)
    s_blur = sg.add_input("mask_blur", "INT", label="边缘羽化", is_widget=True, default_value=1)
    s_ref = sg.add_input("refine_foreground", "BOOLEAN", label="前景精修", is_widget=True, default_value=False)
    s_pre = sg.add_input("filename_prefix", "STRING", label="保存前缀", is_widget=True, default_value="MOSS_RMBG/rmbg")

    o_img = sg.add_output("IMAGE", "IMAGE", label="透明抠图")
    o_msk = sg.add_output("MASK", "MASK", label="抠图遮罩")

    n_rmbg = sg.add_node(
        "BiRefNetRMBG",
        pos=[180, -20],
        size=[360, 240],
        inputs=[
            {"localized_name": "image", "name": "image", "type": "IMAGE", "link": None},
            {"localized_name": "model", "name": "model", "type": "COMBO", "widget": {"name": "model"}, "link": None},
            {"localized_name": "mask_blur", "name": "mask_blur", "type": "INT", "widget": {"name": "mask_blur"}, "link": None},
            {"localized_name": "refine_foreground", "name": "refine_foreground", "type": "BOOLEAN", "widget": {"name": "refine_foreground"}, "link": None},
        ],
        outputs=[
            {"localized_name": "IMAGE", "name": "IMAGE", "type": "IMAGE", "slot_index": 0, "links": []},
            {"localized_name": "MASK", "name": "MASK", "type": "MASK", "slot_index": 1, "links": []},
            {"localized_name": "MASK_IMAGE", "name": "MASK_IMAGE", "type": "IMAGE", "slot_index": 2, "links": []},
        ],
        widgets_values=[DEFAULT_RMBG, 1, 0, False, False, "Alpha", "#222222"],
    )
    n_sv = sg.add_node(
        "SaveImage",
        pos=[660, -20],
        size=[260, 220],
        inputs=[
            {"localized_name": "images", "name": "images", "type": "IMAGE", "link": None},
            {"localized_name": "filename_prefix", "name": "filename_prefix", "type": "STRING", "widget": {"name": "filename_prefix"}, "link": None},
        ],
        outputs=[{"localized_name": "images", "name": "images", "type": "IMAGE", "slot_index": 0, "links": []}],
        widgets_values=["MOSS_RMBG/rmbg"],
    )

    sg.connect(-10, s_img, n_rmbg["id"], 0, "IMAGE")
    sg.connect(-10, s_mod, n_rmbg["id"], 1, "COMBO")
    sg.connect(-10, s_blur, n_rmbg["id"], 2, "INT")
    sg.connect(-10, s_ref, n_rmbg["id"], 3, "BOOLEAN")
    sg.connect(n_rmbg["id"], 0, n_sv["id"], 0, "IMAGE")
    sg.connect(-10, s_pre, n_sv["id"], 1, "STRING")
    sg.connect(n_rmbg["id"], 0, -20, o_img, "IMAGE")
    sg.connect(n_rmbg["id"], 1, -20, o_msk, "MASK")
    return sg


def build_sg_pixai_tagger() -> SubgraphBuilder:
    sg = SubgraphBuilder("moss_pixai_tagger", "PixAI 图片反推（标签提取）")
    s_img = sg.add_input("image", "IMAGE", label="待反推图像", is_widget=False)
    s_th = sg.add_input("threshold", "FLOAT", label="通用标签阈值", is_widget=True, default_value=0.17)
    s_cth = sg.add_input("character_threshold", "FLOAT", label="角色标签阈值", is_widget=True, default_value=0.27)
    s_ex = sg.add_input(
        "exclude_tags",
        "STRING",
        label="过滤标签",
        is_widget=True,
        default_value="commentary_request, commentary, watermark, signature, artist_name, username, text, logo",
    )

    o_tags = sg.add_output("tags", "STRING", label="反推标签")

    n_tag = sg.add_node(
        "PixAITagger",
        pos=[220, -20],
        size=[400, 320],
        inputs=[
            {"localized_name": "image", "name": "image", "type": "IMAGE", "link": None},
            {"localized_name": "threshold", "name": "threshold", "type": "FLOAT", "widget": {"name": "threshold"}, "link": None},
            {"localized_name": "character_threshold", "name": "character_threshold", "type": "FLOAT", "widget": {"name": "character_threshold"}, "link": None},
            {"localized_name": "exclude_tags", "name": "exclude_tags", "type": "STRING", "widget": {"name": "exclude_tags"}, "link": None},
        ],
        outputs=[
            {"localized_name": "tags", "name": "tags", "type": "STRING", "slot_index": 0, "links": []},
            {"localized_name": "scores_json", "name": "scores_json", "type": "STRING", "slot_index": 1, "links": []},
        ],
        widgets_values=[
            DEFAULT_TAGGER,
            0.17,
            0.27,
            True,
            False,
            "commentary_request, commentary, watermark, signature, artist_name, username, text, logo",
            "character,general",
            0.15,
            0.24,
            0.17,
            0.41,
        ],
    )

    sg.connect(-10, s_img, n_tag["id"], 0, "IMAGE")
    sg.connect(-10, s_th, n_tag["id"], 1, "FLOAT")
    sg.connect(-10, s_cth, n_tag["id"], 2, "FLOAT")
    sg.connect(-10, s_ex, n_tag["id"], 3, "STRING")
    sg.connect(n_tag["id"], 0, -20, o_tags, "STRING")
    return sg


def build_workflow() -> dict[str, Any]:
    default_img = pick_default_input_image()

    sg_27b = build_sg_27b_planner()
    sg_compile = build_sg_layout_compile()
    sg_moss = build_sg_moss_core()
    sg_upscale = build_sg_upscale()
    sg_rmbg = build_sg_rmbg()
    sg_pixai = build_sg_pixai_tagger()

    nodes: list[dict[str, Any]] = []
    links: list[list[Any]] = []
    next_link_id = 1

    def get_node(nid: int) -> dict[str, Any]:
        for n in nodes:
            if n["id"] == nid:
                return n
        raise KeyError(f"Root node {nid} not found")

    def link(src_id: int, src_slot: int, dst_id: int, dst_slot: int, link_type: str) -> int:
        nonlocal next_link_id
        lid = next_link_id
        next_link_id += 1
        links.append([lid, src_id, src_slot, dst_id, dst_slot, link_type])
        src = get_node(src_id)
        dst = get_node(dst_id)
        if src["outputs"][src_slot].get("links") is None:
            src["outputs"][src_slot]["links"] = []
        src["outputs"][src_slot]["links"].append(lid)
        dst["inputs"][dst_slot]["link"] = lid
        return lid

    # =========================================================================
    # Row 1: Control Strip (00) + Optional 27B Row (开关-02, 开关-01) + PixAI (开关-06)
    # =========================================================================
    guide_md = (
        "## MOSS-Image 纯原生子图生产工作流\n\n"
        "左侧 **模块总控开关** 控制 6 大可选模块，双击任意子图节点可展开修改内部节点。\n\n"
        "### 三种常用用法\n"
        "1. **纯手写 / 手动画框出图（默认）**：`开关-01` 保持关闭（零 27B 显存），在下方 `布局提示词编译` 写提示词或在 `CreateBoundingBoxes` 手动画框 → 直接执行。\n"
        "2. **27B 一步直出**：打开 `开关-01`（若需看参考图再打开 `开关-02`），填写 `画面构想` → 直接执行（27B 自动卸显存→出框→关进程还显存→MOSS 出图）。\n"
        "3. **27B 先画框 → 人工微调 → 再出图（推荐精细排版）**：\n"
        "   - 第一步：打开 `开关-01`，临时关闭 `开关-03` → 执行（仅跑 27B 并把框填进画布）。\n"
        "   - 第二步：在画布上直接拖动/增删框或修改各框文案。\n"
        "   - 第三步：关闭 `开关-01`（或保持种子不变命中缓存），打开 `开关-03` → 执行出图！\n\n"
        "> **提示**：LoRA 只挂在模型端（不连 CLIP），触发词会在子图内自动 JSON 安全注入，不会破坏画框 JSON 格式。"
    )

    nodes.append(
        {
            "id": 1,
            "type": "Fast Groups Muter (rgthree)",
            "pos": [30, 70],
            "size": [380, 290],
            "flags": {},
            "order": 0,
            "mode": 0,
            "inputs": [],
            "outputs": [{"name": "OPT_CONNECTION", "type": "*", "links": []}],
            "title": "00 模块总控开关（一键启停子模块）",
            "properties": {
                "matchColors": "",
                "matchTitle": "^开关-",
                "showNav": True,
                "showAllGraphs": False,
                "sort": "alphanumeric",
                "customSortAlphabet": "",
                "toggleRestriction": "default",
            },
            "color": "#324966",
            "bgcolor": "#1e2a3a",
        }
    )

    nodes.append(
        {
            "id": 2,
            "type": "MarkdownNote",
            "pos": [440, 70],
            "size": [480, 560],
            "flags": {},
            "order": 1,
            "mode": 0,
            "inputs": [],
            "outputs": [],
            "title": "使用说明",
            "properties": {},
            "widgets_values": [guide_md],
            "widgets_values_named": {"text": guide_md},
            "color": "#263344",
            "bgcolor": "#18202b",
        }
    )

    # 开关-02: Optional 27B Reference Image (muted by default -> zero mmproj VRAM)
    nodes.append(
        {
            "id": 10,
            "type": "LoadImage",
            "pos": [1010, 70],
            "size": [320, 380],
            "flags": {},
            "order": 2,
            "mode": 2,
            "title": "27B 参考图（开启开关-02才生效）",
            "inputs": [],
            "outputs": [
                {"name": "IMAGE", "type": "IMAGE", "links": []},
                {"name": "MASK", "type": "MASK", "links": []},
            ],
            "properties": {"Node name for S&R": "LoadImage"},
            "widgets_values": [default_img, "image"],
            "color": "#4f4331",
            "bgcolor": "#2e271c",
        }
    )

    # 开关-01: Optional 27B Planner Subgraph + Debug Preview (muted by default)
    nodes.append(
        sg_27b.make_root_node(
            11,
            pos=[1420, 70],
            size=[500, 620],
            order=3,
            mode=2,
            color="#3d335c",
            bgcolor="#241e38",
        )
    )
    nodes.append(
        {
            "id": 12,
            "type": "PreviewAny",
            "pos": [1960, 70],
            "size": [400, 620],
            "flags": {},
            "order": 4,
            "mode": 2,
            "title": "27B 规划 JSON / 耗时预览",
            "inputs": [{"name": "source", "type": "*", "link": None}],
            "outputs": [{"name": "STRING", "type": "STRING", "links": []}],
            "properties": {"Node name for S&R": "PreviewAny"},
            "widgets_values": [],
            "widgets_values_named": {},
            "color": "#3d335c",
            "bgcolor": "#241e38",
        }
    )

    # 开关-06: Optional PixAI Image Tagger (muted by default)
    nodes.append(
        {
            "id": 60,
            "type": "LoadImage",
            "pos": [2470, 70],
            "size": [300, 380],
            "flags": {},
            "order": 14,
            "mode": 2,
            "title": "待反推图片",
            "inputs": [],
            "outputs": [
                {"name": "IMAGE", "type": "IMAGE", "links": []},
                {"name": "MASK", "type": "MASK", "links": []},
            ],
            "properties": {"Node name for S&R": "LoadImage"},
            "widgets_values": [default_img, "image"],
            "color": "#2f4f4f",
            "bgcolor": "#1c2f2f",
        }
    )
    nodes.append(
        sg_pixai.make_root_node(
            61,
            pos=[2810, 70],
            size=[360, 260],
            order=15,
            mode=2,
            color="#2f4f4f",
            bgcolor="#1c2f2f",
        )
    )
    nodes.append(
        {
            "id": 62,
            "type": "PreviewAny",
            "pos": [3210, 70],
            "size": [360, 440],
            "flags": {},
            "order": 16,
            "mode": 2,
            "title": "PixAI 反推标签结果（可直接复制）",
            "inputs": [{"name": "source", "type": "*", "link": None}],
            "outputs": [{"name": "STRING", "type": "STRING", "links": []}],
            "properties": {"Node name for S&R": "PreviewAny"},
            "widgets_values": [],
            "widgets_values_named": {},
            "color": "#2f4f4f",
            "bgcolor": "#1c2f2f",
        }
    )

    # =========================================================================
    # Row 2 Left: 核心 画幅、画框与布局编译（常开）
    # =========================================================================
    nodes.append(
        {
            "id": 20,
            "type": "ResolutionSelector",
            "pos": [30, 840],
            "size": [290, 210],
            "flags": {},
            "order": 5,
            "mode": 0,
            "showAdvanced": True,
            "title": "画幅与分辨率 (16 的倍数)",
            "inputs": [],
            "outputs": [
                {"name": "width", "type": "INT", "links": []},
                {"name": "height", "type": "INT", "links": []},
            ],
            "properties": {"Node name for S&R": "ResolutionSelector"},
            "widgets_values": ["3:4 (Portrait Standard)", 1.0, 16],
            "widgets_values_named": {
                "aspect_ratio": "3:4 (Portrait Standard)",
                "megapixels": 1.0,
                "multiple": 16,
            },
            "color": "#264653",
            "bgcolor": "#182d36",
        }
    )

    nodes.append(
        {
            "id": 21,
            "type": "CreateBoundingBoxes",
            "pos": [360, 840],
            "size": [520, 720],
            "flags": {},
            "order": 6,
            "mode": 0,
            "title": "MOSS 坐标画框画布（可接 27B 自动填框 / 手动拖拽微调）",
            "inputs": [
                {"name": "background", "shape": 7, "type": "IMAGE", "link": None},
                {"name": "bboxes", "shape": 7, "type": "BOUNDING_BOX,ARRAY,STRING", "link": None},
                {"name": "width", "type": "INT", "widget": {"name": "width"}, "link": None},
                {"name": "height", "type": "INT", "widget": {"name": "height"}, "link": None},
            ],
            "outputs": [
                {"name": "preview", "type": "IMAGE", "links": []},
                {"name": "bboxes", "type": "BOUNDING_BOX", "links": []},
                {"name": "elements", "type": "ARRAY", "links": []},
            ],
            "properties": {"Node name for S&R": "CreateBoundingBoxes"},
            "widgets_values": [864, 1152, [], []],
            "widgets_values_named": {
                "width": 864,
                "height": 1152,
                "editor_state": [],
                "last_incoming": [],
            },
            "color": "#264653",
            "bgcolor": "#182d36",
        }
    )

    nodes.append(
        sg_compile.make_root_node(
            22,
            pos=[920, 840],
            size=[440, 440],
            order=7,
            mode=0,
            color="#264653",
            bgcolor="#182d36",
        )
    )

    nodes.append(
        {
            "id": 23,
            "type": "PreviewAny",
            "pos": [1400, 840],
            "size": [400, 560],
            "flags": {},
            "order": 8,
            "mode": 0,
            "title": "最终提示词 / Layout JSON 预览",
            "inputs": [{"name": "source", "type": "*", "link": None}],
            "outputs": [{"name": "STRING", "type": "STRING", "links": []}],
            "properties": {"Node name for S&R": "PreviewAny"},
            "widgets_values": [],
            "widgets_values_named": {},
            "color": "#264653",
            "bgcolor": "#182d36",
        }
    )

    # =========================================================================
    # Row 2 Right: 开关-03 MOSS 出图与保存（默认开）
    # =========================================================================
    nodes.append(
        {
            "id": 30,
            "type": "Unet Loader (LoraManager)",
            "pos": [1900, 840],
            "size": [430, 140],
            "flags": {},
            "order": 9,
            "mode": 0,
            "title": "MOSS 底模选择 (Base / SFT / Cat Tower)",
            "inputs": [],
            "outputs": [{"name": "MODEL", "type": "MODEL", "links": []}],
            "properties": {"Node name for S&R": "Unet Loader (LoraManager)"},
            "widgets_values": [DEFAULT_UNET, "fixed", "", "default", "MOSS Image"],
            "widgets_values_named": {
                "unet_name": DEFAULT_UNET,
                "weight_dtype": "default",
                "base_model": "MOSS Image",
            },
            "color": "#2b4d38",
            "bgcolor": "#1a2f22",
        }
    )

    nodes.append(
        {
            "id": 31,
            "type": "Lora Loader (LoraManager)",
            "pos": [1900, 1020],
            "size": [430, 520],
            "flags": {},
            "order": 10,
            "mode": 0,
            "title": "MOSS LoRA 管理（仅挂载 MODEL，CLIP 物理断开）",
            "inputs": [{"name": "model", "type": "MODEL", "link": None}],
            "outputs": [
                {"name": "MODEL", "type": "MODEL", "links": []},
                {"name": "CLIP", "type": "CLIP", "links": []},
                {"name": "trigger_words", "type": "STRING", "links": []},
                {"name": "loaded_loras", "type": "STRING", "links": []},
            ],
            "properties": {"Node name for S&R": "Lora Loader (LoraManager)"},
            "widgets_values": ["", []],
            "color": "#2b4d38",
            "bgcolor": "#1a2f22",
        }
    )

    nodes.append(
        sg_moss.make_root_node(
            32,
            pos=[2370, 840],
            size=[470, 680],
            order=11,
            mode=0,
            color="#2b4d38",
            bgcolor="#1a2f22",
        )
    )

    nodes.append(
        {
            "id": 33,
            "type": "SaveImage",
            "pos": [2880, 840],
            "size": [650, 720],
            "flags": {},
            "order": 12,
            "mode": 0,
            "title": "MOSS 成图输出",
            "inputs": [{"name": "images", "type": "IMAGE", "link": None}],
            "outputs": [{"name": "images", "type": "IMAGE", "links": []}],
            "properties": {"Node name for S&R": "SaveImage"},
            "widgets_values": ["MOSS_Production/moss"],
            "widgets_values_named": {"filename_prefix": "MOSS_Production/moss"},
            "color": "#2b4d38",
            "bgcolor": "#1a2f22",
        }
    )

    # =========================================================================
    # Row 3: 开关-04 超分放大 & 开关-05 透明抠图（默认关）
    # =========================================================================
    nodes.append(
        sg_upscale.make_root_node(
            40,
            pos=[1900, 1730],
            size=[460, 230],
            order=13,
            mode=2,
            color="#5c4033",
            bgcolor="#36251e",
        )
    )

    nodes.append(
        sg_rmbg.make_root_node(
            50,
            pos=[2480, 1730],
            size=[460, 260],
            order=13,
            mode=2,
            color="#5a3551",
            bgcolor="#341e2f",
        )
    )

    # =========================================================================
    # Root Graph Links
    # =========================================================================
    # ResolutionSelector (20) -> 27B Planner (11), CreateBoundingBoxes (21), Layout Compile (22), MOSS Core (32)
    link(20, 0, 11, 0, "INT")  # width -> 27B.width
    link(20, 1, 11, 1, "INT")  # height -> 27B.height
    link(20, 0, 21, 2, "INT")  # width -> CreateBoundingBoxes.width
    link(20, 1, 21, 3, "INT")  # height -> CreateBoundingBoxes.height
    link(20, 0, 22, 1, "INT")  # width -> Compile.width
    link(20, 1, 22, 2, "INT")  # height -> Compile.height
    link(20, 0, 32, 3, "INT")  # width -> MOSSCore.width
    link(20, 1, 32, 4, "INT")  # height -> MOSSCore.height

    # Optional Reference Image (10) -> 27B Planner (11)
    link(10, 0, 11, 2, "IMAGE")

    # 27B Planner (11) -> Debug Preview (12), CreateBoundingBoxes (21), Layout Compile (22)
    link(11, 3, 12, 0, "STRING")  # debug_json -> PreviewAny
    link(11, 1, 21, 1, "STRING")  # bboxes_json -> CreateBoundingBoxes.bboxes
    link(11, 0, 22, 3, "STRING")  # summary_prompt -> Compile.planner_summary
    link(11, 2, 22, 4, "STRING")  # character_boxes -> Compile.planner_character_boxes

    # CreateBoundingBoxes (21) -> Layout Compile (22) -> Prompt Preview (23) -> MOSS Core (32)
    link(21, 2, 22, 0, "ARRAY")   # elements -> Compile.element
    link(22, 0, 23, 0, "STRING")  # final_prompt -> PreviewAny
    link(23, 0, 32, 1, "STRING")  # PreviewAny -> MOSSCore.prompt

    # Unet (30) -> Lora Loader (31) -> MOSS Core (32) -> SaveImage (33) + Post (40, 50)
    link(30, 0, 31, 0, "MODEL")
    link(31, 0, 32, 0, "MODEL")
    link(31, 2, 32, 2, "STRING")  # trigger_words -> MOSSCore.trigger_words (JSON-safe!)
    link(32, 0, 33, 0, "IMAGE")
    link(32, 0, 40, 0, "IMAGE")   # -> Upscale subgraph
    link(32, 0, 50, 0, "IMAGE")   # -> RMBG subgraph

    # PixAI Tagger (60 -> 61 -> 62)
    link(60, 0, 61, 0, "IMAGE")
    link(61, 0, 62, 0, "STRING")

    # =========================================================================
    # Visual Groups (non-overlapping, clear switch prefixes "^开关-")
    # =========================================================================
    groups = [
        {
            "id": 1,
            "title": "00 模块总控与操作指南",
            "bounding": [0, 0, 950, 720],
            "color": "#3c5a78",
            "font_size": 24,
            "flags": {},
        },
        {
            "id": 2,
            "title": "开关-02 27B 参考图（开启才载入视觉 mmproj）",
            "bounding": [980, 0, 380, 720],
            "color": "#7c6542",
            "font_size": 22,
            "flags": {},
        },
        {
            "id": 3,
            "title": "开关-01 27B 布局规划（默认关，零显存占用）",
            "bounding": [1390, 0, 1000, 720],
            "color": "#5d4c86",
            "font_size": 24,
            "flags": {},
        },
        {
            "id": 4,
            "title": "开关-06 图片反推 PixAI（默认关）",
            "bounding": [2430, 0, 1170, 720],
            "color": "#3d6b6b",
            "font_size": 24,
            "flags": {},
        },
        {
            "id": 5,
            "title": "核心 画幅、坐标画框与布局提示词编译（常开）",
            "bounding": [0, 770, 1830, 840],
            "color": "#356478",
            "font_size": 24,
            "flags": {},
        },
        {
            "id": 6,
            "title": "开关-03 MOSS 出图与保存（默认开；做 27B 两步微调时可先关）",
            "bounding": [1860, 770, 1740, 840],
            "color": "#3d7050",
            "font_size": 24,
            "flags": {},
        },
        {
            "id": 7,
            "title": "开关-04 超分放大 2× / 4×（默认关）",
            "bounding": [1860, 1660, 540, 340],
            "color": "#805845",
            "font_size": 22,
            "flags": {},
        },
        {
            "id": 8,
            "title": "开关-05 透明抠图 BiRefNet（默认关）",
            "bounding": [2440, 1660, 540, 370],
            "color": "#7a476e",
            "font_size": 22,
            "flags": {},
        },
    ]

    subgraphs = [
        sg_27b.to_definition(),
        sg_compile.to_definition(),
        sg_moss.to_definition(),
        sg_upscale.to_definition(),
        sg_rmbg.to_definition(),
        sg_pixai.to_definition(),
    ]

    wf: dict[str, Any] = {
        "id": stable_uuid("workflow:MOSS_模块化生产_v1"),
        "revision": 0,
        "last_node_id": max(n["id"] for n in nodes),
        "last_link_id": next_link_id - 1,
        "nodes": nodes,
        "links": links,
        "groups": groups,
        "definitions": {"subgraphs": subgraphs},
        "config": {},
        "extra": {
            "ds": {"scale": 0.42, "offset": [120, 120]},
            "frontendVersion": "1.55.18",
        },
        "version": 0.4,
    }
    validate_structure(wf)
    return wf


def validate_structure(wf: dict[str, Any]) -> None:
    """Assert strict structural integrity across root graph and every subgraph."""
    raw = json.dumps(wf, ensure_ascii=False)
    assert "uap_workbench" not in raw and "Unified-Prompt-Workbench" not in raw, "UAP reference leaked!"

    sg_by_id = {sg["id"]: sg for sg in wf["definitions"]["subgraphs"]}
    root_nodes = {n["id"]: n for n in wf["nodes"]}

    # Validate root links
    for lid, s_id, s_slot, d_id, d_slot, ltype in wf["links"]:
        assert s_id in root_nodes and d_id in root_nodes, f"Broken root link {lid}"
        assert lid in (root_nodes[s_id]["outputs"][s_slot].get("links") or []), f"Src slot missing link {lid}"
        assert root_nodes[d_id]["inputs"][d_slot]["link"] == lid, f"Dst slot link mismatch {lid}"

    # Validate each subgraph definition & root instances
    for n in wf["nodes"]:
        if n["type"] in sg_by_id:
            sg = sg_by_id[n["type"]]
            assert len(n["inputs"]) == len(sg["inputs"]), f"Input count mismatch on {sg['name']}"
            assert len(n["outputs"]) == len(sg["outputs"]), f"Output count mismatch on {sg['name']}"
            widget_inputs = [i for i in n["inputs"] if "widget" in i]
            assert len(n["widgets_values"]) == len(widget_inputs), f"widgets_values len mismatch on {sg['name']}"
            assert len(n["widgets_values_named"]) == len(widget_inputs), f"widgets_values_named len mismatch on {sg['name']}"

    for sg in wf["definitions"]["subgraphs"]:
        in_nodes = {n["id"]: n for n in sg["nodes"]}
        for lk in sg["links"]:
            oid, oslot, tid, tslot, lid = lk["origin_id"], lk["origin_slot"], lk["target_id"], lk["target_slot"], lk["id"]
            if oid == -10:
                assert lid in sg["inputs"][oslot]["linkIds"], f"SG {sg['name']} input linkId missing {lid}"
            else:
                assert lid in (in_nodes[oid]["outputs"][oslot].get("links") or []), f"SG {sg['name']} src missing {lid}"
            if tid == -20:
                assert lid in sg["outputs"][tslot]["linkIds"], f"SG {sg['name']} output linkId missing {lid}"
            else:
                assert in_nodes[tid]["inputs"][tslot]["link"] == lid, f"SG {sg['name']} dst mismatch {lid}"

    # Check group containment & non-overlap among groups
    groups = wf["groups"]
    for i in range(len(groups)):
        ax, ay, aw, ah = groups[i]["bounding"]
        for j in range(i + 1, len(groups)):
            bx, by, bw, bh = groups[j]["bounding"]
            overlap = (ax < bx + bw) and (ax + aw > bx) and (ay < by + bh) and (ay + ah > by)
            assert not overlap, f"Group overlap: {groups[i]['title']} vs {groups[j]['title']}"

    # Check root node non-overlap
    for i in range(len(wf["nodes"])):
        a = wf["nodes"][i]
        ax, ay = a["pos"]
        aw, ah = a["size"]
        for j in range(i + 1, len(wf["nodes"])):
            b = wf["nodes"][j]
            bx, by = b["pos"]
            bw, bh = b["size"]
            overlap = (ax < bx + bw) and (ax + aw > bx) and (ay < by + bh) and (ay + ah > by)
            assert not overlap, f"Node overlap: {a['id']}({a['type']}) vs {b['id']}({b['type']})"


def main() -> None:
    wf = build_workflow()
    WORKFLOW_OUT.parent.mkdir(parents=True, exist_ok=True)
    WORKFLOW_OUT.write_text(json.dumps(wf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {WORKFLOW_OUT} ({WORKFLOW_OUT.stat().st_size} bytes)")
    print(f"  Root nodes: {len(wf['nodes'])}, Root links: {len(wf['links'])}, Groups: {len(wf['groups'])}, Subgraphs: {len(wf['definitions']['subgraphs'])}")
    for sg in wf["definitions"]["subgraphs"]:
        print(f"  Subgraph [{sg['name']}]: {len(sg['nodes'])} nodes, {len(sg['inputs'])} inputs, {len(sg['outputs'])} outputs, {len(sg['links'])} links")


if __name__ == "__main__":
    main()
