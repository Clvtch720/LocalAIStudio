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
