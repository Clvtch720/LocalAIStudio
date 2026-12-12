import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, CircleArrowDown, Cpu, Database, Download, HardDrive, LoaderCircle, RefreshCw, ShieldCheck, Trash2, Zap } from 'lucide-react';

const API = 'http://127.0.0.1:8765/api/v1/models';
type CatalogModel = { id: string; name: string; category: string; description: string; status: string; vram_label: string; download_enabled: boolean; source: string };
type InstalledModel = { model_id: string; name: string; path: string; size_bytes: number; file_count: number; active: boolean };
type DownloadJob = { job_id: string; repo_id: string; status: string; message: string; local_path: string };
type Storage = { directory: string; free_bytes: number; total_bytes: number; installed_count: number; active_model_id: string | null };
type CompatibilityModel = { model_id: string; name: string; modes: string[]; estimated_vram_min_gb: number; estimated_vram_max_gb: number; recommended_system_ram_gb: number; status: string; reason: string; caveat: string; estimated_only: boolean; adapter_available: boolean };
type Compatibility = { gpu: { available: boolean; name?: string; total_vram_gb?: number; used_vram_gb?: number; free_vram_gb?: number }; system_ram_gb: number | null; models: CompatibilityModel[]; disclaimer: string };
const bytes = (n: number) => n >= 1024 ** 3 ? `${(n / 1024 ** 3).toFixed(1)} GB` : `${(n / 1024 ** 2).toFixed(0)} MB`;

export default function ModelManager() {
  const [catalog, setCatalog] = useState<CatalogModel[]>([]);
  const [installed, setInstalled] = useState<InstalledModel[]>([]);
  const [jobs, setJobs] = useState<DownloadJob[]>([]);
  const [storage, setStorage] = useState<Storage | null>(null);
  const [compatibility, setCompatibility] = useState<Compatibility | null>(null);
  const [repoId, setRepoId] = useState('');
  const [token, setToken] = useState('');
  const [accepted, setAccepted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    try {
      const [c, i, j, s, cp] = await Promise.all([
        fetch(`${API}/catalog`), fetch(`${API}/installed`), fetch(`${API}/downloads`), fetch(`${API}/storage`), fetch(`${API}/compatibility`),
      ]);
      if (![c, i, j, s, cp].every(r => r.ok)) throw new Error('Model API returned an error. Is the LocalAIStudio backend running?');
      const [cd, id, jd, sd, cpd] = await Promise.all([c.json(), i.json(), j.json(), s.json(), cp.json()]);
      setCatalog(cd.models); setInstalled(id.models); setJobs(jd.jobs); setStorage(sd); setCompatibility(cpd); setError('');
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not connect to model manager.'); }
  }, []);

  useEffect(() => { void refresh(); const timer = window.setInterval(() => void refresh(), 3000); return () => window.clearInterval(timer); }, [refresh]);

  async function startDownload() {
    setBusy(true); setError(''); setNotice('');
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token.trim()) headers.Authorization = `Bearer ${token.trim()}`;
      const response = await fetch(`${API}/downloads`, { method: 'POST', headers, body: JSON.stringify({ repo_id: repoId, accept_license: accepted }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not start download.');
      setNotice(`Download queued for ${data.repo_id}.`); setRepoId(''); setToken(''); setAccepted(false); await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : 'Download failed to start.'); }
    finally { setBusy(false); }
  }

  async function activate(modelId: string) {
    setError(''); setNotice('');
    try {
      const r = await fetch(`${API}/activate`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ model_id: modelId }) });
      const d = await r.json(); if (!r.ok) throw new Error(d.detail || 'Could not select model.');
      setNotice(d.message); await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not activate model.'); }
  }

  async function remove(modelId: string) {
    if (!window.confirm(`Remove ${modelId} from D:\\AI_Models? This permanently deletes its downloaded files.`)) return;
    setError(''); setNotice('');
    try {
      const r = await fetch(`${API}/installed/${encodeURIComponent(modelId)}`, { method: 'DELETE' });
      const d = await r.json(); if (!r.ok) throw new Error(d.detail || 'Could not remove model.');
      setNotice(`Removed ${modelId}.`); await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not remove model.'); }
  }

  return <div className="model-manager-page">
    <div className="model-page-heading"><div><div className="eyebrow">LOCAL MODEL LIBRARY</div><h1>Model manager</h1><p>Browse candidates, manage downloads, and organize your local model files.</p></div><button className="subtle-button" onClick={() => void refresh()}><RefreshCw size={15}/> Refresh</button></div>
    {error && <div className="model-alert error"><AlertCircle size={17}/>{error}</div>}
    {notice && <div className="model-alert success"><CheckCircle2 size={17}/>{notice}</div>}

    <div className="model-storage-card">
      <div className="storage-icon"><HardDrive size={21}/></div>
      <div className="storage-copy"><span>MODEL STORAGE LOCATION</span><b>{storage?.directory || 'D:\\AI_Models'}</b><small>{storage ? `${storage.installed_count} installed model(s) · ${bytes(storage.free_bytes)} free on this drive` : 'Connecting to local backend…'}</small></div>
      <div className="storage-right"><span>DISK SPACE FREE</span><b>{storage ? bytes(storage.free_bytes) : '—'}</b></div>
    </div>

    <div className="model-section-heading"><div><h2>Model catalog</h2><p>Initial candidates for the RTX 5060 8GB development target.</p></div><span className="catalog-count">{catalog.length} candidates</span></div>
    <div className="model-catalog-grid">{catalog.map(model => <article className="model-card" key={model.id}>
      <div className="model-card-top"><div className="model-type-icon"><Database size={19}/></div><span className="planned-tag">Adapter planned</span></div>
      <h3>{model.name}</h3><p>{model.description}</p>
      <div className="model-meta"><span><Cpu size={13}/>{model.vram_label}</span><span>{model.category.replaceAll('_', ' ')}</span></div>
      <div className="model-card-foot"><span className="model-source">{model.source}</span><button disabled title="Download becomes available after the model's source, license, and inference adapter are verified."><Download size={14}/> Not available yet</button></div>
    </article>)}</div>

    <div className="model-section-heading download-heading"><div><h2>Hardware compatibility</h2><p>Planning estimates for this PC; not benchmarked model requirements.</p></div><span className="catalog-count">{compatibility?.gpu?.name || 'Checking GPU'}</span></div>
    <div className="model-list">
      <div className="model-list-row"><div className="model-list-icon"><Cpu size={17}/></div><div className="model-list-main"><b>{compatibility?.gpu?.name || 'GPU telemetry unavailable'}</b><span>{compatibility?.gpu?.total_vram_gb ? `${compatibility.gpu.total_vram_gb.toFixed(1)} GB VRAM · ${compatibility.gpu.free_vram_gb?.toFixed(1)} GB currently free` : 'Check NVIDIA driver and nvidia-smi'}</span></div><span className="job-status completed">{compatibility?.system_ram_gb ? `${compatibility.system_ram_gb} GB RAM` : 'RAM unknown'}</span></div>
      {compatibility?.models.map(model => <div className="model-list-row" key={model.model_id}><div className="model-list-icon"><Database size={17}/></div><div className="model-list-main"><b>{model.name}</b><span>Estimated VRAM: {model.estimated_vram_min_gb}–{model.estimated_vram_max_gb} GB · System RAM planning target: {model.recommended_system_ram_gb} GB · {model.reason}</span><small>{model.caveat} Adapter: not integrated.</small></div><span className={`job-status ${model.status === 'incompatible' ? 'failed' : model.status === 'limited' ? 'downloading' : 'completed'}`}>{model.status.replaceAll('_', ' ')}</span></div>)}
      <div className="model-footnote">{compatibility?.disclaimer || 'Compatibility estimates unavailable.'}</div>
    </div>

    <div className="model-section-heading download-heading"><div><h2>Download from Hugging Face</h2><p>Import a repository you have checked and have permission to use.</p></div></div>
    <div className="model-download-panel">
      <div className="download-panel-intro"><div className="download-icon"><CircleArrowDown size={20}/></div><div><b>Repository download</b><span>Downloads safe-weight and configuration file types into your model library.</span></div></div>
      <label>Hugging Face repository ID</label>
      <input value={repoId} onChange={e => setRepoId(e.target.value)} placeholder="owner/model-repository" spellCheck={false}/>
      <label>Access token <span className="optional-label">Optional · for gated/private repositories</span></label>
      <input type="password" value={token} onChange={e => setToken(e.target.value)} placeholder="hf_… (used for this download only)" autoComplete="off"/>
      <label className="license-check"><input type="checkbox" checked={accepted} onChange={e => setAccepted(e.target.checked)}/><span>I have reviewed and accept the repository's license and access terms.</span></label>
      <div className="download-warning"><ShieldCheck size={16}/><span>Downloads are not automatically trusted or made generation-ready. Review licenses and model documentation. Python code and common pickle/checkpoint formats are excluded by the initial safe-file filter.</span></div>
      <button className="model-download-button" disabled={busy || !repoId.trim() || !accepted} onClick={() => void startDownload()}>{busy ? <LoaderCircle className="spin" size={16}/> : <Download size={16}/>} Start download</button>
    </div>

    <div className="model-section-heading download-heading"><div><h2>Downloads</h2><p>Background download jobs and their current status.</p></div></div>
    <div className="model-list">{jobs.length ? jobs.slice().reverse().map(job => <div className="model-list-row" key={job.job_id}><div className="model-list-icon"><Download size={17}/></div><div className="model-list-main"><b>{job.repo_id}</b><span>{job.message}</span></div><span className={`job-status ${job.status}`}>{job.status}</span></div>) : <div className="model-empty">No downloads yet.</div>}</div>

    <div className="model-section-heading download-heading"><div><h2>Installed models</h2><p>Files found in your model storage directory.</p></div><span className="catalog-count">{installed.length} installed</span></div>
    <div className="model-list">{installed.length ? installed.map(model => <div className="model-list-row" key={model.model_id}><div className="model-list-icon"><Database size={17}/></div><div className="model-list-main"><b>{model.name}</b><span>{bytes(model.size_bytes)} · {model.file_count} files · {model.path}</span></div>{model.active ? <span className="active-model-tag"><Zap size={12}/> Selected</span> : <button className="small-outline-button" onClick={() => void activate(model.model_id)}>Select</button>}<button className="remove-model-button" title="Remove model" onClick={() => void remove(model.model_id)}><Trash2 size={15}/></button></div>) : <div className="model-empty">No installed models found. Your model files will appear here after a download completes.</div>}</div>
    <div className="model-footnote">Selecting a model records your preferred model; it does not load weights into VRAM. Actual generation will be enabled when its model-specific inference adapter is integrated.</div>
  </div>;
}
