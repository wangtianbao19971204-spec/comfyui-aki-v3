"""Offline MOSS-First profile and workflow parity regressions; no live service I/O."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import validate_profiles as profiles

TOOLS = Path(__file__).resolve().parent
SNAPSHOT = TOOLS.parent


def fixture(path, modules=(), types=(), unregistered=()):
    return {
        "path": path,
        "modules": list(modules),
        "types": list(types or unregistered),
        "unregistered": list(unregistered),
    }


class ProfileScopeRegression(unittest.TestCase):
    def test_profiles_json_matches_moss_first_four_profiles(self):
        cfg = json.loads((TOOLS / "profiles.json").read_text(encoding="utf-8"))
        self.assertEqual(set(cfg.keys()), {"production", "moss-minimal", "diagnostic", "maintenance"})
        self.assertEqual(len(cfg["production"]), 12)
        self.assertEqual(cfg["moss-minimal"], ["comfyui-lora-manager", "comfyui_memory_cleanup"])
        self.assertEqual(cfg["maintenance"], ["ComfyUI-Manager"])
        expected_diag = [p for p in cfg["production"] if p != "ComfyUI-Stocking-Texture"] + ["comfyui-dev-utils"]
        self.assertEqual(set(cfg["diagnostic"]), set(expected_diag))
        self.assertNotIn("ComfyUI-Stocking-Texture", cfg["diagnostic"])
        self.assertIn("comfyui-dev-utils", cfg["diagnostic"])
        for profile, plugins in cfg.items():
            self.assertNotIn("ComfyUI-Unified-Prompt-Workbench", plugins, profile)
            self.assertNotIn("comfyui-easy-use", plugins, profile)
            self.assertNotIn("ComfyUI-Impact-Pack", plugins, profile)
            self.assertNotIn("comfyui_controlnet_aux", plugins, profile)

    def test_selected_workflows_tracks_moss_suite(self):
        workflows = [
            fixture("workflows/MOSS_模块化生产_v1.json"),
            fixture("workflows/MOSS_精简生产_v1.json"),
            fixture("workflows/MOSS_指令编辑_v1.json"),
            fixture("workflows/UAP统一生产工作台_v2.json"),
            fixture("workflows/生产套件_01_Anima原版_LoRA生产_v2.json"),
        ]
        self.assertEqual(
            [Path(item["path"]).name for item in profiles.selected_workflows("production", workflows)],
            ["MOSS_模块化生产_v1.json", "MOSS_精简生产_v1.json", "MOSS_指令编辑_v1.json"],
        )
        self.assertEqual(
            [Path(item["path"]).name for item in profiles.selected_workflows("moss-minimal", workflows)],
            ["MOSS_精简生产_v1.json", "MOSS_指令编辑_v1.json"],
        )
        self.assertEqual(list(profiles.selected_workflows("maintenance", workflows)), [])

    def test_forbids_workbench_and_standalone_lora_manager_coexistence(self):
        plugins = ["ComfyUI-Unified-Prompt-Workbench", "comfyui-lora-manager"]
        inventory = {"checked_at": "fixture", "module_manifest": {"modules": []}, "workflows": []}
        launch = {"args": ["--disable-all-custom-nodes", "--whitelist-custom-nodes", *plugins]}
        with tempfile.TemporaryDirectory(prefix="moss-conflict-regression-") as temporary:
            root = Path(temporary)
            for name in plugins:
                (root / "ComfyUI/custom_nodes" / name).mkdir(parents=True)
            with patch.object(profiles, "ROOT", root), patch.object(
                profiles.subprocess,
                "run",
                return_value=SimpleNamespace(returncode=0, stdout=json.dumps(launch)),
            ):
                result = profiles.validate(inventory, {"production": plugins})
        self.assertFalse(result["passed"])
        self.assertTrue(any(f.get("workbench_lora_manager_conflict") for f in result["failures"]))

    def test_moss_minimal_passes_without_heavy_plugins(self):
        plugins = ["comfyui-lora-manager", "comfyui_memory_cleanup"]
        inventory = {
            "checked_at": "fixture",
            "module_manifest": {"modules": []},
            "workflows": [
                fixture("MOSS_精简生产_v1.json", ["custom_nodes.comfyui-lora-manager"]),
                fixture("MOSS_模块化生产_v1.json", ["custom_nodes.ComfyUI-MOSS-27B-Planner"], unregistered=["MOSS27BLayoutPlanner"]),
            ],
        }
        launch = {"args": ["--disable-all-custom-nodes", "--whitelist-custom-nodes", *plugins]}
        with tempfile.TemporaryDirectory(prefix="moss-minimal-regression-") as temporary:
            root = Path(temporary)
            for name in plugins:
                (root / "ComfyUI/custom_nodes" / name).mkdir(parents=True)
            with patch.object(profiles, "ROOT", root), patch.object(
                profiles.subprocess,
                "run",
                return_value=SimpleNamespace(returncode=0, stdout=json.dumps(launch)),
            ):
                result = profiles.validate(inventory, {"moss-minimal": plugins})
        self.assertTrue(result["passed"], result["failures"])
        self.assertEqual(len(result["profiles"]["moss-minimal"]["workflows"]), 1)

    def test_moss_modular_workflow_template_matches_runtime(self):
        tpl = (TOOLS / "templates/MOSS_模块化生产_v1.json").read_bytes()
        wf = (SNAPSHOT / "ComfyUI/user/default/workflows/MOSS_模块化生产_v1.json").read_bytes()
        self.assertEqual(tpl, wf)
        data = json.loads(tpl.decode("utf-8"))
        self.assertNotIn("uap_workbench", data.get("extra", {}))
        self.assertEqual(len(data.get("definitions", {}).get("subgraphs", [])), 6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
