from datetime import datetime, timezone
from typing import Literal
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="Local AI Studio API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173", "tauri://localhost", "http://tauri.localhost"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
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
