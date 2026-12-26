"""Online hot backup for active non-secret ComfyUI SQLite databases.

Default mode is --dry-run (writes nothing). Pass --apply to execute atomic
single-copy backups via the SQLite Online Backup API (never immutable=1 on the
source), verify PRAGMA integrity_check, compute SHA-256, and update
latest_receipt.json. Strictly excludes settings.json, backups/*.zip, and
private-config/*.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
from typing import Any
from urllib.parse import quote

DEFAULT_RUNTIME_ROOT = Path(r"G:\ComfyUI-aki-v3")
DEFAULT_LOCAL_ROOT = Path(r"G:\ComfyUI-local")
DEFAULT_TARGET_DIR = DEFAULT_LOCAL_ROOT / "db-backups-latest"
EXCLUDED_SECRETS = ["settings.json", "backups/*.zip", "private-config/*"]
KEY_TABLES = {
    "library.sqlite3": ("categories", "prompts"),
    "userdatas_zh_CN_tags.db": ("tag_tags",),
    "userdatas_zh_CN_danbooru.db": ("danbooru_tag",),
    "userdatas_zh_CN_history.db": ("history",),
    "gallery_tags_cache.db": ("hot_tags", "tag_aliases"),
    "lm_model.sqlite": ("models",),
    "lm_downloaded_versions.sqlite": ("downloaded_model_versions",),
}


def _assert_not_secret(path: Path) -> None:
    lowered = path.name.casefold()
    if lowered == "settings.json" or lowered.startswith("settings.json."):
        raise ValueError(f"Refusing to back up secret settings file: {path}")
    if lowered.endswith(".zip"):
        raise ValueError(f"Refusing to back up archive zip file: {path}")
    parts = {p.casefold() for p in path.parts}
    if "private-config" in parts or "backups" in parts:
        raise ValueError(f"Refusing to back up file under excluded directory: {path}")


def _sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _pick_first_existing(*candidates: Path) -> Path:
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


def _resolve_lora_manager_root(local_root: Path) -> Path:
    env_dir = os.environ.get("LORA_MANAGER_SETTINGS_DIR")
    if env_dir:
        return Path(env_dir)
    migrated = local_root / "online-dbs" / "lora-manager-settings"
    if migrated.is_dir():
        return migrated
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        return Path(local_app) / "ComfyUI-LoRA-Manager"
    return migrated


def discover_sources(runtime_root: Path, local_root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    online_prompt = local_root / "online-dbs" / "prompt_library"
    legacy_weilin = (
        runtime_root
        / "ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/modules"
        / "WeiLin-Comfyui-Tools-V52-FullPromptSelector/user_data"
    )
    legacy_gallery_cache = (
        runtime_root
        / "ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/modules"
        / "ComfyUI-Danbooru-Gallery-V50-GalleryOnly/py/shared/data/tags_cache.db"
    )
    lm_root = _resolve_lora_manager_root(local_root)

    databases = [
        {
            "key": "library.sqlite3",
            "source": _pick_first_existing(
                online_prompt / "prompt_selector/library.sqlite3",
                legacy_weilin / "prompt_selector/library.sqlite3",
            ),
            "target_rel": "library.sqlite3",
        },
        {
            "key": "userdatas_zh_CN_tags.db",
            "source": _pick_first_existing(
                online_prompt / "userdatas_zh_CN_tags.db",
                legacy_weilin / "userdatas_zh_CN_tags.db",
            ),
            "target_rel": "userdatas_zh_CN_tags.db",
        },
        {
            "key": "userdatas_zh_CN_danbooru.db",
            "source": _pick_first_existing(
                online_prompt / "userdatas_zh_CN_danbooru.db",
                legacy_weilin / "userdatas_zh_CN_danbooru.db",
            ),
            "target_rel": "userdatas_zh_CN_danbooru.db",
        },
        {
            "key": "userdatas_zh_CN_history.db",
            "source": _pick_first_existing(
                online_prompt / "userdatas_zh_CN_history.db",
                legacy_weilin / "userdatas_zh_CN_history.db",
            ),
            "target_rel": "userdatas_zh_CN_history.db",
        },
        {
            "key": "gallery_tags_cache.db",
            "source": _pick_first_existing(
                online_prompt / "gallery_tags_cache.db",
                legacy_gallery_cache,
            ),
            "target_rel": "gallery_tags_cache.db",
        },
        {
            "key": "comfyui.db",
            "source": runtime_root / "ComfyUI/user/comfyui.db",
            "target_rel": "comfyui.db",
        },
        {
            "key": "browser_inbox.sqlite3",
            "source": local_root / "mutable-data/browser-import/inbox.sqlite3",
            "target_rel": "browser_inbox.sqlite3",
        },
        {
            "key": "lm_model.sqlite",
            "source": lm_root / "cache/model/comfyui.sqlite",
            "target_rel": "lora_manager/model_comfyui.sqlite",
        },
        {
            "key": "lm_model_update.sqlite",
            "source": lm_root / "cache/model_update/comfyui.sqlite",
            "target_rel": "lora_manager/model_update_comfyui.sqlite",
        },
        {
            "key": "lm_recipe.sqlite",
            "source": lm_root / "cache/recipe/comfyui.sqlite",
            "target_rel": "lora_manager/recipe_comfyui.sqlite",
        },
        {
            "key": "lm_downloaded_versions.sqlite",
            "source": lm_root / "cache/download_history/downloaded_versions.sqlite",
            "target_rel": "lora_manager/downloaded_versions.sqlite",
        },
        {
            "key": "lm_download_queue.sqlite",
            "source": lm_root / "cache/download_history/download_queue.sqlite",
            "target_rel": "lora_manager/download_queue.sqlite",
        },
        {
            "key": "lm_tag_fts.sqlite",
            "source": lm_root / "cache/fts/tag_fts.sqlite",
            "target_rel": "lora_manager/tag_fts.sqlite",
        },
        {
            "key": "lm_recipe_fts.sqlite",
            "source": lm_root / "cache/fts/recipe_fts.sqlite",
            "target_rel": "lora_manager/recipe_fts.sqlite",
        },
    ]

    non_secret_files = [
        {
            "key": "lora_manager_stats",
            "source": lm_root / "stats/lora_manager_stats.json",
            "target_rel": "lora_manager/lora_manager_stats.json",
        },
    ]
    return databases, non_secret_files


def _wal_bytes(db_path: Path) -> int:
    wal = db_path.with_name(db_path.name + "-wal")
    return wal.stat().st_size if wal.is_file() else 0


def _backup_sqlite(entry: dict[str, Any], target_dir: Path) -> dict[str, Any]:
    src_path: Path = entry["source"]
    _assert_not_secret(src_path)
    target_path = target_dir / entry["target_rel"]
    _assert_not_secret(target_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(f"{target_path.name}.tmp.{os.getpid()}")
    if tmp_path.exists():
        tmp_path.unlink()

    wal_before = _wal_bytes(src_path)
    # Never add immutable=1 on the source DB; use SQLite Online Backup API via mode=ro URI.
    src_uri = f"file:{quote(src_path.resolve().as_posix(), safe='/:')}?mode=ro"
    try:
        with closing(sqlite3.connect(src_uri, uri=True, timeout=30)) as src_conn, \
                closing(sqlite3.connect(str(tmp_path), timeout=30)) as dst_conn:
            src_conn.backup(dst_conn)
            integrity_rows = dst_conn.execute("PRAGMA integrity_check").fetchall()
            integrity = integrity_rows[0][0] if len(integrity_rows) == 1 else str(integrity_rows)
            if integrity != "ok":
                raise RuntimeError(f"Backup integrity_check failed for {entry['key']}: {integrity}")
            quick_rows = dst_conn.execute("PRAGMA quick_check").fetchall()
            quick = quick_rows[0][0] if len(quick_rows) == 1 else str(quick_rows)
            row_counts: dict[str, int] = {}
            tables = {
                r[0] for r in dst_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            for tbl in KEY_TABLES.get(entry["key"], ()):
                if tbl in tables:
                    row_counts[tbl] = int(dst_conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0])

        digest = _sha256_file(tmp_path)
        size_bytes = tmp_path.stat().st_size
        os.replace(tmp_path, target_path)
        for sidecar in (target_path.name + "-wal", target_path.name + "-shm"):
            sc_path = target_path.with_name(sidecar)
            if sc_path.is_file():
                sc_path.unlink()
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise

    return {
        "source": str(src_path),
        "target": str(target_path),
        "bytes": size_bytes,
        "sha256": digest,
        "integrity_check": integrity,
        "quick_check": quick,
        "row_counts": row_counts,
        "wal_before": wal_before,
        "wal_after": _wal_bytes(src_path),
    }


def _backup_json(entry: dict[str, Any], target_dir: Path) -> dict[str, Any]:
    src_path: Path = entry["source"]
    _assert_not_secret(src_path)
    target_path = target_dir / entry["target_rel"]
    _assert_not_secret(target_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(f"{target_path.name}.tmp.{os.getpid()}")
    shutil.copy2(src_path, tmp_path)
    digest = _sha256_file(tmp_path)
    size_bytes = tmp_path.stat().st_size
    os.replace(tmp_path, target_path)
    return {
        "source": str(src_path),
        "target": str(target_path),
        "bytes": size_bytes,
        "sha256": digest,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Plan only without writing files (default).")
    mode.add_argument("--apply", action="store_true", help="Execute online SQLite backups and write receipt.")
    parser.add_argument("--runtime-root", type=Path, default=DEFAULT_RUNTIME_ROOT)
    parser.add_argument("--local-root", type=Path, default=DEFAULT_LOCAL_ROOT)
    parser.add_argument("--target-dir", type=Path, default=DEFAULT_TARGET_DIR)
    args = parser.parse_args(argv)

    runtime_root = args.runtime_root.resolve()
    local_root = args.local_root.resolve()
    target_dir = args.target_dir.resolve()
    db_entries, file_entries = discover_sources(runtime_root, local_root)

    if not args.apply:
        plan = {
            "schema": 2,
            "mode": "dry-run",
            "target_dir": str(target_dir),
            "excluded_secrets": EXCLUDED_SECRETS,
            "databases": [
                {
                    "key": e["key"],
                    "source": str(e["source"]),
                    "target": str(target_dir / e["target_rel"]),
                    "exists": e["source"].is_file(),
                    "bytes": e["source"].stat().st_size if e["source"].is_file() else 0,
                    "wal_bytes": _wal_bytes(e["source"]) if e["source"].is_file() else 0,
                }
                for e in db_entries
            ],
            "non_secret_files": [
                {
                    "key": e["key"],
                    "source": str(e["source"]),
                    "target": str(target_dir / e["target_rel"]),
                    "exists": e["source"].is_file(),
                    "bytes": e["source"].stat().st_size if e["source"].is_file() else 0,
                }
                for e in file_entries
            ],
        }
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0

    target_dir.mkdir(parents=True, exist_ok=True)
    backed_dbs: dict[str, Any] = {}
    backed_files: dict[str, Any] = {}
    skipped_missing: list[str] = []

    for entry in db_entries:
        if not entry["source"].is_file():
            skipped_missing.append(entry["key"])
            continue
        backed_dbs[entry["key"]] = _backup_sqlite(entry, target_dir)

    for entry in file_entries:
        if not entry["source"].is_file():
            skipped_missing.append(entry["key"])
            continue
        backed_files[entry["key"]] = _backup_json(entry, target_dir)

    receipt = {
        "schema": 2,
        "kind": "online-db-hot-backup",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "excluded_secrets": EXCLUDED_SECRETS,
        "databases": backed_dbs,
        "non_secret_files": backed_files,
        "skipped_missing": skipped_missing,
    }
    receipt_path = target_dir / "latest_receipt.json"
    tmp_receipt = receipt_path.with_name(f"latest_receipt.json.tmp.{os.getpid()}")
    tmp_receipt.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp_receipt, receipt_path)

    summary = {
        "ok": True,
        "databases_backed_up": len(backed_dbs),
        "files_backed_up": len(backed_files),
        "skipped_missing": skipped_missing,
        "receipt": str(receipt_path),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
