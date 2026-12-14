import { useEffect, useMemo, useRef, useState } from 'react';
import { open as openFolderDialog } from '@tauri-apps/plugin-dialog';
import ModelManager from './components/ModelManager';
import {
  Aperture, ArrowUp, AudioWaveform, Check, ChevronDown, CircleHelp, Clapperboard,
  Cpu, Download, Film, FolderOpen, Gauge, ImagePlus, Layers3, LayoutDashboard,
  LoaderCircle, MonitorPlay, MoreHorizontal, Play, Plus, Settings2, Sparkles,
  Upload, Video, WandSparkles, X,
} from 'lucide-react';

type Mode = 'Image to Video' | 'Text to Video' | 'Video to Video' | 'Upscaling';
type ReferenceRole = 'character' | 'object' | 'environment' | 'style' | 'motion';
type ReferenceMeta = { name: string; role: ReferenceRole; notes: string };
const modeKeys: Record<Mode, string> = { 'Image to Video': 'image_to_video', 'Text to Video': 'text_to_video', 'Video to Video': 'video_to_video', 'Upscaling': 'upscaling' };
type Creation = {
  id: string; created_at: string; filename: string; video: string;
  file_path: string; start_image: string | null; prompt: string; duration_seconds: number;
  folder?: string; file_size_bytes?: number; extension?: string; source_video?: string | null;
};
const modes: { name: Mode; icon: typeof Video; description: string }[] = [
  { name: 'Image to Video', icon: ImagePlus, description: 'Animate a still image with a prompt.' },
  { name: 'Text to Video', icon: WandSparkles, description: 'Create a video from a written idea.' },
  { name: 'Video to Video', icon: Film, description: 'Transform an existing video.' },
  { name: 'Upscaling', icon: Aperture, description: 'Improve resolution and visual detail.' },
];

function App() {
  const [mode, setMode] = useState<Mode>('Image to Video');
  const [activePage, setActivePage] = useState<'generate' | 'models' | 'history' | 'projects' | 'settings' | 'engines'>('generate');
  const [projects, setProjects] = useState<any[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [activeProject, setActiveProject] = useState<any | null>(null);
  const [projectName, setProjectName] = useState('');
  const [projectDescription, setProjectDescription] = useState('');
  const [gpuInfo, setGpuInfo] = useState<any>(null);
  const [modelRuntime, setModelRuntime] = useState<any>(null);
  const [capabilities, setCapabilities] = useState<any>(null);
  const [engineId, setEngineId] = useState<'framepack-service' | 'comfyui-service'>('framepack-service');
  const [systemError, setSystemError] = useState('');
  const [prompt, setPrompt] = useState('A cinematic shot, gentle camera movement, natural light, realistic details.');
  const [negative, setNegative] = useState('Flicker, heavy blur, warped geometry, unwanted artifacts.');
  const [file, setFile] = useState<File | null>(null);
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const [references, setReferences] = useState<File[]>([]);
  const [referenceMeta, setReferenceMeta] = useState<ReferenceMeta[]>([]);
  const [referenceDragOver, setReferenceDragOver] = useState(false);
  const [startImageAssetId, setStartImageAssetId] = useState('');
  const [sourceVideoAssetId, setSourceVideoAssetId] = useState('');
  const [referenceAssetIds, setReferenceAssetIds] = useState<string[]>([]);
  const [seed, setSeed] = useState('31337');
  const [steps, setSteps] = useState('25');
  const [cfg, setCfg] = useState('1.0');
  const [guidanceScale, setGuidanceScale] = useState('10');
  const [teaCache, setTeaCache] = useState(true);
  const [mp4Crf, setMp4Crf] = useState('16');
  const referenceInput = useRef<HTMLInputElement>(null);
  const sourceVideoInput = useRef<HTMLInputElement>(null);
  const [apiStatus, setApiStatus] = useState<'checking' | 'online' | 'offline'>('checking');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [duration, setDuration] = useState('5');
  const [ratio, setRatio] = useState('16:9');
  const [resolution, setResolution] = useState('480p');
  const [advanced, setAdvanced] = useState(false);
  const [framepackStatus, setFramepackStatus] = useState<'checking' | 'online' | 'offline'>('checking');
  const [engineLifecycle, setEngineLifecycle] = useState<any>(null);
  const [engineManagerData, setEngineManagerData] = useState<any>(null);
  const [engineLogs, setEngineLogs] = useState<Record<string, string[]>>({});
  const [engineActionBusy, setEngineActionBusy] = useState('');
  const [engineSettings, setEngineSettings] = useState<Record<string, any>>({});
  const [engineSettingsBusy, setEngineSettingsBusy] = useState(false);
  const [videoUrl, setVideoUrl] = useState('');
  const [videoName, setVideoName] = useState('');
  const [latestGenerationId, setLatestGenerationId] = useState('');
  const [creations, setCreations] = useState<Creation[]>([]);
  const [historySearch, setHistorySearch] = useState('');
  const [historySort, setHistorySort] = useState<'newest' | 'oldest' | 'longest' | 'shortest'>('newest');
  const [historyFolder, setHistoryFolder] = useState('All folders');
  const [historyTargetFolder, setHistoryTargetFolder] = useState('');
  const [selectedCreationIds, setSelectedCreationIds] = useState<string[]>([]);
  const [queueJobs, setQueueJobs] = useState<any[]>([]);
  const [queuePaused, setQueuePaused] = useState(false);
  const [projectCreations, setProjectCreations] = useState<Creation[]>([]);
  const [projectAssets, setProjectAssets] = useState<any[]>([]);
  const [projectPresets, setProjectPresets] = useState<any[]>([]);
  const [presetName, setPresetName] = useState('');
  const [presetBusy, setPresetBusy] = useState(false);
  const [generationProfiles, setGenerationProfiles] = useState<any[]>([]);
  const [profileName, setProfileName] = useState('');
  const [profileDescription, setProfileDescription] = useState('');
  const [profileBusy, setProfileBusy] = useState(false);
  const profileImportInput = useRef<HTMLInputElement>(null);
  const [assetFolder, setAssetFolder] = useState('General');
  const [assetBusy, setAssetBusy] = useState(false);
  const assetInput = useRef<HTMLInputElement>(null);
  const startImagePreview = useMemo(() => file && file.type.startsWith('image/') ? URL.createObjectURL(file) : '', [file]);
  const sourceVideoPreview = useMemo(() => videoFile ? URL.createObjectURL(videoFile) : '', [videoFile]);
  useEffect(() => () => { if (startImagePreview) URL.revokeObjectURL(startImagePreview); if (sourceVideoPreview) URL.revokeObjectURL(sourceVideoPreview); }, [startImagePreview, sourceVideoPreview]);

  async function loadCreations() {
    try {
      const response = await fetch('http://127.0.0.1:8765/api/v1/generations/history');
      if (!response.ok) return;
      const data = await response.json();
      const items = (data.items || []).map((item: Creation) => ({ ...item, video: `http://127.0.0.1:8765${item.video}`, start_image: item.start_image ? `http://127.0.0.1:8765${item.start_image}` : null, source_video: item.source_video ? `http://127.0.0.1:8765${item.source_video}` : null }));
      setCreations(items);
      return items;
    } catch { /* History will load when the backend is available. */ }
    return [];
  }

  useEffect(() => {
    fetch('http://127.0.0.1:8765/health').then(r => r.ok ? r.json() : Promise.reject())
      .then(() => setApiStatus('online')).catch(() => setApiStatus('offline'));
    fetch('http://127.0.0.1:8765/api/v1/framepack/status').then(r => r.json()).then(data => setFramepackStatus(data.available ? 'online' : 'offline')).catch(() => setFramepackStatus('offline'));
    loadCreations(); loadProjects(); loadGpu(); loadQueue(); loadGenerationProfiles(); loadModelRuntime(); loadCapabilities(); loadEngineManager(); loadEngineConfig();
    const timer = window.setInterval(() => { loadGpu(); loadQueue(); loadModelRuntime(); loadCapabilities(); loadEngineManager(); }, 5000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (activePage !== 'generate') {
      fetch('http://127.0.0.1:8765/api/v1/engines/release', {method:'POST'}).catch(() => undefined);
      return;
    }
    void activateSelectedEngine(engineId, modeKeys[mode]);
  }, [mode, engineId, activePage]);

  async function loadEngineManager() {
    try { const r = await fetch('http://127.0.0.1:8765/api/v1/engines/manager'); if (r.ok) setEngineManagerData(await r.json()); } catch {}
  }
  async function loadEngineConfig() {
    try { const r = await fetch('http://127.0.0.1:8765/api/v1/engines/config'); if (r.ok) { const d = await r.json(); setEngineSettings(d.engines || {}); } } catch {}
  }
  function updateEngineSetting(id: string, key: string, value: string) {
    setEngineSettings(previous => ({...previous, [id]: {...previous[id], [key]: value}}));
  }
  async function chooseEngineFolder(id: string) {
    try {
      const selected = await openFolderDialog({ directory: true, multiple: false, title: id === 'framepack-service' ? 'Select FramePack installation folder' : 'Select ComfyUI installation folder' });
      if (typeof selected === 'string') updateEngineSetting(id, 'cwd', selected);
    } catch (error) {
      setNotice(`Folder picker unavailable: ${error instanceof Error ? error.message : 'Open LocalAIStudio as the desktop app to use native folder selection.'}`);
    }
  }
  async function saveEngineSettings() {
    setEngineSettingsBusy(true);
    try {
      const r = await fetch('http://127.0.0.1:8765/api/v1/engines/config', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify({engines:Object.fromEntries(['framepack-service','comfyui-service'].map(id=>[id,{url:engineSettings[id]?.url ?? (id==='framepack-service'?'http://127.0.0.1:7860':'http://127.0.0.1:8188'),cwd:engineSettings[id]?.cwd ?? '',command:engineSettings[id]?.command ?? ''}]))})});
      const d = await r.json(); if (!r.ok) throw new Error(d.detail || 'Could not save engine settings.');
      setEngineSettings(d.engines || engineSettings); await loadEngineManager(); setNotice(d.message || 'Engine settings saved.');
    } catch (e) { setNotice(e instanceof Error ? e.message : 'Could not save engine settings.'); }
    finally { setEngineSettingsBusy(false); }
  }
  async function testEngineConnection(id: string) {
    setEngineActionBusy(`${id}:test`);
    try { const r=await fetch(`http://127.0.0.1:8765/api/v1/engines/${id}/test`,{method:'POST'}); const d=await r.json(); if(!r.ok) throw new Error(d.detail || 'Connection test failed.'); setNotice(d.message); await loadEngineManager(); }
    catch(e) { setNotice(e instanceof Error ? e.message : 'Connection test failed.'); }
    finally { setEngineActionBusy(''); }
  }
  async function loadEngineLogs(id: string) {
    try { const r = await fetch(`http://127.0.0.1:8765/api/v1/engines/${id}/logs?lines=100`); const d = await r.json(); setEngineLogs(previous => ({...previous, [id]: d.lines || [d.message || 'No logs available.']})); } catch { setEngineLogs(previous => ({...previous, [id]: ['Could not retrieve engine logs.']})); }
  }
  async function manageEngine(id: string, action: 'start' | 'stop') {
    setEngineActionBusy(`${id}:${action}`);
    try {
      const r = await fetch(`http://127.0.0.1:8765/api/v1/engines/${id}/${action}`, {method:'POST'});
      const d = await r.json(); if (!r.ok) throw new Error(d.detail || `Could not ${action} engine.`);
      setNotice(d.message || `${id} ${action} request completed.`); await loadEngineManager(); await loadEngineLogs(id);
    } catch (error) { setNotice(error instanceof Error ? error.message : `Could not ${action} engine.`); await loadEngineManager(); }
    finally { setEngineActionBusy(''); }
  }

  async function loadQueue() { try { const r = await fetch('http://127.0.0.1:8765/api/v1/generations/queue'); if (r.ok) { const d = await r.json(); setQueueJobs(d.items || []); setQueuePaused(Boolean(d.paused)); if ((d.items || []).some((j: any) => j.status === 'completed')) void loadCreations(); } } catch {} }
  async function toggleQueue() { const action = queuePaused ? 'resume' : 'pause'; try { const r=await fetch(`http://127.0.0.1:8765/api/v1/generations/queue/${action}`,{method:'POST'}); const d=await r.json(); if(!r.ok)throw new Error(d.detail||'Could not update queue.'); await loadQueue(); setNotice(queuePaused ? `Queue resumed (${d.scheduled_jobs || 0} pending jobs scheduled).` : 'Queue paused. The active job will finish.'); } catch(e) { setNotice(e instanceof Error?e.message:'Could not update queue.'); } }
  async function queueAction(job: any, action: 'cancel' | 'retry') { try { const r = await fetch(`http://127.0.0.1:8765/api/v1/generations/queue/${job.id}/${action}`, { method: 'POST' }); const d = await r.json(); if (!r.ok) throw new Error(d.detail || `Could not ${action} job.`); await loadQueue(); setNotice(action === 'cancel' ? 'Queued generation cancelled.' : 'Failed generation added to the queue again.'); } catch (e) { setNotice(e instanceof Error ? e.message : `Could not ${action} job.`); } }
  async function loadGenerationProfiles() { try { const r = await fetch('http://127.0.0.1:8765/api/v1/generation-profiles'); if (r.ok) { const d = await r.json(); setGenerationProfiles(d.items || []); } } catch {} }
  async function saveGenerationProfile() {
    if (!profileName.trim()) { setNotice('Enter a profile name.'); return; }
    setProfileBusy(true);
    try { const r = await fetch('http://127.0.0.1:8765/api/v1/generation-profiles', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({name: profileName.trim(), description: profileDescription.trim(), settings: currentGenerationSettings()}) }); const d = await r.json(); if (!r.ok) throw new Error(d.detail || 'Could not save profile.'); setProfileName(''); setProfileDescription(''); await loadGenerationProfiles(); setNotice(`Workflow profile “${d.name}” saved.`); } catch(e) { setNotice(e instanceof Error ? e.message : 'Could not save profile.'); } finally { setProfileBusy(false); }
  }
  function applyGenerationProfile(profile: any) {
    const v = profile.settings || {};
    if (v.mode && modes.some(item => item.name === v.mode)) setMode(v.mode);
    if (typeof v.prompt === 'string') setPrompt(v.prompt); if (typeof v.negative_prompt === 'string') setNegative(v.negative_prompt);
    if (v.duration_seconds != null) setDuration(String(v.duration_seconds)); if (v.aspect_ratio) setRatio(v.aspect_ratio); if (v.resolution) setResolution(v.resolution);
    if (v.seed != null) setSeed(String(v.seed)); if (v.steps != null) setSteps(String(v.steps)); if (v.cfg != null) setCfg(String(v.cfg)); if (v.guidance_scale != null) setGuidanceScale(String(v.guidance_scale));
    if (typeof v.use_teacache === 'boolean') setTeaCache(v.use_teacache); if (v.mp4_crf != null) setMp4Crf(String(v.mp4_crf));
    setFile(null); setVideoFile(null); setSourceVideoAssetId(''); setReferences([]); setReferenceMeta([]); setStartImageAssetId(v.start_image_asset_id || ''); setReferenceAssetIds(Array.isArray(v.reference_asset_ids) ? v.reference_asset_ids : []);
    if (v.engine_id === 'framepack-service' || v.engine_id === 'comfyui-service') setEngineId(v.engine_id);
    const engineNote = v.engine_id === 'comfyui-service' && !modelRuntime?.generation_engines?.some((item: any) => item.id === 'comfyui-service' && item.configured) ? ' ComfyUI is not currently configured; configure its API workflow before generating.' : '';
    const preferenceNote = v.model_library_preference_id && v.model_library_preference_id !== modelRuntime?.active_library_model?.model_id ? ' The profile references a different library model; the active FramePack engine will remain unchanged.' : '';
    const inputNote = v.mode === 'Video to Video' ? ' Add a source video clip before generating.' : v.mode === 'Image to Video' ? ' Add or select a starting image before generating.' : '';
    setNotice(`Applied workflow profile “${profile.name}”.${inputNote}${engineNote}${preferenceNote}`); setActivePage('generate');
  }
  async function deleteGenerationProfile(profile: any) { if (!window.confirm(`Delete workflow profile “${profile.name}”?`)) return; const r = await fetch(`http://127.0.0.1:8765/api/v1/generation-profiles/${profile.id}`, {method:'DELETE'}); if (r.ok) { await loadGenerationProfiles(); setNotice(`Deleted profile “${profile.name}”.`); } else setNotice('Could not delete this profile.'); }
  function exportGenerationProfile(profile: any) { const blob = new Blob([JSON.stringify({version:1,profiles:[profile]}, null, 2)], {type:'application/json'}); const url = URL.createObjectURL(blob); const link = document.createElement('a'); link.href = url; link.download = `${profile.name.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'') || 'workflow-profile'}.json`; link.click(); URL.revokeObjectURL(url); }
  async function importGenerationProfiles(selected?: File) { if (!selected) return; try { const parsed = JSON.parse(await selected.text()); const profiles = Array.isArray(parsed) ? parsed : parsed.profiles; const r = await fetch('http://127.0.0.1:8765/api/v1/generation-profiles/import', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profiles})}); const d = await r.json(); if (!r.ok) throw new Error(d.detail || 'Could not import profiles.'); await loadGenerationProfiles(); setNotice(`Imported ${d.imported} profile(s); skipped ${d.skipped} duplicate or invalid item(s).`); } catch(e) { setNotice(e instanceof Error ? e.message : 'Invalid profile JSON.'); } finally { if (profileImportInput.current) profileImportInput.current.value = ''; } }
  async function loadProjects() { try { const r=await fetch('http://127.0.0.1:8765/api/v1/projects'); if(r.ok){const d=await r.json();setProjects(d.items||[]);} } catch {} }
  async function loadGpu() { try { const r=await fetch('http://127.0.0.1:8765/gpu'); if(r.ok)setGpuInfo(await r.json()); } catch { setGpuInfo(null); } }
  async function loadModelRuntime() { try { const r = await fetch('http://127.0.0.1:8765/api/v1/models/runtime'); if (r.ok) { const data = await r.json(); setModelRuntime(data); if (data.recommended_engine_id === 'comfyui-service' && data.generation_engines?.some((item: any) => item.id === 'comfyui-service' && item.configured)) setEngineId('comfyui-service'); } } catch { setModelRuntime(null); } }
  async function loadCapabilities() { try { const r = await fetch('http://127.0.0.1:8765/api/v1/capabilities'); if (r.ok) setCapabilities(await r.json()); } catch { setCapabilities(null); } }
  async function activateSelectedEngine(selected: 'framepack-service' | 'comfyui-service', workflow: string) { try { const r = await fetch(`http://127.0.0.1:8765/api/v1/engines/activate/${selected}?workflow_id=${workflow}`, {method:'POST'}); const d = await r.json(); if (!r.ok) throw new Error(d.detail || 'Could not start the selected inference engine.'); setEngineLifecycle(d); } catch (error) { setEngineLifecycle({active_engine:null, message:error instanceof Error ? error.message : 'Engine startup failed.'}); } }
  async function createProject() { if(!projectName.trim()){setSystemError('Enter a project name.');return;} try { const r=await fetch('http://127.0.0.1:8765/api/v1/projects',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:projectName,description:projectDescription})}); const d=await r.json();if(!r.ok)throw new Error(d.detail||'Could not create project.');setProjectName('');setProjectDescription('');setSystemError('');await loadProjects();}catch(e){setSystemError(e instanceof Error?e.message:'Could not create project.');} }
  async function saveToProject() {
    if (!selectedProjectId) { setNotice('Choose a project before saving.'); return; }
    try {
      let savedStartId = startImageAssetId;
      let savedVideoId = sourceVideoAssetId;
      let savedReferenceIds = [...referenceAssetIds];
      const pending: File[] = [];
      const roles: ({ kind: 'start' } | { kind: 'video' } | { kind: 'reference'; referenceIndex: number })[] = [];
      if (file && !savedStartId) { pending.push(file); roles.push({ kind: 'start' }); }
      if (videoFile && !savedVideoId && videoFile.size <= 100 * 1024 * 1024) { pending.push(videoFile); roles.push({ kind: 'video' }); }
      references.forEach((item, index) => { if (!savedReferenceIds[index]) { pending.push(item); roles.push({ kind: 'reference', referenceIndex: index }); } });
      if (pending.length) {
        const body = new FormData(); pending.forEach(item => body.append('files', item)); body.append('folder', 'Generation Inputs');
        const upload = await fetch(`http://127.0.0.1:8765/api/v1/projects/${selectedProjectId}/assets`, { method: 'POST', body });
        const uploaded = await upload.json(); if (!upload.ok) throw new Error(uploaded.detail || 'Could not save source/reference assets.');
        (uploaded.items || []).forEach((asset: any, index: number) => { const role = roles[index]; if (role.kind === 'start') savedStartId = asset.id; else if (role.kind === 'video') savedVideoId = asset.id; else savedReferenceIds[role.referenceIndex] = asset.id; });
        setStartImageAssetId(savedStartId); setSourceVideoAssetId(savedVideoId); setReferenceAssetIds(savedReferenceIds); await loadProjectAssets(selectedProjectId);
      }
      const latestCreation = creations.find(item => item.id === latestGenerationId) || creations.find(item => item.filename === videoName);
      const generationId = latestGenerationId || latestCreation?.id;
      const settings = { mode, engine_id: engineId, model_library_preference_id: modelRuntime?.active_library_model?.model_id || null, prompt, negative_prompt: negative, duration_seconds: duration, aspect_ratio: ratio, resolution, seed, steps, cfg, guidance_scale: guidanceScale, use_teacache: teaCache, mp4_crf: mp4Crf, start_image_asset_id: savedStartId, source_video_asset_id: savedVideoId, reference_asset_ids: savedReferenceIds, reference_metadata: referenceMeta };
      const r = await fetch(`http://127.0.0.1:8765/api/v1/projects/${selectedProjectId}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ settings, ...(generationId ? { generation_id: generationId } : {}) }) });
      const data = await r.json(); if (!r.ok) throw new Error(data.detail || 'Could not save to project.');
      setActiveProject(data);
      const detail = await fetch(`http://127.0.0.1:8765/api/v1/projects/${selectedProjectId}`);
      if (detail.ok) { const project = await detail.json(); setProjectCreations((project.generations || []).map((item: Creation) => ({ ...item, video: `http://127.0.0.1:8765${item.video}`, start_image: item.start_image ? `http://127.0.0.1:8765${item.start_image}` : null, source_video: item.source_video ? `http://127.0.0.1:8765${item.source_video}` : null }))); }
      setNotice(`Saved project settings${file ? ', starting image' : ''}${videoFile && savedVideoId ? ', source video' : videoFile ? ' (source video is over the 100 MB project-asset limit and must be reselected later)' : ''}${references.length ? ' and reference images' : ''}${generationId ? ', and latest video' : ''} to “${data.name}”.`); await loadProjects();
    } catch (e) { setNotice(e instanceof Error ? e.message : 'Could not save to project.'); }
  }
  function currentGenerationSettings() {
    return { mode, engine_id: engineId, model_library_preference_id: modelRuntime?.active_library_model?.model_id || null, prompt, negative_prompt: negative, duration_seconds: duration, aspect_ratio: ratio, resolution, seed, steps, cfg, guidance_scale: guidanceScale, use_teacache: teaCache, mp4_crf: mp4Crf, start_image_asset_id: startImageAssetId, source_video_asset_id: sourceVideoAssetId, reference_asset_ids: referenceAssetIds, reference_metadata: referenceMeta };
  }
  async function loadProjectPresets(projectId: string) {
    try { const r = await fetch(`http://127.0.0.1:8765/api/v1/projects/${projectId}/presets`); if (r.ok) { const d = await r.json(); setProjectPresets(d.items || []); } }
    catch { setProjectPresets([]); }
  }
  async function saveGenerationPreset() {
    if (!activeProject) { setNotice('Open a project before saving a preset.'); return; }
    if (!presetName.trim()) { setNotice('Enter a name for this generation preset.'); return; }
    setPresetBusy(true);
    try {
      const r = await fetch(`http://127.0.0.1:8765/api/v1/projects/${activeProject.id}/presets`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ name: presetName.trim(), settings: currentGenerationSettings() }) });
      const d = await r.json(); if (!r.ok) throw new Error(d.detail || 'Could not save preset.');
      setPresetName(''); await loadProjectPresets(activeProject.id); setNotice(`Preset “${d.name}” saved to ${activeProject.name}.`);
    } catch (e) { setNotice(e instanceof Error ? e.message : 'Could not save preset.'); }
    finally { setPresetBusy(false); }
  }
  async function restoreGenerationPreset(preset: any) {
    if (!activeProject) return;
    if (!window.confirm(`Restore “${preset.name}”? This replaces the current Generate settings.`)) return;
    try {
      const r = await fetch(`http://127.0.0.1:8765/api/v1/projects/${activeProject.id}/presets/${preset.id}/restore`, { method: 'POST' });
      const d = await r.json(); if (!r.ok) throw new Error(d.detail || 'Could not restore preset.');
      const settings = d.settings || {};
      if (settings.mode && modes.some(m => m.name === settings.mode)) setMode(settings.mode);
      if (settings.engine_id === 'framepack-service' || settings.engine_id === 'comfyui-service') setEngineId(settings.engine_id);
      if (typeof settings.prompt === 'string') setPrompt(settings.prompt);
      if (typeof settings.negative_prompt === 'string') setNegative(settings.negative_prompt);
      if (settings.duration_seconds != null) setDuration(String(settings.duration_seconds));
      if (settings.aspect_ratio) setRatio(settings.aspect_ratio);
      if (settings.resolution) setResolution(settings.resolution);
      if (settings.seed != null) setSeed(String(settings.seed));
      if (settings.steps != null) setSteps(String(settings.steps));
      if (settings.cfg != null) setCfg(String(settings.cfg));
      if (settings.guidance_scale != null) setGuidanceScale(String(settings.guidance_scale));
      if (settings.use_teacache != null) setTeaCache(Boolean(settings.use_teacache));
      if (settings.mp4_crf != null) setMp4Crf(String(settings.mp4_crf));
      const assetResponse = await fetch(`http://127.0.0.1:8765/api/v1/projects/${activeProject.id}/assets`);
      const assetData = assetResponse.ok ? await assetResponse.json() : { items: [] };
      const assets = assetData.items || [];
      setProjectAssets(assets.map((asset: any) => ({ ...asset, url: `http://127.0.0.1:8765${asset.url}` })));
      const startAsset = assets.find((asset: any) => asset.id === settings.start_image_asset_id);
      if (startAsset) {
        const response = await fetch(`http://127.0.0.1:8765${startAsset.url}`);
        if (response.ok) { const blob = await response.blob(); setFile(new File([blob], startAsset.name, { type: startAsset.content_type || blob.type || 'image/png' })); setStartImageAssetId(startAsset.id); }
        else { setFile(null); setStartImageAssetId(''); }
      } else { setFile(null); setStartImageAssetId(''); }
      const sourceVideoAsset = assets.find((item: any) => item.id === settings.source_video_asset_id && item.content_type?.startsWith('video/'));
      if (sourceVideoAsset) { const response = await fetch(`http://127.0.0.1:8765${sourceVideoAsset.url}`); if (response.ok) { const blob = await response.blob(); setVideoFile(new File([blob], sourceVideoAsset.name, { type: sourceVideoAsset.content_type || blob.type || 'video/mp4' })); setSourceVideoAssetId(sourceVideoAsset.id); } else { setVideoFile(null); setSourceVideoAssetId(''); } }
      else { setVideoFile(null); setSourceVideoAssetId(''); }
      const restoredFiles: File[] = []; const restoredIds: string[] = [];
      for (const id of (settings.reference_asset_ids || [])) {
        const asset = assets.find((item: any) => item.id === id && item.content_type?.startsWith('image/'));
        if (!asset) continue;
        try { const response = await fetch(`http://127.0.0.1:8765${asset.url}`); if (response.ok) { const blob = await response.blob(); restoredFiles.push(new File([blob], asset.name, { type: asset.content_type || blob.type })); restoredIds.push(asset.id); } } catch {}
      }
      setReferences(restoredFiles); setReferenceAssetIds(restoredIds);
      setReferenceMeta(restoredFiles.map((item, index) => settings.reference_metadata?.[index] || { name: item.name.replace(/\.[^.]+$/, ''), role: 'character', notes: '' }));
      setActiveProject({ ...activeProject, settings });
      setNotice(`Restored preset “${preset.name}”, including its saved source and reference images where available.`);
      await loadProjects();
    } catch (e) { setNotice(e instanceof Error ? e.message : 'Could not restore preset.'); }
  }
  async function deleteGenerationPreset(preset: any) {
    if (!activeProject || !window.confirm(`Delete preset “${preset.name}”?`)) return;
    const r = await fetch(`http://127.0.0.1:8765/api/v1/projects/${activeProject.id}/presets/${preset.id}`, { method: 'DELETE' });
    if (r.ok) { await loadProjectPresets(activeProject.id); setNotice(`Preset “${preset.name}” deleted.`); }
    else setNotice('Could not delete this preset.');
  }

  async function selectProject(projectId: string) {
    setSelectedProjectId(projectId);
    if (!projectId) { setActiveProject(null); setProjectCreations([]); setProjectAssets([]); setProjectPresets([]); return; }
    const fallback = projects.find(item => item.id === projectId) || null;
    setActiveProject(fallback);
    try {
      const response = await fetch(`http://127.0.0.1:8765/api/v1/projects/${projectId}`);
      if (response.ok) {
        const project = await response.json(); setActiveProject(project);
        setProjectCreations((project.generations || []).map((item: Creation) => ({ ...item, video: `http://127.0.0.1:8765${item.video}`, start_image: item.start_image ? `http://127.0.0.1:8765${item.start_image}` : null, source_video: item.source_video ? `http://127.0.0.1:8765${item.source_video}` : null })));
        await loadProjectAssets(projectId); await loadProjectPresets(projectId);
      }
    } catch { setProjectCreations([]); }
  }

  async function openProject(project:any) {
    try { const response = await fetch(`http://127.0.0.1:8765/api/v1/projects/${project.id}`); if (response.ok) project = await response.json(); } catch {}
    setActiveProject(project); setSelectedProjectId(project.id);
    setProjectCreations((project.generations || []).map((item: Creation) => ({ ...item, video: `http://127.0.0.1:8765${item.video}`, start_image: item.start_image ? `http://127.0.0.1:8765${item.start_image}` : null, source_video: item.source_video ? `http://127.0.0.1:8765${item.source_video}` : null })));
    const assetsResponse = await fetch(`http://127.0.0.1:8765/api/v1/projects/${project.id}/assets`);
    const assetData = assetsResponse.ok ? await assetsResponse.json() : { items: [] };
    const assets = assetData.items || [];
    setProjectAssets(assets.map((a: any) => ({ ...a, url: `http://127.0.0.1:8765${a.url}` })));
    await loadProjectPresets(project.id);
    const settings = project.settings || {};
    if (settings.mode && modes.some(m => m.name === settings.mode)) setMode(settings.mode);
    if (settings.engine_id === 'framepack-service' || settings.engine_id === 'comfyui-service') setEngineId(settings.engine_id);
    if (typeof settings.prompt === 'string') setPrompt(settings.prompt);
    if (typeof settings.negative_prompt === 'string') setNegative(settings.negative_prompt);
    if (settings.duration_seconds != null) setDuration(String(settings.duration_seconds));
    if (settings.aspect_ratio) setRatio(settings.aspect_ratio);
    if (settings.resolution) setResolution(settings.resolution);
    if (settings.seed != null) setSeed(String(settings.seed));
    if (settings.steps != null) setSteps(String(settings.steps));
    if (settings.cfg != null) setCfg(String(settings.cfg));
    if (settings.guidance_scale != null) setGuidanceScale(String(settings.guidance_scale));
    if (settings.use_teacache != null) setTeaCache(Boolean(settings.use_teacache));
    if (settings.mp4_crf != null) setMp4Crf(String(settings.mp4_crf));
    const startAsset = assets.find((a: any) => a.id === settings.start_image_asset_id);
    if (startAsset) {
      try { const r = await fetch(`http://127.0.0.1:8765${startAsset.url}`); if (!r.ok) throw new Error(); const blob = await r.blob(); setFile(new File([blob], startAsset.name, { type: startAsset.content_type || blob.type || 'image/png' })); setStartImageAssetId(startAsset.id); }
      catch { setFile(null); setStartImageAssetId(''); }
    } else {
      const prior = project.generations?.[0];
      if (prior?.start_image) { try { const r = await fetch(`http://127.0.0.1:8765${prior.start_image}`); if (r.ok) { const blob = await r.blob(); setFile(new File([blob], 'project-start-image.png', { type: blob.type || 'image/png' })); } else setFile(null); } catch { setFile(null); } }
      else setFile(null);
      setStartImageAssetId('');
    }
    const sourceVideoAsset = assets.find((a: any) => a.id === settings.source_video_asset_id && a.content_type?.startsWith('video/'));
    if (sourceVideoAsset) {
      try { const r = await fetch(`http://127.0.0.1:8765${sourceVideoAsset.url}`); if (r.ok) { const blob = await r.blob(); setVideoFile(new File([blob], sourceVideoAsset.name, { type: sourceVideoAsset.content_type || blob.type || 'video/mp4' })); setSourceVideoAssetId(sourceVideoAsset.id); } else { setVideoFile(null); setSourceVideoAssetId(''); } }
      catch { setVideoFile(null); setSourceVideoAssetId(''); }
    } else { setVideoFile(null); setSourceVideoAssetId(''); }
    const restoredRefs: File[] = []; const restoredRefIds: string[] = [];
    for (const id of (settings.reference_asset_ids || [])) {
      const asset = assets.find((a: any) => a.id === id); if (!asset || !asset.content_type?.startsWith('image/')) continue;
      try { const r = await fetch(`http://127.0.0.1:8765${asset.url}`); if (r.ok) { const blob = await r.blob(); restoredRefs.push(new File([blob], asset.name, { type: asset.content_type || blob.type })); restoredRefIds.push(asset.id); } } catch {}
    }
    setReferences(restoredRefs); setReferenceAssetIds(restoredRefIds);
    setReferenceMeta(restoredRefs.map((item, index) => settings.reference_metadata?.[index] || { name: item.name.replace(/\.[^.]+$/, ''), role: 'character', notes: '' }));
    setNotice(`Project “${project.name}” loaded. Starting image, references, prompts, and generation settings have been restored where saved.`);
    setActivePage('generate');
  }
  async function loadProjectAssets(projectId: string) {
    try { const r = await fetch(`http://127.0.0.1:8765/api/v1/projects/${projectId}/assets`); if (r.ok) { const d = await r.json(); setProjectAssets((d.items || []).map((a: any) => ({ ...a, url: `http://127.0.0.1:8765${a.url}` }))); } }
    catch { setProjectAssets([]); }
  }
  async function uploadProjectAssets(files?: FileList | null) {
    if (!files?.length || !activeProject) return;
    setAssetBusy(true);
    try {
      const body = new FormData(); Array.from(files).forEach(file => body.append('files', file)); body.append('folder', assetFolder || 'General');
      const r = await fetch(`http://127.0.0.1:8765/api/v1/projects/${activeProject.id}/assets`, { method: 'POST', body });
      const d = await r.json(); if (!r.ok) throw new Error(d.detail || 'Asset upload failed.');
      await loadProjectAssets(activeProject.id); setNotice(`${d.items?.length || 0} asset(s) added to “${activeProject.name}”.`);
    } catch (e) { setNotice(e instanceof Error ? e.message : 'Asset upload failed.'); }
    finally { setAssetBusy(false); if (assetInput.current) assetInput.current.value = ''; }
  }
  async function updateProjectAsset(asset: any, patch: {name?: string; folder?: string}) {
    if (!activeProject) return;
    const r = await fetch(`http://127.0.0.1:8765/api/v1/projects/${activeProject.id}/assets/${asset.id}`, { method: 'PATCH', headers: {'Content-Type':'application/json'}, body: JSON.stringify(patch) });
    if (r.ok) await loadProjectAssets(activeProject.id); else setNotice('Could not update this asset.');
  }
  async function deleteProjectAsset(asset: any) {
    if (!activeProject || !window.confirm(`Remove “${asset.name}” from this project?`)) return;
    const r = await fetch(`http://127.0.0.1:8765/api/v1/projects/${activeProject.id}/assets/${asset.id}`, { method: 'DELETE' });
    if (r.ok) { await loadProjectAssets(activeProject.id); setNotice('Project asset removed.'); } else setNotice('Could not remove this asset.');
  }
  async function removeProject(id:string) { if(!window.confirm('Delete this project? Its uploaded assets will be removed, but generated videos will remain.'))return; await fetch(`http://127.0.0.1:8765/api/v1/projects/${id}`,{method:'DELETE'}); if(activeProject?.id===id){setActiveProject(null);setProjectAssets([]);setProjectCreations([]);} await loadProjects(); }
  async function removeCreation(id:string) { if(!window.confirm('Delete this video and its saved starting image? This cannot be undone.'))return; const r=await fetch(`http://127.0.0.1:8765/api/v1/generations/history/${id}`,{method:'DELETE'});if(r.ok){await loadCreations();setNotice('Creation deleted.');}else setNotice('Could not delete this creation.'); }
  async function bulkRemoveCreations() { const ids=selectedCreationIds; if(!ids.length)return; if(!window.confirm(`Permanently delete ${ids.length} selected video(s) and their saved starting images?`))return; try { const r=await fetch('http://127.0.0.1:8765/api/v1/generations/history/bulk-delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ids})}); const d=await r.json(); if(!r.ok)throw new Error(d.detail||'Bulk deletion failed.'); setSelectedCreationIds([]); await loadCreations(); setNotice(`${d.deleted} creation(s) deleted.`); } catch(e) { setNotice(e instanceof Error?e.message:'Bulk deletion failed.'); } }
  const filteredHistory = useMemo(() => { const query=historySearch.trim().toLowerCase(); const items=creations.filter(item=>(historyFolder==='All folders'||(item.folder||'General')===historyFolder)&&(!query || `${item.filename} ${item.prompt||''} ${item.file_path||''}`.toLowerCase().includes(query))); return items.sort((a,b)=>historySort==='oldest'?new Date(a.created_at).getTime()-new Date(b.created_at).getTime():historySort==='longest'?(b.duration_seconds||0)-(a.duration_seconds||0):historySort==='shortest'?(a.duration_seconds||0)-(b.duration_seconds||0):new Date(b.created_at).getTime()-new Date(a.created_at).getTime()); },[creations,historySearch,historySort,historyFolder]);

  async function moveSelectedCreations() { const folder=historyTargetFolder.trim(); if(!folder||!selectedCreationIds.length){setNotice('Enter a folder name and select at least one video.');return;} try { const r=await fetch('http://127.0.0.1:8765/api/v1/generations/history/bulk-folder',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ids:selectedCreationIds,folder})}); const d=await r.json(); if(!r.ok)throw new Error(d.detail||'Could not organize selected videos.'); await loadCreations(); setHistoryFolder(folder); setHistoryTargetFolder(''); setNotice(`${d.updated} video(s) moved to “${folder}”.`); } catch(e) { setNotice(e instanceof Error?e.message:'Could not organize selected videos.'); } }
  const historyFolders = useMemo(() => ['All folders', ...Array.from(new Set(creations.map(item=>item.folder||'General'))).sort((a,b)=>a.localeCompare(b))],[creations]);
  const historyTotalBytes = useMemo(() => creations.reduce((sum,item)=>sum+(item.file_size_bytes||0),0),[creations]);
  const formatBytes = (bytes:number) => bytes < 1024*1024 ? `${(bytes/1024).toFixed(0)} KB` : `${(bytes/1024/1024).toFixed(1)} MB`;

  function toggleCreationSelection(id:string) { setSelectedCreationIds(current=>current.includes(id)?current.filter(value=>value!==id):[...current,id]); }

  const modeCapability = useMemo(() => capabilities?.modes?.find((item: any) => item.mode === modeKeys[mode]), [capabilities, mode]);
  const accepts = 'image/png,image/jpeg,image/webp';
  const uploadLabel = 'Starting image';
  const referencePreviews = useMemo(
    () => references.map(item => ({ file: item, url: URL.createObjectURL(item) })),
    [references]
  );
  useEffect(() => () => referencePreviews.forEach(item => URL.revokeObjectURL(item.url)), [referencePreviews]);

  function addReferences(list: FileList | null) {
    if (!list) return;
    const incoming = Array.from(list).filter(item => item.type.startsWith('image/')).slice(0, Math.max(0, 8 - references.length));
    setReferences(current => [...current, ...incoming].slice(0, 8));
    setReferenceAssetIds(current => [...current, ...incoming.map(() => '')].slice(0, 8));
    setReferenceMeta(current => [...current, ...incoming.map(item => ({ name: item.name.replace(/\.[^.]+$/, ''), role: 'character' as ReferenceRole, notes: '' }))].slice(0, 8));
    if (incoming.length) setNotice(engineId === 'comfyui-service' ? 'Reference images added. Assign a name and role to each one; actual conditioning depends on configured ComfyUI nodes.' : 'References are saved in your workspace, but generation requires ComfyUI. FramePack uses only the starting image.');
  }

  function updateReferenceMeta(index: number, patch: Partial<ReferenceMeta>) { setReferenceMeta(current => current.map((item, i) => i === index ? { ...item, ...patch } : item)); }
  function selectMode(next: Mode) {
    setMode(next); setFile(null); setVideoFile(null); setReferences([]); setReferenceMeta([]); setStartImageAssetId(''); setSourceVideoAssetId(''); setReferenceAssetIds([]); setNotice('');
    if (next === 'Text to Video' || next === 'Video to Video') setEngineId('comfyui-service');
    else if (next === 'Image to Video' && engineId === 'comfyui-service' && !modelRuntime?.generation_engines?.some((item: any) => item.id === 'comfyui-service' && item.configured)) setEngineId('framepack-service');
  }
  async function handleGenerate() {
    if (!['Image to Video', 'Text to Video', 'Video to Video'].includes(mode) || modeCapability?.available === false) { setNotice(modeCapability?.note || 'This workflow is not connected yet. Check the workflow availability status.'); return; }
    if (mode === 'Image to Video' && !file) { setNotice('Add a starting image before continuing.'); return; }
    if ((mode === 'Text to Video' || mode === 'Video to Video') && engineId !== 'comfyui-service') { setNotice('Choose the ComfyUI workflow in Advanced settings.'); return; }
    if (mode === 'Video to Video' && !videoFile) { setNotice('Add a source video clip before generating.'); return; }
    if (engineId === 'comfyui-service' && references.length > Number(modeCapability?.reference_slots || 0)) { setNotice(`This ComfyUI workflow currently maps ${Number(modeCapability?.reference_slots || 0)} reference slot(s), but you added ${references.length}. Configure more reference nodes or remove extra images.`); return; }
    if (!prompt.trim()) { setNotice('Enter a positive prompt before generating.'); return; }
    const durationSeconds = Number(duration);
    if (!Number.isInteger(durationSeconds) || durationSeconds < 1 || durationSeconds > 120) { setNotice('Duration must be a whole number from 1 to 120 seconds.'); return; }
    setBusy(true); setNotice('Adding generation to the local queue…');
    let hardwareWarnings: string[] = [];
    try {
      const check = await fetch('http://127.0.0.1:8765/api/v1/models/validate-generation', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ engine_id: engineId, mode: modeKeys[mode] }) });
      const validation = await check.json();
      if (!check.ok || !validation.can_generate) throw new Error((validation.errors || [validation.detail || 'Generation compatibility check failed.']).join(' '));
      hardwareWarnings = Array.isArray(validation.warnings) ? validation.warnings : [];
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Could not validate the selected generation engine.'); setBusy(false); return; }
    const body = new FormData();
    body.append('mode', modeKeys[mode]);
    body.append('engine_id', engineId);
    body.append('model_library_preference_id', modelRuntime?.active_library_model?.model_id || '');
    if (file && mode === 'Image to Video') body.append('image', file);
    if (videoFile && mode === 'Video to Video') body.append('video', videoFile);
    if ((mode === 'Video to Video' || mode === 'Image to Video') && engineId === 'comfyui-service') { references.forEach(reference => body.append('references', reference)); body.append('reference_metadata', JSON.stringify(referenceMeta)); }
    body.append('prompt', prompt); body.append('negative_prompt', negative);
    body.append('duration_seconds', String(durationSeconds)); body.append('aspect_ratio', ratio); body.append('resolution', resolution); body.append('seed', String(Number(seed) || 31337));
    body.append('steps', String(Number(steps) || 25)); body.append('cfg', String(Number(cfg) || 1));
    body.append('gs', String(Number(guidanceScale) || 10)); body.append('use_teacache', String(teaCache)); body.append('mp4_crf', String(Number(mp4Crf) || 16));
    try {
      const response = await fetch('http://127.0.0.1:8765/api/v1/generations/queue', { method: 'POST', body });
      const data = await response.json(); if (!response.ok) throw new Error(data.detail || 'Could not queue generation.');
      await loadQueue(); setNotice(`Generation queued (${data.job?.id || 'job'}). You can continue editing while it runs.${hardwareWarnings.length ? ` Hardware advisory: ${hardwareWarnings.join(' ')}` : ''}`);
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Could not connect to LocalAIStudio.'); }
    finally { setBusy(false); }
  }

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Clapperboard size={21}/></div><div><b>LOCAL AI STUDIO</b><span>CREATIVE WORKSPACE</span></div></div>
      <div className="side-label">WORKSPACE</div>
      <button className={`nav-item ${activePage === 'generate' ? 'active' : ''}`} onClick={() => setActivePage('generate')}><LayoutDashboard size={17}/> Generate</button>
      <button className="nav-item" onClick={() => {setActivePage('projects');loadProjects();}}><FolderOpen size={17}/> Projects</button>
      <button className="nav-item" onClick={() => {setActivePage('history');loadCreations();}}><Layers3 size={17}/> History</button>
      <div className="side-label models-label">SYSTEM</div>
      <button className={`nav-item ${activePage === 'models' ? 'active' : ''}`} onClick={() => setActivePage('models')}><Download size={17}/> Model manager</button>
      <button className={`nav-item ${activePage === 'engines' ? 'active' : ''}`} onClick={() => {setActivePage('engines');void loadEngineManager();}}><Cpu size={17}/> Engine manager</button>
      <button className="nav-item" onClick={() => {setActivePage('settings');loadGpu();}}><Settings2 size={17}/> Settings</button>
      <div className="sidebar-bottom">
        <div className="gpu-card"><div className="gpu-title"><Cpu size={15}/> LOCAL HARDWARE <span className="live-dot"/></div><b>RTX 5060 · 8 GB</b><span>System memory · 32 GB</span><div className="gpu-meter"><i/></div><small>GPU telemetry integration pending</small></div>
        <div className="api-state"><span className={`status-dot ${apiStatus}`}/><span>LocalAIStudio {apiStatus === 'online' ? 'connected' : apiStatus === 'checking' ? 'checking…' : 'not connected'}</span></div><div className="api-state"><span className={`status-dot ${framepackStatus}`}/><span>FramePack {framepackStatus === 'online' ? 'connected' : framepackStatus === 'checking' ? 'checking…' : 'not detected'}</span></div>
      </div>
    </aside>

    <main className="main-area">
      <header className={`topbar ${activePage !== 'generate' ? 'page-hidden' : ''}`}><div className="breadcrumb">Workspace <span>/</span> <b>Generate</b></div><div className="top-actions"><div className="local-pill"><span className="status-dot online"/> Runs locally</div><button className="icon-btn" title="Help"><CircleHelp size={18}/></button><div className="avatar">L</div></div></header>
      <div className={`content ${activePage !== 'generate' ? 'page-hidden' : ''}`}>
        <div className="page-heading"><div><div className="eyebrow">YOUR CREATIVE ENGINE</div><h1>What are we creating today?</h1><p>Choose a workflow, add your references, and shape the result.</p></div><div className="generate-project-actions"><select aria-label="Choose project" value={selectedProjectId} onChange={e => { void selectProject(e.target.value); }}><option value="">Save to a project…</option>{projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select><button className="subtle-button" onClick={saveToProject} disabled={!selectedProjectId}><FolderOpen size={15}/> Save to project</button><button className="subtle-button" onClick={() => setAdvanced(!advanced)}><Gauge size={16}/> System status</button></div></div>
        {activeProject && <section className="active-project-panel"><div className="active-project-heading"><div><span className="eyebrow">ACTIVE PROJECT</span><h2>{activeProject.name}</h2><p>{activeProject.description || 'Continue creating in this project workspace.'}</p></div><button className="subtle-button" onClick={() => setActivePage('projects')}>Project details</button></div><div className="project-workspace-meta"><span>{projectCreations.length} saved generation{projectCreations.length === 1 ? '' : 's'}</span><span>{activeProject.settings ? 'Settings restored' : 'No saved settings yet'}</span></div>{projectCreations.length > 0 && <div className="creation-grid">{projectCreations.map(item => <article className="creation-card" key={item.id}><div className="creation-media">{item.start_image && <img className="creation-start-thumb" src={item.start_image} alt="Project source image"/>}<video controls playsInline src={item.video}/></div><div className="creation-card-info"><b>{item.filename}</b><a href={item.video} download={item.filename}><Download size={13}/> Download MP4</a>{item.source_video && <a href={item.source_video} download>View source clip</a>}<span className="creation-path">{item.prompt}</span><span className="creation-date">{new Date(item.created_at).toLocaleString()}</span></div></article>)}</div>}</section>}
        <div className="mode-grid">{modes.map(m => { const Icon = m.icon; const capability = capabilities?.modes?.find((item: any) => item.mode === modeKeys[m.name]); const ready = Boolean(capability?.available); return <button key={m.name} className={`mode-card ${mode === m.name ? 'selected' : ''}`} onClick={() => selectMode(m.name)}><div className="mode-icon"><Icon size={19}/></div><div className="mode-copy"><b>{m.name}</b><span>{m.description}</span><small className={`mode-availability ${ready ? 'ready' : ''}`}>{capabilities ? (ready ? 'Ready' : 'Coming soon') : 'Checking availability'}</small></div>{mode === m.name && <Check className="mode-check" size={16}/>}</button>; })}</div>
        <section className="generation-engine-card"><div className="engine-card-main"><div className="engine-card-icon"><Cpu size={18}/></div><div><b>Active generation engine: {(modelRuntime?.generation_engines || []).find((item: any) => item.id === engineId)?.name || 'ComfyUI (primary local runtime)'}</b><span>{engineId === 'framepack-service' ? 'Inference adapter integrated · Image to Video' : ((mode === 'Text to Video' && modeCapability?.available) || (modelRuntime?.generation_engines || []).find((item: any) => item.id === engineId)?.configured) ? 'ComfyUI connected · API workflow configured' : 'ComfyUI adapter available · configuration required'}</span></div></div><div className="engine-card-meta"><span>Selected library model: <b>{modelRuntime?.active_library_model?.name || 'None'}</b></span><button className="subtle-button" onClick={() => { setActivePage('models'); void loadModelRuntime(); }}>Manage models</button></div><p>{modelRuntime?.disclaimer || 'Model library selection is separate from the active inference engine.'}</p>{engineLifecycle?.message && <small className={`engine-advisory ${engineLifecycle.active_engine ? '' : 'warning'}`}>{engineLifecycle.message}</small>}<small className="advanced-note">LocalAIStudio manages only engines it launches. Switching between FramePack and ComfyUI waits for the active generation, then stops the previous managed process to free RAM/VRAM.</small>{modelRuntime?.compatibility?.reason && <small className={`engine-advisory ${['limited','incompatible','unknown'].includes(modelRuntime.compatibility.status) ? 'warning' : ''}`}>Hardware estimate: {modelRuntime.compatibility.status.replaceAll('_',' ')} · {modelRuntime.compatibility.reason}</small>}</section>
        <div className="workspace-grid">
          <section className="editor-panel">
            <div className="panel-heading"><div><span className="step">01</span><div><h2>Build your scene</h2><p>{modes.find(m => m.name === mode)?.description}</p></div></div><button className="more-btn"><MoreHorizontal size={19}/></button></div>
            {mode === 'Image to Video' ? <div className="field-block"><div className="field-title"><label>{uploadLabel}</label><span>PNG, JPG, WEBP</span></div><label className={`upload-zone ${file ? 'has-file' : ''}`}><input type="file" accept={accepts} onChange={e => { setFile(e.target.files?.[0] || null); setStartImageAssetId(''); }}/>{file ? <><div className="file-icon">{startImagePreview ? <img className="start-image-preview" src={startImagePreview} alt="Starting image preview"/> : <Check size={20}/>}</div><div className="upload-main"><b>{file.name}</b><span>{(file.size / 1024 / 1024).toFixed(1)} MB · Ready to use</span></div><button type="button" className="remove-file" onClick={e => {e.preventDefault(); setFile(null); setStartImageAssetId('');}}><X size={16}/></button></> : <><div className="upload-icon"><Upload size={20}/></div><div className="upload-main"><b>Drop a file here or <em>browse</em></b><span>Add the image you want to bring to life.</span></div><span className="upload-add"><Plus size={17}/></span></>}</label></div> : mode === 'Text to Video' ? <div className="workflow-ready-note"><div className="workflow-unavailable-icon"><WandSparkles size={20}/></div><div><b>{modeCapability?.available ? 'Text-to-video workflow ready' : 'Text-to-video setup required'}</b><p>{modeCapability?.note || 'Your prompt will be sent to the configured ComfyUI text-to-video API workflow.'}</p><small>No starting image is required. The ComfyUI graph controls the model architecture and video output node.</small></div></div> : mode === 'Video to Video' ? <div className="field-block"><div className="field-title"><label>Source video clip</label><span>MP4, MOV, WEBM · max 500 MB</span></div><input ref={sourceVideoInput} className="reference-input" type="file" accept="video/mp4,video/quicktime,video/webm" onChange={e => { setVideoFile(e.target.files?.[0] || null); setSourceVideoAssetId(''); }}/><div className={`upload-zone ${videoFile ? 'has-file' : ''}`} onClick={() => sourceVideoInput.current?.click()} role="button" tabIndex={0} onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') sourceVideoInput.current?.click(); }}><div className="file-icon">{videoFile ? <Film size={22}/> : <Upload size={20}/>}</div><div className="upload-main"><b>{videoFile ? videoFile.name : 'Choose a source video'}</b><span>{videoFile ? `${(videoFile.size / 1024 / 1024).toFixed(1)} MB · Ready to transform` : 'Select the clip whose motion or content you want to transform.'}</span></div>{videoFile && <button type="button" className="remove-file" onClick={e => {e.stopPropagation();setVideoFile(null);setSourceVideoAssetId('');}}><X size={16}/></button>}</div>{sourceVideoPreview && <video className="source-video-preview" controls playsInline src={sourceVideoPreview}/>}<div className="workflow-ready-note"><div className="workflow-unavailable-icon"><WandSparkles size={20}/></div><div><b>{modeCapability?.available ? 'Video-to-video workflow ready' : 'Video-to-video setup required'}</b><p>{modeCapability?.note || 'Configure a ComfyUI API workflow with a video loader, transformation nodes, and a video output node.'}</p><small>Motion preservation and transformation strength depend on the model and nodes in your workflow.</small></div></div></div> : <div className="workflow-unavailable"><div className="workflow-unavailable-icon"><CircleHelp size={20}/></div><div><b>{mode} is on the roadmap</b><p>{modeCapability?.note || 'This workflow is not connected to an inference engine yet.'}</p><small>Upload a video, choose target quality and resolution, then create an enhanced copy.</small></div></div>}            {(mode === 'Image to Video' || mode === 'Video to Video') && <section className="reference-studio">
              <div className="reference-studio-heading"><div><span className="eyebrow">REFERENCE LIBRARY</span><h3>Guide your generation</h3><p>Add images, name each reference, and tell the workflow what it represents.</p></div><span className="reference-count">{references.length}/8</span></div>
              <input ref={referenceInput} className="reference-input" type="file" accept="image/png,image/jpeg,image/webp" multiple onChange={e => { addReferences(e.target.files); e.currentTarget.value = ''; }}/>
              <button type="button" className={`reference-dropzone ${referenceDragOver ? 'drag-over' : ''}`} disabled={references.length >= 8} onClick={() => referenceInput.current?.click()} onDragOver={e => { e.preventDefault(); setReferenceDragOver(true); }} onDragLeave={() => setReferenceDragOver(false)} onDrop={e => { e.preventDefault(); setReferenceDragOver(false); addReferences(e.dataTransfer.files); }}>
                <span className="reference-drop-icon"><ImagePlus size={22}/></span><span className="reference-drop-copy"><b>Drop reference images here</b><small>or <em>browse files</em> · PNG, JPG, WEBP · up to 20 MB each</small></span><span className="reference-drop-action"><Plus size={15}/> Add images</span>
              </button>
              {referencePreviews.length > 0 ? <div className="reference-card-grid">{referencePreviews.map((item, index) => <article className="reference-card" key={`${item.file.name}-${item.file.lastModified}-${index}`}>
                <div className="reference-card-image"><img src={item.url} alt={referenceMeta[index]?.name || `Reference ${index + 1}`}/><span className="reference-index">REF {String(index + 1).padStart(2, '0')}</span><button type="button" aria-label={`Remove ${item.file.name}`} title="Remove reference" onClick={() => { setReferences(current => current.filter((_, i) => i !== index)); setReferenceAssetIds(current => current.filter((_, i) => i !== index)); setReferenceMeta(current => current.filter((_, i) => i !== index)); }}><X size={14}/></button></div>
                <div className="reference-card-fields"><label>Reference name<input value={referenceMeta[index]?.name || ''} maxLength={48} onChange={e => updateReferenceMeta(index, { name: e.target.value })} placeholder="e.g. Jade Dragon"/></label><label>Role<select value={referenceMeta[index]?.role || 'character'} onChange={e => updateReferenceMeta(index, { role: e.target.value as ReferenceRole })}><option value="character">Character</option><option value="object">Object / Prop</option><option value="environment">Environment</option><option value="style">Visual style</option><option value="motion">Motion / Pose</option></select></label><label className="reference-notes-label">Notes <input value={referenceMeta[index]?.notes || ''} maxLength={120} onChange={e => updateReferenceMeta(index, { notes: e.target.value })} placeholder="Costume, colors, appearance…"/></label></div>
                <div className="reference-card-footer"><span>{(item.file.size / 1024 / 1024).toFixed(1)} MB</span><span className="reference-role-pill">{(referenceMeta[index]?.role || 'character').replace('_', ' ')}</span></div>
              </article>)}</div> : <div className="reference-empty-state"><Layers3 size={23}/><b>Your reference collection is empty</b><span>Add a character, creature, prop, or environment to start building visual consistency.</span></div>}
              <div className="reference-studio-foot"><span>{engineId !== 'comfyui-service' ? 'Switch to ComfyUI to use reference images. FramePack only consumes the starting image.' : modeCapability?.reference_slots > 0 ? `${modeCapability.reference_slots} reference slot(s) detected in the active ComfyUI workflow. Role labels organize your library; actual conditioning depends on the graph mapping.` : 'No reference slots are mapped in this ComfyUI workflow yet. Configure the image reference node IDs before generation.'}</span><button type="button" className="reference-clear" disabled={!references.length} onClick={() => { setReferences([]); setReferenceAssetIds([]); setReferenceMeta([]); }}>Clear all</button></div>
            </section>}
            <div className="field-block"><div className="field-title"><label>Positive prompt</label><span>Describe what you want</span></div><textarea value={prompt} onChange={e => setPrompt(e.target.value)} rows={4} placeholder="Describe the scene, subject, motion, camera, and atmosphere…"/><div className="textarea-footer"><span>Be specific about movement and camera direction.</span><button onClick={() => setPrompt('A cinematic shot, gentle camera movement, natural light, realistic details.')}><Sparkles size={13}/> Example</button></div></div>
            <div className="field-block"><div className="field-title"><label>Negative prompt</label><span>What to avoid</span></div><textarea className="negative" value={negative} onChange={e => setNegative(e.target.value)} rows={2} placeholder="Things you don't want in the result…"/></div>
            <button className="advanced-toggle" onClick={() => setAdvanced(!advanced)}><Settings2 size={16}/> Advanced settings <ChevronDown size={15} className={advanced ? 'rotate' : ''}/><span>Optional</span></button>
            {advanced && <div className="advanced-box"><div className="field-block"><label>Inference engine</label><select value={engineId} onChange={e=>setEngineId(e.target.value as 'framepack-service' | 'comfyui-service')}>{mode === 'Image to Video' && <option value="framepack-service">FramePack (legacy / optional)</option>}<option value="comfyui-service" disabled={mode === 'Image to Video' ? !modelRuntime?.generation_engines?.some((item: any) => item.id === 'comfyui-service' && item.configured) : !capabilities?.engines?.some((item: any) => item.id === 'comfyui-service' && item.supported_modes?.includes(mode === 'Video to Video' ? 'video_to_video' : 'text_to_video'))}>ComfyUI workflow {(mode === 'Text to Video' || mode === 'Video to Video' ? modeCapability?.available : modelRuntime?.generation_engines?.some((item: any) => item.id === 'comfyui-service' && item.configured)) ? '· connected' : '· configure first'}</option></select><small className="advanced-note">ComfyUI is the primary local runtime. FramePack is retained as an optional legacy connector. ComfyUI uses a separate API-format workflow for each mode. Text to Video requires a prompt node; Image to Video requires prompt and image nodes. Configure node mappings in the backend environment.</small></div><div className="advanced-controls"><label>Seed<input type="number" value={seed} onChange={e=>setSeed(e.target.value)}/></label><label>Steps<input type="number" min="1" max="100" value={steps} onChange={e=>setSteps(e.target.value)}/></label><label>CFG<input type="number" min="0" max="20" step="0.1" value={cfg} onChange={e=>setCfg(e.target.value)}/></label><label>Guidance scale<input type="number" min="0" max="30" step="0.5" value={guidanceScale} onChange={e=>setGuidanceScale(e.target.value)}/></label><label>MP4 quality (CRF)<input type="number" min="0" max="51" value={mp4Crf} onChange={e=>setMp4Crf(e.target.value)}/></label><label className="toggle-setting"><input type="checkbox" checked={teaCache} onChange={e=>setTeaCache(e.target.checked)}/> Use TeaCache</label></div><div className="advanced-note">FramePack receives its supported controls. ComfyUI receives prompt/image and any optional seed, duration, steps, and CFG values mapped in its backend environment. Other workflow values remain controlled by the ComfyUI graph.</div></div>}
          </section>
          <aside className="settings-panel"><div className="panel-heading compact"><div><span className="step">02</span><div><h2>Output settings</h2><p>Choose your video format</p></div></div></div>
            <div className="setting-field"><label htmlFor="video-duration">Duration (seconds)</label><input id="video-duration" className="duration-input" type="number" min={1} max={120} step={1} inputMode="numeric" value={duration} onChange={e => setDuration(e.target.value)} aria-describedby="duration-help" /><span id="duration-help" className="duration-help">Enter any whole number from 1 to 120 seconds.</span></div>
            <div className="setting-field"><label>Aspect ratio</label><div className="segmented">{['16:9','9:16','1:1'].map(x => <button key={x} className={ratio === x ? 'chosen' : ''} onClick={() => setRatio(x)}>{x}</button>)}</div></div>
            <div className="setting-field"><label>Resolution</label><div className="resolution-options">{['480p','720p','1080p'].map(x => <button key={x} className={resolution === x ? 'chosen' : ''} onClick={() => setResolution(x)}><b>{x}</b><span>{x === '480p' ? 'Low VRAM' : x === '720p' ? 'Balanced' : 'High memory'}</span></button>)}</div></div>
            <div className="memory-tip"><Cpu size={16}/><div><b>8 GB VRAM mode</b><span>Start with 480p. Higher resolutions may require extra memory or slower offloading.</span></div></div>
            <div className="generate-area"><button className="generate-btn" onClick={handleGenerate} disabled={busy || !['Image to Video','Text to Video','Video to Video'].includes(mode) || modeCapability?.available === false}>{busy ? <LoaderCircle className="spin" size={17}/> : <Sparkles size={17}/>} {['Image to Video','Text to Video','Video to Video'].includes(mode) ? 'Generate video' : 'Coming soon'} <ArrowUp size={16}/></button><span className="local-note"><Check size={12}/> Designed for local processing</span></div>
          </aside>
        </div>
        {notice && <div className="notice"><span>{notice}</span><button onClick={() => setNotice('')}><X size={15}/></button></div>}
        <section className="queue-section"><div className="results-heading"><div><span className="step">02</span><div><h2>Generation queue</h2><p>Jobs run one at a time through the selected local inference engine. Inference progress is indeterminate because the current FramePack connector does not expose progress callbacks.</p></div></div><div className="queue-actions"><button className="subtle-button" onClick={()=>void toggleQueue()}>{queuePaused?'Resume queue':'Pause queue'}</button><button className="subtle-button" onClick={loadQueue}>Refresh queue</button></div></div>{queuePaused && <p className="queue-paused-note">Queue paused · the active generation is allowed to finish.</p>}{queueJobs.length ? <div className="queue-list">{queueJobs.slice(0, 12).map((job:any) => <article className="queue-item" key={job.id}><div className="queue-job-main"><b>{job.settings?.prompt || 'Untitled generation'}</b><span>{job.image_name || (job.settings?.mode === 'text_to_video' ? 'Text-only prompt' : 'Starting image')} · {new Date(job.created_at).toLocaleString()}</span><small>Stage: {(job.stage || job.status || 'queued').replaceAll('_',' ')}</small>{job.progress !== null && job.progress !== undefined && <div className="queue-progress"><span style={{width:`${job.progress}%`}}/></div>}{job.status === 'running' && job.progress == null && <small>Inference running · exact percentage unavailable</small>}{job.error && <small className="queue-error">{job.error}</small>}{job.failure_hint && <small>{job.failure_hint}</small>}{job.error_type && <small>Error type: {job.error_type}</small>}{job.result?.filename && <small>Output: {job.result.filename}</small>}<details className="queue-job-details"><summary>Inspect generation settings</summary><pre>{JSON.stringify(job.settings || {}, null, 2)}</pre></details></div><span className={`queue-status ${job.status}`}>{job.status}</span><div className="queue-actions">{job.status === 'queued' && <button className="danger-button" onClick={()=>void queueAction(job,'cancel')}>Cancel</button>}{job.status === 'failed' && <button className="subtle-button" disabled={!(job.image_path || job.video_path) || job.source_cleaned} onClick={()=>void queueAction(job,'retry')}>Retry</button>}</div></article>)}</div> : <div className="utility-empty">No generation jobs yet. Submit a generation above to add the first job.</div>}<small className="queue-retention-note">Temporary source uploads for completed, failed, and cancelled jobs are cleaned after 30 days. Job history remains visible.</small></section>
        <section className="results-section"><div className="results-heading"><div><span className="step">03</span><div><h2>Your creations</h2><p>{creations.length ? `${creations.length} saved video${creations.length === 1 ? '' : 's'} · history is stored locally` : 'Generated videos will appear here.'}</p></div></div><button className="subtle-button" onClick={loadCreations}>Refresh history <ArrowUp size={14}/></button></div>{creations.length ? <div className="creation-grid">{creations.map(item => <article className="creation-card" key={item.id}><div className="creation-media">{item.start_image && <img className="creation-start-thumb" src={item.start_image} alt="Starting image"/>}<video controls playsInline src={item.video}/></div><div className="creation-card-info"><b title={item.filename}>{item.filename}</b><a href={item.video} download={item.filename}><Download size={13}/> Download MP4</a><span className="creation-path" title={item.file_path}>Saved: {item.file_path}</span><span className="creation-date">{new Date(item.created_at).toLocaleString()}</span></div></article>)}</div> : <div className="empty-results"><div className="empty-art"><div className="art-frame"><MonitorPlay size={30}/><Play size={13} className="play-mark"/></div><div className="art-spark"><Sparkles size={16}/></div></div><b>Your next creation starts here</b><span>Once you generate a video, it will show up here with its starting image, saved path, preview, and download.</span></div>}</section>
        <footer><span>LOCAL AI STUDIO <i>·</i> EARLY DEVELOPMENT BUILD</span><span>Private by design · Local-first</span></footer>
      </div>
    {activePage === 'engines' && <section className="utility-page engine-manager-page">
      <div className="utility-head"><div><span className="eyebrow">SYSTEM · INFERENCE RUNTIMES</span><h1>Engine manager</h1><p>Start, stop, inspect and troubleshoot the local engines used by your generation workflows.</p></div><button className="subtle-button" onClick={()=>void loadEngineManager()}>Refresh status</button></div>
      <div className="engine-manager-notice"><Cpu size={18}/><div><b>Safe process control</b><p>LocalAIStudio only stops processes it launched. Externally started engines are detected but never terminated. Stopping an engine waits for the active generation queue operation to finish.</p></div></div>
      <div className="telemetry-grid engine-system-grid">{engineManagerData?.system_memory ? <><div className="telemetry-card"><span>System RAM used</span><b>{(engineManagerData.system_memory.used_mb/1024).toFixed(1)} / {(engineManagerData.system_memory.total_mb/1024).toFixed(1)} GB</b><div className="telemetry-track"><i style={{width:`${engineManagerData.system_memory.percent}%`}}/></div><small>Source: {engineManagerData.system_memory.source || 'system API'}</small></div><div className="telemetry-card"><span>Available system RAM</span><b>{(engineManagerData.system_memory.available_mb/1024).toFixed(1)} GB</b></div></> : <div className="telemetry-card"><span>System RAM</span><b>Telemetry unavailable</b><small>{engineManagerData?.system_memory_error || 'Refresh engine telemetry or check backend permissions.'}</small></div>}{gpuInfo?.available ? <><div className="telemetry-card"><span>GPU / VRAM</span><b>{gpuInfo.name}</b></div><div className="telemetry-card"><span>VRAM used</span><b>{(gpuInfo.used_vram_mb/1024).toFixed(1)} / {(gpuInfo.total_vram_mb/1024).toFixed(1)} GB</b><div className="telemetry-track"><i style={{width:`${gpuInfo.used_vram_mb/gpuInfo.total_vram_mb*100}%`}}/></div></div><div className="telemetry-card"><span>GPU utilization</span><b>{gpuInfo.gpu_utilization}%</b></div></> : <div className="telemetry-card"><span>GPU telemetry</span><b>nvidia-smi unavailable</b></div>}</div>
      <div className="engine-manager-grid">{(engineManagerData?.engines || []).map((engine:any)=><article className="engine-manager-card" key={engine.id}><div className="engine-manager-card-head"><div><span className="eyebrow">INFERENCE ENGINE</span><h2>{engine.name}</h2></div><span className={`engine-state ${engine.reachable?'online':'offline'}`}>{engine.reachable?'Reachable':'Offline'}</span></div><section className="engine-config-editor"><h3>Configuration</h3><label>Local API URL<input value={engineSettings[engine.id]?.url ?? engine.url} onChange={e=>updateEngineSetting(engine.id,'url',e.target.value)} placeholder="http://127.0.0.1:7860"/></label><label>Working directory<input value={engineSettings[engine.id]?.cwd ?? ''} onChange={e=>updateEngineSetting(engine.id,'cwd',e.target.value)} placeholder={engine.id==='framepack-service'?'D:\\AI_Models\\FramePack':'Optional ComfyUI installation folder'}/><button type="button" className="subtle-button" onClick={()=>void chooseEngineFolder(engine.id)}><FolderOpen size={13}/> Browse folder</button></label><label>Launch command<input value={engineSettings[engine.id]?.command ?? ''} onChange={e=>updateEngineSetting(engine.id,'command',e.target.value)} placeholder={engine.id==='framepack-service'?'Leave blank to use the managed FramePack launcher':'Optional · configure after installing ComfyUI'}/></label><small>Leave the ComfyUI fields empty until ComfyUI is installed. Save changes before starting an engine. Folder browsing is available in the Tauri desktop app.</small></section><div className="engine-manager-readiness"><b>Runtime readiness</b><span>{engine.readiness?.summary || (engine.reachable ? 'API endpoint responds.' : 'Not checked yet.')}</span>{(engine.readiness?.checks || []).map((check:any)=><small key={check.id} className={check.ok?'readiness-ok':'readiness-warn'}>{check.ok?'✓':'!'} {check.label}: {check.detail}</small>)}</div><div className="engine-manager-stats"><div><span>Process ownership</span><b>{engine.managed?'Managed by LocalAIStudio':engine.reachable?'External process':'Not running'}</b></div><div><span>PID</span><b>{engine.pid ?? '—'}</b></div><div><span>Process RAM (tree)</span><b>{engine.process_memory_mb != null ? `${engine.process_memory_mb.toFixed(0)} MB` : '—'}</b></div><div><span>Process VRAM</span><b>{engine.process_vram_mb != null ? `${engine.process_vram_mb} MB` : 'Unavailable'}</b></div><div><span>CPU</span><b>{engine.process_cpu_percent != null ? `${engine.process_cpu_percent.toFixed(1)}%` : '—'}</b></div><div><span>Endpoint</span><b>{engine.url}</b></div><div><span>Launch command</span><b>{engine.launch_configured?'Configured':'Not configured'}</b></div></div>{engine.error && <p className="utility-error">{engine.error}</p>}<div className="engine-manager-actions"><button className="generate-btn" disabled={!!engineActionBusy || engine.reachable} onClick={()=>void manageEngine(engine.id,'start')}>{engineActionBusy===`${engine.id}:start`?'Starting…':'Start engine'}</button><button className="danger-button" disabled={!!engineActionBusy || !engine.managed} onClick={()=>void manageEngine(engine.id,'stop')}>{engineActionBusy===`${engine.id}:stop`?'Stopping…':'Stop engine'}</button><button className="subtle-button" disabled={!!engineActionBusy} onClick={()=>void testEngineConnection(engine.id)}>Test connection</button><button className="subtle-button" onClick={()=>void loadEngineLogs(engine.id)}>View logs</button></div>{engineLogs[engine.id] && <details className="engine-log-panel" open><summary>Startup log · last 100 lines</summary><pre>{engineLogs[engine.id].join('\n')}</pre></details>}</article>)}</div>
      <div className="engine-config-save"><span>Settings are saved locally and applied immediately to future engine starts. Stop a managed engine before changing its settings.</span><button className="generate-btn" disabled={engineSettingsBusy} onClick={()=>void saveEngineSettings()}>{engineSettingsBusy?'Saving…':'Save engine settings'}</button></div>
      <div className="settings-note"><b>GPU memory reporting</b><p>VRAM values come from NVIDIA telemetry and represent total device usage, not an exact per-engine allocation. Process RAM is reported only for processes launched and tracked by LocalAIStudio. Model weights may be held by child processes, so stopping a managed engine terminates its process tree where supported.</p><p>Use the Configuration fields above to edit local API URLs, working directories, and launch commands. FramePack uses the managed launcher by default when its working directory is set. ComfyUI is optional and can be configured after installation.</p></div>
    </section>}
    {activePage === 'models' && <ModelManager />}
    {activePage === 'history' && <section className="utility-page"><div className="utility-head"><div><span className="eyebrow">LIBRARY</span><h1>Generation history</h1><p>{creations.length} saved video{creations.length===1?'':'s'} · {formatBytes(historyTotalBytes)} total · organize local outputs.</p></div><button className="subtle-button" onClick={loadCreations}>Refresh</button></div><div className="history-toolbar"><input aria-label="Search generation history" value={historySearch} onChange={e=>setHistorySearch(e.target.value)} placeholder="Search filename, prompt, or saved path…"/><select aria-label="Filter by folder" value={historyFolder} onChange={e=>setHistoryFolder(e.target.value)}>{historyFolders.map(folder=><option key={folder} value={folder}>{folder}</option>)}</select><select aria-label="Sort history" value={historySort} onChange={e=>setHistorySort(e.target.value as typeof historySort)}><option value="newest">Newest first</option><option value="oldest">Oldest first</option><option value="longest">Longest duration</option><option value="shortest">Shortest duration</option></select><button className="subtle-button" onClick={()=>setSelectedCreationIds(filteredHistory.map(item=>item.id))} disabled={!filteredHistory.length}>Select visible</button><button className="subtle-button" onClick={()=>setSelectedCreationIds([])} disabled={!selectedCreationIds.length}>Clear selection</button><button className="danger-button" onClick={()=>void bulkRemoveCreations()} disabled={!selectedCreationIds.length}>Delete selected ({selectedCreationIds.length})</button><input aria-label="Destination folder" value={historyTargetFolder} onChange={e=>setHistoryTargetFolder(e.target.value)} placeholder="Folder name…"/><button className="subtle-button" onClick={()=>void moveSelectedCreations()} disabled={!selectedCreationIds.length||!historyTargetFolder.trim()}>Move selected</button></div>{filteredHistory.length ? <div className="creation-grid">{filteredHistory.map(item=><article className={`creation-card ${selectedCreationIds.includes(item.id)?'selected':''}`} key={item.id}><label className="history-select"><input type="checkbox" checked={selectedCreationIds.includes(item.id)} onChange={()=>toggleCreationSelection(item.id)}/> Select</label><div className="creation-media">{item.start_image && <img className="creation-start-thumb" src={item.start_image} alt="Starting image"/>}<video controls playsInline preload="metadata" src={item.video}/></div><div className="creation-card-info"><b title={item.filename}>{item.filename}</b><span className="history-prompt" title={item.prompt}>{item.prompt||'No prompt saved'}</span><span className="creation-date">{new Date(item.created_at).toLocaleString()} · {item.duration_seconds||'—'}s</span><span className="creation-path">{item.folder||'General'} · {item.file_size_bytes!=null?formatBytes(item.file_size_bytes):'Size unavailable'} · {(item.extension||'.mp4').toUpperCase()}</span><a href={item.video} download={item.filename}><Download size={13}/> Download MP4</a><span className="creation-path" title={item.file_path}>Saved: {item.file_path}</span><button className="danger-button" onClick={()=>removeCreation(item.id)}>Delete video</button></div></article>)}</div>:<div className="utility-empty">{creations.length?'No history items match your search.':'No saved generations yet.'}</div>}</section>}
    {activePage === 'projects' && <section className="utility-page"><div className="utility-head"><div><span className="eyebrow">WORKSPACE</span><h1>Projects</h1><p>Create and organize named project records locally.</p></div></div><div className="project-create"><h2>Create a project</h2><label>Project name<input value={projectName} onChange={e=>setProjectName(e.target.value)} placeholder="e.g. Product launch film"/></label><label>Description <span className="muted-inline">Optional</span><textarea value={projectDescription} onChange={e=>setProjectDescription(e.target.value)} rows={3} placeholder="What are you creating?"/></label><button className="generate-btn" onClick={createProject}>Create project</button>{systemError&&<p className="utility-error">{systemError}</p>}</div><div className="project-list">{projects.length?projects.map(project=><article className="project-card" key={project.id}><button className="project-open" onClick={() => openProject(project)}><div><h3>{project.name}</h3><p>{project.description||'No description'}</p><small>{project.settings ? 'Saved Generate settings · ' : ''}Created {new Date(project.created_at).toLocaleString()}</small></div><span className="project-open-hint">Open project →</span></button><button className="danger-button" onClick={()=>removeProject(project.id)}>Delete</button></article>):<div className="utility-empty">No projects yet.</div>}</div>{activeProject && <div className="project-workspace"><div className="utility-head"><div><span className="eyebrow">OPEN PROJECT</span><h2>{activeProject.name}</h2><p>{activeProject.description || 'Project workspace and saved media.'}</p></div><button className="subtle-button" onClick={() => openProject(activeProject)}>Refresh workspace</button></div><div className="project-workspace-meta"><span>{projectCreations.length} saved generation{projectCreations.length === 1 ? '' : 's'}</span><span>{projectAssets.length} project asset{projectAssets.length === 1 ? '' : 's'}</span><span>{activeProject.settings ? 'Generation settings saved' : 'No saved settings yet'}</span></div><section className="project-presets"><div className="project-assets-heading"><div><h3>Generation presets & version history</h3><p>Save named snapshots of prompts and generation settings. Restore any snapshot or remove old ones.</p></div><div className="preset-create"><input aria-label="Preset name" value={presetName} onChange={e=>setPresetName(e.target.value)} placeholder="e.g. Cinematic 16:9 · 25 steps"/><button className="subtle-button" disabled={presetBusy} onClick={()=>void saveGenerationPreset()}><Plus size={14}/>{presetBusy?'Saving…':'Save preset'}</button></div></div>{projectPresets.length ? <div className="preset-list">{projectPresets.map((preset:any)=><article className="preset-card" key={preset.id}><div className="preset-card-info"><b>{preset.name}</b><span>{new Date(preset.created_at).toLocaleString()}</span><small>{preset.settings?.mode || 'Image to Video'} · {preset.settings?.duration_seconds || 5}s · {preset.settings?.aspect_ratio || '16:9'} · {preset.settings?.resolution || '480p'}</small><p>{preset.settings?.prompt || 'No prompt saved'}</p></div><div className="preset-actions"><button className="subtle-button" onClick={()=>void restoreGenerationPreset(preset)}>Restore</button><button className="danger-button" onClick={()=>void deleteGenerationPreset(preset)}>Delete</button></div></article>)}</div> : <div className="utility-empty">No presets yet. Save the current Generate setup to create the first version.</div>}</section><section className="project-assets"><div className="project-assets-heading"><div><h3>Project assets</h3><p>Keep source images, reference videos, and other media organized with this project.</p></div><div className="project-assets-upload"><input aria-label="Asset folder" value={assetFolder} onChange={e=>setAssetFolder(e.target.value)} placeholder="Folder name"/><input ref={assetInput} type="file" accept="image/png,image/jpeg,image/webp,image/gif,video/mp4,video/quicktime,video/webm" multiple hidden onChange={e=>uploadProjectAssets(e.target.files)}/><button className="subtle-button" disabled={assetBusy} onClick={()=>assetInput.current?.click()}><Upload size={14}/>{assetBusy?'Uploading…':'Add assets'}</button></div></div>{projectAssets.length ? <div className="project-assets-grid">{projectAssets.map((asset:any)=><article className="project-asset-card" key={asset.id}><div className="project-asset-preview">{asset.content_type?.startsWith('image/')?<img src={asset.url} alt={asset.name}/>:<video src={asset.url} controls/>}</div><div className="project-asset-info"><b title={asset.name}>{asset.name}</b><span>{asset.folder || 'General'} · {(asset.size_bytes/1024/1024).toFixed(1)} MB</span><div className="project-asset-actions"><button onClick={()=>{const name=window.prompt('Rename asset',asset.name);if(name?.trim())void updateProjectAsset(asset,{name:name.trim()});}}>Rename</button><button onClick={()=>{const folder=window.prompt('Move to folder',asset.folder||'General');if(folder!==null)void updateProjectAsset(asset,{folder});}}>Move</button><button className="danger-button" onClick={()=>void deleteProjectAsset(asset)}>Remove</button></div></div></article>)}</div>:<div className="utility-empty">No assets yet. Add source images or reference videos to this project.</div>}</section>{projectCreations.length ? <div className="creation-grid">{projectCreations.map(item => <article className="creation-card" key={item.id}><div className="creation-media">{item.start_image && <img className="creation-start-thumb" src={item.start_image} alt="Project source image"/>}<video controls playsInline src={item.video}/></div><div className="creation-card-info"><b>{item.filename}</b><a href={item.video} download={item.filename}><Download size={13}/> Download MP4</a>{item.source_video && <a href={item.source_video} download>View source clip</a>}<span className="creation-path">{item.prompt}</span><span className="creation-date">{new Date(item.created_at).toLocaleString()}</span></div></article>)}</div> : <div className="utility-empty">No generated media saved to this project yet. Generate a video, then use Save to Project in the Generate tab.</div>}<button className="generate-btn" onClick={() => { setActivePage('generate'); setNotice(`Continue working on “${activeProject.name}”.`); }}>Continue in Generate</button></div>}</section>}
    {activePage === 'settings' && <section className="utility-page"><div className="utility-head"><div><span className="eyebrow">SYSTEM</span><h1>Settings & hardware</h1><p>Live NVIDIA telemetry, refreshed every three seconds.</p></div><button className="subtle-button" onClick={loadGpu}>Refresh</button></div>{modelRuntime?.local_profile && <section className="generation-engine-card"><div className="engine-card-main"><div className="engine-card-icon"><Cpu size={18}/></div><div><b>{modelRuntime.local_profile.label} · Local-first profile</b><span>Primary runtime: ComfyUI · FramePack: optional</span></div></div><p>Recommended defaults: {modelRuntime.local_profile.default_resolution}, batch size {modelRuntime.local_profile.batch_size}, one video model at a time.</p><small className="advanced-note">{modelRuntime.local_profile.notes}</small><small className="advanced-note">Memory strategy: {modelRuntime.local_profile.memory_strategy.join(' · ')}.</small></section>}<div className="telemetry-grid">{gpuInfo?.available?<><div className="telemetry-card"><span>GPU</span><b>{gpuInfo.name}</b></div><div className="telemetry-card"><span>GPU utilization</span><b>{gpuInfo.gpu_utilization}%</b><div className="telemetry-track"><i style={{width:`${gpuInfo.gpu_utilization}%`}}/></div></div><div className="telemetry-card"><span>VRAM used</span><b>{(gpuInfo.used_vram_mb/1024).toFixed(1)} / {(gpuInfo.total_vram_mb/1024).toFixed(1)} GB</b><div className="telemetry-track"><i style={{width:`${Math.min(100,gpuInfo.used_vram_mb/gpuInfo.total_vram_mb*100)}%`}}/></div></div><div className="telemetry-card"><span>Free VRAM</span><b>{(gpuInfo.free_vram_mb/1024).toFixed(1)} GB</b></div><div className="telemetry-card"><span>Temperature</span><b>{gpuInfo.temperature_c} °C</b></div><div className="telemetry-card"><span>CUDA</span><b>{gpuInfo.cuda_available?`Available · ${gpuInfo.cuda||''}`:'Not detected by backend Python'}</b></div></>:<div className="utility-empty">NVIDIA telemetry unavailable. Check backend and nvidia-smi.</div>}</div><section className="workflow-profiles"><div className="project-assets-heading"><div><h2>Workflow profiles</h2><p>Save reusable prompt and generation configurations. Profiles are stored locally and can be exported or imported as JSON.</p></div><div className="profile-transfer"><input ref={profileImportInput} type="file" accept="application/json,.json" hidden onChange={e=>void importGenerationProfiles(e.target.files?.[0])}/><button className="subtle-button" onClick={()=>profileImportInput.current?.click()}><Upload size={14}/> Import JSON</button></div></div><div className="profile-create"><label>Profile name<input value={profileName} onChange={e=>setProfileName(e.target.value)} placeholder="e.g. Cinematic dragon action"/></label><label>Description<input value={profileDescription} onChange={e=>setProfileDescription(e.target.value)} placeholder="Optional notes about this workflow"/></label><button className="generate-btn" disabled={profileBusy} onClick={()=>void saveGenerationProfile()}>{profileBusy?'Saving…':'Save current Generate setup'}</button></div>{generationProfiles.length ? <div className="profile-list">{generationProfiles.map(profile=><article className="profile-card" key={profile.id}><div><b>{profile.name}</b><p>{profile.description || 'No description'}</p><small>{profile.settings?.mode || 'Image to Video'} · {profile.settings?.duration_seconds || 5}s · {profile.settings?.aspect_ratio || '16:9'} · {profile.settings?.resolution || '480p'} · {profile.settings?.steps || 25} steps · {profile.settings?.model_library_preference_id ? `Library preference: ${profile.settings.model_library_preference_id}` : 'No library preference'}</small><p className="profile-prompt">{profile.settings?.prompt || 'No prompt saved'}</p></div><div className="profile-actions"><button className="subtle-button" onClick={()=>applyGenerationProfile(profile)}>Apply</button><button className="subtle-button" onClick={()=>exportGenerationProfile(profile)}>Export</button><button className="danger-button" onClick={()=>void deleteGenerationProfile(profile)}>Delete</button></div></article>)}</div> : <div className="utility-empty">No workflow profiles yet. Save your current Generate setup to create one.</div>}</section><div className="settings-note"><b>Workflow availability</b><p>LocalAIStudio is designed around four beginner-friendly workflows: Image to Video, Text to Video, Video to Video, and Video Upscaling. Availability is checked against the installed adapters. Image to Video is integrated through FramePack and ComfyUI. Text to Video is integrated through a separate ComfyUI API workflow. Video to Video is available when a dedicated ComfyUI graph is configured; Upscaling remains unavailable until a dedicated upscaling adapter is implemented. For Text to Video, duration, aspect ratio, and resolution are passed only when their ComfyUI node mappings are configured; otherwise the workflow graph controls those values.</p><p>ComfyUI Image-to-Video setup uses COMFYUI_WORKFLOW_FILE plus prompt and image node mappings. Text-to-Video uses COMFYUI_TEXT_WORKFLOW_FILE and COMFYUI_TEXT_PROMPT_NODE_ID. Video-to-Video uses COMFYUI_VIDEO_WORKFLOW_FILE, source-video and prompt node mappings, and optional reference-image node mappings. Export each graph in ComfyUI API format, not regular UI workflow format.</p></div></section>}

    </main>
  </div>;
}

export default App;
