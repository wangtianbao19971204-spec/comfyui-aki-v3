"""Guard against upstream ComfyUI updates dropping the Huishi startup boundary in main.py."""
from __future__ import annotations

from pathlib import Path
import unittest


REPO = Path(__file__).resolve().parents[1]
MAIN_PY = REPO / "snapshot/runtime/ComfyUI/main.py"


class HuishiMainGuardTests(unittest.TestCase):
    def test_huishi_profile_guard_present_in_first_30_lines_of_main_py(self):
        self.assertTrue(MAIN_PY.is_file(), f"Missing ComfyUI main.py: {MAIN_PY}")
        head_lines = MAIN_PY.read_text(encoding="utf-8").splitlines()[:30]
        head_text = "\n".join(head_lines)
        self.assertIn("AKI_HUISHI_PROFILE", head_text)
        self.assertIn("apply_gui_profile", head_text)


if __name__ == "__main__":
    unittest.main()
