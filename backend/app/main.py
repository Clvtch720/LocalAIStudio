from datetime import datetime, timezone
import asyncio
import json
from typing import Literal
from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse
from pathlib import Path
import shutil
import tempfile
import uuid
from starlette.concurrency import run_in_threadpool
from app.services.framepack import FRAMEPACK_URL, OUTPUT_DIR, framepack_status, generate_video
from app.services.comfyui import comfyui_status, generate_video as generate_comfyui_video, generate_text_to_video as generate_comfyui_text_video, generate_video_to_video as generate_comfyui_video_to_video
from app.services.engine_manager import activate_engine, release_engine, engine_manager_status, engine_log, shutdown_managed_engines, public_engine_config, save_engine_config, ENGINE_CONFIG, _reachable
from app.api.models import router as models_router

app = FastAPI(title="Local AI Studio API", version="0.8.0")
app.include_router(models_router)

UPLOAD_DIR = Path(tempfile.gettempdir()) / "localai-studio-uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
HISTORY_FILE = OUTPUT_DIR / "history.json"
PROJECTS_FILE = OUTPUT_DIR / "projects.json"
PROJECT_ASSETS_DIR = OUTPUT_DIR / "project-assets"
JOBS_FILE = OUTPUT_DIR / "generation-jobs.json"
QUEUE_STATE_FILE = OUTPUT_DIR / "generation-queue-state.json"
PROFILES_FILE = OUTPUT_DIR / "generation-profiles.json"
QUEUE_RETENTION_DAYS = 30
JOB_UPLOAD_DIR = UPLOAD_DIR / "queued"
JOB_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
_QUEUE_LOCK = asyncio.Lock()
PROJECT_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
MAX_PROJECT_ASSET_BYTES = 100 * 1024 * 1024
ALLOWED_PROJECT_ASSET_TYPES = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".webp": "image/webp", ".mp4": "video/mp4", ".mov": "video/quicktime",
    ".webm": "video/webm", ".gif": "image/gif",
}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173", "tauri://localhost", "http://tauri.localhost"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)

class Capability(BaseModel):
    mode: Literal["image_to_video", "text_to_video", "video_to_video", "upscaling"]
    available: bool = False
    note: str

class GenerateRequest(BaseModel):
    mode: Literal["image_to_video", "text_to_video", "video_to_video", "upscaling"]
    prompt: str = Field(default="", max_length=10000)
    negative_prompt: str = Field(default="", max_length=10000)
    duration_seconds: int = Field(default=5, ge=1, le=120)
    aspect_ratio: Literal["16:9", "9:16", "1:1"] = "16:9"
    resolution: Literal["480p", "720p", "1080p"] = "480p"




class GenerationProfileRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=300)
    settings: dict = Field(default_factory=dict)

def _read_profiles():
    try:
        data = json.loads(PROFILES_FILE.read_text(encoding="utf-8")) if PROFILES_FILE.exists() else []
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []

def _write_profiles(items):
    temp = PROFILES_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(items, indent=2), encoding="utf-8")
    temp.replace(PROFILES_FILE)

@app.get("/api/v1/generation-profiles")
def list_generation_profiles():
    return {"items": sorted(_read_profiles(), key=lambda item: item.get("updated_at", item.get("created_at", "")), reverse=True)}

@app.post("/api/v1/generation-profiles")
def create_generation_profile(request: GenerationProfileRequest):
    name = request.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Profile name cannot be blank.")
    if len(request.settings) > 60:
        raise HTTPException(status_code=422, detail="Profile contains too many settings.")
    now = datetime.now(timezone.utc).isoformat()
    profile = {"id": uuid.uuid4().hex[:12], "name": name, "description": request.description.strip(), "settings": request.settings, "created_at": now, "updated_at": now}
    items = _read_profiles()
    if any(item.get("name", "").casefold() == name.casefold() for item in items):
        raise HTTPException(status_code=409, detail="A profile with this name already exists.")
    items.insert(0, profile); _write_profiles(items)
    return profile

@app.put("/api/v1/generation-profiles/{profile_id}")
def update_generation_profile(profile_id: str, request: GenerationProfileRequest):
    items = _read_profiles()
    target = next((item for item in items if item.get("id") == profile_id), None)
    if not target: raise HTTPException(status_code=404, detail="Generation profile not found.")
    name = request.name.strip()
    if not name: raise HTTPException(status_code=422, detail="Profile name cannot be blank.")
    if any(item.get("id") != profile_id and item.get("name", "").casefold() == name.casefold() for item in items):
        raise HTTPException(status_code=409, detail="A profile with this name already exists.")
    target.update({"name": name, "description": request.description.strip(), "settings": request.settings, "updated_at": datetime.now(timezone.utc).isoformat()})
    _write_profiles(items); return target

@app.delete("/api/v1/generation-profiles/{profile_id}")
def delete_generation_profile(profile_id: str):
    items = _read_profiles(); updated = [item for item in items if item.get("id") != profile_id]
    if len(updated) == len(items): raise HTTPException(status_code=404, detail="Generation profile not found.")
    _write_profiles(updated); return {"deleted": True, "id": profile_id}

@app.post("/api/v1/generation-profiles/import")
def import_generation_profiles(payload: dict):
    incoming = payload.get("profiles") if isinstance(payload, dict) else None
    if not isinstance(incoming, list) or not incoming or len(incoming) > 50:
        raise HTTPException(status_code=422, detail="Provide between 1 and 50 profiles in a profiles array.")
    items = _read_profiles(); names = {item.get("name", "").casefold() for item in items}; imported = 0; skipped = 0
    for raw in incoming:
        if not isinstance(raw, dict): skipped += 1; continue
        name = str(raw.get("name", "")).strip()[:80]; settings = raw.get("settings", {})
        if not name or not isinstance(settings, dict) or name.casefold() in names: skipped += 1; continue
        now = datetime.now(timezone.utc).isoformat()
        items.insert(0, {"id": uuid.uuid4().hex[:12], "name": name, "description": str(raw.get("description", ""))[:300], "settings": settings, "created_at": now, "updated_at": now})
        names.add(name.casefold()); imported += 1
    _write_profiles(items); return {"imported": imported, "skipped": skipped}


def _read_jobs():
    try:
        data = json.loads(JOBS_FILE.read_text(encoding="utf-8")) if JOBS_FILE.exists() else []
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []

def _write_jobs(items):
    temp = JOBS_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(items, indent=2), encoding="utf-8")
    temp.replace(JOBS_FILE)

def _queue_paused():
    try:
        return bool(json.loads(QUEUE_STATE_FILE.read_text(encoding="utf-8")).get("paused", False))
    except (OSError, json.JSONDecodeError, AttributeError):
        return False

def _set_queue_paused(paused: bool):
    temp = QUEUE_STATE_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps({"paused": paused, "updated_at": datetime.now(timezone.utc).isoformat()}), encoding="utf-8")
    temp.replace(QUEUE_STATE_FILE)

def _cleanup_old_queue_sources():
    """Remove source uploads for terminal jobs older than the retention window; keep job history."""
    cutoff = datetime.now(timezone.utc).timestamp() - QUEUE_RETENTION_DAYS * 86400
    jobs = _read_jobs()
    changed = False
    for job in jobs:
        if job.get("status") not in {"completed", "failed", "cancelled"} or job.get("source_cleaned"):
            continue
        stamp = job.get("finished_at") or job.get("updated_at") or job.get("created_at")
        try:
            age = datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
        except (AttributeError, ValueError):
            continue
        if age >= cutoff:
            continue
        for source in [job.get("image_path"), job.get("video_path"), *(job.get("reference_paths") or [])]:
            if not source:
                continue
            try:
                Path(source).unlink(missing_ok=True)
            except (OSError, ValueError):
                pass
        job["source_cleaned"] = True
        job["image_path"] = None
        job["video_path"] = None
        job["reference_paths"] = []
        job["updated_at"] = datetime.now(timezone.utc).isoformat()
        changed = True
    if changed:
        _write_jobs(jobs)

def _patch_job(job_id, **changes):
    jobs = _read_jobs()
    for job in jobs:
        if job.get("id") == job_id:
            job.update(changes)
            job["updated_at"] = datetime.now(timezone.utc).isoformat()
            break
    _write_jobs(jobs)
    return next((job for job in jobs if job.get("id") == job_id), None)

async def _run_queued_job(job_id: str):
    async with _QUEUE_LOCK:
        job = next((item for item in _read_jobs() if item.get("id") == job_id), None)
        if not job or job.get("status") != "queued":
            return
        if _queue_paused():
            return
        args = job.get("settings", {})
        mode = args.get("mode", "image_to_video")
        image_value = job.get("image_path")
        image_path = Path(image_value) if image_value else None
        video_value = job.get("video_path")
        video_path = Path(video_value) if video_value else None
        if mode == "image_to_video" and (image_path is None or not image_path.is_file()):
            message = "The queued starting image is missing or has expired. Upload the image again and submit a new job."
            _patch_job(job_id, status="failed", stage="failed", progress=0, error=message, error_type="MissingSourceImage", finished_at=datetime.now(timezone.utc).isoformat())
            return
        if mode == "video_to_video" and (video_path is None or not video_path.is_file()):
            message = "The queued source video is missing or has expired. Upload the source clip again and submit a new job."
            _patch_job(job_id, status="failed", stage="failed", progress=0, error=message, error_type="MissingSourceVideo", finished_at=datetime.now(timezone.utc).isoformat())
            return
        _patch_job(job_id, status="running", stage="preparing", progress=5, started_at=datetime.now(timezone.utc).isoformat(), error=None, error_type=None)
        try:
            _patch_job(job_id, stage="inference", progress=None)
            engine_id = args.get("engine_id", "framepack-service")
            if engine_id == "comfyui-service" and mode == "text_to_video":
                result = await run_in_threadpool(
                    generate_comfyui_text_video, args.get("prompt", ""), args.get("negative_prompt", ""),
                    args.get("seed", 31337), args.get("duration_seconds", 5), args.get("steps", 25), args.get("cfg", 1.0),
                    args.get("aspect_ratio", "16:9"), args.get("resolution", "480p"),
                )
            elif engine_id == "comfyui-service" and mode == "image_to_video":
                reference_paths = [path for path in job.get("reference_paths", []) if path and Path(path).is_file()]
                result = await run_in_threadpool(
                    generate_comfyui_video, str(image_path), args.get("prompt", ""),
                    args.get("negative_prompt", ""), args.get("seed", 31337),
                    args.get("duration_seconds", 5), args.get("steps", 25), args.get("cfg", 1.0), reference_paths,
                )
            elif engine_id == "comfyui-service" and mode == "video_to_video":
                reference_paths = [path for path in job.get("reference_paths", []) if path and Path(path).is_file()]
                result = await run_in_threadpool(
                    generate_comfyui_video_to_video, str(video_path), args.get("prompt", ""),
                    args.get("negative_prompt", ""), args.get("seed", 31337), args.get("duration_seconds", 5),
                    args.get("steps", 25), args.get("cfg", 1.0), args.get("aspect_ratio", "16:9"),
                    args.get("resolution", "480p"), reference_paths,
                )
            elif engine_id == "framepack-service" and mode == "image_to_video":
                result = await run_in_threadpool(
                    generate_video, str(image_path), args.get("prompt", ""), args.get("negative_prompt", ""),
                    args.get("seed", 31337), args.get("duration_seconds", 5), args.get("latent_window_size", 9),
                    args.get("steps", 25), args.get("cfg", 1.0), args.get("gs", 10.0), args.get("rs", 0.0),
                    args.get("gpu_memory_preservation", 6), args.get("use_teacache", True), args.get("mp4_crf", 16),
                )
            else:
                raise RuntimeError(f"Unknown generation engine: {engine_id}")
            _patch_job(job_id, stage="saving_output", progress=90)
            generation_id = uuid.uuid4().hex[:12]
            saved_image = None
            saved_source_video = None
            if video_path is not None and video_path.is_file():
                source_suffix = video_path.suffix.lower() if video_path.suffix.lower() in {".mp4", ".mov", ".webm"} else ".mp4"
                saved_source_video = OUTPUT_DIR / f"source-{generation_id}{source_suffix}"
                shutil.copy2(video_path, saved_source_video)
            if image_path is not None and image_path.is_file():
                suffix = image_path.suffix.lower() if image_path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} else ".png"
                saved_image = OUTPUT_DIR / f"start-{generation_id}{suffix}"
                shutil.copy2(image_path, saved_image)
                result["start_image"] = f"/api/v1/outputs/images/{saved_image.name}"
            else:
                result["start_image"] = None
            result["file_path"] = str((OUTPUT_DIR / result["filename"]).resolve())
            entry = {"id": generation_id, "created_at": datetime.now(timezone.utc).isoformat(), "filename": result["filename"], "video": result["video"], "file_path": result["file_path"], "start_image": result["start_image"], "start_image_path": str(saved_image.resolve()) if saved_image else None, "source_video": f"/api/v1/outputs/sources/{saved_source_video.name}" if saved_source_video else None, "source_video_path": str(saved_source_video.resolve()) if saved_source_video else None, "prompt": args.get("prompt", ""), "duration_seconds": args.get("duration_seconds", 5), "mode": mode, "folder": "General"}
            history = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else []
            if not isinstance(history, list): history = []
            history.insert(0, entry)
            temp_history = HISTORY_FILE.with_suffix(".json.tmp")
            temp_history.write_text(json.dumps(history, indent=2), encoding="utf-8")
            temp_history.replace(HISTORY_FILE)
            _patch_job(job_id, status="completed", stage="completed", progress=100, generation_id=generation_id, result={"id": generation_id, "filename": result["filename"], "video": result["video"], "file_path": result["file_path"]}, finished_at=datetime.now(timezone.utc).isoformat())
        except Exception as exc:
            message = str(exc).strip() or "The generation process failed without a detailed message."
            _patch_job(job_id, status="failed", stage="failed", progress=0, error=message, error_type=type(exc).__name__, failure_hint=("Check ComfyUI connectivity, API-format workflow JSON, node mappings, video output node, and GPU memory." if job.get("settings", {}).get("engine_id") == "comfyui-service" else "Check that FramePack is running, the selected model is available, and enough GPU memory is free. Review the backend terminal for the full traceback."), finished_at=datetime.now(timezone.utc).isoformat())


def _gpu_snapshot():
    """Read NVIDIA telemetry; PyTorch is optional for the status endpoint."""
    try:
        import subprocess
        raw = subprocess.check_output([
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu,temperature.gpu",
            "--format=csv,noheader,nounits",
        ], text=True, timeout=5).strip().splitlines()[0]
        values = [value.strip() for value in raw.split(",")]
        data = {
            "available": True, "name": values[0],
            "total_vram_mb": int(values[1]), "used_vram_mb": int(values[2]),
            "free_vram_mb": int(values[3]), "gpu_utilization": int(values[4]),
            "temperature_c": int(values[5]),
        }
        try:
            import torch
            data["pytorch"] = torch.__version__
            data["cuda"] = torch.version.cuda
            data["cuda_available"] = torch.cuda.is_available()
        except ImportError:
            data["pytorch"] = None
            data["cuda"] = None
            data["cuda_available"] = False
        return data
    except Exception as exc:
        return {"available": False, "error": str(exc)}

@app.get("/gpu")
def gpu_status():
    return _gpu_snapshot()

@app.get("/gpu/test")
def gpu_test():
    try:
        import torch
        if not torch.cuda.is_available():
            return {"success": False, "message": "CUDA unavailable in this Python environment."}
        tensor = torch.randn(1024, 1024, device="cuda")
        result = tensor @ tensor
        torch.cuda.synchronize()
        return {"success": True, "device": torch.cuda.get_device_name(0), "result_device": str(result.device)}
    except Exception as exc:
        return {"success": False, "message": str(exc)}

@app.get("/health")
def health():
    return {"status": "ok", "app": "Local AI Studio", "timestamp": datetime.now(timezone.utc).isoformat()}

@app.get("/api/v1/framepack/status")
def framepack_connection_status():
    return framepack_status()

@app.get("/api/v1/comfyui/status")
def comfyui_connection_status():
    return comfyui_status()

@app.get("/api/v1/engines/manager")
def get_engine_manager_status():
    return engine_manager_status()

class EngineSettingsPayload(BaseModel):
    engines: dict[str, dict[str, str]]

@app.get("/api/v1/engines/config")
def get_engine_config():
    return {"engines": public_engine_config()}

@app.put("/api/v1/engines/config")
def put_engine_config(payload: EngineSettingsPayload):
    try:
        return {"engines": save_engine_config(payload.engines), "message": "Engine settings saved."}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/v1/engines/{engine_id}/test")
def test_engine_connection(engine_id: str):
    if engine_id not in ENGINE_CONFIG:
        raise HTTPException(status_code=404, detail="Unknown inference engine.")
    config = ENGINE_CONFIG[engine_id]
    reachable = _reachable(engine_id, timeout=2.5)
    return {"engine_id": engine_id, "reachable": reachable, "url": config["url"], "message": f"{config['name']} connection successful." if reachable else f"Could not connect to {config['name']} at {config['url']}. Start the engine and check its URL."}

@app.post("/api/v1/engines/activate/{engine_id}")
async def activate_inference_engine(engine_id: str, workflow_id: str = "image_to_video"):
    if engine_id not in {"framepack-service", "comfyui-service"}:
        raise HTTPException(status_code=404, detail="Unknown inference engine.")
    # Wait for the current inference to finish before unloading its engine.
    async with _QUEUE_LOCK:
        result = await run_in_threadpool(activate_engine, engine_id, workflow_id)
    if not result.get("started"):
        raise HTTPException(status_code=503, detail=result.get("message", "Could not start inference engine."))
    return result

@app.post("/api/v1/engines/release")
async def release_inference_engine():
    async with _QUEUE_LOCK:
        return await run_in_threadpool(release_engine)

@app.post("/api/v1/engines/{engine_id}/start")
async def start_managed_engine(engine_id: str):
    if engine_id not in {"framepack-service", "comfyui-service"}:
        raise HTTPException(status_code=404, detail="Unknown inference engine.")
    async with _QUEUE_LOCK:
        result = await run_in_threadpool(activate_engine, engine_id, "engine_manager")
    if not result.get("started"):
        raise HTTPException(status_code=503, detail=result.get("message", "Could not start inference engine."))
    return result

@app.post("/api/v1/engines/{engine_id}/stop")
async def stop_managed_engine(engine_id: str):
    if engine_id not in {"framepack-service", "comfyui-service"}:
        raise HTTPException(status_code=404, detail="Unknown inference engine.")
    async with _QUEUE_LOCK:
        result = await run_in_threadpool(release_engine, engine_id)
    return result

@app.get("/api/v1/engines/{engine_id}/logs")
def get_engine_logs(engine_id: str, lines: int = 120):
    try:
        return engine_log(engine_id, lines)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.on_event("shutdown")
def stop_managed_inference_engines():
    shutdown_managed_engines()

@app.get("/api/v1/capabilities")
def capabilities():
    """Return truthful per-mode availability across the installed inference adapters."""
    framepack = framepack_status()
    comfyui = comfyui_status()
    framepack_ready = bool(framepack.get("available"))
    comfyui_ready = bool(comfyui.get("configured"))
    comfyui_text_ready = bool(comfyui.get("text_to_video_configured"))
    comfyui_video_ready = bool(comfyui.get("video_to_video_configured"))
    image_ready = framepack_ready or comfyui_ready
    image_engines = []
    if framepack_ready:
        image_engines.append("framepack-service")
    if comfyui_ready:
        image_engines.append("comfyui-service")
    return {
        "modes": [
            {"mode": "image_to_video", "label": "Image to Video", "available": image_ready,
             "reference_slots": int(comfyui.get("image_reference_slots", 0)), "engines": image_engines,
             "note": ("Ready through " + " and ".join("FramePack" if item == "framepack-service" else "ComfyUI" for item in image_engines) + ".") if image_ready else "Unavailable: neither FramePack nor a configured ComfyUI workflow is reachable."},
            {"mode": "text_to_video", "label": "Text to Video", "available": comfyui_text_ready, "engines": ["comfyui-service"] if comfyui_text_ready else [],
             "note": "Ready through the configured ComfyUI text-to-video workflow." if comfyui_text_ready else (comfyui.get("text_workflow_error") or "Configure a dedicated ComfyUI API-format text-to-video workflow to enable this mode.")},
            {"mode": "video_to_video", "label": "Video to Video", "available": comfyui_video_ready, "engines": ["comfyui-service"] if comfyui_video_ready else [], "reference_slots": int(comfyui.get("video_reference_slots", 0)),
             "note": "Ready through the configured ComfyUI video-to-video workflow." if comfyui_video_ready else (comfyui.get("video_workflow_error") or "Configure a ComfyUI API-format video-to-video workflow with a source-video loader and video output node.")},
            {"mode": "upscaling", "label": "Video Upscaling", "available": False, "engines": [],
             "note": "No video upscaling pipeline is connected yet. A dedicated upscaler and output validation are required."},
        ],
        "engines": [
            {"id": "framepack-service", "name": "FramePack", "available": framepack_ready,
             "supported_modes": ["image_to_video"] if framepack_ready else [], "message": framepack.get("message", "")},
            {"id": "comfyui-service", "name": "ComfyUI", "available": comfyui_ready or comfyui_text_ready or comfyui_video_ready,
             "configured": comfyui_ready, "text_to_video_configured": comfyui_text_ready, "video_to_video_configured": comfyui_video_ready,
             "supported_modes": (["image_to_video"] if comfyui_ready else []) + (["text_to_video"] if comfyui_text_ready else []) + (["video_to_video"] if comfyui_video_ready else []), "message": comfyui.get("message", "")},
        ],
        "product_direction": "Beginner-friendly local video creation with Image to Video, Text to Video, Video to Video, and Video Upscaling.",
    }

@app.post("/api/v1/generations")
async def create_generation(
    image: UploadFile = File(...),
    prompt: str = Form(...),
    negative_prompt: str = Form(""),
    seed: int = Form(31337),
    duration_seconds: float = Form(5),
    latent_window_size: int = Form(9),
    steps: int = Form(25),
    cfg: float = Form(1.0),
    gs: float = Form(10.0),
    rs: float = Form(0.0),
    gpu_memory_preservation: float = Form(6),
    use_teacache: bool = Form(True),
    mp4_crf: int = Form(16),
):
    if not prompt.strip():
        raise HTTPException(status_code=400, detail="A positive prompt is required.")
    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload a valid image file.")
    if not 1 <= duration_seconds <= 120 or not 1 <= latent_window_size <= 33 or not 1 <= steps <= 100:
        raise HTTPException(status_code=400, detail="One or more FramePack settings are outside the supported range.")
    suffix = Path(image.filename or "input.png").suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(status_code=400, detail="Supported image formats: PNG, JPG, JPEG, WEBP.")
    temp_path = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
    try:
        with temp_path.open("wb") as output:
            shutil.copyfileobj(image.file, output)
        result = await run_in_threadpool(
            generate_video, str(temp_path), prompt, negative_prompt, seed,
            duration_seconds, latent_window_size, steps, cfg, gs, rs,
            gpu_memory_preservation, use_teacache, mp4_crf,
        )
        # Persist the original starting image beside the generated video so
        # history cards can restore their thumbnail after the app is reloaded.
        generation_id = uuid.uuid4().hex[:12]
        image_suffix = suffix if suffix in {".png", ".jpg", ".jpeg", ".webp"} else ".png"
        saved_image = OUTPUT_DIR / f"start-{generation_id}{image_suffix}"
        shutil.copy2(temp_path, saved_image)
        result["start_image"] = f"/api/v1/outputs/images/{saved_image.name}"
        result["file_path"] = str((OUTPUT_DIR / result["filename"]).resolve())
        entry = {
            "id": generation_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "filename": result["filename"],
            "video": result["video"],
            "file_path": result["file_path"],
            "start_image": result["start_image"],
            "start_image_path": str(saved_image.resolve()),
            "prompt": prompt,
            "duration_seconds": duration_seconds,
            "folder": "General",
        }
        try:
            history = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else []
            if not isinstance(history, list):
                history = []
        except (json.JSONDecodeError, OSError):
            history = []
        history.insert(0, entry)
        temp_history = HISTORY_FILE.with_suffix(".json.tmp")
        temp_history.write_text(json.dumps(history, indent=2), encoding="utf-8")
        temp_history.replace(HISTORY_FILE)
        result["id"] = generation_id
        return result
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"FramePack generation failed: {exc}") from exc
    finally:
        temp_path.unlink(missing_ok=True)


@app.post("/api/v1/generations/queue")
async def enqueue_generation(
    background_tasks: BackgroundTasks, image: UploadFile | None = File(None), video: UploadFile | None = File(None), references: list[UploadFile] | None = File(None), prompt: str = Form(...),
    mode: str = Form("image_to_video"), negative_prompt: str = Form(""), seed: int = Form(31337), duration_seconds: float = Form(5),
    latent_window_size: int = Form(9), steps: int = Form(25), cfg: float = Form(1.0),
    aspect_ratio: str = Form("16:9"), resolution: str = Form("480p"),
    gs: float = Form(10.0), rs: float = Form(0.0), gpu_memory_preservation: float = Form(6),
    use_teacache: bool = Form(True), mp4_crf: int = Form(16), engine_id: str = Form("framepack-service"), model_library_preference_id: str = Form(""), reference_metadata: str = Form("[]"),
):
    if mode not in {"image_to_video", "text_to_video", "video_to_video"}:
        raise HTTPException(status_code=400, detail=f"The {mode.replace('_', ' ')} workflow is not connected yet. Check GET /api/v1/capabilities for currently available workflows.")
    if mode in {"text_to_video", "video_to_video"} and engine_id != "comfyui-service":
        raise HTTPException(status_code=400, detail=f"{mode.replace('_', ' ').title()} currently requires its configured ComfyUI workflow.")
    if mode == "image_to_video" and engine_id not in {"framepack-service", "comfyui-service"}:
        raise HTTPException(status_code=400, detail="Unknown inference engine. Choose FramePack or ComfyUI.")
    if engine_id == "comfyui-service":
        status = comfyui_status()
        configured = status.get("text_to_video_configured") if mode == "text_to_video" else status.get("video_to_video_configured") if mode == "video_to_video" else status.get("configured")
        if not configured:
            detail = status.get("text_workflow_error") if mode == "text_to_video" else status.get("video_workflow_error") if mode == "video_to_video" else status.get("workflow_error")
            raise HTTPException(status_code=400, detail=detail or status.get("message") or "ComfyUI workflow is not configured.")
        if mode == "video_to_video" and len(references or []) > int(status.get("video_reference_slots", 0)):
            raise HTTPException(status_code=400, detail=f"This ComfyUI video workflow maps {status.get('video_reference_slots', 0)} reference image slot(s); remove extra references or configure additional node mappings.")
        if mode == "image_to_video" and len(references or []) > int(status.get("image_reference_slots", 0)):
            raise HTTPException(status_code=400, detail=f"This ComfyUI image-to-video workflow maps {status.get('image_reference_slots', 0)} reference image slot(s); remove extra references or configure COMFYUI_IMAGE_REFERENCE_NODE_IDS.")
    if not prompt.strip():
        raise HTTPException(status_code=400, detail="A positive prompt is required.")
    video_suffix = ""
    if mode == "image_to_video":
        if image is None or not image.content_type or not image.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="Please upload a valid starting image file.")
        suffix = Path(image.filename or "input.png").suffix.lower()
        if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise HTTPException(status_code=400, detail="Supported image formats: PNG, JPG, JPEG, WEBP.")
        video = None
    elif mode == "video_to_video":
        if video is None or not (video.content_type or "").startswith("video/"):
            raise HTTPException(status_code=400, detail="Please upload a source video clip.")
        video_suffix = Path(video.filename or "source.mp4").suffix.lower()
        if video_suffix not in {".mp4", ".mov", ".webm"}:
            raise HTTPException(status_code=400, detail="Supported source video formats: MP4, MOV, WEBM.")
        image = None
        suffix = ""
    else:
        suffix = ""
        image = None
        video = None
    references = references or []
    try:
        parsed_reference_metadata = json.loads(reference_metadata or "[]")
        if not isinstance(parsed_reference_metadata, list):
            raise ValueError("Reference metadata must be a list.")
    except (TypeError, ValueError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="Reference metadata must be valid JSON.")
    if len(parsed_reference_metadata) > 8:
        raise HTTPException(status_code=400, detail="Choose up to eight reference metadata entries.")
    normalized_reference_metadata = []
    allowed_reference_roles = {"character", "object", "environment", "style", "motion"}
    for item in parsed_reference_metadata:
        if not isinstance(item, dict):
            raise HTTPException(status_code=400, detail="Each reference metadata entry must be an object.")
        role = str(item.get("role", "character"))
        if role not in allowed_reference_roles:
            raise HTTPException(status_code=400, detail="Unsupported reference role.")
        normalized_reference_metadata.append({"name": str(item.get("name", ""))[:48], "role": role, "notes": str(item.get("notes", ""))[:120]})
    if mode in {"video_to_video", "image_to_video"} and engine_id == "comfyui-service":
        if len(references) > 8:
            raise HTTPException(status_code=400, detail="Choose up to eight reference images.")
        for reference in references:
            if not (reference.content_type or "").startswith("image/") or Path(reference.filename or "ref.png").suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                raise HTTPException(status_code=400, detail="Reference files must be PNG, JPG, JPEG, or WEBP images.")
    else:
        references = []
    if not 1 <= duration_seconds <= 120 or not 1 <= latent_window_size <= 33 or not 1 <= steps <= 100:
        raise HTTPException(status_code=400, detail="One or more generation settings are outside the supported range.")
    if aspect_ratio not in {"16:9", "9:16", "1:1"} or resolution not in {"480p", "720p", "1080p"}:
        raise HTTPException(status_code=400, detail="Choose a supported aspect ratio and resolution.")
    if video is not None:
        video_size = video.size
        if video_size is None:
            video.file.seek(0, 2); video_size = video.file.tell(); video.file.seek(0)
        if video_size > 500 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Source video exceeds the 500 MB upload limit.")
    for reference in references:
        ref_size = reference.size
        if ref_size is None:
            reference.file.seek(0, 2); ref_size = reference.file.tell(); reference.file.seek(0)
        if ref_size > 20 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Each reference image must be 20 MB or smaller.")
    job_id = uuid.uuid4().hex[:12]
    saved_input = None
    saved_video = None
    saved_references = []
    image_name = None
    if image is not None:
        saved_input = JOB_UPLOAD_DIR / f"{job_id}{suffix}"
        with saved_input.open("wb") as output:
            shutil.copyfileobj(image.file, output)
        image_name = image.filename or saved_input.name
    if video is not None:
        saved_video = JOB_UPLOAD_DIR / f"{job_id}{video_suffix}"
        with saved_video.open("wb") as output:
            shutil.copyfileobj(video.file, output)
        image_name = video.filename or saved_video.name
    for index, reference in enumerate(references):
        ref_suffix = Path(reference.filename or f"reference-{index}.png").suffix.lower()
        ref_target = JOB_UPLOAD_DIR / f"{job_id}-ref-{index}{ref_suffix}"
        with ref_target.open("wb") as output:
            shutil.copyfileobj(reference.file, output)
        saved_references.append(str(ref_target))
    settings = {"mode": mode, "prompt": prompt, "negative_prompt": negative_prompt, "seed": seed, "duration_seconds": duration_seconds, "aspect_ratio": aspect_ratio, "resolution": resolution, "latent_window_size": latent_window_size, "steps": steps, "cfg": cfg, "gs": gs, "rs": rs, "gpu_memory_preservation": gpu_memory_preservation, "use_teacache": use_teacache, "mp4_crf": mp4_crf, "engine_id": engine_id, "model_library_preference_id": model_library_preference_id or None, "reference_count": len(saved_references), "reference_metadata": normalized_reference_metadata[:len(saved_references)]}
    now = datetime.now(timezone.utc).isoformat()
    _cleanup_old_queue_sources()
    jobs = _read_jobs()
    job = {"id": job_id, "status": "queued", "stage": "queued", "progress": 0, "created_at": now, "updated_at": now, "settings": settings, "image_path": str(saved_input) if saved_input else None, "video_path": str(saved_video) if saved_video else None, "reference_paths": saved_references, "image_name": image_name}
    jobs.append(job)
    _write_jobs(jobs)
    background_tasks.add_task(_run_queued_job, job_id)
    return {"job": job, "message": "Generation added to the local queue."}

@app.get("/api/v1/generations/queue")
def get_generation_queue():
    jobs = _read_jobs()
    return {"items": sorted(jobs, key=lambda item: item.get("created_at", ""), reverse=True), "paused": _queue_paused(), "retention_days": QUEUE_RETENTION_DAYS}

@app.post("/api/v1/generations/queue/pause")
def pause_generation_queue():
    _set_queue_paused(True)
    return {"paused": True, "message": "The active job will finish; pending jobs are paused."}

@app.post("/api/v1/generations/queue/resume")
def resume_generation_queue(background_tasks: BackgroundTasks):
    _set_queue_paused(False)
    pending = [job for job in _read_jobs() if job.get("status") == "queued"]
    for job in pending:
        background_tasks.add_task(_run_queued_job, job["id"])
    return {"paused": False, "scheduled_jobs": len(pending)}

@app.post("/api/v1/generations/queue/{job_id}/cancel")
def cancel_queued_generation(job_id: str):
    job = next((item for item in _read_jobs() if item.get("id") == job_id), None)
    if not job: raise HTTPException(status_code=404, detail="Queue job not found.")
    if job.get("status") != "queued": raise HTTPException(status_code=409, detail="Only jobs that have not started can be cancelled.")
    _patch_job(job_id, status="cancelled", finished_at=datetime.now(timezone.utc).isoformat())
    for source in [job.get("image_path"), job.get("video_path"), *(job.get("reference_paths") or [])]:
        if source:
            try: Path(source).unlink(missing_ok=True)
            except OSError: pass
    return {"status": "cancelled", "id": job_id}

@app.post("/api/v1/generations/queue/{job_id}/retry")
def retry_queued_generation(job_id: str, background_tasks: BackgroundTasks):
    job = next((item for item in _read_jobs() if item.get("id") == job_id), None)
    if not job: raise HTTPException(status_code=404, detail="Queue job not found.")
    if job.get("status") != "failed": raise HTTPException(status_code=409, detail="Only failed jobs can be retried.")
    image_value = job.get("image_path")
    image_path = Path(image_value) if image_value else None
    if job.get("settings", {}).get("mode") == "image_to_video" and (image_path is None or not image_path.is_file()):
        raise HTTPException(status_code=410, detail="Original queued image is no longer available. Upload it again and submit a new job.")
    video_value = job.get("video_path")
    video_path = Path(video_value) if video_value else None
    if job.get("settings", {}).get("mode") == "video_to_video" and (video_path is None or not video_path.is_file()):
        raise HTTPException(status_code=410, detail="Original queued source video is no longer available. Upload it again and submit a new job.")
    new_id = uuid.uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat()
    retry = {**job, "id": new_id, "status": "queued", "stage": "queued", "progress": 0, "created_at": now, "updated_at": now, "started_at": None, "finished_at": None, "error": None, "error_type": None, "failure_hint": None, "result": None, "source_cleaned": False, "retry_of": job_id}
    jobs = _read_jobs(); jobs.append(retry); _write_jobs(jobs)
    background_tasks.add_task(_run_queued_job, new_id)
    return {"job": retry}

@app.get("/api/v1/generations/history")
def generation_history():
    """Return saved generation records whose video files still exist."""
    try:
        records = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else []
    except (json.JSONDecodeError, OSError):
        records = []
    valid = []
    for record in records if isinstance(records, list) else []:
        filename = record.get("filename", "")
        video_path = OUTPUT_DIR / filename if Path(filename).name == filename and filename.endswith(".mp4") else None
        if video_path and video_path.is_file():
            enriched = dict(record)
            enriched.setdefault("folder", "General")
            enriched["file_size_bytes"] = video_path.stat().st_size
            enriched["extension"] = video_path.suffix.lower()
            image_name = Path(enriched.get("start_image_path") or "").name
            image_path = OUTPUT_DIR / image_name if image_name.startswith("start-") else None
            enriched["start_image_size_bytes"] = image_path.stat().st_size if image_path and image_path.is_file() else None
            valid.append(enriched)
    folders = sorted({str(item.get("folder") or "General") for item in valid}, key=str.casefold)
    return {"items": valid, "folders": folders, "total_size_bytes": sum(item.get("file_size_bytes", 0) for item in valid)}


@app.post("/api/v1/generations/history/bulk-folder")
def bulk_folder_generations(payload: dict):
    ids = payload.get("ids", []) if isinstance(payload, dict) else []
    folder = payload.get("folder", "") if isinstance(payload, dict) else ""
    if not isinstance(ids, list) or not ids or len(ids) > 100 or not all(isinstance(value, str) and value for value in ids):
        raise HTTPException(status_code=422, detail="Provide between 1 and 100 generation IDs.")
    if not isinstance(folder, str) or not folder.strip() or len(folder.strip()) > 60 or any(ord(ch) < 32 for ch in folder):
        raise HTTPException(status_code=422, detail="Folder name must contain 1–60 printable characters.")
    try:
        records = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else []
    except (json.JSONDecodeError, OSError):
        records = []
    requested = set(ids)
    changed = 0
    for record in records:
        if record.get("id") in requested:
            record["folder"] = folder.strip()
            changed += 1
    if not changed:
        raise HTTPException(status_code=404, detail="No matching generations were found.")
    temp = HISTORY_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(records, indent=2), encoding="utf-8")
    temp.replace(HISTORY_FILE)
    return {"updated": changed, "folder": folder.strip()}


@app.get("/api/v1/outputs/images/{filename}")
def get_output_image(filename: str):
    if Path(filename).name != filename or not filename.startswith("start-"):
        raise HTTPException(status_code=404, detail="Image not found.")
    target = OUTPUT_DIR / filename
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Image not found.")
    return FileResponse(target)


@app.get("/api/v1/outputs/{filename}")
def get_output(filename: str):
    # Restrict serving to generated MP4s inside the configured output directory.
    if Path(filename).name != filename or not filename.endswith(".mp4"):
        raise HTTPException(status_code=404, detail="Output not found.")
    target = OUTPUT_DIR / filename
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Output not found.")
    return FileResponse(target, media_type="video/mp4", filename=filename)

@app.get("/api/v1/outputs/sources/{filename}")
def get_output_source_video(filename: str):
    if Path(filename).name != filename or not filename.startswith("source-") or Path(filename).suffix.lower() not in {".mp4", ".mov", ".webm"}:
        raise HTTPException(status_code=404, detail="Source video not found.")
    target = OUTPUT_DIR / filename
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Source video not found.")
    media_type = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}[target.suffix.lower()]
    return FileResponse(target, media_type=media_type, filename=filename)


@app.post("/api/v1/generations/validate")
def validate_generation(request: GenerateRequest):
    """Validate workflow settings without running inference."""
    if not request.prompt.strip() and request.mode != "upscaling":
        return {"valid": False, "message": "A prompt is required for this workflow."}
    return {
        "valid": True,
        "queued": False,
        "message": "Settings validated. Use POST /api/v1/generations to run FramePack image-to-video.",
        "settings": request.model_dump(),
    }


@app.get("/api/v1/projects")
def list_projects():
    try: items = json.loads(PROJECTS_FILE.read_text(encoding="utf-8")) if PROJECTS_FILE.exists() else []
    except (json.JSONDecodeError, OSError): items = []
    return {"items": items if isinstance(items, list) else []}

class ProjectRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)

@app.post("/api/v1/projects")
def create_project(request: ProjectRequest):
    try: items = json.loads(PROJECTS_FILE.read_text(encoding="utf-8")) if PROJECTS_FILE.exists() else []
    except (json.JSONDecodeError, OSError): items = []
    if not isinstance(items, list): items = []
    name = request.name.strip()
    if not name: raise HTTPException(status_code=400, detail="Project name is required.")
    item = {"id": uuid.uuid4().hex[:12], "name": name, "description": request.description.strip(), "created_at": datetime.now(timezone.utc).isoformat(), "generation_ids": []}
    items.insert(0, item)
    temp = PROJECTS_FILE.with_suffix(".json.tmp"); temp.write_text(json.dumps(items, indent=2), encoding="utf-8"); temp.replace(PROJECTS_FILE)
    return item

class ProjectUpdateRequest(BaseModel):
    settings: dict | None = None
    generation_id: str | None = None

class ProjectPresetRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    settings: dict

@app.patch("/api/v1/projects/{project_id}")
def update_project(project_id: str, request: ProjectUpdateRequest):
    try: items = json.loads(PROJECTS_FILE.read_text(encoding="utf-8")) if PROJECTS_FILE.exists() else []
    except (json.JSONDecodeError, OSError): items = []
    project = next((item for item in items if item.get("id") == project_id), None)
    if not project: raise HTTPException(status_code=404, detail="Project not found.")
    if request.settings is not None:
        project["settings"] = request.settings
    if request.generation_id:
        ids = project.setdefault("generation_ids", [])
        if request.generation_id not in ids:
            ids.insert(0, request.generation_id)
    if request.settings is not None or request.generation_id:
        project["updated_at"] = datetime.now(timezone.utc).isoformat()
    temp = PROJECTS_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(items, indent=2), encoding="utf-8")
    temp.replace(PROJECTS_FILE)
    return project

@app.get("/api/v1/projects/{project_id}/presets")
def list_project_presets(project_id: str):
    project = _find_project(_read_projects(), project_id)
    presets = project.get("presets", [])
    return {"items": sorted(presets, key=lambda item: item.get("created_at", ""), reverse=True)}

@app.post("/api/v1/projects/{project_id}/presets")
def create_project_preset(project_id: str, request: ProjectPresetRequest):
    items = _read_projects()
    project = _find_project(items, project_id)
    name = request.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Preset name is required.")
    preset = {
        "id": uuid.uuid4().hex[:12],
        "name": name,
        "settings": request.settings,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    project.setdefault("presets", []).insert(0, preset)
    project["updated_at"] = preset["created_at"]
    _write_projects(items)
    return preset

@app.post("/api/v1/projects/{project_id}/presets/{preset_id}/restore")
def restore_project_preset(project_id: str, preset_id: str):
    items = _read_projects()
    project = _find_project(items, project_id)
    preset = next((item for item in project.get("presets", []) if item.get("id") == preset_id), None)
    if not preset:
        raise HTTPException(status_code=404, detail="Preset not found.")
    project["settings"] = preset.get("settings", {})
    project["restored_preset_id"] = preset_id
    project["updated_at"] = datetime.now(timezone.utc).isoformat()
    _write_projects(items)
    return {"settings": project["settings"], "preset": preset}

@app.delete("/api/v1/projects/{project_id}/presets/{preset_id}")
def delete_project_preset(project_id: str, preset_id: str):
    items = _read_projects()
    project = _find_project(items, project_id)
    before = len(project.get("presets", []))
    project["presets"] = [item for item in project.get("presets", []) if item.get("id") != preset_id]
    if len(project["presets"]) == before:
        raise HTTPException(status_code=404, detail="Preset not found.")
    _write_projects(items)
    return {"deleted": True}

@app.get("/api/v1/projects/{project_id}")
def get_project(project_id: str):
    try:
        items = json.loads(PROJECTS_FILE.read_text(encoding="utf-8")) if PROJECTS_FILE.exists() else []
    except (json.JSONDecodeError, OSError):
        items = []
    project = next((item for item in items if item.get("id") == project_id), None)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        history = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else []
    except (json.JSONDecodeError, OSError):
        history = []
    ids = set(project.get("generation_ids", []))
    project["generations"] = [item for item in history if item.get("id") in ids and (OUTPUT_DIR / Path(item.get("filename", "")).name).is_file()]
    return project

def _read_projects():
    try:
        items = json.loads(PROJECTS_FILE.read_text(encoding="utf-8")) if PROJECTS_FILE.exists() else []
    except (json.JSONDecodeError, OSError):
        items = []
    return items if isinstance(items, list) else []


def _write_projects(items):
    temp = PROJECTS_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(items, indent=2), encoding="utf-8")
    temp.replace(PROJECTS_FILE)


def _find_project(items, project_id):
    project = next((item for item in items if item.get("id") == project_id), None)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    project.setdefault("assets", [])
    return project


@app.get("/api/v1/projects/{project_id}/assets")
def list_project_assets(project_id: str):
    project = _find_project(_read_projects(), project_id)
    assets = []
    for asset in project.get("assets", []):
        stored = Path(asset.get("stored_name", "")).name
        if stored and (PROJECT_ASSETS_DIR / project_id / stored).is_file():
            assets.append({**asset, "url": f"/api/v1/projects/{project_id}/assets/{asset['id']}/file"})
    return {"items": assets, "folders": sorted({a.get("folder", "General") for a in assets})}


@app.post("/api/v1/projects/{project_id}/assets")
async def upload_project_assets(project_id: str, files: list[UploadFile] = File(...), folder: str = Form("General")):
    items = _read_projects()
    project = _find_project(items, project_id)
    folder_name = (folder or "General").strip()[:80] or "General"
    project_dir = PROJECT_ASSETS_DIR / project_id
    project_dir.mkdir(parents=True, exist_ok=True)
    added = []
    for upload in files:
        original = Path(upload.filename or "asset").name
        suffix = Path(original).suffix.lower()
        if suffix not in ALLOWED_PROJECT_ASSET_TYPES:
            raise HTTPException(status_code=400, detail=f"Unsupported asset type: {suffix or 'unknown'}. Use PNG, JPG, WEBP, GIF, MP4, MOV, or WEBM.")
        content = await upload.read(MAX_PROJECT_ASSET_BYTES + 1)
        if not content:
            continue
        if len(content) > MAX_PROJECT_ASSET_BYTES:
            raise HTTPException(status_code=413, detail=f"{original} exceeds the 100 MB per-file limit.")
        asset_id = uuid.uuid4().hex[:16]
        stored_name = f"{asset_id}{suffix}"
        target = project_dir / stored_name
        target.write_bytes(content)
        asset = {
            "id": asset_id, "name": original, "stored_name": stored_name,
            "folder": folder_name, "content_type": ALLOWED_PROJECT_ASSET_TYPES[suffix],
            "size_bytes": len(content), "created_at": datetime.now(timezone.utc).isoformat(),
        }
        project.setdefault("assets", []).insert(0, asset)
        added.append({**asset, "url": f"/api/v1/projects/{project_id}/assets/{asset_id}/file"})
    project["updated_at"] = datetime.now(timezone.utc).isoformat()
    _write_projects(items)
    return {"items": added}


class ProjectAssetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    folder: str | None = Field(default=None, max_length=80)


@app.patch("/api/v1/projects/{project_id}/assets/{asset_id}")
def update_project_asset(project_id: str, asset_id: str, request: ProjectAssetUpdate):
    items = _read_projects()
    project = _find_project(items, project_id)
    asset = next((a for a in project.get("assets", []) if a.get("id") == asset_id), None)
    if not asset:
        raise HTTPException(status_code=404, detail="Project asset not found.")
    if request.name is not None:
        name = Path(request.name.strip()).name
        if not name or Path(name).name != name:
            raise HTTPException(status_code=400, detail="A valid asset name is required.")
        asset["name"] = name
    if request.folder is not None:
        asset["folder"] = request.folder.strip()[:80] or "General"
    project["updated_at"] = datetime.now(timezone.utc).isoformat()
    _write_projects(items)
    return {**asset, "url": f"/api/v1/projects/{project_id}/assets/{asset_id}/file"}


@app.delete("/api/v1/projects/{project_id}/assets/{asset_id}")
def delete_project_asset(project_id: str, asset_id: str):
    items = _read_projects()
    project = _find_project(items, project_id)
    asset = next((a for a in project.get("assets", []) if a.get("id") == asset_id), None)
    if not asset:
        raise HTTPException(status_code=404, detail="Project asset not found.")
    stored = Path(asset.get("stored_name", "")).name
    if stored:
        (PROJECT_ASSETS_DIR / project_id / stored).unlink(missing_ok=True)
    project["assets"] = [a for a in project.get("assets", []) if a.get("id") != asset_id]
    project["updated_at"] = datetime.now(timezone.utc).isoformat()
    _write_projects(items)
    return {"deleted": True}


@app.get("/api/v1/projects/{project_id}/assets/{asset_id}/file")
def get_project_asset_file(project_id: str, asset_id: str):
    project = _find_project(_read_projects(), project_id)
    asset = next((a for a in project.get("assets", []) if a.get("id") == asset_id), None)
    if not asset:
        raise HTTPException(status_code=404, detail="Project asset not found.")
    stored = Path(asset.get("stored_name", "")).name
    target = PROJECT_ASSETS_DIR / project_id / stored
    if not stored or not target.is_file():
        raise HTTPException(status_code=404, detail="Asset file not found.")
    return FileResponse(target, media_type=asset.get("content_type", "application/octet-stream"), filename=asset.get("name", stored))


@app.delete("/api/v1/projects/{project_id}")
def delete_project(project_id: str):
    try: items = json.loads(PROJECTS_FILE.read_text(encoding="utf-8")) if PROJECTS_FILE.exists() else []
    except (json.JSONDecodeError, OSError): items = []
    updated = [item for item in items if item.get("id") != project_id]
    if len(updated) == len(items): raise HTTPException(status_code=404, detail="Project not found.")
    PROJECTS_FILE.write_text(json.dumps(updated, indent=2), encoding="utf-8")
    shutil.rmtree(PROJECT_ASSETS_DIR / project_id, ignore_errors=True)
    return {"deleted": True}

@app.post("/api/v1/generations/history/bulk-delete")
def bulk_delete_generations(payload: dict):
    ids = payload.get("ids", []) if isinstance(payload, dict) else []
    if not isinstance(ids, list) or not ids or len(ids) > 100 or not all(isinstance(value, str) and value for value in ids):
        raise HTTPException(status_code=422, detail="Provide between 1 and 100 generation IDs.")
    try:
        records = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else []
    except (json.JSONDecodeError, OSError):
        records = []
    requested = set(ids)
    targets = [record for record in records if record.get("id") in requested]
    if not targets:
        raise HTTPException(status_code=404, detail="No matching generations were found.")
    for record in targets:
        filename = record.get("filename", "")
        if Path(filename).name == filename and filename.endswith(".mp4"):
            (OUTPUT_DIR / filename).unlink(missing_ok=True)
        image_name = Path(record.get("start_image_path") or "").name
        if image_name.startswith("start-"):
            (OUTPUT_DIR / image_name).unlink(missing_ok=True)
    HISTORY_FILE.write_text(json.dumps([record for record in records if record.get("id") not in requested], indent=2), encoding="utf-8")
    return {"deleted": len(targets), "requested": len(ids)}


@app.delete("/api/v1/generations/history/{generation_id}")
def delete_generation(generation_id: str):
    try: records = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else []
    except (json.JSONDecodeError, OSError): records = []
    target = next((r for r in records if r.get("id") == generation_id), None)
    if not target: raise HTTPException(status_code=404, detail="Generation not found.")
    filename = target.get("filename", "")
    if Path(filename).name == filename and filename.endswith(".mp4"): (OUTPUT_DIR / filename).unlink(missing_ok=True)
    image_name = Path(target.get("start_image_path") or "").name
    if image_name.startswith("start-"): (OUTPUT_DIR / image_name).unlink(missing_ok=True)
    HISTORY_FILE.write_text(json.dumps([r for r in records if r.get("id") != generation_id], indent=2), encoding="utf-8")
    return {"deleted": True}
