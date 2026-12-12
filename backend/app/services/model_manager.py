from __future__ import annotations

import json
import os
import re
import shutil
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_MODELS_DIR = Path(os.environ.get("LOCALAI_MODELS_DIR", r"D:\AI_Models"))
REPO_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$")
SAFE_ALLOW_PATTERNS = [
    "*.safetensors", "*.json", "*.txt", "*.model", "*.tiktoken",
    "*.yaml", "*.yml", "*.md", "*.jinja", "*.merges", "*.vocab",
]

# These are workflow candidates, not promises of 8GB compatibility. Model-specific
# adapters and tested VRAM profiles will be added as each inference pipeline is integrated.
CATALOG: list[dict[str, Any]] = [
    {
        "id": "framepack-candidate",
        "name": "FramePack (candidate)",
        "category": "image_to_video",
        "description": "Research candidate for image-to-video workflows. Requires a verified model repository and adapter before generation.",
        "status": "planned",
        "vram_label": "Needs testing on 8GB",
        "download_enabled": False,
        "source": "Hugging Face repository (configure after adapter validation)",
    },
    {
        "id": "wan-ti2v-candidate",
        "name": "Wan 2.2 TI2V 5B (candidate)",
        "category": "text_image_to_video",
        "description": "Text/image-to-video candidate. Quantization, offloading, and memory use must be validated on this machine.",
        "status": "planned",
        "vram_label": "Needs testing on 8GB",
        "download_enabled": False,
        "source": "Hugging Face repository (configure after adapter validation)",
    },
    {
        "id": "realesrgan-candidate",
        "name": "Real-ESRGAN (candidate)",
        "category": "upscaling",
        "description": "Image upscaling candidate. Video upscaling will require a frame-by-frame FFmpeg pipeline.",
        "status": "planned",
        "vram_label": "Likely lighter; test required",
        "download_enabled": False,
        "source": "Verified project weights will be added with the upscaling adapter",
    },
]

class ModelManager:
    def __init__(self) -> None:
        self.root = DEFAULT_MODELS_DIR.expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._jobs: dict[str, dict[str, Any]] = {}
        self._active_model: str | None = self._read_active()
        self._metadata_file = self.root / ".localai_registry.json"

    def _read_active(self) -> str | None:
        try:
            data = json.loads((self.root / ".active_model.json").read_text(encoding="utf-8"))
            return data.get("model_id")
        except (OSError, json.JSONDecodeError):
            return None

    def _write_active(self) -> None:
        (self.root / ".active_model.json").write_text(
            json.dumps({"model_id": self._active_model}, indent=2), encoding="utf-8"
        )

    def storage_info(self) -> dict[str, Any]:
        usage = shutil.disk_usage(self.root)
        installed = self.list_installed()
        return {
            "directory": str(self.root),
            "exists": self.root.exists(),
            "total_bytes": usage.total,
            "free_bytes": usage.free,
            "used_bytes": usage.used,
            "installed_count": len(installed),
            "active_model_id": self._active_model,
        }

    def list_installed(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        if not self.root.exists():
            return found
        for folder in self.root.iterdir():
            if not folder.is_dir() or folder.name.startswith("."):
                continue
            files = [p for p in folder.rglob("*") if p.is_file()]
            if not files:
                continue
            total = sum(p.stat().st_size for p in files)
            found.append({
                "model_id": folder.name,
                "name": folder.name.replace("--", "/"),
                "path": str(folder),
                "size_bytes": total,
                "file_count": len(files),
                "active": folder.name == self._active_model,
            })
        return sorted(found, key=lambda item: item["name"].lower())

    def list_jobs(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._jobs.values())

    def start_download(self, repo_id: str, accept_license: bool, token: str | None = None) -> dict[str, Any]:
        repo_id = repo_id.strip()
        if not REPO_ID_RE.fullmatch(repo_id):
            raise ValueError("Enter a valid Hugging Face repository ID in the form owner/repository.")
        if not accept_license:
            raise ValueError("Confirm that you have reviewed and accepted the model repository's license and terms.")
        folder_name = repo_id.replace("/", "--")
        target = (self.root / folder_name).resolve()
        if self.root not in target.parents:
            raise ValueError("Invalid model destination.")
        if target.exists() and any(target.iterdir()):
            raise ValueError("A non-empty folder for this repository already exists. Remove it first or choose another repository.")

        job_id = str(uuid.uuid4())
        job = {
            "job_id": job_id,
            "repo_id": repo_id,
            "status": "queued",
            "message": "Download queued.",
            "local_path": str(target),
            "started_at": datetime.now(timezone.utc).isoformat(),
            "finished_at": None,
        }
        with self._lock:
            self._jobs[job_id] = job
        thread = threading.Thread(target=self._download_worker, args=(job_id, repo_id, target, token), daemon=True)
        thread.start()
        return job

    def _download_worker(self, job_id: str, repo_id: str, target: Path, token: str | None) -> None:
        with self._lock:
            self._jobs[job_id].update(status="downloading", message="Downloading allowed model and configuration files from Hugging Face.")
        try:
            from huggingface_hub import snapshot_download
            snapshot_download(
                repo_id=repo_id,
                local_dir=str(target),
                token=token or None,
                allow_patterns=SAFE_ALLOW_PATTERNS,
                ignore_patterns=["*.bin", "*.pt", "*.pth", "*.ckpt", "*.onnx", "*.exe", "*.dll"],
            )
            files = [p for p in target.rglob("*") if p.is_file()]
            if not files:
                raise RuntimeError("No files matching the safe download filters were found in this repository.")
            with self._lock:
                self._jobs[job_id].update(
                    status="completed",
                    message=f"Downloaded {len(files)} files. Review the model license and adapter compatibility before use.",
                    finished_at=datetime.now(timezone.utc).isoformat(),
                )
        except Exception as exc:  # surfaced to the local UI for troubleshooting
            with self._lock:
                self._jobs[job_id].update(
                    status="failed",
                    message=str(exc)[:1000],
                    finished_at=datetime.now(timezone.utc).isoformat(),
                )

    def activate(self, model_id: str) -> dict[str, Any]:
        folder = (self.root / model_id).resolve()
        if self.root not in folder.parents or not folder.is_dir():
            raise ValueError("Installed model folder was not found.")
        if not any(p.is_file() for p in folder.rglob("*")):
            raise ValueError("This model folder contains no files.")
        self._active_model = model_id
        self._write_active()
        return {"active_model_id": model_id, "message": "Model selected. This does not load weights into GPU memory; an inference adapter must do that."}

    def remove(self, model_id: str) -> dict[str, Any]:
        folder = (self.root / model_id).resolve()
        if self.root not in folder.parents or not folder.is_dir():
            raise ValueError("Installed model folder was not found.")
        if model_id == self._active_model:
            raise ValueError("Deactivate or select another model before removing this model.")
        shutil.rmtree(folder)
        return {"removed": model_id}

manager = ModelManager()
