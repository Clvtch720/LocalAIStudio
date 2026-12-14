from __future__ import annotations

import os
import shlex
import subprocess
import threading
import time
import tempfile
import json
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen

# Also support direct imports of this service in tests and utilities.
from app.config import load_project_env

load_project_env()


_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_FRAMEPACK_WORKDIR = os.getenv("FRAMEPACK_WORKDIR", "").strip()
_FRAMEPACK_SCRIPT = _PROJECT_ROOT / "backend" / "scripts" / "run_framepack_managed.bat"
_FRAMEPACK_COMMAND = os.getenv("FRAMEPACK_LAUNCH_COMMAND", "").strip()
if not _FRAMEPACK_COMMAND and os.name == "nt" and _FRAMEPACK_WORKDIR and _FRAMEPACK_SCRIPT.is_file():
    # Use a dedicated managed launcher; never edit or invoke the user's run.bat.
    _FRAMEPACK_COMMAND = f'cmd.exe /c "{_FRAMEPACK_SCRIPT}"'

ENGINE_CONFIG = {
    "framepack-service": {
        "name": "FramePack",
        "url": os.getenv("FRAMEPACK_URL", "http://127.0.0.1:7860").rstrip("/"),
        "command": _FRAMEPACK_COMMAND,
        "cwd": _FRAMEPACK_WORKDIR or None,
        "ready_path": "/",
    },
    "comfyui-service": {
        "name": "ComfyUI",
        "url": os.getenv("COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/"),
        "command": os.getenv("COMFYUI_LAUNCH_COMMAND", "").strip(),
        "cwd": os.getenv("COMFYUI_WORKDIR", "").strip() or None,
        "ready_path": "/system_stats",
    },
}

_LOCK = threading.RLock()
_PROCESSES: dict[str, subprocess.Popen] = {}
_ACTIVE_ENGINE: str | None = None
_ACTIVE_WORKFLOW: str | None = None
_LAST_ERROR: dict[str, str] = {}
_LOG_DIR = Path(tempfile.gettempdir()) / "localai-studio-engine-logs"
_LOG_DIR.mkdir(parents=True, exist_ok=True)
_LOG_HANDLES: dict[str, Any] = {}
_CONFIG_FILE = _PROJECT_ROOT / "outputs" / "engine-config.json"


def public_engine_config() -> dict[str, Any]:
    with _LOCK:
        return {key: {"name": value["name"], "url": value["url"], "command": value["command"], "cwd": value["cwd"] or ""} for key, value in ENGINE_CONFIG.items()}


def save_engine_config(payload: dict[str, dict[str, str]]) -> dict[str, Any]:
    allowed = {"framepack-service", "comfyui-service"}
    if set(payload) - allowed:
        raise ValueError("Unknown engine in configuration.")
    normalized: dict[str, dict[str, str]] = {}
    for engine_id, item in payload.items():
        url = str(item.get("url", "")).strip().rstrip("/")
        command = str(item.get("command", "")).strip()
        cwd = str(item.get("cwd", "")).strip()
        if not url.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]")):
            raise ValueError(f"{engine_id}: URL must use a localhost address for this local application.")
        if len(url) > 500 or len(command) > 2000 or len(cwd) > 1000:
            raise ValueError(f"{engine_id}: one or more settings are too long.")
        if cwd and not Path(cwd).expanduser().is_dir():
            raise ValueError(f"{engine_id}: working directory does not exist: {cwd}")
        normalized[engine_id] = {"url": url, "command": command, "cwd": cwd}
    with _LOCK:
        if any(_PROCESSES.get(key) and _PROCESSES[key].poll() is None for key in normalized):
            raise ValueError("Stop the managed engine before changing its configuration.")
        updated = {}
        for key, item in normalized.items():
            ENGINE_CONFIG[key].update(item)
            ENGINE_CONFIG[key]["cwd"] = item["cwd"] or None
            if key == "framepack-service":
                os.environ["FRAMEPACK_WORKDIR"] = item["cwd"]
            elif key == "comfyui-service":
                os.environ["COMFYUI_WORKDIR"] = item["cwd"]
            if key == "framepack-service" and not ENGINE_CONFIG[key]["command"] and os.name == "nt" and ENGINE_CONFIG[key]["cwd"] and _FRAMEPACK_SCRIPT.is_file():
                ENGINE_CONFIG[key]["command"] = f'cmd.exe /c "{_FRAMEPACK_SCRIPT}"'
            updated[key] = {"name": ENGINE_CONFIG[key]["name"], "url": ENGINE_CONFIG[key]["url"], "command": ENGINE_CONFIG[key]["command"], "cwd": ENGINE_CONFIG[key]["cwd"] or ""}
        _CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        temporary = _CONFIG_FILE.with_suffix(".tmp")
        temporary.write_text(json.dumps({k: {"url": v["url"], "command": v["command"], "cwd": v["cwd"] or ""} for k, v in ENGINE_CONFIG.items()}, indent=2), encoding="utf-8")
        temporary.replace(_CONFIG_FILE)
        return public_engine_config()


def _load_saved_engine_config() -> None:
    if not _CONFIG_FILE.is_file():
        return
    try:
        saved = json.loads(_CONFIG_FILE.read_text(encoding="utf-8"))
        for key, item in saved.items():
            if key in ENGINE_CONFIG and isinstance(item, dict):
                ENGINE_CONFIG[key]["url"] = str(item.get("url", ENGINE_CONFIG[key]["url"])).rstrip("/")
                ENGINE_CONFIG[key]["command"] = str(item.get("command", ENGINE_CONFIG[key]["command"]))
                ENGINE_CONFIG[key]["cwd"] = str(item.get("cwd", "")).strip() or None
    except (OSError, ValueError, TypeError):
        pass


_load_saved_engine_config()


def _reachable(engine_id: str, timeout: float = 1.5) -> bool:
    config = ENGINE_CONFIG[engine_id]
    try:
        with urlopen(config["url"] + config["ready_path"], timeout=timeout) as response:
            return 200 <= response.status < 500
    except Exception:
        return False


def _parse_command(command: str) -> list[str] | str:
    # Use a shell only when explicitly requested by a command containing shell syntax.
    if os.name == "nt":
        return command
    return shlex.split(command)


def _start(engine_id: str, wait_seconds: float = 45.0) -> dict[str, Any]:
    config = ENGINE_CONFIG[engine_id]
    existing = _PROCESSES.get(engine_id)
    if existing and existing.poll() is None:
        return {"started": True, "managed": True, "message": f"{config['name']} is already running under LocalAIStudio."}
    if _reachable(engine_id):
        return {"started": True, "managed": False, "message": f"{config['name']} is already running externally; LocalAIStudio will not terminate it."}
    command = config["command"]
    if not command:
        return {"started": False, "managed": False, "message": f"{config['name']} is offline and no launch command is configured. Set the {engine_id.split('-')[0].upper()}_LAUNCH_COMMAND environment variable."}
    try:
        log_path = _LOG_DIR / f"{engine_id}.log"
        if log_path.exists() and log_path.stat().st_size > 5 * 1024 * 1024:
            backup = log_path.with_suffix(".log.1")
            if backup.exists():
                backup.unlink()
            log_path.replace(backup)
        log_handle = open(log_path, "a", encoding="utf-8", buffering=1)
        _LOG_HANDLES[engine_id] = log_handle
        kwargs: dict[str, Any] = {"cwd": config["cwd"] or None, "stdout": log_handle, "stderr": subprocess.STDOUT}
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
        else:
            kwargs["start_new_session"] = True
        process = subprocess.Popen(_parse_command(command), **kwargs)
        _PROCESSES[engine_id] = process
        deadline = time.monotonic() + wait_seconds
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Launch command exited with code {process.returncode} before {config['name']} became ready.")
            if _reachable(engine_id):
                _LAST_ERROR.pop(engine_id, None)
                return {"started": True, "managed": True, "pid": process.pid, "message": f"{config['name']} started and is ready."}
            time.sleep(0.5)
        raise TimeoutError(f"{config['name']} did not become reachable within {int(wait_seconds)} seconds. Check its launch command and backend logs.")
    except Exception as exc:
        _LAST_ERROR[engine_id] = str(exc)
        _stop(engine_id)
        return {"started": False, "managed": False, "message": str(exc)}


def _stop(engine_id: str) -> dict[str, Any]:
    process = _PROCESSES.get(engine_id)
    config = ENGINE_CONFIG[engine_id]
    if not process:
        return {"stopped": False, "managed": False, "message": f"{config['name']} was not launched by LocalAIStudio; external processes are left untouched."}
    if process.poll() is not None:
        _PROCESSES.pop(engine_id, None)
        return {"stopped": True, "managed": True, "message": f"{config['name']} has already exited."}
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, timeout=12, check=False)
        else:
            import signal
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=3)
        _PROCESSES.pop(engine_id, None)
        handle = _LOG_HANDLES.pop(engine_id, None)
        if handle:
            handle.close()
        return {"stopped": True, "managed": True, "message": f"LocalAIStudio stopped its {config['name']} process."}
    except Exception as exc:
        _LAST_ERROR[engine_id] = str(exc)
        return {"stopped": False, "managed": True, "message": f"Could not stop {config['name']}: {exc}"}


def activate_engine(engine_id: str, workflow_id: str | None = None) -> dict[str, Any]:
    global _ACTIVE_ENGINE, _ACTIVE_WORKFLOW
    if engine_id not in ENGINE_CONFIG:
        raise ValueError(f"Unknown inference engine: {engine_id}")
    with _LOCK:
        previous = _ACTIVE_ENGINE
        previous_workflow = _ACTIVE_WORKFLOW
        # Release the previous workflow even when two tabs share ComfyUI. This
        # forces model/runtime memory to be reclaimed before the next workflow.
        workflow_changed = bool(previous_workflow and workflow_id and previous_workflow != workflow_id)
        if previous and (previous != engine_id or workflow_changed):
            stopped = _stop(previous)
            if stopped.get("managed") and not stopped.get("stopped"):
                return {"active_engine": previous, "previous_engine": previous, "engine_id": engine_id, "started": False, "managed": True, "message": stopped.get("message", "The previous engine could not be stopped; refusing to start another engine to avoid unnecessary RAM/VRAM usage.")}
        result = _start(engine_id)
        if result.get("started"):
            _ACTIVE_ENGINE = engine_id
            _ACTIVE_WORKFLOW = workflow_id or _ACTIVE_WORKFLOW
        else:
            _ACTIVE_ENGINE = None
            _ACTIVE_WORKFLOW = None
        return {"active_engine": _ACTIVE_ENGINE, "active_workflow": _ACTIVE_WORKFLOW, "previous_engine": previous, "previous_workflow": previous_workflow, "engine_id": engine_id, **result}


def release_engine(engine_id: str | None = None) -> dict[str, Any]:
    global _ACTIVE_ENGINE, _ACTIVE_WORKFLOW
    with _LOCK:
        target = engine_id or _ACTIVE_ENGINE
        if target not in ENGINE_CONFIG:
            return {"released": False, "message": "No managed inference engine is active."}
        result = _stop(target)
        if _ACTIVE_ENGINE == target:
            _ACTIVE_ENGINE = None
            _ACTIVE_WORKFLOW = None
        return {"released": bool(result.get("stopped")), **result}



def _system_memory_snapshot() -> dict[str, Any] | None:
    """Return host RAM telemetry with platform fallbacks when psutil is absent."""
    try:
        import psutil
        vm = psutil.virtual_memory()
        return {
            "total_mb": round(vm.total / 1048576),
            "used_mb": round(vm.used / 1048576),
            "available_mb": round(vm.available / 1048576),
            "percent": float(vm.percent),
            "source": "psutil",
        }
    except Exception:
        pass

    if os.name == "nt":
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
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                total = int(status.ullTotalPhys)
                available = int(status.ullAvailPhys)
                used = max(0, total - available)
                return {
                    "total_mb": round(total / 1048576),
                    "used_mb": round(used / 1048576),
                    "available_mb": round(available / 1048576),
                    "percent": round(used / total * 100, 1) if total else 0,
                    "source": "windows_global_memory_status",
                }
        except Exception:
            pass

    try:
        page_size = os.sysconf("SC_PAGE_SIZE")
        total_pages = os.sysconf("SC_PHYS_PAGES")
        available_pages = os.sysconf("SC_AVPHYS_PAGES")
        total = int(page_size * total_pages)
        available = int(page_size * available_pages)
        used = max(0, total - available)
        return {
            "total_mb": round(total / 1048576),
            "used_mb": round(used / 1048576),
            "available_mb": round(available / 1048576),
            "percent": round(used / total * 100, 1) if total else 0,
            "source": "os_sysconf",
        }
    except Exception:
        return None

def engine_manager_status() -> dict[str, Any]:
    with _LOCK:
        engines = []
        for engine_id, config in ENGINE_CONFIG.items():
            process = _PROCESSES.get(engine_id)
            managed_running = bool(process and process.poll() is None)
            reachable = _reachable(engine_id, timeout=0.5)
            process_memory_mb = None
            process_cpu_percent = None
            process_vram_mb = None
            process_pids = set()
            if managed_running:
                try:
                    import psutil
                    measured = psutil.Process(process.pid)
                    descendants = measured.children(recursive=True)
                    process_pids = {process.pid, *(child.pid for child in descendants)}
                    process_memory_mb = round((measured.memory_info().rss + sum(child.memory_info().rss for child in descendants if child.is_running())) / (1024 * 1024), 1)
                    process_cpu_percent = measured.cpu_percent(interval=None)
                except Exception:
                    process_pids = {process.pid}
            if process_pids:
                try:
                    raw_gpu_processes = subprocess.check_output(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], text=True, timeout=3)
                    allocated = 0
                    for line in raw_gpu_processes.splitlines():
                        parts = [part.strip() for part in line.split(",", 1)]
                        if len(parts) == 2 and parts[0].isdigit() and int(parts[0]) in process_pids:
                            digits = "".join(ch for ch in parts[1] if ch.isdigit())
                            if digits:
                                allocated += int(digits)
                    process_vram_mb = allocated
                except Exception:
                    pass
            cwd_path = Path(config["cwd"]).expanduser() if config["cwd"] else None
            is_optional_unconfigured = engine_id == "comfyui-service" and not config["cwd"] and not config["command"] and not reachable
            readiness_checks = [
                {"id": "endpoint", "label": "API endpoint", "ok": reachable, "detail": "Responding" if reachable else "No response from configured local URL"},
                {"id": "working-directory", "label": "Working directory", "ok": bool(cwd_path and cwd_path.is_dir()), "detail": str(cwd_path) if cwd_path and cwd_path.is_dir() else ("Not configured" if not cwd_path else f"Folder not found: {cwd_path}")},
                {"id": "launch-command", "label": "Launch command", "ok": bool(config["command"]), "detail": "Configured" if config["command"] else "No launch command configured"},
            ]
            if engine_id == "framepack-service":
                launcher_ok = _FRAMEPACK_SCRIPT.is_file()
                readiness_checks.append({"id": "managed-launcher", "label": "LocalAIStudio launcher", "ok": launcher_ok, "detail": str(_FRAMEPACK_SCRIPT) if launcher_ok else "Managed FramePack launcher script is missing"})
            failed_checks = [check for check in readiness_checks if not check["ok"]]
            readiness_summary = "ComfyUI is optional and not installed/configured yet." if is_optional_unconfigured else ("Ready to launch or connect." if not failed_checks else f"{len(failed_checks)} setup check(s) need attention.")
            engines.append({
                "id": engine_id,
                "name": config["name"],
                "url": config["url"],
                "readiness": {"summary": readiness_summary, "checks": readiness_checks},
                "reachable": reachable,
                "managed": managed_running,
                "pid": process.pid if managed_running else None,
                "process_memory_mb": process_memory_mb,
                "process_vram_mb": process_vram_mb,
                "process_cpu_percent": process_cpu_percent,
                "launch_configured": bool(config["command"]),
                "working_directory": config["cwd"] or "",
                "error": _LAST_ERROR.get(engine_id),
            })
        system_memory = _system_memory_snapshot()
        return {"active_engine": _ACTIVE_ENGINE, "active_workflow": _ACTIVE_WORKFLOW, "engines": engines, "system_memory": system_memory, "system_memory_available": system_memory is not None, "system_memory_error": None if system_memory else "Host memory telemetry is unavailable through psutil and platform APIs.", "policy": "Only processes launched by LocalAIStudio are stopped automatically."}


def engine_log(engine_id: str, max_lines: int = 120) -> dict[str, Any]:
    if engine_id not in ENGINE_CONFIG:
        raise ValueError(f"Unknown inference engine: {engine_id}")
    path = _LOG_DIR / f"{engine_id}.log"
    if not path.exists():
        return {"engine_id": engine_id, "lines": [], "message": "No LocalAIStudio launch log is available. External process logs are not accessible."}
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[-max(1, min(max_lines, 300)):]
        return {"engine_id": engine_id, "lines": lines}
    except OSError as exc:
        return {"engine_id": engine_id, "lines": [], "message": str(exc)}


def shutdown_managed_engines() -> None:
    global _ACTIVE_ENGINE, _ACTIVE_WORKFLOW
    with _LOCK:
        for engine_id in list(_PROCESSES):
            _stop(engine_id)
        _ACTIVE_ENGINE = None
        _ACTIVE_WORKFLOW = None
