"""Native ComfyUI nodes for optional local GGUF (27B/8B) MOSS-Image layout planning.

Uses the local standalone `tools/llama.cpp/llama-server.exe` process so that
unloading after generation reclaims 100% of GPU VRAM cleanly before MOSS runs.
"""
from __future__ import annotations

import atexit
import base64
import gc
import io
import json
import logging
import os
import re
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
import torch

try:
    import comfy.model_management as model_management
except Exception:  # pragma: no cover - offline unit test fallback
    model_management = None

try:
    import folder_paths
except Exception:  # pragma: no cover - offline unit test fallback
    folder_paths = None

logger = logging.getLogger("ComfyUI-MOSS-27B-Planner")

# Resolve workspace root: .../ComfyUI/custom_nodes/ComfyUI-MOSS-27B-Planner/nodes.py -> parents[3]
NODE_DIR = Path(__file__).resolve().parent
COMFY_DIR = NODE_DIR.parents[1]
RUNTIME_ROOT = COMFY_DIR.parent
DEFAULT_LLAMA_SERVER = RUNTIME_ROOT / "tools" / "llama.cpp" / "llama-server.exe"
DEFAULT_LLM_DIR = COMFY_DIR / "models" / "LLM"

_SERVER_LOCK = threading.Lock()
_ACTIVE_SERVER: dict[str, Any] = {
    "proc": None,
    "port": None,
    "signature": None,
    "log_file": None,
}

LAYOUT_SYSTEM_PROMPT = """You are an expert visual director and MOSS-Image spatial layout architect.
Convert the user's request (and optional reference image) into a structured MOSS-Image layout plan in strict JSON.

Rules:
1. Explicit 0..1000 canvas coordinates:
   - x_min, x_max are HORIZONTAL positions (0 = left edge, 500 = horizontal center, 1000 = right edge), with 0 <= x_min < x_max <= 1000.
   - y_min, y_max are VERTICAL positions (0 = top edge, 500 = vertical center, 1000 = bottom edge), with 0 <= y_min < y_max <= 1000.
2. Drawing order: order `elements` from BACK to FRONT (background first, main characters/objects next, foreground props and text overlays last).
3. `summary`: 2 concise English sentences describing the overall style, atmosphere, lighting, color palette, and framing.
4. `elements`: 2 to 8 well-spaced boxes matching the requested canvas aspect ratio (keep x_max - x_min >= 80 and y_max - y_min >= 50 unless small icon).
   - Visual subjects/objects/characters: set `"type": "obj"`, `"text": ""`, and write 1-2 concise English visual sentences in `"desc"` (appearance, clothing, pose, lighting).
   - Rendered text/titles/signs: set `"type": "text"`, put the EXACT verbatim text (preserve Chinese or English characters exactly) in `"text"`, and write 1 concise English sentence describing typography/color/lighting in `"desc"`.
5. `character_boxes`: list of 1-based indices referencing `elements` (e.g. [2]) for boxes depicting human/anime characters (only `"type": "obj"` elements).
6. Output ONLY valid JSON matching the schema. No markdown fences or commentary."""

CAPTION_SYSTEM_PROMPT = """You are an expert visual director writing a rich, cohesive natural-language prompt for MOSS-Image.
Expand the user's brief idea (and optional reference image) into a clear, vivid English image description (2-3 concise paragraphs covering subject/character details, pose & composition, environment/props, lighting, palette, and rendering style).
Keep any quoted text to render verbatim (Chinese or English). Output ONLY the final prompt text with no preamble, markdown fences, or explanations."""

LAYOUT_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["summary", "character_boxes", "elements"],
    "properties": {
        "summary": {"type": "string"},
        "character_boxes": {
            "type": "array",
            "items": {"type": "integer", "minimum": 1, "maximum": 32},
        },
        "elements": {
            "type": "array",
            "minItems": 1,
            "maxItems": 16,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["type", "x_min", "y_min", "x_max", "y_max", "desc", "text"],
                "properties": {
                    "type": {"type": "string", "enum": ["obj", "text"]},
                    "x_min": {"type": "integer", "minimum": 0, "maximum": 1000},
                    "y_min": {"type": "integer", "minimum": 0, "maximum": 1000},
                    "x_max": {"type": "integer", "minimum": 0, "maximum": 1000},
                    "y_max": {"type": "integer", "minimum": 0, "maximum": 1000},
                    "desc": {"type": "string"},
                    "text": {"type": "string"},
                },
            },
        },
    },
}


def _llm_models_dir() -> Path:
    if folder_paths is not None:
        base = Path(folder_paths.models_dir) / "LLM"
        if base.is_dir():
            return base
    return DEFAULT_LLM_DIR


def _list_gguf_models() -> tuple[list[str], list[str]]:
    llm_dir = _llm_models_dir()
    models: list[str] = []
    mmprojs: list[str] = []
    if llm_dir.is_dir():
        for entry in sorted(llm_dir.iterdir()):
            if not entry.is_file() or entry.suffix.lower() != ".gguf":
                continue
            if "mmproj" in entry.name.lower():
                mmprojs.append(entry.name)
            else:
                models.append(entry.name)
    # Prefer Huihui 27B first if present
    models.sort(key=lambda n: (0 if "27b" in n.lower() else 1, n.lower()))
    if not models:
        models = ["(ComfyUI/models/LLM 中未找到 .gguf 模型)"]
    return models, mmprojs


def _resolve_mmproj(model_name: str, mmproj_choice: str) -> Path | None:
    if mmproj_choice == "none":
        return None
    llm_dir = _llm_models_dir()
    if mmproj_choice != "auto":
        candidate = llm_dir / mmproj_choice
        return candidate if candidate.is_file() else None
    _, mmprojs = _list_gguf_models()
    if not mmprojs:
        return None
    lower_model = model_name.lower()
    if "qwen3-vl-8b" in lower_model:
        for m in mmprojs:
            if "qwen3-vl-8b" in m.lower():
                return llm_dir / m
    if "27b" in lower_model or "huihui" in lower_model:
        for m in mmprojs:
            if "mmproj-model" in m.lower() or "27b" in m.lower():
                return llm_dir / m
    return None


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _log_dir() -> Path:
    log_dir = RUNTIME_ROOT / "temp" / "moss_27b_planner"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def _pid_file(log_dir: Path | None = None) -> Path:
    return (log_dir if log_dir is not None else _log_dir()) / "llama_server.pid"


def _check_server_health(port: int | None, timeout: float = 2.0) -> bool:
    if not port:
        return False
    health_url = f"http://127.0.0.1:{int(port)}/health"
    try:
        with urllib.request.urlopen(health_url, timeout=timeout) as resp:
            if resp.status != 200:
                return False
            body = resp.read().decode("utf-8", errors="replace").strip()
            if not body:
                return True
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return True
            if isinstance(data, dict) and "status" in data:
                return str(data["status"]).lower() == "ok"
            return True
    except Exception:
        return False


def _get_process_cmdline(pid: int) -> str | None:
    if pid <= 0:
        return None
    if os.name == "nt":
        try:
            res = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}' -ErrorAction SilentlyContinue).CommandLine",
                ],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if res.returncode == 0:
                out = (res.stdout or "").strip()
                return out or None
        except Exception:
            return None
        return None
    try:
        raw = Path(f"/proc/{int(pid)}/cmdline").read_text(encoding="utf-8", errors="replace")
        cmdline = raw.replace("\x00", " ").strip()
        return cmdline or None
    except Exception:
        return None


def _terminate_pid(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(int(pid)), "/T", "/F"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    else:
        import signal
        os.kill(int(pid), signal.SIGTERM)


def _cleanup_stale_pid_file(log_dir: Path, active_pid: int | None = None) -> None:
    pid_path = _pid_file(log_dir)
    if not pid_path.is_file():
        return
    try:
        data = json.loads(pid_path.read_text(encoding="utf-8"))
        pid = int(data.get("pid") or 0) if isinstance(data, dict) else 0
    except Exception:
        pid = 0
    if pid > 0 and pid != active_pid:
        cmdline = _get_process_cmdline(pid)
        if cmdline and "llama-server" in cmdline.lower():
            logger.warning("Terminating stale llama-server orphan pid=%s", pid)
            try:
                _terminate_pid(pid)
            except Exception as exc:  # pragma: no cover
                logger.warning("Failed to terminate stale llama-server pid=%s: %s", pid, exc)
    try:
        pid_path.unlink()
    except OSError:
        pass


def _write_pid_file(log_dir: Path, pid: int, port: int, exe: Path) -> None:
    pid_path = _pid_file(log_dir)
    payload = {"pid": int(pid), "port": int(port), "exe": str(exe)}
    with open(pid_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def _prune_old_logs(log_dir: Path, keep: int = 3) -> None:
    logs = sorted(
        log_dir.glob("llama_server_*.err.log"),
        key=lambda p: (p.stat().st_mtime, p.name),
        reverse=True,
    )
    for stale in logs[keep:]:
        try:
            stale.unlink()
        except OSError:
            pass


def _stop_active_server_unlocked() -> None:
    proc = _ACTIVE_SERVER.get("proc")
    stopped_pid = getattr(proc, "pid", None)
    if proc is not None:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=4)
        except Exception as exc:  # pragma: no cover
            logger.warning("Failed to stop llama-server: %s", exc)
    _ACTIVE_SERVER["proc"] = None
    _ACTIVE_SERVER["port"] = None
    _ACTIVE_SERVER["signature"] = None
    if stopped_pid is not None:
        pid_path = RUNTIME_ROOT / "temp" / "moss_27b_planner" / "llama_server.pid"
        if pid_path.is_file():
            try:
                data = json.loads(pid_path.read_text(encoding="utf-8"))
                if isinstance(data, dict) and int(data.get("pid") or 0) == int(stopped_pid):
                    pid_path.unlink()
            except Exception:
                pass


def _stop_active_server() -> None:
    with _SERVER_LOCK:
        _stop_active_server_unlocked()


atexit.register(_stop_active_server)


def _unload_comfy_vram() -> None:
    if model_management is not None:
        try:
            model_management.unload_all_models()
            model_management.soft_empty_cache()
        except Exception as exc:
            logger.warning("ComfyUI VRAM unload warning: %s", exc)
    gc.collect()
    if torch.cuda.is_available():
        try:
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
        except Exception:
            pass


def _is_port_conflict_error(log_tail: str) -> bool:
    low = (log_tail or "").lower()
    return any(
        token in low
        for token in (
            "address already in use",
            "wsaeaddrinuse",
            "10048",
            "couldn't bind",
            "failed to bind",
            "bind error",
            "port already in use",
        )
    )


def _ensure_server(
    model_path: Path,
    mmproj_path: Path | None,
    ctx_size: int,
    gpu_layers: int,
    timeout_sec: int = 240,
) -> tuple[int, bool]:
    """Start or reuse a local llama-server instance. Returns (port, started_new)."""
    exe = DEFAULT_LLAMA_SERVER
    if not exe.is_file():
        raise FileNotFoundError(f"找不到本地 llama-server.exe：{exe}")
    if not model_path.is_file():
        raise FileNotFoundError(f"找不到 GGUF 模型文件：{model_path}")

    signature = (str(model_path), str(mmproj_path or ""), int(ctx_size), int(gpu_layers))
    max_attempts = 3
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    with _SERVER_LOCK:
        proc = _ACTIVE_SERVER.get("proc")
        if proc is not None and proc.poll() is None and _ACTIVE_SERVER.get("signature") == signature:
            existing_port = _ACTIVE_SERVER.get("port")
            if _check_server_health(existing_port, timeout=2.0):
                return int(existing_port), False
            logger.warning("Existing llama-server on port %s failed health check; restarting.", existing_port)

        _stop_active_server_unlocked()
        log_dir = _log_dir()
        _cleanup_stale_pid_file(log_dir)

        last_err = ""
        for attempt in range(1, max_attempts + 1):
            port = _pick_free_port()
            timestamp = f"{time.strftime('%Y%m%d_%H%M%S')}-{int(time.time() * 1000) % 1000:03d}"
            err_log = log_dir / f"llama_server_{timestamp}_{os.getpid()}.err.log"

            cmd = [
                str(exe),
                "-m", str(model_path),
                "-c", str(int(ctx_size)),
                "--fit", "on",
                "--fit-target", "1024",
                "-ctk", "q8_0",
                "-ctv", "q8_0",
                "--reasoning", "off",
                "--no-reasoning-preserve",
                "--host", "127.0.0.1",
                "--port", str(port),
                "--no-webui",
                "-np", "1",
                "-fa", "on",
                "--jinja",
            ]
            if gpu_layers >= 0:
                cmd.extend(["-ngl", str(int(gpu_layers))])
            if mmproj_path is not None:
                cmd.extend(["--mmproj", str(mmproj_path), "--image-min-tokens", "1024"])

            err_handle = err_log.open("wb")
            try:
                proc = subprocess.Popen(
                    cmd,
                    cwd=str(exe.parent),
                    stdout=subprocess.DEVNULL,
                    stderr=err_handle,
                    creationflags=creationflags,
                )
            except Exception:
                err_handle.close()
                raise
            err_handle.close()

            _prune_old_logs(log_dir, keep=3)
            _write_pid_file(log_dir, proc.pid, port, exe)
            _ACTIVE_SERVER["proc"] = proc
            _ACTIVE_SERVER["port"] = port
            _ACTIVE_SERVER["signature"] = signature
            _ACTIVE_SERVER["log_file"] = str(err_log)

            # Poll /health until ready
            deadline = time.monotonic() + timeout_sec
            retrying_port = False
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    tail = ""
                    try:
                        tail = err_log.read_text(encoding="utf-8", errors="replace")[-1500:]
                    except Exception:
                        pass
                    _stop_active_server_unlocked()
                    if attempt < max_attempts and _is_port_conflict_error(tail):
                        logger.warning(
                            "llama-server port %s conflicted (attempt %d/%d); retrying with a new port.",
                            port,
                            attempt,
                            max_attempts,
                        )
                        retrying_port = True
                        break
                    raise RuntimeError(f"llama-server 提前退出（exit={proc.returncode}）：\n{tail}")
                if _check_server_health(port, timeout=2.0):
                    return port, True
                last_err = f"port {port} not ready"
                time.sleep(0.4)

            if retrying_port:
                continue

            _stop_active_server_unlocked()
            raise TimeoutError(f"等待本地 llama-server 就绪超时（{timeout_sec}s）：{last_err}")

        raise RuntimeError(f"llama-server 启动重试 {max_attempts} 次后仍失败：{last_err}")


def _tensor_to_data_uri(image_tensor: torch.Tensor, max_side: int = 1024) -> str:
    arr = image_tensor[0].detach().cpu().numpy()
    arr = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    pil = Image.fromarray(arr)
    if pil.mode != "RGB":
        pil = pil.convert("RGB")
    w, h = pil.size
    longest = max(w, h)
    if longest > max_side:
        scale = max_side / float(longest)
        pil = pil.resize((max(16, int(round(w * scale))), max(16, int(round(h * scale)))), Image.LANCZOS)
    buf = io.BytesIO()
    pil.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _strip_thinking_and_fences(text: str) -> str:
    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE).strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, flags=re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()
    return cleaned


def sanitize_layout_payload(raw_text: str) -> tuple[str, list[dict[str, Any]], str]:
    """Parse and sanitize LLM layout JSON into (summary, elements_for_create_bboxes, character_boxes_str)."""
    cleaned = _strip_thinking_and_fences(raw_text)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            data = json.loads(cleaned[start : end + 1])
        else:
            raise ValueError(f"27B 输出不是合法 JSON：{cleaned[:400]}")

    if not isinstance(data, dict):
        raise ValueError("27B 输出的 JSON 顶层必须是对象")

    summary = str(data.get("summary") or "").strip()
    raw_elements = data.get("elements")
    if not isinstance(raw_elements, list):
        raw_elements = data.get("items") if isinstance(data.get("items"), list) else []

    elements: list[dict[str, Any]] = []
    is_char_flags: list[bool] = []
    for item in raw_elements:
        if not isinstance(item, dict):
            continue
        if all(k in item for k in ("x_min", "y_min", "x_max", "y_max")):
            try:
                x0 = int(round(float(item["x_min"])))
                y0 = int(round(float(item["y_min"])))
                x1 = int(round(float(item["x_max"])))
                y1 = int(round(float(item["y_max"])))
            except (TypeError, ValueError):
                continue
        else:
            bbox = item.get("bbox")
            if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
                continue
            try:
                y0, x0, y1, x1 = [int(round(float(v))) for v in bbox]
            except (TypeError, ValueError):
                continue
        y0, y1 = max(0, min(1000, y0)), max(0, min(1000, y1))
        x0, x1 = max(0, min(1000, x0)), max(0, min(1000, x1))
        if y0 > y1:
            y0, y1 = y1, y0
        if x0 > x1:
            x0, x1 = x1, x0
        if y1 - y0 < 16:
            y1 = min(1000, y0 + 16)
            if y1 - y0 < 16:
                y0 = max(0, y1 - 16)
        if x1 - x0 < 16:
            x1 = min(1000, x0 + 16)
            if x1 - x0 < 16:
                x0 = max(0, x1 - 16)

        raw_type = str(item.get("type") or item.get("label") or "obj").strip().lower()
        etype = "text" if raw_type == "text" else "obj"
        desc = str(item.get("desc") or item.get("caption") or "").strip()
        text_val = str(item.get("text") or "").strip()
        if etype == "text" and not text_val:
            etype = "obj"
        elem: dict[str, Any] = {
            "type": etype,
            "bbox": [y0, x0, y1, x1],
            "desc": desc,
        }
        if etype == "text":
            elem["text"] = text_val
        elements.append(elem)
        is_char_flags.append(str(item.get("label", "")).strip().lower() == "character")

    raw_chars = data.get("character_boxes", [])
    char_indices: list[int] = []
    if isinstance(raw_chars, str):
        raw_chars = [int(m) for m in re.findall(r"\d+", raw_chars)]
    if isinstance(raw_chars, list):
        for idx in raw_chars:
            try:
                i = int(idx)
            except (TypeError, ValueError):
                continue
            if 1 <= i <= len(elements) and elements[i - 1]["type"] == "obj" and i not in char_indices:
                char_indices.append(i)
    # Also auto-mark elements explicitly labelled "character" if LLM used items/label format
    for i, is_char in enumerate(is_char_flags, start=1):
        if is_char and elements[i - 1]["type"] == "obj" and i not in char_indices:
            char_indices.append(i)

    char_str = ", ".join(str(i) for i in sorted(char_indices))
    return summary, elements, char_str


def _call_chat_completion(
    port: int,
    system_prompt: str,
    user_text: str,
    image_uri: str | None,
    temperature: float,
    max_tokens: int,
    seed: int,
    use_json_schema: bool,
    timeout_sec: int = 600,
) -> str:
    if image_uri is not None:
        user_content: Any = [
            {"type": "image_url", "image_url": {"url": image_uri}},
            {"type": "text", "text": user_text},
        ]
    else:
        user_content = user_text

    payload: dict[str, Any] = {
        "model": "local-gguf",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        "temperature": float(temperature),
        "max_tokens": int(max_tokens),
        "seed": int(seed),
        "chat_template_kwargs": {"enable_thinking": False},
    }
    if use_json_schema:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "moss_layout",
                "strict": True,
                "schema": LAYOUT_JSON_SCHEMA,
            },
        }

    req = urllib.request.Request(
        url=f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            body = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"llama-server HTTP {exc.code}: {err_body[:600]}") from exc

    parsed = json.loads(body)
    choices = parsed.get("choices") or []
    if not choices:
        raise RuntimeError(f"llama-server 未返回 choices：{body[:400]}")
    content = choices[0].get("message", {}).get("content", "")
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError(f"llama-server 返回空内容：{body[:400]}")
    return content


class MOSS27BLayoutPlanner:
    """Optional local 27B/8B GGUF planner producing MOSS global prompt + 0-1000 BBox JSON."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        models, mmprojs = _list_gguf_models()
        mmproj_choices = ["auto", "none", *mmprojs]
        return {
            "required": {
                "enabled": ("BOOLEAN", {"default": False, "tooltip": "关闭时不加载 27B、不占显存，直接透传空值。"}),
                "user_idea": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "输入中文或英文画面想法（开启 27B 后生效）；可同时在左侧接入参考图。",
                    },
                ),
                "mode": (["layout_json", "caption_only"], {"default": "layout_json"}),
                "width": ("INT", {"default": 1024, "min": 256, "max": 4096, "step": 16}),
                "height": ("INT", {"default": 1280, "min": 256, "max": 4096, "step": 16}),
                "model_gguf": (models, {"default": models[0]}),
                "mmproj_gguf": (mmproj_choices, {"default": "auto", "tooltip": "仅在接入 reference_image 时加载视觉投影器，未接图时不占显存。"}),
                "temperature": ("FLOAT", {"default": 0.4, "min": 0.0, "max": 1.5, "step": 0.05}),
                "max_tokens": ("INT", {"default": 2048, "min": 128, "max": 8192, "step": 64}),
                "seed": ("INT", {"default": 42, "min": 0, "max": 2147483647, "control_after_generate": False, "tooltip": "固定随机种子；保持不变时 ComfyUI 会命中缓存、不会重复拉起 27B 或覆盖你手动微调好的画框，想重算布局时改这个数字即可。"}),
                "unload_comfy_vram_before": ("BOOLEAN", {"default": True, "tooltip": "启动 27B 前先释放 ComfyUI 驻留模型显存，防止 32GB 显存溢出。"}),
                "unload_llm_after": ("BOOLEAN", {"default": True, "tooltip": "生成完 JSON 后立刻关闭 llama-server 进程，100% 归还显存给 MOSS。"}),
            },
            "optional": {
                "reference_image": ("IMAGE",),
                "extra_instruction": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "可选附加要求：画风、画师、角色触发词、必须渲染的精确文案等。",
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("summary_prompt", "bboxes_json", "character_boxes", "debug_json")
    FUNCTION = "plan"
    CATEGORY = "MOSS/Layout"

    def plan(
        self,
        enabled: bool,
        user_idea: str,
        mode: str,
        width: int,
        height: int,
        model_gguf: str,
        mmproj_gguf: str,
        temperature: float,
        max_tokens: int,
        seed: int,
        unload_comfy_vram_before: bool,
        unload_llm_after: bool,
        reference_image: torch.Tensor | None = None,
        extra_instruction: str = "",
    ) -> tuple[str, str, str, str]:
        if not enabled:
            return ("", "", "", "[MOSS 27B 规划器未开启] 零显存占用，已跳过。")

        idea = (user_idea or "").strip()
        extra = (extra_instruction or "").strip()
        if not idea and reference_image is None:
            return ("", "", "", "[MOSS 27B 规划器] 请先填写 user_idea 或接入 reference_image。")

        model_path = _llm_models_dir() / model_gguf
        has_image = reference_image is not None and isinstance(reference_image, torch.Tensor) and reference_image.numel() > 0
        mmproj_path = _resolve_mmproj(model_gguf, mmproj_gguf) if has_image else None
        if has_image and mmproj_path is None:
            raise FileNotFoundError(
                f"已接入参考图但未找到与模型 {model_gguf} 匹配的 mmproj 文件（当前选择：{mmproj_gguf}），请确认 ComfyUI/models/LLM 中存在对应 mmproj.gguf。"
            )

        if unload_comfy_vram_before:
            _unload_comfy_vram()

        orientation = "portrait" if height > width else ("landscape" if width > height else "square")
        prompt_parts = [
            f"Target canvas: {width}x{height} ({orientation}).",
            f"User request:\n{idea or 'Analyze the reference image and build a clean MOSS-Image layout plan matching its composition and key elements.'}",
        ]
        if extra:
            prompt_parts.append(f"Additional requirements:\n{extra}")
        if has_image:
            prompt_parts.append(
                "A reference image is attached. Use its visual composition, pose, subjects, and any signage/text as guidance while honoring the user request."
            )
        user_msg = "\n\n".join(prompt_parts)
        image_uri = _tensor_to_data_uri(reference_image) if has_image else None

        if "27b" in model_gguf.lower():
            ctx_size = 6144 if has_image else 4096
        else:
            ctx_size = 8192
        t0 = time.monotonic()
        try:
            port, _ = _ensure_server(model_path, mmproj_path, ctx_size=ctx_size, gpu_layers=-1)
            raw = _call_chat_completion(
                port=port,
                system_prompt=LAYOUT_SYSTEM_PROMPT if mode == "layout_json" else CAPTION_SYSTEM_PROMPT,
                user_text=user_msg,
                image_uri=image_uri,
                temperature=temperature,
                max_tokens=max_tokens,
                seed=seed,
                use_json_schema=(mode == "layout_json"),
            )
        finally:
            if unload_llm_after:
                _stop_active_server()
                if torch.cuda.is_available():
                    try:
                        torch.cuda.empty_cache()
                    except Exception:
                        pass

        elapsed = round(time.monotonic() - t0, 2)
        if mode == "caption_only":
            caption = _strip_thinking_and_fences(raw)
            debug = f"[27B caption_only 完成 | {elapsed}s | model={model_gguf} | unloaded={unload_llm_after}]\n\n{caption}"
            return (caption, "", "", debug)

        summary, elements, char_boxes = sanitize_layout_payload(raw)
        bboxes_json = json.dumps(elements, ensure_ascii=False, indent=2)
        debug_payload = {
            "meta": {
                "model": model_gguf,
                "mmproj": mmproj_path.name if mmproj_path else None,
                "canvas": f"{width}x{height}",
                "elapsed_sec": elapsed,
                "box_count": len(elements),
                "unloaded_llm": unload_llm_after,
            },
            "summary": summary,
            "character_boxes": char_boxes,
            "elements": elements,
        }
        return (summary, bboxes_json, char_boxes, json.dumps(debug_payload, ensure_ascii=False, indent=2))


class MOSSPromptMerge:
    """Merge manual prompt / character_boxes with optional 27B planner outputs."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "manual_prompt": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "placeholder": "手写全局/正向提示词（27B 关闭时直接使用；27B 开启时按 prompt_source 规则合流）。",
                    },
                ),
                "manual_character_boxes": (
                    "STRING",
                    {
                        "default": "",
                        "placeholder": "手动指定人物框编号，如 1, 2（留空则沿用 27B 标注）。",
                    },
                ),
                "prompt_source": (
                    [
                        "auto_planner_first",
                        "manual_only",
                        "manual_prefix_plus_planner",
                        "planner_plus_manual_suffix",
                    ],
                    {"default": "auto_planner_first"},
                ),
            },
            "optional": {
                "planner_summary": ("STRING", {"forceInput": True}),
                "planner_character_boxes": ("STRING", {"forceInput": True}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("effective_prompt", "effective_character_boxes")
    FUNCTION = "merge"
    CATEGORY = "MOSS/Layout"

    def merge(
        self,
        manual_prompt: str,
        manual_character_boxes: str,
        prompt_source: str,
        planner_summary: str = "",
        planner_character_boxes: str = "",
    ) -> tuple[str, str]:
        manual = (manual_prompt or "").strip()
        planned = (planner_summary or "").strip()
        if prompt_source == "manual_only" or not planned:
            effective = manual
        elif prompt_source == "auto_planner_first":
            effective = planned
        elif prompt_source == "manual_prefix_plus_planner":
            effective = f"{manual}, {planned}" if manual else planned
        else:
            effective = f"{planned}, {manual}" if manual else planned

        chars = (manual_character_boxes or "").strip() or (planner_character_boxes or "").strip()
        return (effective, chars)


class MOSSLayoutSwitch:
    """Choose between compiled layout JSON prompt and plain text prompt."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "use_layout": ("BOOLEAN", {"default": True, "tooltip": "开启：使用画框编译后的 MOSS Layout JSON；关闭：跳过画框走纯自然语言提示词。"}),
                "plain_prompt": ("STRING", {"forceInput": True}),
            },
            "optional": {
                "layout_prompt": ("STRING", {"forceInput": True}),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("final_prompt",)
    FUNCTION = "select"
    CATEGORY = "MOSS/Layout"

    def select(self, use_layout: bool, plain_prompt: str, layout_prompt: str = "") -> tuple[str]:
        if use_layout and (layout_prompt or "").strip():
            return (layout_prompt,)
        return (plain_prompt or "",)


class MOSSInjectTriggerWords:
    """Safely inject LoRA trigger words into either plain prompt or MOSS Layout JSON."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "prompt": ("STRING", {"forceInput": True}),
            },
            "optional": {
                "trigger_words": ("STRING", {"forceInput": True}),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("prompt",)
    FUNCTION = "inject"
    CATEGORY = "MOSS/Layout"

    def inject(self, prompt: str, trigger_words: str = "") -> tuple[str]:
        base = (prompt or "").strip()
        tw = (trigger_words or "").strip().strip(",")
        if not tw:
            return (base,)
        if not base:
            return (tw,)
        if base.startswith("{") and base.endswith("}"):
            try:
                obj = json.loads(base)
                if isinstance(obj, dict) and isinstance(obj.get("summary"), dict) and "items" in obj:
                    caption = str(obj["summary"].get("caption") or "").strip()
                    if tw.lower() not in caption.lower():
                        obj["summary"]["caption"] = f"{tw}, {caption}" if caption else tw
                    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":")),)
            except Exception:
                pass
        if tw.lower() in base.lower():
            return (base,)
        return (f"{tw}, {base}",)


NODE_CLASS_MAPPINGS = {
    "MOSS27BLayoutPlanner": MOSS27BLayoutPlanner,
    "MOSSPromptMerge": MOSSPromptMerge,
    "MOSSLayoutSwitch": MOSSLayoutSwitch,
    "MOSSInjectTriggerWords": MOSSInjectTriggerWords,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "MOSS27BLayoutPlanner": "MOSS 27B 布局规划器（可选）",
    "MOSSPromptMerge": "MOSS 提示词合流",
    "MOSSLayoutSwitch": "MOSS 布局开关",
    "MOSSInjectTriggerWords": "MOSS 触发词安全注入",
}
