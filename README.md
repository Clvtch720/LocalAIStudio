# LocalAIStudio

Beginner-friendly local AI video generation desktop app scaffold.

## Current status
- React/Vite desktop UI scaffold with four workflows.
- FastAPI local backend with health and capability endpoints.
- Tauri 2 desktop wrapper.
- AI inference is intentionally a stub: no model is downloaded or run yet.

## Requirements (Windows 10)
- Windows 10 version 1809 or newer recommended, with Microsoft Edge WebView2 Runtime.
- Node.js 20+ and npm.
- Rust stable with the MSVC toolchain (Visual Studio Build Tools C++ workload).
- Python 3.11 (64-bit).
- Current NVIDIA driver for the RTX 5060.

## Start the UI in browser mode
Terminal 1:
```powershell
cd desktop
npm install
npm run dev
```

## Start the local API
Terminal 2:
```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload
```

Open http://127.0.0.1:5173. The UI checks the local API at http://127.0.0.1:8765.

## Run as a Tauri desktop app
After installing the Windows prerequisites:
```powershell
cd desktop
npm run tauri dev
```

## Next engineering steps
1. Add safe file upload handling and project persistence.
2. Add model catalog/install manager with license and disk-space checks.
3. Add GPU/VRAM detection and compatible CUDA/PyTorch setup checks.
4. Implement one image-to-video adapter (start with a low-VRAM workflow) and real job progress.
5. Add cancellation, output preview, metadata, and generation history.

Do not assume all video models support negative prompts, end frames, or video references. Each model adapter must declare its capabilities.

## Model Manager (Milestone 4)

The Model Manager stores model repositories outside the application at `D:\AI_Models` by default. Override this location by setting `LOCALAI_MODELS_DIR` before starting the backend.

### Backend setup (Windows PowerShell)

```powershell
cd LocalAIStudio\backend
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
```

Keep this backend terminal open. The desktop frontend's Model Manager connects to this unified API on port 8765. The unified app also exposes `/gpu` and `/gpu/test`.

### Model Manager API

- `GET /api/v1/models/catalog` — initial candidate catalog
- `GET /api/v1/models/installed` — scans the model storage directory
- `GET /api/v1/models/downloads` — download job statuses
- `GET /api/v1/models/storage` — storage path and disk space
- `POST /api/v1/models/downloads` — queue a Hugging Face repository download
- `POST /api/v1/models/activate` — select an installed model
- `DELETE /api/v1/models/installed/{model_id}` — delete an installed model

The download request body is `{"repo_id":"owner/repository","accept_license":true}`. An optional Hugging Face access token can be sent as a Bearer authorization header. Tokens are used for the request and are not saved by the application.

### Safety and current limitations

- The catalog entries are explicitly marked as candidates; none is advertised as tested or ready for RTX 5060 8GB generation yet.
- Downloads are restricted to common safe model/configuration file extensions, including `.safetensors`; Python files and common pickle/checkpoint formats are excluded by the initial filter. This is a conservative first pass, not a guarantee that downloaded content is trustworthy.
- Review repository ownership, license, and access terms before downloading. Gated repositories may require an approved account/token.
- Download status currently reports queued/downloading/completed/failed states, not byte-level progress.
- Selecting a model only records the preferred model. It does not load weights into VRAM or enable generation; model-specific inference adapters are a later milestone.
- The initial catalog's VRAM labels are planning guidance, not verified memory requirements.

### Frontend

```powershell
cd LocalAIStudio\desktop
npm install
npm run dev
```

Open the Model manager item in the left sidebar. The frontend expects the backend at `http://127.0.0.1:8765`.

## Model compatibility estimates (v0.3)

The Model Manager exposes `GET /api/v1/models/compatibility`. It compares live NVIDIA telemetry and detected system RAM against explicitly labeled planning estimates. These estimates are not verified model requirements, performance guarantees, or permission to download/run a candidate. Model-specific inference adapters remain unimplemented. Install updated backend dependencies with `python -m pip install -r requirements.txt`.

## v0.3.1 compatibility RAM detection fix

The compatibility endpoint now returns both `system_ram_gb` (the field used by the current React UI) and a detailed `system_memory` object. RAM detection first uses `psutil`, then falls back to the Windows `GlobalMemoryStatusEx` API if `psutil` is unavailable. Install backend dependencies with:

```powershell
python -m pip install -r requirements.txt
```

Restart the backend after updating. Check `GET /api/v1/models/compatibility` and look for `system_ram_gb` and `system_memory.total_ram_gb`.
