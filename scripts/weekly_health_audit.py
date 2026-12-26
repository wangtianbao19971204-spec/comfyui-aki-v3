"""Strictly read-only weekly health audit for the MOSS-First ComfyUI workspace.

Checks CIM disk space, library.sqlite3-wal size (16 MiB threshold), SQLite
quick_check (?mode=ro&immutable=1), ReparsePoints, maintain.py status, temp/logs
sizes, local ports 8188/8787/8788, and C-drive/dual-DB split-brain risks.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
from typing import Any
from urllib.parse import quote

DEFAULT_RUNTIME_ROOT = Path(r"G:\ComfyUI-aki-v3")
DEFAULT_LOCAL_ROOT = Path(r"G:\ComfyUI-local")
DEFAULT_WAL_THRESHOLD_MIB = 16.0
PORTS_TO_CHECK = (8188, 8787, 8788)
SKIP_DIR_NAMES = {".git", "preview", "preview_thumbnails", "__pycache__", "node_modules"}
REPARSE_ATTR = 0x400


def _check_disks_cim() -> dict[str, Any]:
    cmd = [
        "powershell",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        "Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | "
        "Select-Object DeviceID, VolumeName, Size, FreeSpace | ConvertTo-Json -Compress",
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
        if res.returncode != 0 or not res.stdout.strip():
            return {"ok": False, "error": f"cim_exit_{res.returncode}", "disks": []}
        raw = json.loads(res.stdout)
        items = raw if isinstance(raw, list) else [raw]
        disks = []
        warnings = []
        for item in items:
            size = int(item.get("Size") or 0)
            free = int(item.get("FreeSpace") or 0)
            free_gib = round(free / (1024 ** 3), 2)
            free_pct = round((free / size) * 100.0, 2) if size > 0 else 0.0
            dev = str(item.get("DeviceID") or "")
            low = (free_gib < 20.0) or (free_pct < 10.0)
            if low:
                warnings.append(f"{dev} low space: {free_gib} GiB ({free_pct}%)")
            disks.append({
                "device_id": dev,
                "volume_name": str(item.get("VolumeName") or ""),
                "size_gib": round(size / (1024 ** 3), 2),
                "free_gib": free_gib,
                "free_pct": free_pct,
                "low_space": low,
            })
        return {"ok": not warnings, "disks": disks, "warnings": warnings}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__, "disks": []}


def _check_wal_files(runtime_root: Path, local_root: Path, threshold_bytes: int) -> dict[str, Any]:
    candidates = [
        local_root / "online-dbs/prompt_library/prompt_selector/library.sqlite3-wal",
        runtime_root
        / "ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/modules"
        / "WeiLin-Comfyui-Tools-V52-FullPromptSelector/user_data/prompt_selector/library.sqlite3-wal",
    ]
    rows = []
    warnings = []
    for path in candidates:
        if path.is_file():
            size = path.stat().st_size
            over = size > threshold_bytes
            if over:
                warnings.append(f"WAL exceeds threshold: {path} ({round(size / (1024 ** 2), 2)} MiB)")
            rows.append({
                "path": str(path),
                "bytes": size,
                "mib": round(size / (1024 ** 2), 2),
                "exceeds_threshold": over,
            })
    return {
        "ok": not warnings,
        "threshold_mib": round(threshold_bytes / (1024 ** 2), 2),
        "wal_files": rows,
        "warnings": warnings,
    }


def _collect_sqlite_targets(runtime_root: Path, local_root: Path) -> list[Path]:
    seen: set[str] = set()
    targets: list[Path] = []

    def add(path: Path) -> None:
        if not path.is_file():
            return
        key = str(path.resolve()).casefold()
        if key not in seen:
            seen.add(key)
            targets.append(path)

    online_prompt = local_root / "online-dbs/prompt_library"
    legacy_weilin = (
        runtime_root
        / "ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/modules"
        / "WeiLin-Comfyui-Tools-V52-FullPromptSelector/user_data"
    )
    for base in (online_prompt, legacy_weilin):
        for rel in (
            "prompt_selector/library.sqlite3",
            "userdatas_zh_CN_tags.db",
            "userdatas_zh_CN_danbooru.db",
            "userdatas_zh_CN_history.db",
            "gallery_tags_cache.db",
            "prompt_selector/cache/tag_search.v1.db",
        ):
            add(base / rel)

    add(runtime_root / "ComfyUI/user/comfyui.db")
    add(local_root / "mutable-data/browser-import/inbox.sqlite3")

    for lm_root in (local_root / "online-dbs/lora-manager-settings",):
        if lm_root.is_dir():
            for p in sorted(lm_root.rglob("*.sqlite")):
                add(p)

    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        c_lm = Path(local_app) / "ComfyUI-LoRA-Manager"
        if c_lm.is_dir():
            for p in sorted(c_lm.rglob("*.sqlite")):
                add(p)

    backup_root = local_root / "db-backups-latest"
    if backup_root.is_dir():
        for p in sorted(backup_root.rglob("*")):
            if p.is_file() and p.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
                add(p)
    return targets


def _check_sqlite_databases(targets: list[Path]) -> dict[str, Any]:
    results = []
    failures = []
    for path in targets:
        uri = f"file:{quote(path.resolve().as_posix(), safe='/:')}?mode=ro&immutable=1"
        try:
            with closing(sqlite3.connect(uri, uri=True, timeout=10)) as conn:
                rows = conn.execute("PRAGMA quick_check").fetchall()
            status = rows[0][0] if len(rows) == 1 else str(rows)
            ok = status == "ok"
            if not ok:
                failures.append(str(path))
            results.append({
                "path": str(path),
                "bytes": path.stat().st_size,
                "quick_check": status,
                "ok": ok,
            })
        except Exception as exc:
            failures.append(str(path))
            results.append({
                "path": str(path),
                "bytes": path.stat().st_size if path.exists() else 0,
                "quick_check": f"error:{type(exc).__name__}",
                "ok": False,
            })
    return {"ok": not failures, "count": len(results), "failures": failures, "databases": results}


def _scan_reparse_points(roots: list[tuple[Path, int]]) -> dict[str, Any]:
    found: list[str] = []
    for base, max_depth in roots:
        if not base.is_dir():
            continue
        stack: list[tuple[Path, int]] = [(base, 0)]
        while stack:
            current, depth = stack.pop()
            try:
                with os.scandir(current) as it:
                    for entry in it:
                        try:
                            st = entry.stat(follow_symlinks=False)
                        except OSError:
                            continue
                        is_reparse = bool(getattr(st, "st_file_attributes", 0) & REPARSE_ATTR) or entry.is_symlink()
                        if is_reparse:
                            found.append(entry.path)
                            continue
                        if depth < max_depth and entry.is_dir(follow_symlinks=False):
                            if entry.name.casefold() in SKIP_DIR_NAMES:
                                continue
                            stack.append((Path(entry.path), depth + 1))
            except OSError:
                continue
    return {"count": len(found), "paths": sorted(found)}


def _dir_size(path: Path, max_files: int = 200000) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "exists": False, "bytes": 0, "mib": 0.0, "files": 0, "truncated": False}
    total = 0
    files = 0
    truncated = False
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        st = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if bool(getattr(st, "st_file_attributes", 0) & REPARSE_ATTR) or entry.is_symlink():
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(Path(entry.path))
                    elif entry.is_file(follow_symlinks=False):
                        total += st.st_size
                        files += 1
                        if files >= max_files:
                            truncated = True
                            stack.clear()
                            break
        except OSError:
            continue
    return {
        "path": str(path),
        "exists": True,
        "bytes": total,
        "mib": round(total / (1024 ** 2), 2),
        "files": files,
        "truncated": truncated,
    }


def _check_ports(ports: tuple[int, ...]) -> dict[str, Any]:
    statuses = {}
    for port in ports:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            listening = sock.connect_ex(("127.0.0.1", port)) == 0
        statuses[str(port)] = {"listening": listening}
    return statuses


def _check_maintain_status(repo_root: Path) -> dict[str, Any]:
    script = repo_root / "scripts/maintain.py"
    if not script.is_file():
        return {"ok": False, "error": "maintain_py_missing"}
    try:
        res = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(script), "status", "--json"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        if res.returncode != 0:
            return {"ok": False, "exit_code": res.returncode}
        data = json.loads(res.stdout)
        return {
            "ok": True,
            "branch": data.get("branch"),
            "head": data.get("head"),
            "working_tree_clean": data.get("working_tree_clean"),
            "changes_count": len(data.get("changes") or []),
            "hooks_configured": data.get("hooks_configured"),
            "backup_status": (data.get("backup") or {}).get("status"),
        }
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__}


def _check_split_brain(runtime_root: Path, local_root: Path) -> dict[str, Any]:
    warnings = []
    local_app = os.environ.get("LOCALAPPDATA")
    c_lm = Path(local_app) / "ComfyUI-LoRA-Manager" if local_app else None
    g_lm = local_root / "online-dbs/lora-manager-settings"
    c_lm_exists = bool(c_lm and c_lm.exists())
    g_lm_exists = g_lm.exists()
    if c_lm_exists and g_lm_exists:
        warnings.append(f"C-drive split-brain detected: both {c_lm} and {g_lm} exist")
    elif c_lm_exists:
        warnings.append(f"LoRA Manager data still on C-drive: {c_lm}")

    migrated_lib = local_root / "online-dbs/prompt_library/prompt_selector/library.sqlite3"
    legacy_lib = (
        runtime_root
        / "ComfyUI/custom_nodes/ComfyUI-Unified-Prompt-Workbench/modules"
        / "WeiLin-Comfyui-Tools-V52-FullPromptSelector/user_data/prompt_selector/library.sqlite3"
    )
    if migrated_lib.is_file() and legacy_lib.is_file():
        warnings.append("Dual prompt library DB detected (both online-dbs and legacy WeiLin exist)")

    env_snapshot = {
        key: os.environ.get(key)
        for key in ("LORA_MANAGER_SETTINGS_DIR", "WEILIN_USER_DATA_DIR", "UW_LIBRARY_STORE")
    }
    return {
        "ok": not warnings,
        "c_drive_lora_manager_exists": c_lm_exists,
        "g_drive_lora_manager_exists": g_lm_exists,
        "migrated_library_exists": migrated_lib.is_file(),
        "legacy_library_exists": legacy_lib.is_file(),
        "env": env_snapshot,
        "warnings": warnings,
    }


def run_audit(runtime_root: Path, local_root: Path, repo_root: Path, wal_threshold_mib: float) -> dict[str, Any]:
    disks = _check_disks_cim()
    wal = _check_wal_files(runtime_root, local_root, int(wal_threshold_mib * 1024 * 1024))
    sqlite_res = _check_sqlite_databases(_collect_sqlite_targets(runtime_root, local_root))
    reparse = _scan_reparse_points([
        (runtime_root, 1),
        (runtime_root / "ComfyUI/custom_nodes", 1),
        (runtime_root / "ComfyUI/models", 2),
        (local_root / "online-dbs", 2),
    ])
    maintain = _check_maintain_status(repo_root)
    sizes = [
        _dir_size(runtime_root / "temp"),
        _dir_size(runtime_root / "ComfyUI/temp"),
        _dir_size(runtime_root / "production_tools/logs"),
        _dir_size(local_root / "temp"),
    ]
    ports = _check_ports(PORTS_TO_CHECK)
    split_brain = _check_split_brain(runtime_root, local_root)

    if not sqlite_res["ok"]:
        overall = "fail"
    elif not disks["ok"] or not wal["ok"] or not split_brain["ok"] or not maintain.get("ok"):
        overall = "warn"
    else:
        overall = "ok"

    return {
        "schema": 1,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "mode": "readonly",
        "overall": overall,
        "disks": disks,
        "wal": wal,
        "sqlite": sqlite_res,
        "reparse_points": reparse,
        "maintain": maintain,
        "temp_and_logs": sizes,
        "ports": ports,
        "split_brain": split_brain,
    }


def print_human(report: dict[str, Any]) -> None:
    print(f"周巡检结论：{report['overall']}（检查时间：{report['checked_at']}）")
    print("磁盘空间：")
    for d in report["disks"].get("disks", []):
        flag = " [偏低]" if d["low_space"] else ""
        print(f"  {d['device_id']} {d['free_gib']} / {d['size_gib']} GiB ({d['free_pct']}%){flag}")
    print(f"WAL 检查：阈值 {report['wal']['threshold_mib']} MiB，发现 {len(report['wal']['wal_files'])} 个活跃 WAL")
    for w in report["wal"]["warnings"]:
        print(f"  [WARN] {w}")
    print(f"SQLite quick_check：{report['sqlite']['count']} 个库，异常 {len(report['sqlite']['failures'])} 个")
    print(f"ReparsePoint 统计：{report['reparse_points']['count']} 处")
    m = report["maintain"]
    print(f"主仓状态：{m.get('branch')} @ {str(m.get('head') or '')[:12]} | dirty={m.get('changes_count')} | backup={m.get('backup_status')}")
    print("temp / logs 体积：")
    for s in report["temp_and_logs"]:
        if s["exists"]:
            print(f"  {s['path']}: {s['mib']} MiB ({s['files']} files)")
    ports = ", ".join(f"{k}={'OPEN' if v['listening'] else 'closed'}" for k, v in report["ports"].items())
    print(f"本地端口：{ports}")
    for w in report["split_brain"]["warnings"]:
        print(f"  [WARN] {w}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Output structured JSON.")
    parser.add_argument("--runtime-root", type=Path, default=DEFAULT_RUNTIME_ROOT)
    parser.add_argument("--local-root", type=Path, default=DEFAULT_LOCAL_ROOT)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--wal-threshold-mib", type=float, default=DEFAULT_WAL_THRESHOLD_MIB)
    args = parser.parse_args(argv)

    report = run_audit(
        args.runtime_root.resolve(),
        args.local_root.resolve(),
        args.repo_root.resolve(),
        args.wal_threshold_mib,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
