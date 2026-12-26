"""Verify standalone comfyui-lora-manager autocomplete has no dead Workbench/PromptSelector endpoints."""
from __future__ import annotations

from pathlib import Path
import unittest


REPO = Path(__file__).resolve().parents[1]
AUTOCOMPLETE_JS = (
    REPO
    / "snapshot/runtime/ComfyUI/custom_nodes/comfyui-lora-manager/web/comfyui/autocomplete.js"
)


class LoraManagerEndpointsTests(unittest.TestCase):
    def test_no_dead_prompt_selector_or_library_endpoints(self):
        self.assertTrue(AUTOCOMPLETE_JS.is_file(), f"Missing standalone autocomplete.js: {AUTOCOMPLETE_JS}")
        content = AUTOCOMPLETE_JS.read_text(encoding="utf-8")
        self.assertNotIn("/prompt_selector/", content)
        self.assertNotIn("'/library'", content)
        self.assertNotIn('"/library"', content)
        self.assertNotIn("'/library/", content)
        self.assertNotIn('"/library/', content)


if __name__ == "__main__":
    unittest.main()
