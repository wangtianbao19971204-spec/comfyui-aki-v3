"""Isolation and read-only regression tests for standalone prompt_library_server.py."""
from __future__ import annotations

import ast
import contextlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
SERVER_PATH = REPO / "snapshot/runtime/production_tools/prompt_library_server.py"
FORBIDDEN_IMPORTS = frozenset({"prompt_selector", "dao", "comfy", "nodes", "torch"})


def _load_server_module():
    spec = importlib.util.spec_from_file_location("prompt_library_server_test", SERVER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PromptLibraryServerTests(unittest.TestCase):
    def test_source_has_zero_forbidden_imports_and_enforces_readonly_sqlite(self):
        self.assertTrue(SERVER_PATH.is_file(), f"Missing server: {SERVER_PATH}")
        source = SERVER_PATH.read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertEqual(imported & FORBIDDEN_IMPORTS, set(), f"Forbidden imports found: {imported & FORBIDDEN_IMPORTS}")
        self.assertIn("mode=ro", source)
        self.assertIn("query_only", source)

    def test_readonly_queries_against_isolated_sqlite_fixture(self):
        server = _load_server_module()
        with tempfile.TemporaryDirectory(prefix="prompt-lib-srv-") as temp:
            data_dir = Path(temp)
            ps_dir = data_dir / "prompt_selector"
            ps_dir.mkdir(parents=True)
            lib_db = ps_dir / "library.sqlite3"
            with contextlib.closing(sqlite3.connect(lib_db)) as conn:
                conn.executescript(
                    """
                    CREATE TABLE library_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                    CREATE TABLE categories (id TEXT PRIMARY KEY, name TEXT NOT NULL, position INTEGER NOT NULL, payload TEXT NOT NULL);
                    CREATE TABLE category_orders (category_id TEXT PRIMARY KEY, order_json TEXT NOT NULL);
                    CREATE TABLE prompts (id TEXT PRIMARY KEY, category_id TEXT NOT NULL, payload TEXT NOT NULL);
                    """
                )
                conn.execute(
                    "INSERT INTO categories VALUES (?, ?, ?, ?)",
                    ("cat-1", "场景示例", 0, json.dumps({"id": "cat-1", "name": "场景示例"})),
                )
                prompt_payload = {
                    "id": "p-1",
                    "alias": "晴空庭院",
                    "prompt": "blue sky, sunlit courtyard",
                    "negative_prompt": "blurry",
                    "tags": ["sky", "courtyard"],
                    "favorite": True,
                }
                conn.execute(
                    "INSERT INTO prompts VALUES (?, ?, ?)",
                    ("p-1", "cat-1", json.dumps(prompt_payload, ensure_ascii=False)),
                )
                conn.execute(
                    "INSERT INTO category_orders VALUES (?, ?)",
                    ("cat-1", json.dumps(["p-1"])),
                )
                conn.commit()

            tags_db = data_dir / "userdatas_zh_CN_tags.db"
            with contextlib.closing(sqlite3.connect(tags_db)) as conn:
                conn.executescript(
                    """
                    CREATE TABLE tag_groups (id_index INTEGER PRIMARY KEY, name TEXT, color TEXT, create_time INTEGER, p_uuid TEXT);
                    CREATE TABLE tag_subgroups (id_index INTEGER PRIMARY KEY, group_id INTEGER, name TEXT, color TEXT, create_time INTEGER, p_uuid TEXT, g_uuid TEXT);
                    CREATE TABLE tag_tags (id_index INTEGER PRIMARY KEY, subgroup_id INTEGER, text TEXT, desc TEXT, color TEXT, create_time INTEGER, t_uuid TEXT, g_uuid TEXT);
                    """
                )
                conn.execute("INSERT INTO tag_groups VALUES (1, '风景', '#89b4fa', 0, 'g1')")
                conn.execute("INSERT INTO tag_subgroups VALUES (1, 1, '天空', '#cba6f7', 0, 'g1', 'sg1')")
                conn.execute("INSERT INTO tag_tags VALUES (1, 1, 'blue_sky', '蓝天', '#94e2d5', 0, 't1', 'sg1')")
                conn.commit()

            before_lib = lib_db.read_bytes()
            before_tags = tags_db.read_bytes()

            store = server.PromptLibraryStore(data_dir)
            try:
                health = store.health()
                self.assertEqual(health["status"], "ok")
                self.assertEqual(health["mode"], "readonly")
                self.assertEqual(health["categories"], 1)
                self.assertEqual(health["prompts"], 1)
                self.assertEqual(health["tags"], 1)

                cats = store.list_categories()
                self.assertEqual(len(cats), 1)
                self.assertEqual(cats[0]["id"], "cat-1")

                listing = store.list_prompts(query="courtyard")
                self.assertEqual(listing["total"], 1)
                self.assertEqual(listing["items"][0]["id"], "p-1")
                self.assertEqual(listing["items"][0]["negative_prompt"], "blurry")

                tags = store.search_tags(query="blue_sky")
                self.assertEqual(len(tags), 1)
                self.assertEqual(tags[0]["text"], "blue_sky")

                # Connection must reject writes (mode=ro + PRAGMA query_only=ON).
                with self.assertRaises(sqlite3.OperationalError):
                    store._conn("library").execute("DELETE FROM prompts")

                # Filename guard rejects traversal/absolute paths.
                for unsafe in ("../secret.png", "a/b.png", r"a\b.png", "C:file.png", ""):
                    self.assertFalse(server.is_safe_filename(unsafe))
                self.assertTrue(server.is_safe_filename("example_01.webp"))
            finally:
                store.close()

            self.assertEqual(lib_db.read_bytes(), before_lib)
            self.assertEqual(tags_db.read_bytes(), before_tags)

    def test_readonly_danbooru_zh_sqlite_fallback_and_write_guard(self):
        server = _load_server_module()
        with tempfile.TemporaryDirectory(prefix="prompt-lib-danbooru-zh-") as temp:
            data_dir = Path(temp)
            db_path = data_dir / "danbooru_tags.sqlite"
            with contextlib.closing(sqlite3.connect(db_path)) as conn:
                conn.executescript(
                    """
                    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                    CREATE TABLE tag (
                        id INTEGER PRIMARY KEY,
                        tag TEXT NOT NULL UNIQUE,
                        nai_tag TEXT NOT NULL,
                        category INTEGER NOT NULL,
                        category_name TEXT NOT NULL,
                        zh TEXT NOT NULL DEFAULT '',
                        count INTEGER NOT NULL DEFAULT 0,
                        aliases TEXT NOT NULL DEFAULT '',
                        notes TEXT NOT NULL DEFAULT ''
                    );
                    CREATE TABLE alias (
                        alias_norm TEXT NOT NULL,
                        alias_raw TEXT NOT NULL,
                        tag_id INTEGER NOT NULL
                    );
                    """
                )
                conn.execute(
                    "INSERT INTO tag VALUES (1, 'chisa_(wuthering_waves)', 'chisa (wuthering waves)', 4, 'character', '朽叶千咲（鸣潮）', 3473, 'chisa|千咲', '《鸣潮》的可操作角色')"
                )
                conn.execute("INSERT INTO alias VALUES ('千咲', '千咲', 1)")
                conn.commit()

            before_bytes = db_path.read_bytes()
            store = server.PromptLibraryStore(data_dir)
            try:
                health = store.health()
                self.assertEqual(health["danbooru_tags"], 1)
                hits = store.search_tags(query="千咲")
                self.assertEqual(len(hits), 1)
                self.assertEqual(hits[0]["text"], "chisa (wuthering waves)")
                self.assertEqual(hits[0]["source"], "danbooru")
                self.assertEqual(hits[0]["subgroup"], "character")
                with self.assertRaises(sqlite3.OperationalError):
                    store._conn("danbooru_zh").execute("DELETE FROM tag")
            finally:
                store.close()
            self.assertEqual(db_path.read_bytes(), before_bytes)

    def test_cli_accepts_open_flag_for_launcher_cmd(self):
        server = _load_server_module()
        args = server.build_arg_parser().parse_args(["--host", "127.0.0.1", "--port", "8788", "--open"])
        self.assertEqual(args.host, "127.0.0.1")
        self.assertEqual(args.port, 8788)
        self.assertTrue(args.open_browser)


if __name__ == "__main__":
    unittest.main()
