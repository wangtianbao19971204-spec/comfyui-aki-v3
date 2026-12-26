"""Regression tests for MOSS-First profiles.json structure and mutual-exclusion invariants."""
from __future__ import annotations

import json
from pathlib import Path
import unittest


REPO = Path(__file__).resolve().parents[1]
PROFILES_PATH = REPO / "snapshot/runtime/production_tools/profiles.json"
REQUIRED_PROFILES = ("production", "moss-minimal", "diagnostic", "maintenance")


class LaunchAndProfilesTests(unittest.TestCase):
    def test_profiles_contain_all_four_moss_first_tiers(self):
        self.assertTrue(PROFILES_PATH.is_file(), f"Missing profiles.json: {PROFILES_PATH}")
        data = json.loads(PROFILES_PATH.read_text(encoding="utf-8-sig"))
        self.assertIsInstance(data, dict)
        for name in REQUIRED_PROFILES:
            with self.subTest(profile=name):
                self.assertIn(name, data)
                plugins = data[name]
                self.assertIsInstance(plugins, list)
                self.assertGreater(len(plugins), 0)
                self.assertEqual(len(plugins), len(set(plugins)), f"Duplicate plugin in profile {name}")

    def test_no_easy_use_and_no_workbench_with_standalone_lora_manager_coexistence(self):
        data = json.loads(PROFILES_PATH.read_text(encoding="utf-8-sig"))
        for name, plugins in data.items():
            with self.subTest(profile=name):
                lowered = {p.casefold() for p in plugins}
                self.assertNotIn("comfyui-easy-use", lowered, f"Retired comfyui-easy-use found in {name}")
                has_workbench = "comfyui-unified-prompt-workbench" in lowered
                has_standalone_lm = "comfyui-lora-manager" in lowered
                self.assertFalse(
                    has_workbench and has_standalone_lm,
                    f"Workbench and standalone comfyui-lora-manager must never coexist in profile {name}",
                )

    def test_production_profile_includes_core_moss_plugins(self):
        data = json.loads(PROFILES_PATH.read_text(encoding="utf-8-sig"))
        production = set(data["production"])
        for required in (
            "comfyui-lora-manager",
            "ComfyUI-MOSS-27B-Planner",
            "rgthree-comfy",
            "comfyui_memory_cleanup",
        ):
            self.assertIn(required, production)


if __name__ == "__main__":
    unittest.main()
