"""Start ComfyUI with an explicit MOSS-First plugin profile; keep the original launcher intact."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import time
import urllib.error
import urllib.request

PROFILES = ("production", "moss-minimal", "diagnostic", "maintenance")
ENV_KEYS = (
    "LORA_MANAGER_SETTINGS_DIR",
    "UW_LIBRARY_STORE",
    "WEILIN_USER_DATA_DIR",
)


def default_env_values(root: Path) -> dict[str, str]:
    online_dbs = root.parent / "ComfyUI-local" / "online-dbs"
    return {
        "LORA_MANAGER_SETTINGS_DIR": str(online_dbs / "lora-manager-settings"),
        "UW_LIBRARY_STORE": "sqlite",
        "WEILIN_USER_DATA_DIR": str(online_dbs / "prompt_library"),
    }


def apply_default_env(env: dict[str, str], root: Path) -> dict[str, str]:
    """Populate defaults with setdefault so explicit isolation overrides (e.g. 8190) stay intact."""
    for key, value in default_env_values(root).items():
        env.setdefault(key, value)
    return {key: env[key] for key in ENV_KEYS}


def resolve_profiles_path(root: Path, explicit: Path | None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    runtime_candidate = root / "production_tools/profiles.json"
    if runtime_candidate.is_file():
        return runtime_candidate
    return Path(__file__).resolve().parent / "profiles.json"


def _parse_pid_file(pid_path: Path) -> tuple[int | None, float | None]:
    raw = pid_path.read_text(encoding="utf-8").strip()
    if not raw:
        return None, None
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and "pid" in data:
            create_time = data.get("create_time")
            return int(data["pid"]), float(create_time) if create_time is not None else None
        if isinstance(data, int):
            return data, None
    except (ValueError, TypeError):
        pass
    try:
        return int(raw.splitlines()[0].strip()), None
    except (ValueError, IndexError):
        return None, None


def stop_orphan_llama_server(root: Path) -> str | None:
    """Stop a lingering llama-server.exe tracked by temp/moss_27b_planner/llama_server.pid."""
    pid_path = root / "temp" / "moss_27b_planner" / "llama_server.pid"
    if not pid_path.is_file():
        return None
    import psutil

    pid, expected_create_time = _parse_pid_file(pid_path)
    if pid is None or pid <= 0:
        return f"Skipped invalid llama_server.pid: {pid_path}"
    try:
        proc = psutil.Process(pid)
        if not proc.is_running():
            pid_path.unlink(missing_ok=True)
            return None
        name_matches = proc.name().casefold() == "llama-server.exe"
        exe_matches = False
        try:
            exe_matches = Path(proc.exe()).name.casefold() == "llama-server.exe"
        except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
            pass
        if not (name_matches or exe_matches):
            return f"Skipped PID {pid} in llama_server.pid (not llama-server.exe)."
        if expected_create_time is not None and abs(proc.create_time() - expected_create_time) > 1.0:
            return f"Skipped PID {pid} in llama_server.pid (create_time mismatch)."
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except psutil.TimeoutExpired:
            return f"Sent terminate to orphan llama-server.exe (PID {pid}), still exiting."
        pid_path.unlink(missing_ok=True)
        return f"Stopped orphan llama-server.exe (PID {pid})."
    except psutil.NoSuchProcess:
        pid_path.unlink(missing_ok=True)
        return None
    except (psutil.AccessDenied, OSError) as exc:
        return f"Could not stop orphan llama-server.exe (PID {pid}): {exc}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=PROFILES, nargs="?", default="production")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--python", type=Path, default=None, help="Override Python executable path.")
    parser.add_argument("--profiles", type=Path, default=None, help="Override profiles.json path.")
    parser.add_argument("--port", type=int, default=8188)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--stop", action="store_true")
    parser.add_argument(
        "--memory-mode",
        choices=["single-gpu", "no-pin", "original"],
        default="no-pin",
        help="single-gpu restricts CUDA to device 0; no-pin disables pinned memory.",
    )
    parser.add_argument("--preview-method", choices=["none", "auto", "latent2rgb", "taesd"])
    parser.add_argument("--reserve-vram", type=float)
    parser.add_argument("--cuda-malloc", action="store_true")
    args = parser.parse_args()

    root = args.root.resolve()
    comfy = root / "ComfyUI"
    python = args.python.resolve() if args.python is not None else (root / "python/python.exe")
    profiles_path = resolve_profiles_path(root, args.profiles)
    config = json.loads(profiles_path.read_text(encoding="utf-8"))
    names = config[args.profile]
    for name in names:
        if not (comfy / "custom_nodes" / name).is_dir():
            raise FileNotFoundError(name)

    flags = [
        "-X", "utf8", "-B", "-s", "main.py",
        "--listen", "127.0.0.1",
        "--port", str(args.port),
        "--disable-auto-launch",
        "--disable-all-custom-nodes",
        "--whitelist-custom-nodes", *names,
    ]
    # A non-default validation port gets its own SQLite file, so a minimal/diagnostic
    # smoke server can coexist with the production UI without locking its DB.
    if args.port != 8188:
        flags += ["--database-url", f"sqlite:///{(comfy / 'user' / f'comfyui_{args.port}.db').as_posix()}"]
    if args.memory_mode == "no-pin":
        flags += ["--disable-pinned-memory"]
    if args.memory_mode == "single-gpu":
        flags += ["--cuda-device", "0"]
    if args.preview_method:
        flags += ["--preview-method", args.preview_method]
    if args.reserve_vram is not None:
        if args.reserve_vram < 0:
            parser.error("--reserve-vram must be non-negative")
        flags += ["--reserve-vram", str(args.reserve_vram)]
    if args.cuda_malloc:
        flags += ["--cuda-malloc"]

    env = os.environ.copy()
    effective_env = apply_default_env(env, root)
    state_dir = root / "production_tools/state"
    state = state_dir / f"server_{args.port}.json"

    if args.dry_run:
        print(json.dumps(
            {
                "executable": str(python),
                "cwd": str(comfy),
                "profiles": str(profiles_path),
                "args": flags,
                "env": effective_env,
            },
            ensure_ascii=False,
            indent=2,
        ))
        return

    if args.stop:
        import psutil

        receipt = json.loads(state.read_text(encoding="utf-8"))
        process = psutil.Process(receipt["pid"])
        if Path(process.exe()).resolve() != python.resolve() or process.create_time() != receipt["create_time"]:
            raise RuntimeError("Saved process identity no longer matches; no process was stopped.")
        queue = json.load(urllib.request.urlopen(f"http://127.0.0.1:{args.port}/queue", timeout=5))
        if queue.get("queue_running") or queue.get("queue_pending"):
            raise RuntimeError("Queue is not empty; finish or cancel jobs before stopping.")
        process.terminate()
        process.wait(timeout=30)
        print("ComfyUI stopped.")
        llama_msg = stop_orphan_llama_server(root)
        if llama_msg:
            print(llama_msg)
        return

    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", args.port)) == 0:
            raise RuntimeError(f"Port {args.port} already in use. Existing server was left running.")

    stamp = time.strftime("%Y%m%d_%H%M%S")
    logdir = root / "production_tools/logs"
    logdir.mkdir(parents=True, exist_ok=True)
    state_dir.mkdir(parents=True, exist_ok=True)
    env.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    with (logdir / f"{stamp}_{args.profile}.stdout.log").open("w", encoding="utf-8") as stdout, \
            (logdir / f"{stamp}_{args.profile}.stderr.log").open("w", encoding="utf-8") as stderr:
        process = subprocess.Popen(
            [str(python), *flags],
            cwd=comfy,
            env=env,
            stdout=stdout,
            stderr=stderr,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    import psutil

    receipt = {
        "pid": process.pid,
        "create_time": psutil.Process(process.pid).create_time(),
        "root": str(root),
        "port": args.port,
        "profile": args.profile,
        "memory_mode": args.memory_mode,
        "profiles": str(profiles_path),
        "args": flags,
        "env": effective_env,
    }
    state.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ComfyUI {args.profile}: PID {process.pid}; http://127.0.0.1:{args.port}; logs: {logdir}")
    for key in ENV_KEYS:
        print(f"  {key}={effective_env[key]}")


if __name__ == "__main__":
    main()
