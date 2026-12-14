from __future__ import annotations

import copy
import json
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.services.framepack import OUTPUT_DIR

COMFYUI_URL = os.getenv("COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
WORKFLOW_FILE = Path(os.getenv("COMFYUI_WORKFLOW_FILE", "")).expanduser() if os.getenv("COMFYUI_WORKFLOW_FILE") else None
PROMPT_NODE_ID = os.getenv("COMFYUI_PROMPT_NODE_ID", "")
PROMPT_INPUT = os.getenv("COMFYUI_PROMPT_INPUT", "text")
NEGATIVE_NODE_ID = os.getenv("COMFYUI_NEGATIVE_NODE_ID", "")
NEGATIVE_INPUT = os.getenv("COMFYUI_NEGATIVE_INPUT", "text")
IMAGE_NODE_ID = os.getenv("COMFYUI_IMAGE_NODE_ID", "")
IMAGE_INPUT = os.getenv("COMFYUI_IMAGE_INPUT", "image")
IMAGE_REFERENCE_NODE_IDS = [x.strip() for x in os.getenv("COMFYUI_IMAGE_REFERENCE_NODE_IDS", "").split(",") if x.strip()]
IMAGE_REFERENCE_INPUTS = [x.strip() for x in os.getenv("COMFYUI_IMAGE_REFERENCE_INPUTS", "image").split(",") if x.strip()]
SEED_NODE_ID = os.getenv("COMFYUI_SEED_NODE_ID", "")
SEED_INPUT = os.getenv("COMFYUI_SEED_INPUT", "seed")
DURATION_NODE_ID = os.getenv("COMFYUI_DURATION_NODE_ID", "")
DURATION_INPUT = os.getenv("COMFYUI_DURATION_INPUT", "duration")
STEPS_NODE_ID = os.getenv("COMFYUI_STEPS_NODE_ID", "")
STEPS_INPUT = os.getenv("COMFYUI_STEPS_INPUT", "steps")
CFG_NODE_ID = os.getenv("COMFYUI_CFG_NODE_ID", "")
CFG_INPUT = os.getenv("COMFYUI_CFG_INPUT", "cfg")
TEXT_WORKFLOW_FILE = Path(os.getenv("COMFYUI_TEXT_WORKFLOW_FILE", "")).expanduser() if os.getenv("COMFYUI_TEXT_WORKFLOW_FILE") else None
TEXT_PROMPT_NODE_ID = os.getenv("COMFYUI_TEXT_PROMPT_NODE_ID", "")
TEXT_PROMPT_INPUT = os.getenv("COMFYUI_TEXT_PROMPT_INPUT", "text")
TEXT_NEGATIVE_NODE_ID = os.getenv("COMFYUI_TEXT_NEGATIVE_NODE_ID", "")
TEXT_NEGATIVE_INPUT = os.getenv("COMFYUI_TEXT_NEGATIVE_INPUT", "text")
TEXT_SEED_NODE_ID = os.getenv("COMFYUI_TEXT_SEED_NODE_ID", "")
TEXT_SEED_INPUT = os.getenv("COMFYUI_TEXT_SEED_INPUT", "seed")
TEXT_DURATION_NODE_ID = os.getenv("COMFYUI_TEXT_DURATION_NODE_ID", "")
TEXT_DURATION_INPUT = os.getenv("COMFYUI_TEXT_DURATION_INPUT", "duration")
TEXT_STEPS_NODE_ID = os.getenv("COMFYUI_TEXT_STEPS_NODE_ID", "")
TEXT_STEPS_INPUT = os.getenv("COMFYUI_TEXT_STEPS_INPUT", "steps")
TEXT_CFG_NODE_ID = os.getenv("COMFYUI_TEXT_CFG_NODE_ID", "")
TEXT_CFG_INPUT = os.getenv("COMFYUI_TEXT_CFG_INPUT", "cfg")
TEXT_ASPECT_NODE_ID = os.getenv("COMFYUI_TEXT_ASPECT_NODE_ID", "")
TEXT_ASPECT_INPUT = os.getenv("COMFYUI_TEXT_ASPECT_INPUT", "aspect_ratio")
TEXT_RESOLUTION_NODE_ID = os.getenv("COMFYUI_TEXT_RESOLUTION_NODE_ID", "")
TEXT_RESOLUTION_INPUT = os.getenv("COMFYUI_TEXT_RESOLUTION_INPUT", "resolution")
VIDEO_WORKFLOW_FILE = Path(os.getenv("COMFYUI_VIDEO_WORKFLOW_FILE", "")).expanduser() if os.getenv("COMFYUI_VIDEO_WORKFLOW_FILE") else None
VIDEO_SOURCE_NODE_ID = os.getenv("COMFYUI_VIDEO_SOURCE_NODE_ID", "")
VIDEO_SOURCE_INPUT = os.getenv("COMFYUI_VIDEO_SOURCE_INPUT", "video")
VIDEO_PROMPT_NODE_ID = os.getenv("COMFYUI_VIDEO_PROMPT_NODE_ID", "")
VIDEO_PROMPT_INPUT = os.getenv("COMFYUI_VIDEO_PROMPT_INPUT", "text")
VIDEO_NEGATIVE_NODE_ID = os.getenv("COMFYUI_VIDEO_NEGATIVE_NODE_ID", "")
VIDEO_NEGATIVE_INPUT = os.getenv("COMFYUI_VIDEO_NEGATIVE_INPUT", "text")
VIDEO_SEED_NODE_ID = os.getenv("COMFYUI_VIDEO_SEED_NODE_ID", "")
VIDEO_SEED_INPUT = os.getenv("COMFYUI_VIDEO_SEED_INPUT", "seed")
VIDEO_DURATION_NODE_ID = os.getenv("COMFYUI_VIDEO_DURATION_NODE_ID", "")
VIDEO_DURATION_INPUT = os.getenv("COMFYUI_VIDEO_DURATION_INPUT", "duration")
VIDEO_STEPS_NODE_ID = os.getenv("COMFYUI_VIDEO_STEPS_NODE_ID", "")
VIDEO_STEPS_INPUT = os.getenv("COMFYUI_VIDEO_STEPS_INPUT", "steps")
VIDEO_CFG_NODE_ID = os.getenv("COMFYUI_VIDEO_CFG_NODE_ID", "")
VIDEO_CFG_INPUT = os.getenv("COMFYUI_VIDEO_CFG_INPUT", "cfg")
VIDEO_ASPECT_NODE_ID = os.getenv("COMFYUI_VIDEO_ASPECT_NODE_ID", "")
VIDEO_ASPECT_INPUT = os.getenv("COMFYUI_VIDEO_ASPECT_INPUT", "aspect_ratio")
VIDEO_RESOLUTION_NODE_ID = os.getenv("COMFYUI_VIDEO_RESOLUTION_NODE_ID", "")
VIDEO_RESOLUTION_INPUT = os.getenv("COMFYUI_VIDEO_RESOLUTION_INPUT", "resolution")
VIDEO_REFERENCE_NODE_IDS = [x.strip() for x in os.getenv("COMFYUI_VIDEO_REFERENCE_NODE_IDS", "").split(",") if x.strip()]
VIDEO_REFERENCE_INPUTS = [x.strip() for x in os.getenv("COMFYUI_VIDEO_REFERENCE_INPUTS", "image").split(",") if x.strip()]
POLL_SECONDS = max(1.0, float(os.getenv("COMFYUI_POLL_SECONDS", "2")))
TIMEOUT_SECONDS = max(60, int(os.getenv("COMFYUI_TIMEOUT_SECONDS", "3600")))


def _request(path: str, data: bytes | None = None, headers: dict[str, str] | None = None, timeout: int = 20) -> bytes:
    request = Request(f"{COMFYUI_URL}{path}", data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    with urlopen(request, timeout=timeout) as response:
        return response.read()


def _workflow() -> dict[str, Any]:
    if WORKFLOW_FILE is None or not WORKFLOW_FILE.is_file():
        raise RuntimeError("ComfyUI workflow is not configured. Set COMFYUI_WORKFLOW_FILE to an API-format workflow JSON file.")
    try:
        data = json.loads(WORKFLOW_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not read ComfyUI workflow JSON: {exc}") from exc
    if not isinstance(data, dict) or not data:
        raise RuntimeError("ComfyUI workflow must be a non-empty API-format JSON object.")
    required = [(PROMPT_NODE_ID, PROMPT_INPUT, "positive prompt"), (IMAGE_NODE_ID, IMAGE_INPUT, "input image")]
    missing = [label for node_id, input_name, label in required if not node_id or node_id not in data or input_name not in data[node_id].get("inputs", {})]
    if NEGATIVE_NODE_ID and (NEGATIVE_NODE_ID not in data or NEGATIVE_INPUT not in data[NEGATIVE_NODE_ID].get("inputs", {})):
        missing.append("negative prompt mapping")
    optional_mappings = [
        (SEED_NODE_ID, SEED_INPUT, "seed mapping"),
        (DURATION_NODE_ID, DURATION_INPUT, "duration mapping"),
        (STEPS_NODE_ID, STEPS_INPUT, "steps mapping"),
        (CFG_NODE_ID, CFG_INPUT, "CFG mapping"),
    ]
    for node_id, input_name, label in optional_mappings:
        if node_id and (node_id not in data or input_name not in data[node_id].get("inputs", {})):
            missing.append(label)
    if len(IMAGE_REFERENCE_INPUTS) not in {1, len(IMAGE_REFERENCE_NODE_IDS)}:
        missing.append("image reference input mapping count")
    for index, node_id in enumerate(IMAGE_REFERENCE_NODE_IDS):
        input_name = IMAGE_REFERENCE_INPUTS[0] if len(IMAGE_REFERENCE_INPUTS) == 1 else IMAGE_REFERENCE_INPUTS[index]
        if node_id not in data or input_name not in data[node_id].get("inputs", {}):
            missing.append(f"image reference slot {index + 1}")
    if missing:
        raise RuntimeError("ComfyUI workflow node mapping is invalid: " + ", ".join(missing) + ". Check the configured node IDs and input names.")
    return data



def _text_workflow() -> dict[str, Any]:
    if TEXT_WORKFLOW_FILE is None or not TEXT_WORKFLOW_FILE.is_file():
        raise RuntimeError("ComfyUI text-to-video workflow is not configured. Set COMFYUI_TEXT_WORKFLOW_FILE to an API-format workflow JSON file.")
    try:
        data = json.loads(TEXT_WORKFLOW_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not read ComfyUI text-to-video workflow JSON: {exc}") from exc
    if not isinstance(data, dict) or not data:
        raise RuntimeError("ComfyUI text-to-video workflow must be a non-empty API-format JSON object.")
    required = [(TEXT_PROMPT_NODE_ID, TEXT_PROMPT_INPUT, "positive prompt")]
    missing = [label for node_id, input_name, label in required if not node_id or node_id not in data or input_name not in data[node_id].get("inputs", {})]
    for node_id, input_name, label in [
        (TEXT_NEGATIVE_NODE_ID, TEXT_NEGATIVE_INPUT, "negative prompt mapping"),
        (TEXT_SEED_NODE_ID, TEXT_SEED_INPUT, "seed mapping"),
        (TEXT_DURATION_NODE_ID, TEXT_DURATION_INPUT, "duration mapping"),
        (TEXT_STEPS_NODE_ID, TEXT_STEPS_INPUT, "steps mapping"),
        (TEXT_CFG_NODE_ID, TEXT_CFG_INPUT, "CFG mapping"),
        (TEXT_ASPECT_NODE_ID, TEXT_ASPECT_INPUT, "aspect ratio mapping"),
        (TEXT_RESOLUTION_NODE_ID, TEXT_RESOLUTION_INPUT, "resolution mapping"),
    ]:
        if node_id and (node_id not in data or input_name not in data[node_id].get("inputs", {})):
            missing.append(label)
    if missing:
        raise RuntimeError("ComfyUI text workflow node mapping is invalid: " + ", ".join(missing) + ". Check the configured node IDs and input names.")
    return data


def _video_workflow() -> dict[str, Any]:
    if VIDEO_WORKFLOW_FILE is None or not VIDEO_WORKFLOW_FILE.is_file():
        raise RuntimeError("ComfyUI video-to-video workflow is not configured. Set COMFYUI_VIDEO_WORKFLOW_FILE to an API-format workflow JSON file.")
    try:
        data = json.loads(VIDEO_WORKFLOW_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not read ComfyUI video-to-video workflow JSON: {exc}") from exc
    if not isinstance(data, dict) or not data:
        raise RuntimeError("ComfyUI video-to-video workflow must be a non-empty API-format JSON object.")
    required = [(VIDEO_SOURCE_NODE_ID, VIDEO_SOURCE_INPUT, "source video"), (VIDEO_PROMPT_NODE_ID, VIDEO_PROMPT_INPUT, "positive prompt")]
    missing = [label for node_id, input_name, label in required if not node_id or node_id not in data or input_name not in data[node_id].get("inputs", {})]
    mappings = [
        (VIDEO_NEGATIVE_NODE_ID, VIDEO_NEGATIVE_INPUT, "negative prompt"),
        (VIDEO_SEED_NODE_ID, VIDEO_SEED_INPUT, "seed"),
        (VIDEO_DURATION_NODE_ID, VIDEO_DURATION_INPUT, "duration"),
        (VIDEO_STEPS_NODE_ID, VIDEO_STEPS_INPUT, "steps"),
        (VIDEO_CFG_NODE_ID, VIDEO_CFG_INPUT, "CFG"),
        (VIDEO_ASPECT_NODE_ID, VIDEO_ASPECT_INPUT, "aspect ratio"),
        (VIDEO_RESOLUTION_NODE_ID, VIDEO_RESOLUTION_INPUT, "resolution"),
    ]
    for node_id, input_name, label in mappings:
        if node_id and (node_id not in data or input_name not in data[node_id].get("inputs", {})):
            missing.append(label + " mapping")
    if len(VIDEO_REFERENCE_INPUTS) not in {1, len(VIDEO_REFERENCE_NODE_IDS)}:
        missing.append("reference image input mapping count")
    for node_id in VIDEO_REFERENCE_NODE_IDS:
        input_name = VIDEO_REFERENCE_INPUTS[0] if len(VIDEO_REFERENCE_INPUTS) == 1 else VIDEO_REFERENCE_INPUTS[VIDEO_REFERENCE_NODE_IDS.index(node_id)]
        if node_id not in data or input_name not in data[node_id].get("inputs", {}):
            missing.append("reference image node " + node_id)
    if missing:
        raise RuntimeError("ComfyUI video workflow node mapping is invalid: " + ", ".join(missing) + ". Check the configured node IDs and input names.")
    return data


def comfyui_status() -> dict[str, Any]:
    configured = WORKFLOW_FILE is not None and bool(PROMPT_NODE_ID and IMAGE_NODE_ID)
    try:
        raw = _request("/system_stats", timeout=5)
        stats = json.loads(raw.decode("utf-8"))
        workflow_ok = False
        workflow_error = None
        text_workflow_ok = False
        text_workflow_error = None
        video_workflow_ok = False
        video_workflow_error = None
        if configured:
            try:
                _workflow()
                workflow_ok = True
            except Exception as exc:
                workflow_error = str(exc)
        try:
            _text_workflow()
            text_workflow_ok = True
        except Exception as exc:
            text_workflow_error = str(exc)
        try:
            _video_workflow()
            video_workflow_ok = True
        except Exception as exc:
            video_workflow_error = str(exc)
        return {
            "available": True,
            "configured": bool(configured and workflow_ok),
            "url": COMFYUI_URL,
            "workflow_file": str(WORKFLOW_FILE) if WORKFLOW_FILE else None,
            "workflow_valid": workflow_ok,
            "workflow_error": workflow_error,
            "text_to_video_configured": text_workflow_ok,
            "text_workflow_file": str(TEXT_WORKFLOW_FILE) if TEXT_WORKFLOW_FILE else None,
            "text_workflow_error": text_workflow_error,
            "video_to_video_configured": video_workflow_ok,
            "video_reference_slots": len(VIDEO_REFERENCE_NODE_IDS),
            "image_reference_slots": len(IMAGE_REFERENCE_NODE_IDS),
            "video_workflow_file": str(VIDEO_WORKFLOW_FILE) if VIDEO_WORKFLOW_FILE else None,
            "video_workflow_error": video_workflow_error,
            "system": stats.get("system", {}),
            "message": "ComfyUI is reachable and the workflow is configured." if configured and workflow_ok else "ComfyUI is reachable, but workflow configuration is incomplete.",
        }
    except Exception as exc:
        return {
            "available": False,
            "configured": False,
            "url": COMFYUI_URL,
            "workflow_file": str(WORKFLOW_FILE) if WORKFLOW_FILE else None,
            "workflow_valid": False,
            "text_to_video_configured": False,
            "text_workflow_error": f"ComfyUI is not reachable: {exc}",
            "video_to_video_configured": False,
            "video_reference_slots": 0,
            "image_reference_slots": 0,
            "video_workflow_error": f"ComfyUI is not reachable: {exc}",
            "message": f"ComfyUI is not reachable: {exc}",
        }


def _upload_image(image_path: str) -> str:
    boundary = f"----LocalAIStudio{uuid.uuid4().hex}"
    filename = Path(image_path).name
    content = Path(image_path).read_bytes()
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{filename}\"\r\n"
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode() + content + f"\r\n--{boundary}--\r\n".encode()
    raw = _request("/upload/image", body, {"Content-Type": f"multipart/form-data; boundary={boundary}"}, timeout=120)
    result = json.loads(raw.decode("utf-8"))
    name = result.get("name")
    if not name:
        raise RuntimeError(f"ComfyUI did not return an uploaded image name: {result!r}")
    return str(name)


def _find_video_outputs(history_item: dict[str, Any]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    outputs = history_item.get("outputs", {})
    if not isinstance(outputs, dict):
        return found
    for node_output in outputs.values():
        if not isinstance(node_output, dict):
            continue
        for key in ("videos", "gifs", "images"):
            values = node_output.get(key, [])
            if not isinstance(values, list):
                continue
            for item in values:
                if isinstance(item, dict) and Path(str(item.get("filename", ""))).suffix.lower() in {".mp4", ".webm", ".mov", ".mkv"}:
                    found.append(item)
    return found


def generate_video(image_path: str, prompt: str, negative_prompt: str = "", seed: int = 31337, duration_seconds: float = 5, steps: int = 25, cfg: float = 1.0, reference_paths: list[str] | None = None, **_settings: Any) -> dict[str, Any]:
    workflow = copy.deepcopy(_workflow())
    uploaded_name = _upload_image(image_path)
    workflow[PROMPT_NODE_ID]["inputs"][PROMPT_INPUT] = prompt
    workflow[IMAGE_NODE_ID]["inputs"][IMAGE_INPUT] = uploaded_name
    if NEGATIVE_NODE_ID:
        workflow[NEGATIVE_NODE_ID]["inputs"][NEGATIVE_INPUT] = negative_prompt
    if SEED_NODE_ID:
        workflow[SEED_NODE_ID]["inputs"][SEED_INPUT] = int(seed)
    if DURATION_NODE_ID:
        workflow[DURATION_NODE_ID]["inputs"][DURATION_INPUT] = float(duration_seconds)
    if STEPS_NODE_ID:
        workflow[STEPS_NODE_ID]["inputs"][STEPS_INPUT] = int(steps)
    if CFG_NODE_ID:
        workflow[CFG_NODE_ID]["inputs"][CFG_INPUT] = float(cfg)
    refs = reference_paths or []
    if refs and not IMAGE_REFERENCE_NODE_IDS:
        raise RuntimeError("Reference images were supplied, but COMFYUI_IMAGE_REFERENCE_NODE_IDS is not configured. Map reference-image inputs in your ComfyUI API workflow or remove the references.")
    if len(refs) > len(IMAGE_REFERENCE_NODE_IDS):
        raise RuntimeError(f"This ComfyUI image-to-video workflow maps {len(IMAGE_REFERENCE_NODE_IDS)} reference image slot(s), but {len(refs)} were supplied.")
    if len(IMAGE_REFERENCE_INPUTS) not in {1, len(IMAGE_REFERENCE_NODE_IDS)}:
        raise RuntimeError("COMFYUI_IMAGE_REFERENCE_INPUTS must contain one input name or one per reference node ID.")
    for index, ref_path in enumerate(refs):
        uploaded_ref = _upload_image(ref_path)
        node_id = IMAGE_REFERENCE_NODE_IDS[index]
        input_name = IMAGE_REFERENCE_INPUTS[0] if len(IMAGE_REFERENCE_INPUTS) == 1 else IMAGE_REFERENCE_INPUTS[index]
        if node_id not in workflow or input_name not in workflow[node_id].get("inputs", {}):
            raise RuntimeError(f"Image reference mapping {index + 1} is invalid: node {node_id}, input {input_name}.")
        workflow[node_id]["inputs"][input_name] = uploaded_ref

    payload = json.dumps({"prompt": workflow, "client_id": f"localai-studio-{uuid.uuid4().hex}"}).encode()
    queued = json.loads(_request("/prompt", payload, {"Content-Type": "application/json"}, timeout=30).decode())
    prompt_id = queued.get("prompt_id")
    if not prompt_id:
        raise RuntimeError(f"ComfyUI did not accept the workflow: {queued!r}")

    deadline = time.monotonic() + TIMEOUT_SECONDS
    history_item: dict[str, Any] | None = None
    while time.monotonic() < deadline:
        try:
            history = json.loads(_request(f"/history/{prompt_id}", timeout=15).decode())
            candidate = history.get(prompt_id)
            if candidate and candidate.get("outputs"):
                history_item = candidate
                break
        except (URLError, TimeoutError, json.JSONDecodeError):
            pass
        time.sleep(POLL_SECONDS)
    if history_item is None:
        raise TimeoutError(f"ComfyUI job {prompt_id} did not finish within {TIMEOUT_SECONDS} seconds.")

    videos = _find_video_outputs(history_item)
    if not videos:
        raise RuntimeError("ComfyUI completed the workflow but returned no video output. Ensure the workflow ends with a video output node (for example, VHS Video Combine).")
    selected = videos[-1]
    query = urlencode({"filename": selected["filename"], "subfolder": selected.get("subfolder", ""), "type": selected.get("type", "output")})
    video_bytes = _request(f"/view?{query}", timeout=120)
    suffix = Path(str(selected["filename"])).suffix.lower()
    if suffix not in {".mp4", ".webm", ".mov", ".mkv"}:
        suffix = ".mp4"
    target = OUTPUT_DIR / f"comfyui-{uuid.uuid4().hex[:12]}{suffix}"
    staging = target.with_suffix(target.suffix + ".part")
    try:
        staging.write_bytes(video_bytes)
        if not staging.stat().st_size:
            raise RuntimeError("ComfyUI returned an empty video file.")
        staging.replace(target)
    except Exception:
        staging.unlink(missing_ok=True)
        raise
    return {"success": True, "video": f"/api/v1/outputs/{target.name}", "filename": target.name, "size_bytes": target.stat().st_size, "output_dir": str(OUTPUT_DIR)}


def generate_text_to_video(prompt: str, negative_prompt: str = "", seed: int = 31337, duration_seconds: float = 5, steps: int = 25, cfg: float = 1.0, aspect_ratio: str = "16:9", resolution: str = "480p", **_settings: Any) -> dict[str, Any]:
    """Run a dedicated ComfyUI API workflow that has no image input."""
    workflow = copy.deepcopy(_text_workflow())
    workflow[TEXT_PROMPT_NODE_ID]["inputs"][TEXT_PROMPT_INPUT] = prompt
    if TEXT_NEGATIVE_NODE_ID:
        workflow[TEXT_NEGATIVE_NODE_ID]["inputs"][TEXT_NEGATIVE_INPUT] = negative_prompt
    if TEXT_SEED_NODE_ID:
        workflow[TEXT_SEED_NODE_ID]["inputs"][TEXT_SEED_INPUT] = int(seed)
    if TEXT_DURATION_NODE_ID:
        workflow[TEXT_DURATION_NODE_ID]["inputs"][TEXT_DURATION_INPUT] = float(duration_seconds)
    if TEXT_STEPS_NODE_ID:
        workflow[TEXT_STEPS_NODE_ID]["inputs"][TEXT_STEPS_INPUT] = int(steps)
    if TEXT_CFG_NODE_ID:
        workflow[TEXT_CFG_NODE_ID]["inputs"][TEXT_CFG_INPUT] = float(cfg)
    if TEXT_ASPECT_NODE_ID:
        workflow[TEXT_ASPECT_NODE_ID]["inputs"][TEXT_ASPECT_INPUT] = aspect_ratio
    if TEXT_RESOLUTION_NODE_ID:
        workflow[TEXT_RESOLUTION_NODE_ID]["inputs"][TEXT_RESOLUTION_INPUT] = resolution

    payload = json.dumps({"prompt": workflow, "client_id": f"localai-studio-t2v-{uuid.uuid4().hex}"}).encode()
    queued = json.loads(_request("/prompt", payload, {"Content-Type": "application/json"}, timeout=30).decode())
    prompt_id = queued.get("prompt_id")
    if not prompt_id:
        raise RuntimeError(f"ComfyUI did not accept the text-to-video workflow: {queued!r}")

    deadline = time.monotonic() + TIMEOUT_SECONDS
    history_item: dict[str, Any] | None = None
    while time.monotonic() < deadline:
        try:
            history = json.loads(_request(f"/history/{prompt_id}", timeout=15).decode())
            candidate = history.get(prompt_id)
            if candidate and candidate.get("outputs"):
                history_item = candidate
                break
        except (URLError, TimeoutError, json.JSONDecodeError):
            pass
        time.sleep(POLL_SECONDS)
    if history_item is None:
        raise TimeoutError(f"ComfyUI text-to-video job {prompt_id} did not finish within {TIMEOUT_SECONDS} seconds.")

    videos = _find_video_outputs(history_item)
    if not videos:
        raise RuntimeError("ComfyUI completed the text-to-video workflow but returned no video output. Ensure the workflow ends with a supported video output node.")
    selected = videos[-1]
    query = urlencode({"filename": selected["filename"], "subfolder": selected.get("subfolder", ""), "type": selected.get("type", "output")})
    video_bytes = _request(f"/view?{query}", timeout=120)
    suffix = Path(str(selected["filename"])).suffix.lower()
    if suffix not in {".mp4", ".webm", ".mov", ".mkv"}:
        suffix = ".mp4"
    target = OUTPUT_DIR / f"comfyui-t2v-{uuid.uuid4().hex[:12]}{suffix}"
    staging = target.with_suffix(target.suffix + ".part")
    try:
        staging.write_bytes(video_bytes)
        if not staging.stat().st_size:
            raise RuntimeError("ComfyUI returned an empty text-to-video output file.")
        staging.replace(target)
    except Exception:
        staging.unlink(missing_ok=True)
        raise
    return {"success": True, "video": f"/api/v1/outputs/{target.name}", "filename": target.name, "size_bytes": target.stat().st_size, "output_dir": str(OUTPUT_DIR)}


def generate_video_to_video(video_path: str, prompt: str, negative_prompt: str = "", seed: int = 31337, duration_seconds: float = 5, steps: int = 25, cfg: float = 1.0, aspect_ratio: str = "16:9", resolution: str = "480p", reference_paths: list[str] | None = None, **_settings: Any) -> dict[str, Any]:
    """Run a separately configured ComfyUI video-to-video graph."""
    workflow = copy.deepcopy(_video_workflow())
    uploaded_video = _upload_image(video_path)
    workflow[VIDEO_SOURCE_NODE_ID]["inputs"][VIDEO_SOURCE_INPUT] = uploaded_video
    workflow[VIDEO_PROMPT_NODE_ID]["inputs"][VIDEO_PROMPT_INPUT] = prompt
    if VIDEO_NEGATIVE_NODE_ID:
        workflow[VIDEO_NEGATIVE_NODE_ID]["inputs"][VIDEO_NEGATIVE_INPUT] = negative_prompt
    if VIDEO_SEED_NODE_ID:
        workflow[VIDEO_SEED_NODE_ID]["inputs"][VIDEO_SEED_INPUT] = int(seed)
    if VIDEO_DURATION_NODE_ID:
        workflow[VIDEO_DURATION_NODE_ID]["inputs"][VIDEO_DURATION_INPUT] = float(duration_seconds)
    if VIDEO_STEPS_NODE_ID:
        workflow[VIDEO_STEPS_NODE_ID]["inputs"][VIDEO_STEPS_INPUT] = int(steps)
    if VIDEO_CFG_NODE_ID:
        workflow[VIDEO_CFG_NODE_ID]["inputs"][VIDEO_CFG_INPUT] = float(cfg)
    if VIDEO_ASPECT_NODE_ID:
        workflow[VIDEO_ASPECT_NODE_ID]["inputs"][VIDEO_ASPECT_INPUT] = aspect_ratio
    if VIDEO_RESOLUTION_NODE_ID:
        workflow[VIDEO_RESOLUTION_NODE_ID]["inputs"][VIDEO_RESOLUTION_INPUT] = resolution
    refs = reference_paths or []
    if refs and not VIDEO_REFERENCE_NODE_IDS:
        raise RuntimeError("Reference images were supplied, but COMFYUI_VIDEO_REFERENCE_NODE_IDS is not configured. Map each reference-image input in your workflow or remove the references.")
    if len(refs) > len(VIDEO_REFERENCE_NODE_IDS):
        raise RuntimeError(f"This ComfyUI workflow maps {len(VIDEO_REFERENCE_NODE_IDS)} reference image slot(s), but {len(refs)} were supplied.")
    for index, ref_path in enumerate(refs):
        uploaded_ref = _upload_image(ref_path)
        node_id = VIDEO_REFERENCE_NODE_IDS[index]
        input_name = VIDEO_REFERENCE_INPUTS[0] if len(VIDEO_REFERENCE_INPUTS) == 1 else VIDEO_REFERENCE_INPUTS[index]
        workflow[node_id]["inputs"][input_name] = uploaded_ref

    payload = json.dumps({"prompt": workflow, "client_id": f"localai-studio-v2v-{uuid.uuid4().hex}"}).encode()
    queued = json.loads(_request("/prompt", payload, {"Content-Type": "application/json"}, timeout=30).decode())
    prompt_id = queued.get("prompt_id")
    if not prompt_id:
        raise RuntimeError(f"ComfyUI did not accept the video-to-video workflow: {queued!r}")
    deadline = time.monotonic() + TIMEOUT_SECONDS
    history_item: dict[str, Any] | None = None
    while time.monotonic() < deadline:
        try:
            history = json.loads(_request(f"/history/{prompt_id}", timeout=15).decode())
            candidate = history.get(prompt_id)
            if candidate and candidate.get("outputs"):
                history_item = candidate
                break
        except (URLError, TimeoutError, json.JSONDecodeError):
            pass
        time.sleep(POLL_SECONDS)
    if history_item is None:
        raise TimeoutError(f"ComfyUI video-to-video job {prompt_id} did not finish within {TIMEOUT_SECONDS} seconds.")
    videos = _find_video_outputs(history_item)
    if not videos:
        raise RuntimeError("ComfyUI completed the video-to-video workflow but returned no video output. Ensure the graph ends with a supported video output node.")
    selected = videos[-1]
    selected_suffix = Path(str(selected.get("filename", ""))).suffix.lower()
    if selected_suffix != ".mp4":
        raise RuntimeError(f"ComfyUI returned a {selected_suffix or 'non-MP4'} video. Configure the video output node to save MP4 for LocalAIStudio history playback.")
    query = urlencode({"filename": selected["filename"], "subfolder": selected.get("subfolder", ""), "type": selected.get("type", "output")})
    video_bytes = _request(f"/view?{query}", timeout=120)
    target = OUTPUT_DIR / f"comfyui-v2v-{uuid.uuid4().hex[:12]}.mp4"
    staging = target.with_suffix(".mp4.part")
    try:
        staging.write_bytes(video_bytes)
        if not staging.stat().st_size:
            raise RuntimeError("ComfyUI returned an empty video-to-video output file.")
        staging.replace(target)
    except Exception:
        staging.unlink(missing_ok=True)
        raise
    return {"success": True, "video": f"/api/v1/outputs/{target.name}", "filename": target.name, "size_bytes": target.stat().st_size, "output_dir": str(OUTPUT_DIR)}

