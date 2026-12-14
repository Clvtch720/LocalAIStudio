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
        "model_id": "wan-vace-1.3b-candidate", "name": "Wan 2.1 VACE 1.3B (multi-reference candidate)",
        "modes": ["image_to_video", "video_to_video"], "estimated_vram_min_gb": 8.0,
        "estimated_vram_max_gb": 12.0, "recommended_system_ram_gb": 32,
        "quantization": "Use a supported reduced-precision text encoder and model variant where available",
        "offloading": "Plan for ComfyUI native offloading and tiled VAE decode",
        "readiness": "reference_workflow_candidate",
        "caveat": "The VACE 1.3B weights are listed at about 7GB by ComfyUI documentation. That is not a total runtime VRAM figure; an 8GB card may still OOM. Must be benchmarked with the exact graph and reference count.",
    },
    {
        "model_id": "wan-ti2v-candidate", "name": "Wan 2.2 TI2V 5B (low-VRAM baseline candidate)",
        "modes": ["text_to_video", "image_to_video"], "estimated_vram_min_gb": 8.0,
        "estimated_vram_max_gb": 8.0, "recommended_system_ram_gb": 32,
        "quantization": "Use the ComfyUI-recommended model package; do not assume arbitrary quantized files are interchangeable",
        "offloading": "ComfyUI native offloading; CPU/RAM offload and conservative frame/resolution settings",
        "readiness": "comfyui_documented_8gb_candidate",
        "caveat": "ComfyUI documentation says the 5B workflow should fit on 8GB with native offloading. This is a vendor/documentation claim, not a benchmark on the user's RTX 5060. It is not a multi-reference workflow.",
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


def _system_memory() -> dict[str, Any] | None:
    """Return system RAM details, with a Windows-native fallback if psutil is absent."""
    # Preferred cross-platform implementation.
    try:
        import psutil
        memory = psutil.virtual_memory()
        return {
            "total_ram_gb": round(memory.total / (1024 ** 3), 2),
            "available_ram_gb": round(memory.available / (1024 ** 3), 2),
            "used_ram_percent": float(memory.percent),
            "source": "psutil",
        }
    except Exception:
        pass

    # Windows fallback: GlobalMemoryStatusEx is part of Windows, no extra package needed.
    try:
        import ctypes
        from ctypes import wintypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", wintypes.DWORD),
                ("dwMemoryLoad", wintypes.DWORD),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MEMORYSTATUSEX()
        status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return None
        gib = 1024 ** 3
        return {
            "total_ram_gb": round(status.ullTotalPhys / gib, 2),
            "available_ram_gb": round(status.ullAvailPhys / gib, 2),
            "used_ram_percent": float(status.dwMemoryLoad),
            "source": "windows_api",
        }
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
        return {
            "available": True,
            "name": name,
            "total_vram_gb": round(int(total) / 1024, 2),
            "used_vram_gb": round(int(used) / 1024, 2),
            "free_vram_gb": round(int(free) / 1024, 2),
        }
    except Exception as exc:
        return {"available": False, "error": str(exc)}


def compatibility_report() -> dict[str, Any]:
    gpu = _gpu_snapshot()
    memory = _system_memory()
    # Keep this legacy field because the current React UI reads system_ram_gb.
    ram_gb = memory["total_ram_gb"] if memory else None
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
        elif ram_gb is not None and ram_gb < profile["recommended_system_ram_gb"]:
            status = "limited"
            reason = "System RAM is below this profile's recommended planning target."
        else:
            status = "hardware_fit_estimate"
            reason = "Reported hardware meets this profile's planning estimate, but the exact model has not been benchmarked here."

        item.update({
            "status": status,
            "reason": reason,
            "estimated_only": True,
            "adapter_available": False,
        })
        reports.append(item)

    return {
        "recommended_local_profile": {
            "id": "nvidia-8gb-local-first",
            "label": "NVIDIA 8GB · Local-first",
            "primary_runtime": "ComfyUI",
            "legacy_engine": "FramePack",
            "default_resolution": "480p",
            "batch_size": 1,
            "model_concurrency": 1,
            "memory_strategy": ["ComfyUI native model offloading", "one video model loaded at a time", "tiled VAE decode when the workflow supports it", "short preview clips before longer renders"],
            "avoid": ["Wan 14B models", "multiple simultaneous video models", "assuming VACE multi-reference will fit in 8GB without a real test"],
            "notes": "A planning profile based on the user's stated RTX 5060 8GB / 32GB RAM / 100–250GB free SSD. Runtime telemetry remains authoritative; these are not benchmark results.",
        },
        "gpu": gpu,
        "system_ram_gb": ram_gb,
        "system_memory": memory,
        "models": reports,
        "disclaimer": (
            "These are conservative planning estimates, not verified model requirements or performance guarantees. "
            "Actual use depends on exact model files, precision, resolution, frame count, runtime, and other GPU processes. "
            "Model entries are planning candidates; the ComfyUI connector exists, but exact model graphs and hardware performance must be verified locally."
        ),
    }
