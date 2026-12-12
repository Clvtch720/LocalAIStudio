from typing import Optional
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from app.services.model_manager import CATALOG, manager
from app.services.compatibility import compatibility_report

router = APIRouter(prefix="/api/v1/models", tags=["models"])

class DownloadRequest(BaseModel):
    repo_id: str = Field(min_length=3, max_length=200)
    accept_license: bool = False

class ActivateRequest(BaseModel):
    model_id: str = Field(min_length=1, max_length=200)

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
