"""Verify MOSS primary workflows and stocking texture workflow remain valid JSON without UAP contamination."""
from __future__ import annotations

import json
from pathlib import Path
import unittest


REPO = Path(__file__).resolve().parents[1]
WORKFLOWS_DIR = REPO / "snapshot/runtime/ComfyUI/user/default/workflows"
TEMPLATES_DIR = REPO / "snapshot/runtime/production_tools/templates"

UAP_FORBIDDEN_MARKERS = (
    "uap_workbench",
    "uap_layout_group",
    "uap_model_contracts",
    "DanbooruBrowserImportV05",
)


class PathsAndSkillsWorkflowTests(unittest.TestCase):
    def test_moss_workflows_are_valid_json_and_uap_free(self):
        for filename in ("MOSS_模块化生产_v1.json", "MOSS_指令编辑_v1.json"):
            path = WORKFLOWS_DIR / filename
            with self.subTest(workflow=filename):
                self.assertTrue(path.is_file(), f"Missing workflow: {path}")
                raw = path.read_text(encoding="utf-8-sig")
                data = json.loads(raw)
                self.assertIsInstance(data, dict)
                self.assertIsInstance(data.get("nodes"), list)
                self.assertGreater(len(data["nodes"]), 0)
                for marker in UAP_FORBIDDEN_MARKERS:
                    self.assertNotIn(marker, raw, f"Unexpected UAP marker {marker!r} in {filename}")

    def test_stocking_workflow_and_template_match_without_uap_layout_group(self):
        wf_path = WORKFLOWS_DIR / "生产扩展_丝袜纹理修复.json"
        tpl_path = TEMPLATES_DIR / "生产扩展_丝袜纹理修复.json"
        self.assertTrue(wf_path.is_file(), f"Missing workflow: {wf_path}")
        self.assertTrue(tpl_path.is_file(), f"Missing template: {tpl_path}")
        wf_raw = wf_path.read_text(encoding="utf-8-sig")
        tpl_raw = tpl_path.read_text(encoding="utf-8-sig")
        wf_data = json.loads(wf_raw)
        tpl_data = json.loads(tpl_raw)
        self.assertEqual(wf_data, tpl_data)
        self.assertNotIn("uap_layout_group", wf_raw)
        self.assertNotIn("uap_layout_group", tpl_raw)


if __name__ == "__main__":
    unittest.main()
