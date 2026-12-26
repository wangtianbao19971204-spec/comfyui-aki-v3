"""Regression tests for prompt library SQLite single-backup retention, idle skip, and WAL cleanup."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import time
import unittest


REPO = Path(__file__).resolve().parents[1]
STORE_PATH = (
    REPO
    / "snapshot/runtime/ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench"
    / "modules/WeiLin-Comfyui-Tools-V52-FullPromptSelector/prompt_selector/library_store.py"
)
SPEC = importlib.util.spec_from_file_location("library_store_fixes_test", STORE_PATH)
library_store = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(library_store)


class LibraryStoreFixesTests(unittest.TestCase):
    def _create_store(self, root: Path):
        db_path = root / "library.sqlite3"
        store = library_store.LibraryStore(db_path, create=True)
        doc = {
            "version": "1.6",
            "last_modified": "2026-12-26T00:00:00",
            "categories": [
                {
                    "id": "cat-1",
                    "name": "Example",
                    "prompts": [{"id": "p-1", "prompt": "blue sky"}],
                }
            ],
        }
        store.commit_document(doc, library_store.ChangeSet(full=True))
        return store, db_path

    def test_backup_retain_default_is_one(self):
        self.assertEqual(library_store.BACKUP_RETAIN, 1)

    def test_retain_one_prunes_older_backups(self):
        with tempfile.TemporaryDirectory(prefix="lib-retain-") as temp:
            root = Path(temp)
            store, _ = self._create_store(root)
            try:
                backup_dir = root / "library_backups"
                first = Path(store.backup(backup_dir, retain=1))
                self.assertTrue(first.is_file())
                time.sleep(0.02)
                second = Path(store.backup(backup_dir, retain=1))
                self.assertTrue(second.is_file())
                remaining = sorted(p.name for p in backup_dir.glob("library_*.sqlite3"))
                self.assertEqual(remaining, [second.name])
                self.assertFalse(first.exists())
            finally:
                store.close()

    def test_auto_maintenance_skips_idle_backup_when_no_writes(self):
        with tempfile.TemporaryDirectory(prefix="lib-idle-") as temp:
            root = Path(temp)
            store, _ = self._create_store(root)
            try:
                backup_dir = root / "library_backups"
                maint = library_store.AutoMaintenance(
                    store,
                    backup_dir=backup_dir,
                    enable_export=False,
                    enable_backup=True,
                    backup_interval_s=0.01,
                    backup_retain=1,
                )
                maint.last_backup_attempt_at = 0.0
                maint.writes_since_backup = 0
                maint.dirty = False
                maint._tick()
                self.assertIsNone(maint.last_backup_path)
                self.assertFalse(backup_dir.exists())

                maint._final_work()
                self.assertIsNone(maint.last_backup_path)
                self.assertFalse(backup_dir.exists())

                maint.notify_write(1)
                maint._tick()
                self.assertIsNotNone(maint.last_backup_path)
                self.assertEqual(maint.writes_since_backup, 0)
                self.assertEqual(len(list(backup_dir.glob("library_*.sqlite3"))), 1)
            finally:
                store.close()

    def test_close_truncates_wal_to_zero(self):
        with tempfile.TemporaryDirectory(prefix="lib-wal-") as temp:
            root = Path(temp)
            store, db_path = self._create_store(root)
            store.close()
            wal_path = Path(str(db_path) + "-wal")
            if wal_path.exists():
                self.assertEqual(wal_path.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
