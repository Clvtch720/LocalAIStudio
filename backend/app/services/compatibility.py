import psutil

from __future__ import annotations

from typing import Any

# Planning estimates only. These are NOT benchmark results or guaranteed requirements.
# Reassess each profile after integrating and testing its exact model revision/quantization.
PROFILES: list[dict[str, Any]] = [
    {
        "model_id": "framepack-candidate", "name": "FramePack (candidate)",
        "modes": ["image_to_video"], "estimated_vram_min_gb": 6.0,
        "estimated_vram_max_gb": 10.0, "recommended_system_ram_gb": 32,
        "quantization": "Model/revision dependent; verify before use",
        "offloading": "Potentially required; adapter not integrated",
        "readiness": "research_candidate",
        "caveat": "Estimate only. Exact repository, precision, resolution, and runtime settings change memory use.",
    },
    {
        "model_id": "wan-ti2v-candidate", "name": "Wan 2.2 TI2V 5B (candidate)",
        "modes": ["text_to_video", "image_to_video"], "estimated_vram_min_gb": 8.0,
        "estimated_vram_max_gb": 14.0, "recommended_system_ram_gb": 32,
        "quantization": "Quantized variants may reduce memory; exact variant must be verified",
        "offloading": "Likely needed on 8GB; adapter not integrated",
        "readiness": "research_candidate",
        "caveat": "Not currently validated on RTX 5060 8GB. Low-resolution/offload settings may still be slow or fail.",
    },
    {
        "model_id": "realesrgan-candidate", "name": "Real-ESRGAN (candidate)",
        "modes": ["upscaling"], "estimated_vram_min_gb": 2.0,
        "estimated_vram_max_gb": 6.0, "recommended_system_ram_gb": 8,
        "quantization": "Usually not the primary optimization lever for this family",
        "offloading": "Not expected for small image tiles; implementation dependent",
        "readiness": "research_candidate",
        "caveat": "Hardware estimate for image upscaling only. Video frame pipeline and adapter are not integrated.",
    },
]

def _system_ram_gb() -> float | None:
    try:
        import psutil
        return round(psutil.virtual_memory().total / (1024 ** 3), 1)
    except Exception:
        return None

def _gpu_snapshot() -> dict[str, Any]:
    try:
        import subprocess
        raw = subprocess.check_output([
            "nvidia-smi", "--query-gpu=name,memory.total,memory.used,memory.free",
            "--format=csv,noheader,nounits"
        ], text=True, timeout=5).strip().splitlines()[0]
        name, total, used, free = [x.strip() for x in raw.split(",")]
        return {"available": True, "name": name, "total_vram_gb": int(total)/1024,
                "used_vram_gb": int(used)/1024, "free_vram_gb": int(free)/1024}
    except Exception as exc:
        return {"available": False, "error": str(exc)}

def compatibility_report() -> dict[str, Any]:
    gpu = _gpu_snapshot()
    ram = _system_ram_gb()
    reports = []
    for profile in PROFILES:
        item = dict(profile)
        if not gpu.get("available"):
            status = "unknown"
            reason = "NVIDIA GPU telemetry unavailable; hardware fit cannot be estimated."
        elif gpu["total_vram_gb"] < profile["estimated_vram_min_gb"]:
            status = "incompatible"
            reason = "Reported total VRAM is below this profile's estimated minimum."
        elif gpu["free_vram_gb"] < profile["estimated_vram_max_gb"]:
            status = "limited"
            reason = "Current free VRAM is below the profile's estimated upper range; close GPU applications or use offloading/quantization if supported."
        elif ram is not None and ram < profile["recommended_system_ram_gb"]:
            status = "limited"
            reason = "System RAM is below the profile's recommended planning target."
        else:
            status = "hardware_fit_estimate"
            reason = "Reported hardware meets this profile's planning estimate, but the exact model has not been benchmarked here."
        item.update({"status": status, "reason": reason, "estimated_only": True,
                     "adapter_available": False})
        reports.append(item)
    return {
        "gpu": gpu, "system_ram_gb": ram, "models": reports,
        "disclaimer": "These are conservative planning estimates, not verified model requirements or performance guarantees. Actual use depends on exact model files, precision, resolution, frame count, runtime, and other GPU processes. No inference adapters are currently connected."
    }

def get_system_memory():
    memory = psutil.virtual_memory()

    return {
        "total_ram_gb": round(memory.total / (1024**3), 2),
        "available_ram_gb": round(memory.available / (1024**3), 2),
        "used_ram_percent": memory.percent
    }