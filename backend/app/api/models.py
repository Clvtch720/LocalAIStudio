from typing import Optional
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from app.services.model_manager import CATALOG, manager
from app.services.compatibility import compatibility_report
from app.services.comfyui import comfyui_status

router = APIRouter(prefix="/api/v1/models", tags=["models"])

class DownloadRequest(BaseModel):
    repo_id: str = Field(min_length=3, max_length=200)
    accept_license: bool = False

class ActivateRequest(BaseModel):
    model_id: str = Field(min_length=1, max_length=200)


class RuntimeValidationRequest(BaseModel):
    engine_id: str = Field(default="framepack-service", min_length=1, max_length=80)
    mode: str = Field(default="image_to_video", min_length=1, max_length=40)

@router.get("/runtime")
def runtime_status():
    """Describe the actual inference adapter separately from downloaded model files."""
    installed_models = manager.list_installed()
    active_id = manager.storage_info().get("active_model_id")
    active = next((item for item in installed_models if item["model_id"] == active_id), None)
    report = compatibility_report()
    framepack_profile = next((item for item in report.get("models", []) if item.get("model_id") == "wan-ti2v-candidate"), None)
    comfy = comfyui_status()
    return {
        "generation_engines": [
            {"id": "framepack-service", "name": "FramePack (legacy/optional)", "adapter_available": True, "configured": True, "role": "secondary", "supported_modes": ["image_to_video"], "endpoint": "configured FramePack /process connector"},
            {"id": "comfyui-service", "name": "ComfyUI (primary local runtime)", "adapter_available": True, "role": "primary", **comfy, "supported_modes": (["image_to_video"] if comfy.get("configured") else []) + (["text_to_video"] if comfy.get("text_to_video_configured") else []) + (["video_to_video"] if comfy.get("video_to_video_configured") else [])},
        ],
        "generation_engine": {"id": "comfyui-service", "name": "ComfyUI (primary local runtime)", "adapter_available": True, "supported_modes": ["image_to_video", "text_to_video", "video_to_video"]},
        "active_library_model": active,
        "installed_model_count": len(installed_models),
        "compatibility": framepack_profile,
        "hardware": {"gpu": report.get("gpu"), "system_memory": report.get("system_memory")},
        "recommended_engine_id": "comfyui-service",
        "local_profile": report.get("recommended_local_profile"),
        "disclaimer": "ComfyUI is the primary local workflow runtime. FramePack remains an optional legacy image-to-video connector. Downloaded/selected library models are not automatically loaded or used for inference; each ComfyUI API workflow must be configured separately.",
    }

@router.post("/validate-generation")
def validate_generation(request: RuntimeValidationRequest):
    comfy = comfyui_status()
    supported_engines = {"framepack-service": ["image_to_video"]}
    comfy_modes = []
    if comfy.get("configured"):
        comfy_modes.append("image_to_video")
    if comfy.get("text_to_video_configured"):
        comfy_modes.append("text_to_video")
    if comfy.get("video_to_video_configured"):
        comfy_modes.append("video_to_video")
    if comfy_modes:
        supported_engines["comfyui-service"] = comfy_modes
    supported_modes = supported_engines.get(request.engine_id)
    if supported_modes is None:
        reason = "ComfyUI is not configured for this mode. Set the relevant API workflow file and prompt node mappings." if request.engine_id == "comfyui-service" else "No inference adapter is integrated for this engine."
        return {"can_generate": False, "engine_id": request.engine_id, "mode": request.mode, "errors": [reason], "warnings": []}
    if request.mode not in supported_modes:
        return {"can_generate": False, "engine_id": request.engine_id, "mode": request.mode, "errors": [f"{request.mode} is not supported by {request.engine_id}."], "warnings": []}
    report = compatibility_report()
    profile = next((item for item in report.get("models", []) if item.get("model_id") == "framepack-candidate"), None)
    warnings = []
    if request.engine_id == "comfyui-service":
        warnings.append("VRAM and supported output settings depend on the selected ComfyUI workflow and model; inspect that graph's requirements before running large jobs.")
    elif not report.get("gpu", {}).get("available"):
        warnings.append("GPU telemetry is unavailable; hardware fit cannot be checked.")
    elif profile and profile.get("status") in {"limited", "incompatible", "unknown"}:
        warnings.append(profile.get("reason", "Hardware compatibility needs review."))
    return {"can_generate": True, "engine_id": request.engine_id, "mode": request.mode, "errors": [], "warnings": warnings, "hardware_estimate_only": True}

@router.get("/catalog")
def catalog():
    return {"models": CATALOG, "note": "Catalog entries are candidates, not verified 8GB compatibility claims. Model-specific adapters are added separately."}

@router.get("/compatibility")
def compatibility():
    return compatibility_report()

@router.get("/installed")
def installed():
    return {"models": manager.list_installed()}

@router.get("/downloads")
def downloads():
    return {"jobs": manager.list_jobs()}

@router.get("/storage")
def storage():
    return manager.storage_info()

@router.post("/downloads")
def start_download(request: DownloadRequest, authorization: Optional[str] = Header(default=None)):
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    try:
        return manager.start_download(request.repo_id, request.accept_license, token)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/activate")
def activate(request: ActivateRequest):
    try:
        return manager.activate(request.model_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.delete("/installed/{model_id}")
def remove(model_id: str):
    try:
        return manager.remove(model_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
