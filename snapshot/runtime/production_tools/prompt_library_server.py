"""Standalone strictly read-only HTTP browser for the prompt & tag SQLite library.

Zero imports from WeiLin / prompt_selector / dao / comfy / nodes / torch.
Uses only Python stdlib plus aiohttp.web. Every SQLite connection enforces
``mode=ro`` URI and ``PRAGMA query_only = ON`` and never writes, creates, or
repairs any database or thumbnail file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import re
import sqlite3
from typing import Any
from urllib.parse import quote

DEFAULT_DATA_DIR = Path(r"G:\ComfyUI-local\online-dbs\prompt_library")
DEFAULT_DANBOORU_ZH_DB = Path(r"G:\ComfyUI-local\projects\danbooru-tags-zh\exports\danbooru_tags.sqlite")
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8788
CACHE_CONTROL = "public, max-age=86400"
_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._()+\- \u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+$")
_IMAGE_CONTENT_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
}


def resolve_data_dir(explicit: Path | str | None = None) -> Path:
    if explicit:
        return Path(explicit)
    env_dir = os.environ.get("WEILIN_USER_DATA_DIR")
    if env_dir:
        return Path(env_dir)
    return DEFAULT_DATA_DIR


def resolve_danbooru_zh_db(data_dir: Path) -> Path:
    env_db = os.environ.get("DANBOORU_TAGS_DB")
    if env_db:
        return Path(env_db)
    local_candidate = data_dir / "danbooru_tags.sqlite"
    if local_candidate.is_file():
        return local_candidate
    try:
        if data_dir.resolve() == DEFAULT_DATA_DIR.resolve():
            return DEFAULT_DANBOORU_ZH_DB
    except OSError:
        pass
    return local_candidate


def _pick_existing(*candidates: Path) -> Path:
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


def open_readonly_db(path: Path) -> sqlite3.Connection:
    """Open an existing SQLite database strictly read-only with query_only enabled."""
    resolved = path.resolve()
    uri = f"file:{quote(resolved.as_posix(), safe='/:')}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def is_safe_filename(filename: str) -> bool:
    """Allow strictly a single path segment with no traversal or separators."""
    if not filename or filename in {".", ".."}:
        return False
    if any(ch in filename for ch in ("/", "\\", "\x00", ":")):
        return False
    if any(ord(ch) < 32 for ch in filename):
        return False
    if Path(filename).name != filename:
        return False
    if ".." in filename and (filename.startswith("..") or filename.endswith("..")):
        return False
    if not _SAFE_SEGMENT_RE.match(filename):
        return False
    return True


def thumbnail_cache_name(filename: str) -> str:
    """Match the existing SHA-1 WebP naming rule for pre-generated thumbnails."""
    return hashlib.sha1(filename.encode("utf-8", "ignore")).hexdigest() + ".webp"


def _resolve_single_file(base_dir: Path, filename: str) -> Path | None:
    if not base_dir.is_dir() or not is_safe_filename(filename):
        return None
    root = base_dir.resolve()
    candidate = root / filename
    if candidate.is_symlink():
        return None
    try:
        resolved = candidate.resolve(strict=True)
    except OSError:
        return None
    if resolved.parent != root or not resolved.is_file():
        return None
    return resolved


def _extract_prompt_record(row: sqlite3.Row, category_names: dict[str, str]) -> dict[str, Any]:
    raw_payload = row["payload"]
    try:
        payload = json.loads(raw_payload) if isinstance(raw_payload, str) else {}
    except ValueError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    cls = payload.get("_classification") if isinstance(payload.get("_classification"), dict) else {}
    image = payload.get("image") or ""
    if not isinstance(image, str):
        image = ""
    image_name = image if is_safe_filename(image) else ""
    positive_prompt = payload.get("prompt") if isinstance(payload.get("prompt"), str) else ""
    negative_prompt = ""
    for key in ("negative_prompt", "negative"):
        val = payload.get(key)
        if isinstance(val, str) and val:
            negative_prompt = val
            break
    tags = payload.get("tags") if isinstance(payload.get("tags"), list) else []
    subcategories = cls.get("subcategories") if isinstance(cls.get("subcategories"), list) else []
    cat_id = str(row["category_id"])
    return {
        "id": str(row["id"]),
        "category_id": cat_id,
        "category_name": category_names.get(cat_id, cat_id),
        "alias": str(payload.get("alias") or ""),
        "prompt": positive_prompt,
        "negative_prompt": negative_prompt,
        "description": str(payload.get("description") or ""),
        "image": image_name,
        "preview_url": f"/preview/{quote(image_name)}" if image_name else "",
        "thumb_url": f"/thumb/{quote(image_name)}" if image_name else "",
        "tags": [str(t) for t in tags if t is not None],
        "favorite": bool(payload.get("favorite", False)),
        "template": bool(payload.get("template", False)),
        "usage": str(cls.get("usage") or ""),
        "primary_class": str(cls.get("primary_class") or ""),
        "subcategories": [str(s) for s in subcategories if s is not None],
        "usage_count": int(payload.get("usage_count") or 0),
        "created_at": str(payload.get("created_at") or ""),
        "updated_at": str(payload.get("updated_at") or ""),
    }


class PromptLibraryStore:
    """Strictly read-only query facade over the prompt & tag SQLite files."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        self.data_dir = resolve_data_dir(data_dir)
        ps_dir = self.data_dir / "prompt_selector"
        self.paths = {
            "library": _pick_existing(ps_dir / "library.sqlite3", self.data_dir / "library.sqlite3"),
            "tags": _pick_existing(self.data_dir / "userdatas_zh_CN_tags.db"),
            "danbooru_zh": resolve_danbooru_zh_db(self.data_dir),
            "danbooru": _pick_existing(self.data_dir / "userdatas_zh_CN_danbooru.db"),
            "tag_search": _pick_existing(ps_dir / "cache" / "tag_search.v1.db", self.data_dir / "tag_search.v1.db"),
        }
        self.preview_dir = ps_dir / "preview"
        self.thumb_dir = ps_dir / "preview_thumbnails"
        self._conns: dict[str, sqlite3.Connection] = {}
        self._category_cache: list[dict[str, Any]] | None = None
        self._category_names: dict[str, str] | None = None
        self._counts_cache: dict[str, int] | None = None

    def _conn(self, key: str) -> sqlite3.Connection | None:
        existing = self._conns.get(key)
        if existing is not None:
            return existing
        path = self.paths[key]
        if not path.is_file():
            return None
        conn = open_readonly_db(path)
        self._conns[key] = conn
        return conn

    def close(self) -> None:
        for conn in self._conns.values():
            try:
                conn.close()
            except sqlite3.Error:
                pass
        self._conns.clear()

    def _ensure_categories(self) -> tuple[list[dict[str, Any]], dict[str, str]]:
        if self._category_cache is not None and self._category_names is not None:
            return self._category_cache, self._category_names
        conn = self._conn("library")
        if conn is None:
            self._category_cache = []
            self._category_names = {}
            return [], {}
        counts = {
            str(r["category_id"]): int(r["cnt"])
            for r in conn.execute("SELECT category_id, COUNT(*) AS cnt FROM prompts GROUP BY category_id").fetchall()
        }
        categories: list[dict[str, Any]] = []
        names: dict[str, str] = {}
        for row in conn.execute("SELECT id, name, position FROM categories ORDER BY position ASC, name ASC").fetchall():
            cid = str(row["id"])
            cname = str(row["name"])
            names[cid] = cname
            categories.append({
                "id": cid,
                "name": cname,
                "position": int(row["position"]),
                "count": counts.get(cid, 0),
            })
        self._category_cache = categories
        self._category_names = names
        return categories, names

    def health(self) -> dict[str, Any]:
        if self._counts_cache is None:
            categories, _ = self._ensure_categories()
            prompts_count = sum(item["count"] for item in categories)
            tags_count = 0
            tags_conn = self._conn("tags")
            if tags_conn is not None:
                row = tags_conn.execute("SELECT COUNT(*) FROM tag_tags").fetchone()
                tags_count = int(row[0]) if row else 0
            danbooru_count = 0
            danbooru_zh_conn = self._conn("danbooru_zh")
            if danbooru_zh_conn is not None:
                row = danbooru_zh_conn.execute("SELECT COUNT(*) FROM tag").fetchone()
                danbooru_count = int(row[0]) if row else 0
            else:
                danbooru_conn = self._conn("danbooru")
                if danbooru_conn is not None:
                    row = danbooru_conn.execute("SELECT COUNT(*) FROM danbooru_tag").fetchone()
                    danbooru_count = int(row[0]) if row else 0
            self._counts_cache = {
                "categories": len(categories),
                "prompts": prompts_count,
                "tags": tags_count,
                "danbooru_tags": danbooru_count,
            }
        db_status = {
            name: {"present": path.is_file(), "bytes": path.stat().st_size if path.is_file() else 0}
            for name, path in self.paths.items()
        }
        return {
            "status": "ok",
            "mode": "readonly",
            "data_dir": str(self.data_dir),
            "databases": db_status,
            "categories": self._counts_cache["categories"],
            "prompts": self._counts_cache["prompts"],
            "tags": self._counts_cache["tags"],
            "danbooru_tags": self._counts_cache["danbooru_tags"],
            "counts": dict(self._counts_cache),
        }

    def list_categories(self) -> list[dict[str, Any]]:
        categories, _ = self._ensure_categories()
        return categories

    def list_prompts(
        self,
        category_id: str = "",
        query: str = "",
        page: int = 1,
        page_size: int = 40,
    ) -> dict[str, Any]:
        page = max(1, int(page))
        page_size = max(1, min(200, int(page_size)))
        offset = (page - 1) * page_size
        conn = self._conn("library")
        if conn is None:
            return {"page": page, "page_size": page_size, "total": 0, "items": []}

        categories, names = self._ensure_categories()
        cat = category_id.strip()
        q = query.strip()

        where_parts: list[str] = []
        params: list[Any] = []
        if cat:
            where_parts.append("category_id = ?")
            params.append(cat)
        if q:
            where_parts.append("LOWER(payload) LIKE ? ESCAPE '\\'")
            params.append(f"%{_escape_like(q.lower())}%")

        where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""
        if not q and not cat:
            total = sum(item["count"] for item in categories)
        elif not q and cat:
            cat_map = {item["id"]: item["count"] for item in categories}
            total = cat_map.get(cat, 0)
        else:
            row = conn.execute(f"SELECT COUNT(*) FROM prompts {where_sql}", params).fetchone()
            total = int(row[0]) if row else 0

        rows = conn.execute(
            f"SELECT id, category_id, payload FROM prompts {where_sql} ORDER BY rowid ASC LIMIT ? OFFSET ?",
            [*params, page_size, offset],
        ).fetchall()
        items = [_extract_prompt_record(r, names) for r in rows]
        return {"page": page, "page_size": page_size, "total": total, "items": items}

    def search_tags(self, query: str = "", limit: int = 50) -> list[dict[str, Any]]:
        limit = max(1, min(200, int(limit)))
        q = query.strip()
        results: list[dict[str, Any]] = []
        seen_keys: set[tuple[str, str]] = set()

        tags_conn = self._conn("tags")
        search_conn = self._conn("tag_search")

        def append_tag_rows(rows: list[sqlite3.Row]) -> None:
            for r in rows:
                text = str(r["text"] or "")
                desc = str(r["desc"] or "")
                key = ("tags", f"{r['id_index']}")
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                results.append({
                    "source": "tags",
                    "id": int(r["id_index"]),
                    "text": text,
                    "desc": desc,
                    "group": str(r["group_name"] or ""),
                    "subgroup": str(r["subgroup_name"] or ""),
                    "color": str(r["color"] or ""),
                    "hot": 0,
                })

        if tags_conn is not None:
            base_select = (
                "SELECT t.id_index, t.text, t.desc, t.color, "
                "COALESCE(sg.name, '') AS subgroup_name, COALESCE(g.name, '') AS group_name "
                "FROM tag_tags t "
                "LEFT JOIN tag_subgroups sg ON sg.id_index = t.subgroup_id "
                "LEFT JOIN tag_groups g ON g.id_index = sg.group_id "
            )
            if q and search_conn is not None and len(q) >= 3:
                # FTS5 trigram index is contentless and case-sensitive; try exact then lower-case.
                rowids: list[int] = []
                for variant in dict.fromkeys((q, q.lower())):
                    fts_query = '"' + variant.replace('"', '""') + '"'
                    try:
                        matched = search_conn.execute(
                            "SELECT rowid FROM tag_search WHERE tag_search MATCH ? LIMIT ?",
                            (fts_query, limit),
                        ).fetchall()
                    except sqlite3.Error:
                        matched = []
                    for m in matched:
                        rid = int(m[0])
                        if rid not in rowids:
                            rowids.append(rid)
                    if len(rowids) >= limit:
                        break
                if rowids:
                    placeholders = ",".join("?" for _ in rowids)
                    rows = tags_conn.execute(
                        f"{base_select} WHERE t.id_index IN ({placeholders})",
                        rowids,
                    ).fetchall()
                    row_map = {int(r["id_index"]): r for r in rows}
                    append_tag_rows([row_map[rid] for rid in rowids if rid in row_map])

            if len(results) < limit:
                remaining = limit - len(results)
                if q:
                    pattern = f"%{_escape_like(q.lower())}%"
                    rows = tags_conn.execute(
                        f"{base_select} WHERE LOWER(t.text) LIKE ? ESCAPE '\\' OR LOWER(COALESCE(t.desc, '')) LIKE ? ESCAPE '\\' LIMIT ?",
                        (pattern, pattern, remaining),
                    ).fetchall()
                else:
                    rows = tags_conn.execute(f"{base_select} ORDER BY t.id_index ASC LIMIT ?", (remaining,)).fetchall()
                append_tag_rows(rows)

        if len(results) < limit:
            danbooru_zh_conn = self._conn("danbooru_zh")
            if danbooru_zh_conn is not None:
                remaining = limit - len(results)
                if q:
                    q_low = q.lower()
                    q_under = re.sub(r"\s+", "_", q_low)
                    q_space = q_low.replace("_", " ").strip()
                    pattern = f"%{_escape_like(q_low)}%"
                    raw_pattern = f"%{_escape_like(q)}%"
                    rows = danbooru_zh_conn.execute(
                        "SELECT t.id, t.tag, t.nai_tag, t.category_name, t.zh, t.count, t.notes "
                        "FROM tag t "
                        "WHERE t.tag = ? OR t.nai_tag = ? OR t.zh = ? "
                        "OR EXISTS (SELECT 1 FROM alias a WHERE a.tag_id = t.id AND a.alias_norm IN (?, ?, ?)) "
                        "OR LOWER(t.tag) LIKE ? ESCAPE '\\' OR LOWER(t.nai_tag) LIKE ? ESCAPE '\\' "
                        "OR t.zh LIKE ? ESCAPE '\\' OR t.aliases LIKE ? ESCAPE '\\' "
                        "ORDER BY (CASE WHEN t.tag = ? OR t.nai_tag = ? THEN 0 "
                        "WHEN t.zh = ? OR EXISTS (SELECT 1 FROM alias a WHERE a.tag_id = t.id AND a.alias_norm IN (?, ?, ?)) THEN 1 "
                        "ELSE 2 END) ASC, t.count DESC LIMIT ?",
                        (
                            q_under, q_space, q, q_low, q_under, q_space,
                            pattern, pattern, raw_pattern, raw_pattern,
                            q_under, q_space, q, q_low, q_under, q_space, remaining,
                        ),
                    ).fetchall()
                else:
                    rows = danbooru_zh_conn.execute(
                        "SELECT id, tag, nai_tag, category_name, zh, count, notes FROM tag ORDER BY count DESC LIMIT ?",
                        (remaining,),
                    ).fetchall()
                for r in rows:
                    cat_name = str(r["category_name"] or "")
                    zh_text = str(r["zh"] or "")
                    notes_text = str(r["notes"] or "")
                    desc = f"{zh_text} · {notes_text}" if (zh_text and notes_text) else (zh_text or notes_text)
                    results.append({
                        "source": "danbooru",
                        "id": int(r["id"]),
                        "text": str(r["nai_tag"] or r["tag"] or ""),
                        "desc": desc[:160],
                        "group": f"Danbooru·{cat_name}" if cat_name else "Danbooru",
                        "subgroup": cat_name,
                        "color": "",
                        "hot": int(r["count"] or 0),
                    })
            else:
                danbooru_conn = self._conn("danbooru")
                if danbooru_conn is not None:
                    remaining = limit - len(results)
                    if q:
                        pattern = f"%{_escape_like(q.lower())}%"
                        rows = danbooru_conn.execute(
                            "SELECT id_index, tag, translate, hot FROM danbooru_tag "
                            "WHERE LOWER(tag) LIKE ? ESCAPE '\\' OR LOWER(COALESCE(translate, '')) LIKE ? ESCAPE '\\' "
                            "ORDER BY hot DESC LIMIT ?",
                            (pattern, pattern, remaining),
                        ).fetchall()
                    else:
                        rows = danbooru_conn.execute(
                            "SELECT id_index, tag, translate, hot FROM danbooru_tag ORDER BY hot DESC LIMIT ?",
                            (remaining,),
                        ).fetchall()
                    for r in rows:
                        results.append({
                            "source": "danbooru",
                            "id": int(r["id_index"]),
                            "text": str(r["tag"] or ""),
                            "desc": str(r["translate"] or ""),
                            "group": "Danbooru",
                            "subgroup": "",
                            "color": "",
                            "hot": int(r["hot"] or 0),
                        })
        return results[:limit]

    def resolve_preview(self, filename: str) -> Path | None:
        return _resolve_single_file(self.preview_dir, filename)

    def resolve_thumb(self, filename: str) -> Path | None:
        if not is_safe_filename(filename):
            return None
        hashed = thumbnail_cache_name(filename)
        for candidate in (
            _resolve_single_file(self.thumb_dir, hashed),
            _resolve_single_file(self.thumb_dir, filename),
            _resolve_single_file(self.preview_dir, filename),
        ):
            if candidate is not None:
                return candidate
        return None


INDEX_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>提示词库只读浏览器 (8788)</title>
<style>
  :root {
    --bg: #0f1117;
    --panel: #171a23;
    --card: #1d212d;
    --border: #2c3345;
    --text: #e6ebf5;
    --muted: #9aa4ba;
    --accent: #5b9dff;
    --accent-soft: rgba(91, 157, 255, .14);
    --ok: #3ccf91;
    --warn: #f0b254;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: "Segoe UI", "Microsoft YaHei", system-ui, sans-serif;
    background: var(--bg); color: var(--text); height: 100vh; display: flex; flex-direction: column;
  }
  header {
    display: flex; align-items: center; gap: 14px; padding: 12px 18px;
    background: var(--panel); border-bottom: 1px solid var(--border); flex-wrap: wrap;
  }
  .brand { font-size: 16px; font-weight: 700; display: flex; align-items: center; gap: 8px; }
  .badge {
    font-size: 12px; padding: 2px 8px; border-radius: 999px;
    background: rgba(60, 207, 145, .15); color: var(--ok); border: 1px solid rgba(60, 207, 145, .35);
  }
  .stats { font-size: 12px; color: var(--muted); display: flex; gap: 12px; flex-wrap: wrap; }
  .tabs { margin-left: auto; display: flex; gap: 8px; }
  button, input {
    font: inherit; color: var(--text); background: var(--card);
    border: 1px solid var(--border); border-radius: 8px; padding: 7px 12px;
  }
  button { cursor: pointer; transition: border-color .15s, background .15s; }
  button:hover { border-color: var(--accent); background: var(--accent-soft); }
  button.active { background: var(--accent); color: #0b1220; border-color: var(--accent); font-weight: 600; }
  .layout { flex: 1; display: flex; min-height: 0; }
  aside {
    width: 280px; border-right: 1px solid var(--border); background: var(--panel);
    display: flex; flex-direction: column; min-height: 0;
  }
  aside .filter { padding: 10px; border-bottom: 1px solid var(--border); }
  aside .filter input { width: 100%; }
  .cat-list { flex: 1; overflow-y: auto; padding: 6px; }
  .cat-item {
    display: flex; justify-content: space-between; align-items: center; gap: 8px;
    width: 100%; text-align: left; border: 1px solid transparent; background: transparent;
    padding: 7px 10px; border-radius: 7px; margin-bottom: 2px; font-size: 13px;
  }
  .cat-item:hover { background: var(--card); border-color: var(--border); }
  .cat-item.active { background: var(--accent-soft); border-color: var(--accent); color: #fff; }
  .cat-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .cat-count { color: var(--muted); font-size: 12px; flex-shrink: 0; }
  main { flex: 1; display: flex; flex-direction: column; min-width: 0; min-height: 0; }
  .toolbar {
    display: flex; gap: 8px; align-items: center; padding: 10px 16px;
    border-bottom: 1px solid var(--border); background: rgba(23, 26, 35, .6); flex-wrap: wrap;
  }
  .toolbar input { flex: 1; min-width: 220px; }
  .content { flex: 1; overflow-y: auto; padding: 16px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 14px; }
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    overflow: hidden; display: flex; flex-direction: column;
  }
  .thumb-wrap {
    aspect-ratio: 4 / 3; background: #12151e; display: flex; align-items: center; justify-content: center;
    cursor: pointer; overflow: hidden; border-bottom: 1px solid var(--border);
  }
  .thumb-wrap img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .thumb-empty { color: var(--muted); font-size: 12px; }
  .card-body { padding: 10px 12px; display: flex; flex-direction: column; gap: 8px; flex: 1; }
  .card-title { font-weight: 600; font-size: 14px; display: flex; justify-content: space-between; gap: 8px; }
  .meta { font-size: 11px; color: var(--muted); }
  .prompt-text {
    font-size: 12px; line-height: 1.45; color: #cbd4e6; background: #141822;
    border: 1px solid var(--border); border-radius: 8px; padding: 8px;
    max-height: 110px; overflow-y: auto; word-break: break-word; white-space: pre-wrap;
  }
  .actions { display: flex; gap: 6px; margin-top: auto; flex-wrap: wrap; }
  .actions button { font-size: 12px; padding: 5px 10px; }
  .pager {
    display: flex; align-items: center; justify-content: center; gap: 10px;
    padding: 10px; border-top: 1px solid var(--border); background: var(--panel); font-size: 13px;
  }
  .tag-table { width: 100%; border-collapse: collapse; font-size: 13px; }
  .tag-table th, .tag-table td {
    text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border);
  }
  .tag-table th { color: var(--muted); font-weight: 600; background: var(--panel); position: sticky; top: 0; }
  .pill { font-size: 11px; padding: 2px 7px; border-radius: 999px; background: var(--panel); border: 1px solid var(--border); color: var(--muted); }
  .lightbox {
    position: fixed; inset: 0; background: rgba(0,0,0,.85); display: none;
    align-items: center; justify-content: center; z-index: 100; padding: 24px;
  }
  .lightbox.open { display: flex; }
  .lightbox img { max-width: 94vw; max-height: 92vh; border-radius: 10px; border: 1px solid var(--border); }
  .toast {
    position: fixed; bottom: 20px; right: 20px; background: #1e293b; color: #fff;
    border: 1px solid var(--accent); padding: 8px 14px; border-radius: 8px;
    opacity: 0; pointer-events: none; transition: opacity .2s; font-size: 13px; z-index: 120;
  }
  .toast.show { opacity: 1; }
  .hidden { display: none !important; }
</style>
</head>
<body>
<header>
  <div class="brand">提示词库浏览站 <span class="badge">纯只读 8788</span></div>
  <div class="stats" id="stats">正在加载统计…</div>
  <div class="tabs">
    <button id="tabPrompts" class="active">提示词库</button>
    <button id="tabTags">词条检索</button>
  </div>
</header>
<div class="layout" id="promptsView">
  <aside>
    <div class="filter"><input id="catFilter" type="search" placeholder="筛选分类名称…"></div>
    <div class="cat-list" id="catList"></div>
  </aside>
  <main>
    <div class="toolbar">
      <input id="promptSearch" type="search" placeholder="搜索提示词 / 别名 / 描述…">
      <button id="searchBtn">搜索</button>
      <span class="meta" id="resultMeta"></span>
    </div>
    <div class="content"><div class="grid" id="promptGrid"></div></div>
    <div class="pager">
      <button id="prevBtn">上一页</button>
      <span id="pageInfo">1 / 1</span>
      <button id="nextBtn">下一页</button>
    </div>
  </main>
</div>
<div class="layout hidden" id="tagsView">
  <main>
    <div class="toolbar">
      <input id="tagSearch" type="search" placeholder="搜索 Tag / 中文释义（支持 FTS5 三元组与 Danbooru）…">
      <button id="tagSearchBtn">检索</button>
    </div>
    <div class="content">
      <table class="tag-table">
        <thead><tr><th>来源</th><th>Tag</th><th>中文释义</th><th>分类</th><th>热度</th><th>操作</th></tr></thead>
        <tbody id="tagRows"></tbody>
      </table>
    </div>
  </main>
</div>
<div class="lightbox" id="lightbox"><img id="lightboxImg" alt="预览原图"></div>
<div class="toast" id="toast"></div>
<script>
const state = { categories: [], categoryId: '', query: '', page: 1, pageSize: 40, total: 0 };
const $ = id => document.getElementById(id);

function showToast(msg) {
  const t = $('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => t.classList.remove('show'), 1600);
}

async function copyText(text, label) {
  try {
    await navigator.clipboard.writeText(text);
    showToast(`已复制${label}`);
  } catch {
    const ta = document.createElement('textarea');
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    ta.remove();
    showToast(`已复制${label}`);
  }
}

async function loadHealth() {
  const res = await fetch('/health');
  const d = await res.json();
  $('stats').textContent = `分类 ${d.categories.toLocaleString()} · 提示词 ${d.prompts.toLocaleString()} · 词条 ${d.tags.toLocaleString()} · Danbooru ${d.danbooru_tags.toLocaleString()}`;
}

function renderCategories() {
  const filter = $('catFilter').value.trim().toLowerCase();
  const list = $('catList');
  list.replaceChildren();
  const makeBtn = (id, name, count) => {
    const btn = document.createElement('button');
    btn.className = 'cat-item' + (state.categoryId === id ? ' active' : '');
    const nameSpan = document.createElement('span');
    nameSpan.className = 'cat-name';
    nameSpan.textContent = name;
    nameSpan.title = name;
    const countSpan = document.createElement('span');
    countSpan.className = 'cat-count';
    countSpan.textContent = count;
    btn.append(nameSpan, countSpan);
    btn.onclick = () => {
      state.categoryId = id;
      state.page = 1;
      renderCategories();
      loadPrompts();
    };
    return btn;
  };
  const totalAll = state.categories.reduce((acc, c) => acc + c.count, 0);
  list.append(makeBtn('', '全部分类', totalAll));
  for (const cat of state.categories) {
    if (filter && !cat.name.toLowerCase().includes(filter)) continue;
    list.append(makeBtn(cat.id, cat.name, cat.count));
  }
}

async function loadCategories() {
  const res = await fetch('/api/categories');
  const d = await res.json();
  state.categories = d.categories || [];
  renderCategories();
}

async function loadPrompts() {
  const params = new URLSearchParams({
    category_id: state.categoryId,
    q: state.query,
    page: String(state.page),
    page_size: String(state.pageSize),
  });
  $('resultMeta').textContent = '加载中…';
  const res = await fetch('/api/prompts?' + params.toString());
  const d = await res.json();
  state.total = d.total || 0;
  const maxPage = Math.max(1, Math.ceil(state.total / state.pageSize));
  $('pageInfo').textContent = `${d.page} / ${maxPage}`;
  $('resultMeta').textContent = `共 ${state.total.toLocaleString()} 条`;
  $('prevBtn').disabled = d.page <= 1;
  $('nextBtn').disabled = d.page >= maxPage;

  const grid = $('promptGrid');
  grid.replaceChildren();
  for (const item of d.items || []) {
    const card = document.createElement('article');
    card.className = 'card';
    const thumbWrap = document.createElement('div');
    thumbWrap.className = 'thumb-wrap';
    if (item.thumb_url) {
      const img = document.createElement('img');
      img.loading = 'lazy';
      img.src = item.thumb_url;
      img.alt = item.alias || item.id;
      img.onerror = () => { thumbWrap.replaceChildren(Object.assign(document.createElement('div'), { className: 'thumb-empty', textContent: '无预览图' })); };
      thumbWrap.append(img);
      thumbWrap.onclick = () => {
        $('lightboxImg').src = item.preview_url;
        $('lightbox').classList.add('open');
      };
    } else {
      const empty = document.createElement('div');
      empty.className = 'thumb-empty';
      empty.textContent = '无预览图';
      thumbWrap.append(empty);
    }
    const body = document.createElement('div');
    body.className = 'card-body';
    const title = document.createElement('div');
    title.className = 'card-title';
    const titleText = document.createElement('span');
    titleText.textContent = item.alias || '(未命名)';
    title.append(titleText);
    if (item.usage) {
      const pill = document.createElement('span');
      pill.className = 'pill';
      pill.textContent = item.usage;
      title.append(pill);
    }
    const meta = document.createElement('div');
    meta.className = 'meta';
    meta.textContent = item.category_name;
    const promptBox = document.createElement('div');
    promptBox.className = 'prompt-text';
    promptBox.textContent = item.prompt || '';
    const actions = document.createElement('div');
    actions.className = 'actions';
    const copyPos = document.createElement('button');
    copyPos.textContent = '复制正向';
    copyPos.onclick = () => copyText(item.prompt || '', '正向提示词');
    actions.append(copyPos);
    if (item.negative_prompt) {
      const copyNeg = document.createElement('button');
      copyNeg.textContent = '复制负面';
      copyNeg.onclick = () => copyText(item.negative_prompt, '负面提示词');
      actions.append(copyNeg);
    }
    body.append(title, meta, promptBox, actions);
    card.append(thumbWrap, body);
    grid.append(card);
  }
}

async function loadTags() {
  const q = $('tagSearch').value.trim();
  const params = new URLSearchParams({ q, limit: '80' });
  const res = await fetch('/api/tags?' + params.toString());
  const d = await res.json();
  const tbody = $('tagRows');
  tbody.replaceChildren();
  for (const item of d.items || []) {
    const tr = document.createElement('tr');
    const cSrc = document.createElement('td');
    cSrc.innerHTML = '';
    const badge = document.createElement('span');
    badge.className = 'pill';
    badge.textContent = item.source;
    cSrc.append(badge);
    const cText = document.createElement('td');
    cText.textContent = item.text;
    const cDesc = document.createElement('td');
    cDesc.textContent = item.desc;
    const cGrp = document.createElement('td');
    cGrp.textContent = [item.group, item.subgroup].filter(Boolean).join(' / ');
    const cHot = document.createElement('td');
    cHot.textContent = item.hot ? item.hot.toLocaleString() : '-';
    const cAct = document.createElement('td');
    const btn = document.createElement('button');
    btn.textContent = '复制';
    btn.onclick = () => copyText(item.text, '词条');
    cAct.append(btn);
    tr.append(cSrc, cText, cDesc, cGrp, cHot, cAct);
    tbody.append(tr);
  }
}

$('catFilter').addEventListener('input', renderCategories);
$('searchBtn').onclick = () => { state.query = $('promptSearch').value.trim(); state.page = 1; loadPrompts(); };
$('promptSearch').addEventListener('keydown', e => { if (e.key === 'Enter') $('searchBtn').click(); });
$('prevBtn').onclick = () => { if (state.page > 1) { state.page -= 1; loadPrompts(); } };
$('nextBtn').onclick = () => { state.page += 1; loadPrompts(); };
$('tagSearchBtn').onclick = loadTags;
$('tagSearch').addEventListener('keydown', e => { if (e.key === 'Enter') loadTags(); });
$('tabPrompts').onclick = () => {
  $('tabPrompts').classList.add('active'); $('tabTags').classList.remove('active');
  $('promptsView').classList.remove('hidden'); $('tagsView').classList.add('hidden');
};
$('tabTags').onclick = () => {
  $('tabTags').classList.add('active'); $('tabPrompts').classList.remove('active');
  $('tagsView').classList.remove('hidden'); $('promptsView').classList.add('hidden');
  loadTags();
};
$('lightbox').onclick = () => $('lightbox').classList.remove('open');
document.addEventListener('keydown', e => { if (e.key === 'Escape') $('lightbox').classList.remove('open'); });

Promise.all([loadHealth(), loadCategories(), loadPrompts()]).catch(err => showToast('加载失败: ' + err));
</script>
</body>
</html>
"""


def _file_response(file_path: Path, web_mod: Any) -> Any:
    content_type = _IMAGE_CONTENT_TYPES.get(file_path.suffix.lower())
    if not content_type:
        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    return web_mod.FileResponse(
        path=file_path,
        headers={
            "Cache-Control": CACHE_CONTROL,
            "Content-Type": content_type,
            "X-Content-Type-Options": "nosniff",
        },
    )


def create_app(data_dir: Path | str | None = None) -> Any:
    from aiohttp import web

    store = PromptLibraryStore(data_dir)
    app = web.Application()
    app["store"] = store

    async def on_cleanup(_app: Any) -> None:
        store.close()

    app.on_cleanup.append(on_cleanup)

    async def handle_index(_request: Any) -> Any:
        return web.Response(text=INDEX_HTML, content_type="text/html", charset="utf-8")

    async def handle_health(_request: Any) -> Any:
        return web.json_response(store.health())

    async def handle_categories(_request: Any) -> Any:
        return web.json_response({"categories": store.list_categories()})

    async def handle_prompts(request: Any) -> Any:
        try:
            page = int(request.query.get("page", "1"))
            page_size = int(request.query.get("page_size", "40"))
        except ValueError:
            return web.json_response({"error": "invalid_pagination"}, status=400)
        result = store.list_prompts(
            category_id=request.query.get("category_id", ""),
            query=request.query.get("q", ""),
            page=page,
            page_size=page_size,
        )
        return web.json_response(result)

    async def handle_tags(request: Any) -> Any:
        try:
            limit = int(request.query.get("limit", "50"))
        except ValueError:
            return web.json_response({"error": "invalid_limit"}, status=400)
        q = request.query.get("q", "")
        return web.json_response({"query": q, "limit": max(1, min(200, limit)), "items": store.search_tags(q, limit)})

    async def handle_preview(request: Any) -> Any:
        raw_filename = request.match_info["filename"]
        if not is_safe_filename(raw_filename):
            return web.json_response({"error": "invalid_filename"}, status=400)
        resolved = store.resolve_preview(raw_filename)
        if resolved is None:
            return web.json_response({"error": "not_found"}, status=404)
        return _file_response(resolved, web)

    async def handle_thumb(request: Any) -> Any:
        raw_filename = request.match_info["filename"]
        if not is_safe_filename(raw_filename):
            return web.json_response({"error": "invalid_filename"}, status=400)
        resolved = store.resolve_thumb(raw_filename)
        if resolved is None:
            return web.json_response({"error": "not_found"}, status=404)
        return _file_response(resolved, web)

    app.add_routes([
        web.get("/", handle_index),
        web.get("/health", handle_health),
        web.get("/api/categories", handle_categories),
        web.get("/api/prompts", handle_prompts),
        web.get("/api/tags", handle_tags),
        web.get("/preview/{filename}", handle_preview),
        web.get("/thumb/{filename}", handle_thumb),
    ])
    return app


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=None, help="Prompt library user_data root directory.")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--open", dest="open_browser", action="store_true", help="Open the UI in the default browser.")
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    from aiohttp import web

    app = create_app(args.data_dir)
    if args.open_browser:
        import threading
        import webbrowser

        target_host = "127.0.0.1" if args.host in {"0.0.0.0", "::"} else args.host
        url = f"http://{target_host}:{args.port}/"
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    web.run_app(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
