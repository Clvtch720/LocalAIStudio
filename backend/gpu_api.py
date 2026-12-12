
import subprocess
import torch
from fastapi import FastAPI

app = FastAPI(title="LocalAIStudio GPU Monitor")


def get_gpu_info():
    if not torch.cuda.is_available():
        return {"available": False, "message": "CUDA not available"}

    try:
        result = subprocess.check_output([
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu,temperature.gpu",
            "--format=csv,noheader,nounits"
        ], text=True)

        values = [v.strip() for v in result.strip().split(",")]

        return {
            "available": True,
            "name": values[0],
            "total_vram_mb": int(values[1]),
            "used_vram_mb": int(values[2]),
            "free_vram_mb": int(values[3]),
            "gpu_utilization": int(values[4]),
            "temperature_c": int(values[5]),
            "pytorch": torch.__version__,
            "cuda": torch.version.cuda
        }

    except Exception as e:
        return {"available": False, "error": str(e)}


@app.get("/gpu")
def gpu_status():
    return get_gpu_info()


@app.get("/gpu/test")
def gpu_test():
    if not torch.cuda.is_available():
        return {"success": False, "message": "CUDA unavailable"}

    x = torch.randn(2000, 2000, device="cuda")
    y = x @ x
    torch.cuda.synchronize()

    return {
        "success": True,
        "device": torch.cuda.get_device_name(0),
        "result_device": str(y.device)
    }
