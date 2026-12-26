"""Regression tests for ComfyUI-MOSS-27B-Planner layout sanitization and mmproj resolution."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[1]
NODES_PATH = REPO / "snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-MOSS-27B-Planner/nodes.py"


def _load_planner_module():
    stubs = {}
    for mod_name in ("numpy", "torch"):
        if mod_name not in sys.modules:
            try:
                __import__(mod_name)
            except ImportError:
                stub = types.ModuleType(mod_name)
                if mod_name == "torch":
                    stub.Tensor = object
                    stub.cuda = types.SimpleNamespace(
                        is_available=lambda: False,
                        empty_cache=lambda: None,
                        ipc_collect=lambda: None,
                    )
                stubs[mod_name] = stub
    with patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location("moss_27b_planner_nodes_test", NODES_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


planner = _load_planner_module()


class Moss27BPlannerTests(unittest.TestCase):
    def test_sanitize_layout_payload_preserves_character_index_after_skipped_invalid_items(self):
        payload = {
            "summary": "A bright anime courtyard scene under clear sunlight.",
            "character_boxes": [],
            "elements": [
                "not-a-dict-should-be-skipped",
                {"type": "obj", "bbox": [1, 2]},  # invalid bbox length -> skipped
                {"type": "obj", "x_min": "bad", "y_min": 0, "x_max": 100, "y_max": 100},  # bad coord -> skipped
                {
                    "type": "obj",
                    "x_min": 0,
                    "y_min": 0,
                    "x_max": 1000,
                    "y_max": 1000,
                    "desc": "Courtyard background with sunlit stone walls.",
                    "text": "",
                },
                {
                    "label": "character",
                    "type": "obj",
                    "x_min": 300,
                    "y_min": 150,
                    "x_max": 700,
                    "y_max": 950,
                    "desc": "Anime girl smiling in a blue summer dress.",
                    "text": "",
                },
                {
                    "type": "text",
                    "x_min": 100,
                    "y_min": 40,
                    "x_max": 900,
                    "y_max": 140,
                    "desc": "Clean white sans-serif title.",
                    "text": "SUMMER",
                },
            ],
        }
        raw = "<think>draft thoughts</think>\n```json\n" + json.dumps(payload) + "\n```"
        summary, elements, char_str = planner.sanitize_layout_payload(raw)
        self.assertEqual(summary, payload["summary"])
        self.assertEqual(len(elements), 3)
        self.assertEqual(elements[0]["bbox"], [0, 0, 1000, 1000])
        self.assertEqual(elements[1]["bbox"], [150, 300, 950, 700])
        self.assertEqual(elements[2]["type"], "text")
        self.assertEqual(elements[2]["text"], "SUMMER")
        # After skipping 3 invalid entries, the character element is at 1-based index 2 (not 5).
        self.assertEqual(char_str, "2")

    def test_sanitize_layout_payload_ignores_text_box_in_character_boxes_and_clamps_bounds(self):
        payload = {
            "summary": "Minimal layout.",
            "character_boxes": [1, 2, 99],
            "elements": [
                {"type": "obj", "x_min": 600, "y_min": 500, "x_max": 400, "y_max": 505, "desc": "Subject", "text": ""},
                {"type": "text", "x_min": 50, "y_min": 50, "x_max": 250, "y_max": 120, "desc": "Sign", "text": "HI"},
                {"type": "text", "x_min": 10, "y_min": 10, "x_max": 200, "y_max": 80, "desc": "Empty text", "text": ""},
            ],
        }
        _, elements, char_str = planner.sanitize_layout_payload(json.dumps(payload))
        self.assertEqual(len(elements), 3)
        # Reversed x bounds swapped; tiny y span expanded to >= 16.
        y0, x0, y1, x1 = elements[0]["bbox"]
        self.assertEqual((x0, x1), (400, 600))
        self.assertGreaterEqual(y1 - y0, 16)
        # Text element without text falls back to obj.
        self.assertEqual(elements[2]["type"], "obj")
        # Only box 1 is a valid obj character box; box 2 is text, box 99 is out of range.
        self.assertEqual(char_str, "1")

    def test_resolve_mmproj_does_not_silently_attach_mismatched_mmproj(self):
        with tempfile.TemporaryDirectory(prefix="moss-mmproj-") as temp:
            llm_dir = Path(temp)
            (llm_dir / "Huihui-Qwen3.8-27B-abliterated-Q8_0.gguf").write_bytes(b"")
            (llm_dir / "Qwen3-VL-8B-Instruct.gguf").write_bytes(b"")
            (llm_dir / "Unrelated-TextOnly-14B.gguf").write_bytes(b"")
            (llm_dir / "mmproj-model-bf16.gguf").write_bytes(b"")
            (llm_dir / "Qwen3-VL-8B-Instruct.mmproj-f16.gguf").write_bytes(b"")

            with patch.object(planner, "_llm_models_dir", return_value=llm_dir):
                self.assertIsNone(planner._resolve_mmproj("Unrelated-TextOnly-14B.gguf", "auto"))
                self.assertIsNone(planner._resolve_mmproj("Huihui-Qwen3.8-27B-abliterated-Q8_0.gguf", "none"))
                self.assertEqual(
                    planner._resolve_mmproj("Huihui-Qwen3.8-27B-abliterated-Q8_0.gguf", "auto"),
                    llm_dir / "mmproj-model-bf16.gguf",
                )
                self.assertEqual(
                    planner._resolve_mmproj("Qwen3-VL-8B-Instruct.gguf", "auto"),
                    llm_dir / "Qwen3-VL-8B-Instruct.mmproj-f16.gguf",
                )
                self.assertEqual(
                    planner._resolve_mmproj("Unrelated-TextOnly-14B.gguf", "mmproj-model-bf16.gguf"),
                    llm_dir / "mmproj-model-bf16.gguf",
                )
                self.assertIsNone(
                    planner._resolve_mmproj("Unrelated-TextOnly-14B.gguf", "missing.mmproj.gguf")
                )


if __name__ == "__main__":
    unittest.main()
