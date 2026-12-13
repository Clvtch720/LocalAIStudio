from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any

from gradio_client import Client, handle_file

FRAMEPACK_URL = os.getenv("FRAMEPACK_URL", "http://127.0.0.1:7860").rstrip("/")
PROJECT_ROOT = Path(__file__).resolve().parents[3]
OUTPUT_DIR = Path(os.getenv("LOCALAI_OUTPUT_DIR", str(PROJECT_ROOT / "outputs"))).expanduser().resolve()
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def framepack_status() -> dict[str, Any]:
    try:
        client = Client(FRAMEPACK_URL, verbose=False)
        view = client.view_api(return_format="dict")
        endpoints = (view or {}).get("named_endpoints", {})
        ready = "/process" in endpoints
        return {
            "available": ready,
            "url": FRAMEPACK_URL,
            "endpoint": "/process" if ready else None,
            "message": "FramePack API is ready." if ready else "FramePack is reachable, but /process was not found.",
        }
    except Exception as exc:
        return {"available": False, "url": FRAMEPACK_URL, "message": str(exc)}


def generate_video(
    image_path: str,
    prompt: str,
    negative_prompt: str = "",
    seed: int = 31337,
    duration_seconds: float = 5,
    latent_window_size: int = 9,
    steps: int = 25,
    cfg: float = 1.0,
    gs: float = 10.0,
    rs: float = 0.0,
    gpu_memory_preservation: float = 6,
    use_teacache: bool = True,
    mp4_crf: int = 16,
) -> dict[str, Any]:
    client = Client(FRAMEPACK_URL, verbose=False)
    api = client.view_api(return_format="dict")
    if "/process" not in (api or {}).get("named_endpoints", {}):
        raise RuntimeError("FramePack /process endpoint is unavailable. Check the FramePack API server.")

    # The Gradio schema advertises several numeric controls as floats, but
    # FramePack uses latent_window_size/steps as integer dimensions/counts.
    # Passing 9.0 for latent_window_size reaches torch.split() as a float and
    # crashes inference before an MP4 can be written.
    seed = int(seed)
    latent_window_size = int(latent_window_size)
    steps = int(steps)
    mp4_crf = int(mp4_crf)

    # Argument order follows the live /process schema supplied by the user.
    result = client.predict(
        handle_file(image_path), prompt, negative_prompt, seed, float(duration_seconds),
        latent_window_size, steps, float(cfg), float(gs), float(rs),
        float(gpu_memory_preservation), bool(use_teacache), mp4_crf,
        api_name="/process",
    )
    video_data = None
    if isinstance(result, (list, tuple)):
        video_data = result[0] if result else None
    elif isinstance(result, dict):
        video_data = result
    if isinstance(video_data, dict) and isinstance(video_data.get("video"), dict):
        video_data = video_data["video"]
    source = video_data.get("path") if isinstance(video_data, dict) else video_data if isinstance(video_data, str) else None
    if not source or not Path(source).is_file():
        raise RuntimeError(f"FramePack completed but returned no accessible video file: {video_data!r}")

    target = OUTPUT_DIR / f"framepack-{uuid.uuid4().hex[:12]}.mp4"
    shutil.copy2(source, target)
    return {
        "success": True,
        "video": f"/api/v1/outputs/{target.name}",
        "filename": target.name,
        "size_bytes": target.stat().st_size,
        "output_dir": str(OUTPUT_DIR),
    }
