from datetime import datetime, timezone
from typing import Literal
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app.api.models import router as models_router

app = FastAPI(title="Local AI Studio API", version="0.1.0")
app.include_router(models_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173", "tauri://localhost", "http://tauri.localhost"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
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
    duration_seconds: int = Field(default=5, ge=1, le=30)
    aspect_ratio: Literal["16:9", "9:16", "1:1"] = "16:9"
    resolution: Literal["480p", "720p", "1080p"] = "480p"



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

@app.get("/api/v1/capabilities")
def capabilities():
    return [
        Capability(mode="image_to_video", note="Inference adapter not installed yet."),
        Capability(mode="text_to_video", note="Inference adapter not installed yet."),
        Capability(mode="video_to_video", note="Inference adapter not installed yet."),
        Capability(mode="upscaling", note="FFmpeg/upscaling pipeline not connected yet."),
    ]

@app.post("/api/v1/generations/validate")
def validate_generation(request: GenerateRequest):
    """Validate settings only. This endpoint does not run or queue AI inference."""
    if not request.prompt.strip() and request.mode != "upscaling":
        return {"valid": False, "message": "A prompt is required for this workflow."}
    return {
        "valid": True,
        "queued": False,
        "message": "Settings validated. No generation adapter is connected yet.",
        "settings": request.model_dump(),
    }
