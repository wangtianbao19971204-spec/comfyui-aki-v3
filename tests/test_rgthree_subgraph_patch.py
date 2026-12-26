"""Regression tests for rgthree-comfy Subgraph mode === LiteGraph.ALWAYS patch."""
from __future__ import annotations

from pathlib import Path
import unittest


REPO = Path(__file__).resolve().parents[1]
RGTHREE_ROOT = REPO / "snapshot/runtime/ComfyUI/custom_nodes/rgthree-comfy"


class RgthreeSubgraphPatchTests(unittest.TestCase):
    def test_compiled_js_and_ts_source_both_guard_subgraph_always_mode(self):
        targets = (
            RGTHREE_ROOT / "web/comfyui/utils.js",
            RGTHREE_ROOT / "src_web/comfyui/utils.ts",
        )
        for path in targets:
            with self.subTest(path=path.relative_to(REPO).as_posix()):
                self.assertTrue(path.is_file(), f"Missing rgthree file: {path}")
                content = path.read_text(encoding="utf-8")
                self.assertIn("changeModeOfNodes", content)
                self.assertIn("mode === LiteGraph.ALWAYS", content)
                self.assertIn("reduceNodesDepthFirst", content)


if __name__ == "__main__":
    unittest.main()
