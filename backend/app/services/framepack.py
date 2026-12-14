from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

from gradio_client import Client, handle_file

# Load project .env before reading service configuration.
from app.config import load_project_env

load_project_env()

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


def _walk_video_result(value: Any, seen: set[int] | None = None) -> tuple[str | None, str | None]:
    """Find a local path or Gradio file URL in nested Gradio return data."""
    if seen is None:
        seen = set()
    marker = id(value)
    if marker in seen:
        return None, None
    seen.add(marker)

    if isinstance(value, (str, os.PathLike)):
        text = os.fspath(value)
        if text.startswith(("http://", "https://", "/gradio_api/", "/file=")):
            return None, text
        return text, None

    if isinstance(value, dict):
        # Preserve both fields: a server-side path may not be visible to the
        # backend process, while the accompanying URL can still be fetched.
        path_value = value.get("path") or value.get("name")
        url_value = value.get("url")
        local_path = _walk_video_result(path_value, seen)[0] if path_value else None
        remote_url = _walk_video_result(url_value, seen)[1] if url_value else None
        for key in ("video", "data", "value", "output", "files"):
            if key in value:
                nested_path, nested_url = _walk_video_result(value[key], seen)
                local_path = local_path or nested_path
                remote_url = remote_url or nested_url
                if local_path and remote_url:
                    break
        return local_path, remote_url

    if isinstance(value, (list, tuple)):
        for item in value:
            local, remote = _walk_video_result(item, seen)
            if local or remote:
                return local, remote
        return None, None

    # Newer gradio_client releases may expose FileData-like objects.
    for attr in ("path", "url", "video", "data"):
        try:
            child = getattr(value, attr, None)
        except Exception:
            child = None
        if child:
            local, remote = _walk_video_result(child, seen)
            if local or remote:
                return local, remote
    return None, None


def _download_gradio_file(file_url: str, destination: Path) -> None:
    """Download a Gradio file URL, constrained to the configured FramePack host."""
    base = urlsplit(FRAMEPACK_URL)
    resolved = urljoin(FRAMEPACK_URL + "/", file_url)
    target = urlsplit(resolved)
    if target.scheme not in ("http", "https") or target.netloc != base.netloc:
        raise RuntimeError("FramePack returned a file URL outside the configured local server.")
    request = Request(resolved, headers={"Accept": "video/mp4, application/octet-stream"})
    with urlopen(request, timeout=120) as response, destination.open("wb") as output:
        shutil.copyfileobj(response, output)
    if not destination.is_file() or destination.stat().st_size == 0:
        destination.unlink(missing_ok=True)
        raise RuntimeError("FramePack's returned file URL produced an empty download.")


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

    # Match integer controls to FramePack's expected integer types.
    seed = int(seed)
    latent_window_size = int(latent_window_size)
    steps = int(steps)
    mp4_crf = int(mp4_crf)

    result = client.predict(
        handle_file(image_path), prompt, negative_prompt, seed, float(duration_seconds),
        latent_window_size, steps, float(cfg), float(gs), float(rs),
        float(gpu_memory_preservation), bool(use_teacache), mp4_crf,
        api_name="/process",
    )

    source_path, source_url = _walk_video_result(result)
    target = OUTPUT_DIR / f"framepack-{uuid.uuid4().hex[:12]}.mp4"
    staging = OUTPUT_DIR / f".{target.stem}.part"

    try:
        if source_path and Path(source_path).is_file():
            shutil.copy2(source_path, staging)
        elif source_url:
            _download_gradio_file(source_url, staging)
        elif source_path:
            # Some Gradio versions return a server-side path that is not
            # directly visible to the client process. Try the Gradio file
            # route for that path before declaring the output unavailable.
            from urllib.parse import quote
            encoded = quote(source_path.replace("\\", "/"), safe="/:")
            _download_gradio_file(f"/gradio_api/file={encoded}", staging)
        else:
            raise RuntimeError(
                "FramePack returned successfully, but its response contained no recognizable video path or URL. "
                f"Returned type: {type(result).__name__}; response: {result!r}"
            )

        if not staging.is_file() or staging.stat().st_size == 0:
            raise RuntimeError("The returned FramePack video is empty.")
        staging.replace(target)
    except Exception:
        staging.unlink(missing_ok=True)
        raise

    return {
        "success": True,
        "video": f"/api/v1/outputs/{target.name}",
        "filename": target.name,
        "size_bytes": target.stat().st_size,
        "output_dir": str(OUTPUT_DIR),
    }
