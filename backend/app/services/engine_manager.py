from __future__ import annotations

import os
import shlex
import subprocess
import threading
import time
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen


ENGINE_CONFIG = {
    "framepack-service": {
        "name": "FramePack",
        "url": os.getenv("FRAMEPACK_URL", "http://127.0.0.1:7860").rstrip("/"),
        "command": os.getenv("FRAMEPACK_LAUNCH_COMMAND", "").strip(),
        "cwd": os.getenv("FRAMEPACK_WORKDIR", "").strip() or None,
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
        kwargs: dict[str, Any] = {"cwd": config["cwd"] or None, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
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


def engine_manager_status() -> dict[str, Any]:
    with _LOCK:
        engines = []
        for engine_id, config in ENGINE_CONFIG.items():
            process = _PROCESSES.get(engine_id)
            managed_running = bool(process and process.poll() is None)
            reachable = _reachable(engine_id, timeout=0.5)
            engines.append({
                "id": engine_id,
                "name": config["name"],
                "url": config["url"],
                "reachable": reachable,
                "managed": managed_running,
                "pid": process.pid if managed_running else None,
                "launch_configured": bool(config["command"]),
                "error": _LAST_ERROR.get(engine_id),
            })
        return {"active_engine": _ACTIVE_ENGINE, "active_workflow": _ACTIVE_WORKFLOW, "engines": engines, "policy": "Only processes launched by LocalAIStudio are stopped automatically."}


def shutdown_managed_engines() -> None:
    global _ACTIVE_ENGINE, _ACTIVE_WORKFLOW
    with _LOCK:
        for engine_id in list(_PROCESSES):
            _stop(engine_id)
        _ACTIVE_ENGINE = None
        _ACTIVE_WORKFLOW = None
