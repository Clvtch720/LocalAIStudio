# LocalAIStudio v0.8.0 — Reference Library Studio

## v0.8.0 changes
- Replaced the basic reference thumbnail picker with a dedicated Reference Library panel.
- Added drag-and-drop image upload, named references, role assignment (character, object/prop, environment, visual style, motion/pose), and notes.
- Added per-reference removal, clear-all, file-size display, and reference-count display.
- Reference metadata is included with generation queue settings and saved project/preset settings.
- Role labels organize references for users; they do not automatically alter ComfyUI conditioning. The selected API workflow must map compatible reference inputs.
- The UI remains ComfyUI-dependent for reference generation; FramePack still uses only its starting image.

## Important limitation
This release improves reference organization and upload UX. It does not create or validate a Wan/VACE/IPAdapter graph, nor does it guarantee that every role can be consumed by every ComfyUI workflow. Actual reference conditioning depends on the node mappings in the configured API workflow.

# LocalAIStudio v0.8.0 — Multi-Reference Studio

## What's new
- ComfyUI Image-to-Video can now accept multiple additional reference images, mapped to explicit Load Image nodes in the configured API workflow.
- Added `COMFYUI_IMAGE_REFERENCE_NODE_IDS` and `COMFYUI_IMAGE_REFERENCE_INPUTS` environment settings. The original starting image remains mapped through `COMFYUI_IMAGE_NODE_ID` / `COMFYUI_IMAGE_INPUT`; additional references occupy the configured slots in upload order.
- Capability reporting exposes the number of mapped Image-to-Video and Video-to-Video reference slots. Requests that exceed configured slots are rejected before entering the queue.
- Image-to-Video references are persisted with queued jobs and forwarded to ComfyUI at execution time. FramePack remains single-start-image only.

## Important limitations
- This is a configurable multi-image input bridge, not an automatic VACE installer or a guaranteed multi-reference identity-conditioning graph. Each extra node must exist in the user's ComfyUI API-format workflow and be connected to model-supported conditioning logic.
- The UI maps references in order; semantic roles such as character, object, environment, and style are determined by the ComfyUI graph, not inferred by LocalAIStudio.
- ComfyUI and model weights are not bundled. This build has not been run against the user's RTX 5060; successful inference depends on the installed workflow, custom nodes, models, and VRAM use.

# LocalAIStudio

**Current project version: v0.7.0 — configurable multi-reference ComfyUI Image-to-Video support.**

Beginner-friendly local AI video generation desktop app scaffold.

## Current status (v0.7.0)
- React/Vite desktop UI and Tauri 2 wrapper with four planned beginner-friendly workflows.
- FastAPI local backend with a live per-mode capability registry.
- ComfyUI is the designated primary local runtime; FramePack remains an optional legacy image-to-video connector. ComfyUI workflows still require local API-format graph configuration.
- Text-to-Video, Video-to-Video, and Video Upscaling are visible as roadmap workflows but are not yet connected to inference. The UI and API prevent unsupported jobs from being submitted.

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



## v0.6.6 — local engine setup

The backend now automatically loads a project-root `.env` file before reading FramePack and engine settings. Copy `.env.example` to `.env` in the LocalAIStudio root. The example includes your confirmed FramePack folder (`D:\AI_Models\FramePack`) and the default local URL. Restart the backend after changing `.env`. Existing Windows environment variables take priority over `.env` values.

When running on Windows with `FRAMEPACK_WORKDIR` set, Engine Manager can launch FramePack through `backend\scripts\run_framepack_managed.bat`. This dedicated launcher calls FramePack's `environment.bat`, uses its bundled Python, and starts Gradio without opening a browser or waiting at a `pause` prompt. Your original FramePack `run.bat` is not modified. LocalAIStudio only terminates a process tree it launched itself; manually started FramePack instances are detected but left untouched.

ComfyUI remains optional and unconfigured. Leave its values blank until ComfyUI is installed.

### Configure

1. Copy `.env.example` to `.env` in the LocalAIStudio project root.
2. Confirm `FRAMEPACK_WORKDIR=D:\AI_Models\FramePack` (the Windows path may also be written with single backslashes).
3. Restart the backend.
4. Open Engine Manager and use Start on FramePack.

## FramePack connector (v0.4 integration)

The backend now includes a Gradio client adapter for the FramePack API contract exposed by your running FramePack instance. It targets `http://127.0.0.1:7860` by default and calls the named `/process` endpoint using the parameter order from `/gradio_api/info`. The connector currently implements **image-to-video only**. Text-to-video, video-to-video, and upscaling remain unavailable because they are not exposed by the supplied API schema.

### Start FramePack and LocalAIStudio

1. Start your existing FramePack installation and leave its Gradio server running on port 7860.
2. In PowerShell, optionally set the endpoint if your FramePack port differs: `$env:FRAMEPACK_URL = "http://127.0.0.1:7860"`.
3. Install the updated backend dependencies: `python -m pip install -r requirements.txt`. This adds `gradio_client` and `python-multipart`; it does not download model weights.
4. Start LocalAIStudio's backend and desktop frontend using the commands above.
5. Check `http://127.0.0.1:8765/api/v1/framepack/status`. The `available` field should be `true` when FramePack is running and `/process` is advertised.

### Generation and output

- Choose **Image to Video**, upload a PNG/JPG/WEBP image, enter prompts, choose a duration, and press Generate.
- The backend uploads the image through the Gradio client and maps the prompt, negative prompt, seed, duration, latent window, steps, CFG, distilled CFG, CFG rescale, GPU memory preservation, TeaCache, and MP4 CRF parameters to `/process`. Defaults match the API schema you supplied.
- Completed MP4s are copied into `LocalAIStudio/outputs` by default and served through the LocalAIStudio API. Override the destination with `LOCALAI_OUTPUT_DIR`.
- The current request remains active until FramePack finishes. The UI shows a busy state, but this first connector pass does not yet expose frame-level progress or a cancel button. `/end_process` is known from the API schema but is not yet wired to the UI.
- FramePack must be reachable from the same Windows machine. The FramePack process and its existing model directory are not modified by this connector.

### Important

The API schema confirms the endpoint and parameter contract, but an actual generation still needs to be tested against your installed FramePack build and its local model/runtime setup. No model weights are included in this ZIP.


## v0.4.3 Gradio output handoff fix

The FramePack connector now handles nested Gradio Video/File return values, including local paths, FileData-like objects, and same-server Gradio file URLs. It stages the MP4 in the LocalAIStudio output directory, verifies that it is non-empty, then atomically moves it into place. The API response is returned only after the output has been saved successfully.


## v0.4.4 custom duration control

- The Image-to-Video duration field accepts any whole number from 1 through 120 seconds.
- The selected value is validated in the frontend before submission.
- The backend generation endpoint and settings-validation model both accept the same 1–120 second range.
- FramePack receives the requested duration value through its existing `duration_seconds` parameter. Actual maximum duration, memory use, and generation time remain dependent on the installed FramePack build and available hardware.


## v0.4.5 reference image picker and compact creations

- Image-to-Video now supports selecting up to eight additional reference images and displays removable thumbnails.
- Important current connector limitation: the supplied FramePack `/process` API contract accepts one starting image. Additional reference images are therefore selected and previewed in the UI but are not sent to FramePack yet; they do not influence the generated video until a FramePack endpoint/model adapter that supports multiple reference images is connected.
- The generated video is displayed in a compact creation card with a fixed 240px width (responsive on narrow screens).


## v0.4.6 – Start-image previews and persistent generation history

- The selected starting image is previewed in the upload area.
- Completed generations save a copy of the starting image alongside the MP4.
- The backend records generation metadata in `outputs/history.json`.
- On app startup, LocalAIStudio loads saved history and restores video cards in **Your creations**.
- Each history card includes the starting-image thumbnail, video preview, download link, timestamp, and full saved MP4 path.
- History is local to this installation and remains available after refreshing/restarting the frontend, provided the `outputs` folder is kept.
- Older videos created before this history feature are not automatically backfilled because their original starting-image metadata may not exist.


## v0.4.7 — History, Projects & Settings
- Dedicated Generation History page with refresh, preview, saved path, download and safe deletion of a generation plus its saved starting image.
- Locally persisted Projects records (create/list/delete) in `outputs/projects.json`. Projects are organizational records and do not yet attach generations to projects.
- Settings & Hardware page with live NVIDIA telemetry polling (GPU utilization, VRAM, temperature, CUDA visibility).
- Existing generation workflow and Model Manager retained. Text-to-Video, Video-to-Video and Upscaling remain placeholders pending model pipeline integration. Resolution/aspect-ratio controls are not yet wired to FramePack.


## v0.4.8 — Project save and resume workflow
- Generate now includes a project selector and **Save to project** action.
- Saves the current workflow, prompts, duration, aspect ratio, and resolution into the selected local project.
- Selecting **Open project** on a project card returns to Generate and restores the saved settings.
- Source image files are not embedded in project settings; select the source image again when resuming unless it is already available in the current session.
- Existing project records remain compatible; projects without saved settings continue to open with the current Generate defaults.


## v0.4.9 — Complete project workspaces
- Projects now keep a list of linked generation IDs, while generated MP4s and their original starting images remain in the local outputs library. This avoids duplicating large media files and keeps existing generation history intact.
- Saving to a project stores the current Generate settings and links the latest generated video/source-image pair when one is available.
- Opening a project loads its saved settings and displays its linked generations in the Generate workspace, including source-image thumbnails, video playback, prompt, timestamp, and MP4 download.
- Added a project-detail API that resolves the project's linked generation records from local history. Existing v0.4.7/v0.4.8 projects remain compatible; projects without linked media simply show an empty workspace.
- Deleting a project does not delete its videos or source images. Deleting a generation from History removes the underlying media; stale project links are ignored when the project is opened.
- Current FramePack pipeline persists the single starting image and generated MP4. Additional reference images remain preview-only and are not yet passed to FramePack or stored as project assets.


## v0.5.0 — Project asset management

- Add multiple image and video assets to a project workspace.
- Organize assets with editable folder labels.
- Rename, move, preview, and remove individual project assets.
- Store project assets locally under the configured output directory in `project-assets/`.
- Enforce supported media extensions and a 100 MB per-file upload limit.
- Deleting a project removes its project-asset files; deleting an individual asset does not affect other project media or generation history.


## v0.5.1 — Restore complete generation setup when opening a project

- Saving to a project now stores the selected starting image and up to eight additional reference images as project assets, then records their asset IDs in the project's generation settings.
- Opening a project restores the starting image and saved reference images into the Generate tab as actual file objects, so the normal upload/generation flow can use the starting image without asking the user to select it again.
- Restores workflow mode, positive and negative prompts, duration, aspect ratio, resolution, seed, steps, CFG, distilled guidance scale, TeaCache, and MP4 CRF.
- Exposes the supported FramePack advanced controls and sends their values to the existing generation API.
- Existing projects remain compatible. If a project has no saved start-image asset ID, the app attempts to restore the source image from its most recent linked generation.
- Important connector limitation: the current FramePack `/process` contract accepts one starting image. Additional reference images are persisted and restored in the UI, but are not yet consumed by the current FramePack connector. Aspect ratio and resolution remain saved project preferences; the current FramePack connector does not apply them to inference.


## v0.5.3 — Generation presets and project version history

- Save multiple named snapshots of a project's current generation configuration.
- Each preset stores prompts, mode, duration, aspect ratio, resolution, advanced FramePack controls, and linked source/reference asset IDs.
- View snapshots in reverse chronological order with timestamps and a short settings summary.
- Restore a preset to the active project settings, or delete an obsolete preset.
- Presets are stored in the existing local `projects.json` project data, so no additional database or service is required.

Restoring a preset restores the generation settings. The saved asset IDs remain part of the preset; if you need the source/reference files loaded into the Generate upload controls, reopen the project after restoring. This version still does not add multi-reference conditioning to FramePack inference.


## v0.5.3 — Generation Queue & Job Management

- Submit image-to-video generations to a persistent local queue and continue working while inference runs.
- Queue jobs are processed one at a time to avoid concurrent FramePack inference competing for GPU memory.
- Track queued, running, completed, failed, and cancelled jobs with timestamps and error messages.
- Cancel jobs that have not started, and retry failed jobs when their original source image is still available.
- Queue records and their source images are stored under the configured local output directory.

Limitations: cancellation is available only before a job starts; an active FramePack inference cannot be interrupted safely by this queue adapter. Queue processing is local to the running backend process; after an unexpected backend shutdown, jobs left in `running` state are not automatically resumed.


## v0.5.4 — Queue workflow improvements

- Pause or resume pending queue processing. A generation already running is allowed to finish; pausing does not attempt to interrupt FramePack inference.
- Inspect each job's saved prompt and full generation settings from the queue.
- Show honest workflow stages and stage-based progress for preparation and output saving. During FramePack inference, progress remains indeterminate because the current connector does not provide progress callbacks. No ETA is fabricated.
- Preserve structured failure diagnostics, including exception type and actionable troubleshooting guidance.
- Automatically remove source-image uploads for completed, failed, or cancelled jobs after 30 days. Job history metadata is retained; an old failed job whose source was cleaned cannot be retried.

Queue controls are available at `POST /api/v1/generations/queue/pause` and `POST /api/v1/generations/queue/resume`. The queue status response now includes the paused state and source-retention period.


## v0.5.5 — Generation history & output management

- Search saved generations by filename, prompt text, or saved output path.
- Sort history by newest, oldest, longest duration, or shortest duration.
- Select visible items or individual videos, then bulk-delete selected MP4s and their saved starting images.
- Keep individual deletion available, with a confirmation before media is permanently removed.
- Improve history cards with prompt previews, duration, timestamps, and selectable states.
- Add `POST /api/v1/generations/history/bulk-delete` with validation for up to 100 generation IDs per request.

All history and output management remains local to the configured LocalAIStudio output directory. Bulk deletion is permanent; it does not delete project records, and stale project links continue to be ignored by the existing project history resolver.


## v0.5.6 — Media library enhancements

- Add logical output folders to generated videos. New generations start in `General`; selected history items can be assigned to a named folder without moving or renaming their underlying media files.
- Filter generation history by folder while retaining search and sort controls.
- Show generated MP4 file size and extension, plus aggregate storage used by visible library records.
- Keep the original starting-image thumbnail and native video preview on each history card.
- Add `POST /api/v1/generations/history/bulk-folder` to assign a folder label to up to 100 generation records. Folder labels are metadata only; the physical output directory remains unchanged.

The library reports the size of generated MP4 files. It does not recursively scan arbitrary files in the output directory, and this release does not create physical subdirectories or generate separate poster images.


## v0.5.7 — Generation workflow profiles

- Save reusable, named generation profiles from the current Generate setup, including prompts, mode, duration, aspect ratio, resolution, seed, steps, CFG, guidance scale, TeaCache, MP4 CRF, and project asset references.
- Apply a profile to restore its saved configuration in the Generate workspace. A starting image must be selected again if its referenced project asset is unavailable; profiles do not duplicate or embed media files.
- Export individual profiles as portable JSON and import profile JSON files. Duplicate names are skipped during import.
- Manage local profiles with list, create, update, delete, and import API endpoints under `/api/v1/generation-profiles`.
- Profiles are global to this local installation, independent of project-specific presets, and stored in `outputs/generation-profiles.json`.

Profile application restores settings and saved asset identifiers only; it does not automatically load project media or change the active project. Resolution and aspect ratio remain saved configuration metadata and are not currently applied by the FramePack inference connector.


## v0.5.8 — Model & workflow integration

- Add a runtime status endpoint that distinguishes the active FramePack inference adapter from models downloaded into the local model library.
- Show the active generation engine, selected library model, and hardware compatibility estimate directly in the Generate workspace.
- Add a generation preflight endpoint that validates engine/mode compatibility before a job is queued. Hardware telemetry produces advisory warnings only; planning estimates do not block a generation.
- Store the selected engine identifier in queued job settings and in reusable workflow profile settings.
- Reject queue submissions that request an engine without an integrated adapter instead of silently routing them to FramePack.
- Preserve the existing Hugging Face model library and installed-model selection. Selecting a library model is still a library preference only: downloaded weights are not loaded into VRAM or used by the current FramePack connector.

Current inference support remains Image-to-Video through the configured FramePack `/process` service. Text-to-Video, Video-to-Video, and Upscaling still require separate tested inference adapters. Compatibility values are planning estimates, not benchmark results or guaranteed requirements.


## v0.5.9 — ComfyUI inference adapter

LocalAIStudio now includes a second real inference connector: ComfyUI's HTTP API. This is a workflow adapter, not a bundled model. Install and run ComfyUI separately, install the model/custom nodes your workflow needs, and export the graph using **Save (API Format)**.

Configure the LocalAIStudio backend environment before starting it:

```env
COMFYUI_URL=http://127.0.0.1:8188
COMFYUI_WORKFLOW_FILE=C:/AI/ComfyUI/workflows/localai_api.json
COMFYUI_PROMPT_NODE_ID=6
COMFYUI_PROMPT_INPUT=text
COMFYUI_IMAGE_NODE_ID=10
COMFYUI_IMAGE_INPUT=image
# Optional: map additional workflow inputs by node ID and input key
COMFYUI_NEGATIVE_NODE_ID=7
COMFYUI_NEGATIVE_INPUT=text
COMFYUI_SEED_NODE_ID=3
COMFYUI_SEED_INPUT=seed
COMFYUI_DURATION_NODE_ID=12
COMFYUI_DURATION_INPUT=length
COMFYUI_STEPS_NODE_ID=3
COMFYUI_STEPS_INPUT=steps
COMFYUI_CFG_NODE_ID=3
COMFYUI_CFG_INPUT=cfg
COMFYUI_TIMEOUT_SECONDS=3600
COMFYUI_POLL_SECONDS=2
```

Node IDs and input names must match the API-format workflow exactly. Prompt and image mappings are required. Negative prompt, seed, duration, steps, and CFG mappings are optional. The workflow must produce a video file through a supported video output node (for example, VideoHelperSuite's VHS Video Combine). LocalAIStudio uploads the starting image, submits the graph, waits for completion, and copies the returned video into its normal output/history library.

In Generate → Advanced, choose **ComfyUI workflow** after the backend reports it as reachable and configured. If the option remains disabled, inspect `GET /api/v1/comfyui/status` for the connection or workflow mapping error. The engine validation and queue APIs also check configuration before accepting a job.

**Important limitations:** ComfyUI itself, model weights, custom nodes, and workflow JSON are not bundled. Compatibility and VRAM use depend on the graph and selected model; no 8 GB guarantee is made. Only Image-to-Video is integrated in LocalAIStudio's current UI. Parameters not mapped to a workflow node remain controlled by the graph. FramePack remains the default engine.


## v0.6.0 — Multi-workflow studio foundation

This release aligns the Generate workspace with the product direction: a beginner-friendly local video studio with the straightforward interaction style of hosted tools such as Kling AI, while keeping advanced engine configuration optional. The four first-class workflows are Image to Video, Text to Video, Video to Video, and Video Upscaling.

- Add a live capability registry at `GET /api/v1/capabilities`, reporting actual mode availability and which installed engines can run each mode.
- Capability status is derived from the FramePack connection and the configured ComfyUI workflow; a downloaded library model is not incorrectly treated as an active inference engine.
- Show `Ready` or `Coming soon` on each workflow card and explain unavailable workflow requirements in the Generate workspace.
- Keep the positive and negative prompt controls visible as the shared creative controls; show the planned input expectations for workflows that are not connected yet.
- Only show the active Image-to-Video starting-image uploader for the currently supported mode, avoiding the misleading appearance that video input or text-only generation is already functional.
- Include the selected workflow mode in queue submissions and reject unsupported modes at the API boundary, even if a client bypasses the UI.
- Preserve existing projects, profiles, queue, history, Model Manager, FramePack, and ComfyUI integration.

### Actual support in v0.6.0

| Workflow | Status | Current engine support |
|---|---|---|
| Image to Video | Integrated | FramePack; ComfyUI when an API workflow is configured |
| Text to Video | Coming soon | No native text-to-video pipeline connected |
| Video to Video | Coming soon | No source-video transformation pipeline connected |
| Video Upscaling | Coming soon | No upscaling pipeline connected |

This is a workflow-foundation release, not a claim that all four inference pipelines are complete. Reference images remain visible in the Image-to-Video UI, but the existing FramePack `/process` contract consumes only its starting image; additional references are not yet passed into inference. Resolution and aspect-ratio settings are also still preferences until a selected model/workflow explicitly maps them.


## v0.6.1 — Text-to-Video workflow (ComfyUI)

LocalAIStudio now supports a real prompt-only Text-to-Video queue path through a dedicated ComfyUI API-format workflow. This is separate from the existing Image-to-Video graph: no placeholder image is uploaded, and the backend rejects the request unless the text workflow is configured and its prompt mapping is valid. The generated video is saved into the normal local output/history library without a fake starting-image thumbnail.

### Configure the Text-to-Video workflow

1. Install and run ComfyUI, including the text-to-video model and any required custom nodes.
2. Build or import a ComfyUI graph that starts from text prompts (no `Load Image` input) and ends with a supported video output node.
3. Export it using **Save (API Format)**.
4. Set the following backend environment variables, using node IDs and input keys from your exported graph:

```env
COMFYUI_URL=http://127.0.0.1:8188
COMFYUI_TEXT_WORKFLOW_FILE=C:/AI/ComfyUI/workflows/text_to_video_api.json
COMFYUI_TEXT_PROMPT_NODE_ID=6
COMFYUI_TEXT_PROMPT_INPUT=text
COMFYUI_TEXT_NEGATIVE_NODE_ID=7
COMFYUI_TEXT_NEGATIVE_INPUT=text
COMFYUI_TEXT_SEED_NODE_ID=3
COMFYUI_TEXT_SEED_INPUT=seed
COMFYUI_TEXT_DURATION_NODE_ID=12
COMFYUI_TEXT_DURATION_INPUT=length
COMFYUI_TEXT_STEPS_NODE_ID=3
COMFYUI_TEXT_STEPS_INPUT=steps
COMFYUI_TEXT_CFG_NODE_ID=3
COMFYUI_TEXT_CFG_INPUT=cfg
COMFYUI_TEXT_ASPECT_NODE_ID=12
COMFYUI_TEXT_ASPECT_INPUT=aspect_ratio
COMFYUI_TEXT_RESOLUTION_NODE_ID=12
COMFYUI_TEXT_RESOLUTION_INPUT=resolution
```

Only the workflow file and positive-prompt node mapping are required. Negative prompt, seed, duration, steps, CFG, aspect ratio, and resolution mappings are optional; omit a mapping if the workflow does not expose that input. The example node IDs and input names above are placeholders and must be replaced with values from your graph. A setting is passed only when its mapping is configured. If aspect ratio or resolution is not mapped, the ComfyUI graph controls that output property.

The backend checks the text workflow independently from the Image-to-Video workflow at `GET /api/v1/comfyui/status` and `GET /api/v1/capabilities`. In Generate, select **Text to Video**, enter positive and negative prompts, choose output settings, and submit. The existing queue serializes the run with other local jobs.

### Scope and limitations

- Text-to-Video is supported only through a separately configured ComfyUI graph. No model weights or custom nodes are bundled.
- The exact model, duration limits, supported aspect ratios, resolution choices, and VRAM requirements depend on the graph and installed model. UI values are passed only through explicit node mappings; they are not proof that the model supports every value.
- Actual GPU inference must be tested on the target machine after installing the chosen model and custom nodes.
- Video-to-Video and Video Upscaling remain unavailable until dedicated input/output adapters are implemented.
- Image-to-Video remains available through FramePack and the existing ComfyUI image workflow.


## v0.6.2 — Video-to-Video workflow (ComfyUI)

LocalAIStudio adds a Video-to-Video workflow backed by a dedicated ComfyUI API-format graph. In Generate, select a source MP4, MOV, or WEBM clip, optionally add up to four reference images, enter positive and negative prompts, and submit the job to the existing sequential queue. The source clip is previewed before submission. Successful outputs are saved to normal generation history, and a copy of the source clip is retained beside the generated result for provenance.

This is a configurable adapter, not a bundled video model. The graph must include a video loader/input node, prompt conditioning, the desired video transformation model/nodes, and a supported video output node. Motion preservation, transformation strength, temporal consistency, and model-specific parameters are controlled by that graph.

### ComfyUI Video-to-Video configuration

Export the graph using **Save (API Format)** and configure these backend environment variables (example values only):

```env
COMFYUI_VIDEO_WORKFLOW_FILE=C:/AI/ComfyUI/workflows/video_to_video_api.json
COMFYUI_VIDEO_SOURCE_NODE_ID=20
COMFYUI_VIDEO_SOURCE_INPUT=video
COMFYUI_VIDEO_PROMPT_NODE_ID=6
COMFYUI_VIDEO_PROMPT_INPUT=text
COMFYUI_VIDEO_NEGATIVE_NODE_ID=7
COMFYUI_VIDEO_NEGATIVE_INPUT=text
COMFYUI_VIDEO_SEED_NODE_ID=3
COMFYUI_VIDEO_SEED_INPUT=seed
COMFYUI_VIDEO_DURATION_NODE_ID=20
COMFYUI_VIDEO_DURATION_INPUT=duration
COMFYUI_VIDEO_STEPS_NODE_ID=3
COMFYUI_VIDEO_STEPS_INPUT=steps
COMFYUI_VIDEO_CFG_NODE_ID=3
COMFYUI_VIDEO_CFG_INPUT=cfg
COMFYUI_VIDEO_ASPECT_NODE_ID=20
COMFYUI_VIDEO_ASPECT_INPUT=aspect_ratio
COMFYUI_VIDEO_RESOLUTION_NODE_ID=20
COMFYUI_VIDEO_RESOLUTION_INPUT=resolution
COMFYUI_VIDEO_REFERENCE_NODE_IDS=31,32
COMFYUI_VIDEO_REFERENCE_INPUTS=image
```

Only the workflow file, source-video node, and positive-prompt node are required. Negative prompt and parameter mappings are optional. `COMFYUI_VIDEO_REFERENCE_NODE_IDS` is a comma-separated list of image-loader node IDs. `COMFYUI_VIDEO_REFERENCE_INPUTS` may be one input name shared by all nodes, or a comma-separated list with one input name per node. The graph must expose a matching input on each configured node. The user may supply no more reference images than the number of mapped slots.

The adapter uploads the source clip and reference images to ComfyUI's `/upload/image` endpoint, then substitutes the returned filenames into the mapped graph inputs. Confirm that the selected ComfyUI installation and video-loader/custom nodes accept video files through this endpoint. Some third-party workflows may require a different loader/upload convention and will need a matching adapter adjustment. The backend accepts source clips up to 500 MB and reference images up to 20 MB each.

### v0.6.2 limitations

- Actual ComfyUI inference depends on your own graph, model weights, custom nodes, and GPU. No universal Video-to-Video model is bundled.
- Reference images are passed only to explicitly configured graph nodes; they are not automatically injected into arbitrary workflows.
- The current graph interface maps up to four reference-image slots. It does not accept reference videos yet.
- Upscaling remains Coming Soon and is still guarded by backend capability validation.
- A configured workflow's availability means its JSON and node mappings validate; it does not guarantee that all custom nodes/models are installed or that the graph will fit available VRAM.


### Current workflow availability after v0.6.2

| Workflow | Status | Requirements |
|---|---|---|
| Image to Video | Integrated | FramePack or configured ComfyUI image workflow |
| Text to Video | Integrated | Configured ComfyUI text workflow |
| Video to Video | Integrated | Configured ComfyUI video workflow with a compatible video upload/loader node |
| Video Upscaling | Coming Soon | Dedicated upscaling model/graph and output validation |

“Integrated” means LocalAIStudio can validate the configured graph, submit it through the queue, and collect its MP4 result. It does not mean a model or custom node is bundled, nor does it guarantee that an arbitrary graph will run on the local GPU.

When saving a Video-to-Video setup to a project, the source clip is copied into Project Assets when it is 100 MB or smaller, and its asset ID is stored with the project settings and project presets. Larger source clips can still be submitted directly (up to the 500 MB queue upload limit), but must be selected again after reopening the project. The queue keeps temporary source clips and reference images until the existing 30-day cleanup policy applies.

## v0.6.3 — automatic inference-engine lifecycle management

LocalAIStudio can now launch and stop its inference backends when the user changes workflow modes. It waits for the active generation to finish before changing engines, so a running inference is never terminated just because the user clicked another workflow tab. Moving between Text-to-Video and Video-to-Video keeps the same ComfyUI server alive; switching between FramePack and ComfyUI releases the previous LocalAIStudio-managed process. Leaving the Generate workspace releases the active managed engine, and backend shutdown stops any remaining managed engines.

### Configure automatic launch (Windows PowerShell)

Set these variables before starting the LocalAIStudio backend. Use the actual paths on your machine:

```powershell
$env:FRAMEPACK_LAUNCH_COMMAND = '"C:\AI\FramePack\.venv\Scripts\python.exe" "C:\AI\FramePack\demo_gradio.py" --server-name 127.0.0.1 --server-port 7860'
$env:FRAMEPACK_WORKDIR = 'C:\AI\FramePack'
$env:FRAMEPACK_URL = 'http://127.0.0.1:7860'

$env:COMFYUI_LAUNCH_COMMAND = '"C:\AI\ComfyUI\.venv\Scripts\python.exe" "C:\AI\ComfyUI\main.py" --listen 127.0.0.1 --port 8188'
$env:COMFYUI_WORKDIR = 'C:\AI\ComfyUI'
$env:COMFYUI_URL = 'http://127.0.0.1:8188'
```

The launch command is optional for each engine. If the service is already running manually, LocalAIStudio will connect to it but will not terminate it later. For automatic memory cleanup, configure the launch command so LocalAIStudio owns the process. The app intentionally never kills an arbitrary process by port or process name.

### Lifecycle API

- `GET /api/v1/engines/manager` — current engine, reachability, process ownership, and launch configuration.
- `POST /api/v1/engines/activate/framepack-service` — start/connect FramePack, releasing a different previously managed engine after the active queue job finishes.
- `POST /api/v1/engines/activate/comfyui-service` — start/connect ComfyUI with the same safe handoff behavior.
- `POST /api/v1/engines/release` — release the active engine if LocalAIStudio owns its process.

Only FramePack and ComfyUI are managed as separate processes. Because Text-to-Video and Video-to-Video share ComfyUI, changing between those two tabs stops and relaunches the same ComfyUI process to unload the previous workflow runtime. Actual VRAM release depends on the engine exiting cleanly and its model/runtime implementation.


## v0.6.4 — Engine Manager

- Added an Engine Manager workspace for FramePack and ComfyUI with manual Start/Stop controls, reachability, process ownership, PID, process-tree RAM, per-process VRAM where NVIDIA reports compute PIDs, CPU, launch configuration state, and startup logs.
- Added system RAM and NVIDIA VRAM/GPU telemetry to the Engine Manager. VRAM is device-wide, not an exact per-engine measurement.
- Added backend endpoints: `GET /api/v1/engines/manager`, `POST /api/v1/engines/{engine_id}/start`, `POST /api/v1/engines/{engine_id}/stop`, and `GET /api/v1/engines/{engine_id}/logs`.
- Engine stdout/stderr from processes launched by LocalAIStudio is written to rotating-by-overwrite per-engine log files in the system temporary directory (`localai-studio-engine-logs`). The UI shows the last 100 lines.
- Process RAM aggregates the tracked launcher and its child processes where psutil can inspect them. Per-process VRAM is matched against NVIDIA compute-process PIDs when nvidia-smi exposes them; otherwise it is shown as unavailable. Externally launched processes are detected but never stopped or logged by LocalAIStudio.
- Start/Stop operations serialize behind the generation queue lock so an active generation is not terminated mid-run.
- Only processes launched by LocalAIStudio are stopped automatically. Configure `FRAMEPACK_LAUNCH_COMMAND`, `FRAMEPACK_WORKDIR`, `COMFYUI_LAUNCH_COMMAND`, and `COMFYUI_WORKDIR` for automatic startup.


## v0.6.5 Engine telemetry reliability

- Engine Manager system RAM reporting now falls back from `psutil` to the Windows `GlobalMemoryStatusEx` API, then to POSIX `sysconf` where available.
- RAM telemetry reports its source and includes a diagnostic error when all providers fail.
- The Engine Manager UI displays the telemetry source and a useful fallback message instead of a generic unavailable label.
- This change does not alter process ownership or engine shutdown behavior. GPU telemetry continues to use `nvidia-smi`; per-engine VRAM remains best-effort and may be unavailable for external processes or child-process configurations not exposed by NVIDIA telemetry.


## v0.6.7 — Engine Manager configuration

Engine Manager now includes editable local API URLs, working directories, and launch commands for FramePack and ComfyUI. Use **Save engine settings** to persist the configuration in `outputs/engine-config.json`; settings are applied to future launches. A managed engine must be stopped before its configuration can be changed. Use **Test connection** to check the configured local endpoint without launching the engine.

FramePack's managed launcher remains the default on Windows when a FramePack working directory is configured and the launch command is left blank. It uses the dedicated `backend/scripts/run_framepack_managed.bat`; the original FramePack `run.bat` is not modified. ComfyUI fields are optional and can remain empty until ComfyUI is installed. Enter or paste the installation folder path into the Working directory field; this build does not include a native folder-picker dialog.


## v0.6.9 — Local-first runtime architecture

- ComfyUI is designated as the primary local workflow runtime; FramePack remains available as an optional legacy image-to-video connector.
- Adds an RTX 8GB local-first planning profile: 480p starting point, batch size 1, one video model at a time, native ComfyUI offloading, and tiled VAE decode when the graph supports it.
- Updates model candidates: Wan 2.2 TI2V 5B is the low-VRAM text/image-to-video baseline candidate; Wan 2.1 VACE 1.3B is an experimental multi-reference candidate with a clear warning that its roughly 7GB checkpoint does not equal total runtime VRAM.
- Adds the local hardware profile to Settings and returns it from the model runtime API.
- ComfyUI remains unconfigured until the user installs it and provides its actual folder/launch command and API workflow JSON files. No models are downloaded automatically.
- Does not yet implement a dedicated multi-reference Image-to-Video graph. Existing multi-reference node mapping is still limited to the configured Video-to-Video workflow. VACE image-reference integration is a subsequent milestone.

Hardware guidance is based on published ComfyUI documentation, not a benchmark on the user's RTX 5060. The ComfyUI Wan 2.2 guide states TI2V-5B should fit on 8GB with native offloading; VACE docs list the 1.3B checkpoint at approximately 7GB, so full inference may exceed 8GB.

## v0.6.8 — Engine Manager usability and diagnostics

- Added a native folder picker to the Tauri desktop app for FramePack and ComfyUI working directories. The picker requires the desktop app; browser-only mode may not provide the native dialog.
- Added per-engine runtime readiness checks for local API reachability, working-directory existence, launch-command configuration, and the LocalAIStudio-managed FramePack launcher.
- ComfyUI is explicitly reported as optional when no folder or launch command is configured; no ComfyUI installation is bundled or required.
- Existing engine configuration storage, connection test, Start/Stop controls, generation APIs, and original FramePack `run.bat` remain unchanged.

To use the folder picker, run the Tauri desktop app. In Engine Manager, click **Browse folder** next to Working directory, select the installation folder, then save settings.
