import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Building2,
  CheckCircle2,
  Cpu,
  Database,
  Globe,
  Layers,
  Mail,
  MessageSquare,
  Play,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Target,
  TrendingUp,
  WifiOff,
} from 'lucide-react';
import { apiRequest, Product, Prospect } from './api';

type Tab =
  | 'business'
  | 'products'
  | 'prospects'
  | 'pipeline'
  | 'outreach'
  | 'replies'
  | 'system';

const TIER_STYLES: Record<string, string> = {
  hot: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
  warm: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  cold: 'bg-slate-600/30 text-slate-300 border-slate-500/40',
  unscored: 'bg-slate-800 text-slate-400 border-slate-700',
};

const INTENT_STYLES: Record<string, string> = {
  interested: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
  pricing_question: 'bg-sky-500/20 text-sky-300 border-sky-500/40',
  objection: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  timing_later: 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40',
  wrong_person: 'bg-purple-500/20 text-purple-300 border-purple-500/40',
  out_of_office: 'bg-slate-600/30 text-slate-300 border-slate-500/40',
  not_interested: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
};

export default function App() {
  const [tab, setTab] = useState<Tab>('business');
  const [status, setStatus] = useState<any>(null);
  const [hardware, setHardware] = useState<any>(null);
  const [business, setBusiness] = useState<any>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [activeProductId, setActiveProductId] = useState<string>('');
  const [prospects, setProspects] = useState<Prospect[]>([]);
  const [selectedProspectId, setSelectedProspectId] = useState<string>('');
  const [selectedProspectDetail, setSelectedProspectDetail] = useState<Prospect | null>(null);
  const [drafts, setDrafts] = useState<any[]>([]);
  const [conversations, setConversations] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [logSummary, setLogSummary] = useState<any>(null);
  const [queueTasks, setQueueTasks] = useState<any[]>([]);

  const [busyKey, setBusyKey] = useState<string>('');
  const [toast, setToast] = useState<{ kind: 'ok' | 'warn' | 'err'; text: string } | null>(null);

  // Forms
  const [bizCompany, setBizCompany] = useState('');
  const [bizWebsite, setBizWebsite] = useState('');
  const [bizDocTitle, setBizDocTitle] = useState('');
  const [bizDocContent, setBizDocContent] = useState('');

  const [newProdName, setNewProdName] = useState('');
  const [newProdTagline, setNewProdTagline] = useState('');
  const [newProdDesc, setNewProdDesc] = useState('');
  const [newProdPricing, setNewProdPricing] = useState('');
  const [newProdOffer, setNewProdOffer] = useState('');
  const [newProdBenefits, setNewProdBenefits] = useState('');

  const [webUrl, setWebUrl] = useState('');
  const [webMethod, setWebMethod] = useState<'beautifulsoup4' | 'playwright' | 'scrapy'>('beautifulsoup4');
  const [newNoteTitle, setNewNoteTitle] = useState('');
  const [newNoteBody, setNewNoteBody] = useState('');

  const [newProspCompany, setNewProspCompany] = useState('');
  const [newProspDomain, setNewProspDomain] = useState('');
  const [newProspIndustry, setNewProspIndustry] = useState('');
  const [newProspSize, setNewProspSize] = useState('');
  const [newProspContact, setNewProspContact] = useState('');
  const [newProspTitle, setNewProspTitle] = useState('');
  const [newProspEmail, setNewProspEmail] = useState('');

  const notify = (kind: 'ok' | 'warn' | 'err', text: string) => {
    setToast({ kind, text });
    window.setTimeout(() => setToast(null), 6500);
  };

  const loadCore = useCallback(async () => {
    try {
      const [st, hw, biz, prods, lg, q] = await Promise.all([
        apiRequest('/api/system/status'),
        apiRequest('/api/system/hardware'),
        apiRequest('/api/business'),
        apiRequest('/api/products'),
        apiRequest('/api/system/logs?limit=100'),
        apiRequest('/api/system/queue'),
      ]);
      setStatus(st.data);
      setHardware(hw.data);
      setBusiness(biz.data.business);
      if (biz.data.business) {
        setBizCompany(biz.data.business.company_name || '');
        setBizWebsite(biz.data.business.website || '');
      }
      const prodList: Product[] = prods.data.products || [];
      setProducts(prodList);
      setActiveProductId((prev) => {
        if (prev && prodList.some((p) => p.id === prev)) return prev;
        return prodList[0]?.id || '';
      });
      setLogs(lg.data.logs || []);
      setLogSummary(lg.data.summary || null);
      setQueueTasks(q.data.tasks || []);
    } catch (e: any) {
      notify('err', e.message || 'Failed to load local backend');
    }
  }, []);

  const loadProductScoped = useCallback(async (productId: string) => {
    if (!productId) return;
    try {
      const [pr, dr, cv] = await Promise.all([
        apiRequest(`/api/prospects?product_id=${encodeURIComponent(productId)}`),
        apiRequest(`/api/drafts?product_id=${encodeURIComponent(productId)}`),
        apiRequest(`/api/conversations?product_id=${encodeURIComponent(productId)}`),
      ]);
      const pList: Prospect[] = pr.data.prospects || [];
      setProspects(pList);
      setSelectedProspectId((prev) => {
        if (prev && pList.some((p) => p.id === prev)) return prev;
        return pList[0]?.id || '';
      });
      setDrafts(dr.data.drafts || []);
      setConversations(cv.data.conversations || []);
    } catch (e: any) {
      notify('err', e.message);
    }
  }, []);

  const loadProspectDetail = useCallback(async (prospectId: string, productId: string) => {
    if (!prospectId) {
      setSelectedProspectDetail(null);
      return;
    }
    try {
      const res = await apiRequest(
        `/api/prospects/${encodeURIComponent(prospectId)}?product_id=${encodeURIComponent(productId)}`
      );
      setSelectedProspectDetail(res.data.prospect);
    } catch {
      setSelectedProspectDetail(null);
    }
  }, []);

  useEffect(() => {
    loadCore();
  }, [loadCore]);

  useEffect(() => {
    if (activeProductId) loadProductScoped(activeProductId);
  }, [activeProductId, loadProductScoped]);

  useEffect(() => {
    if (selectedProspectId && activeProductId) {
      loadProspectDetail(selectedProspectId, activeProductId);
    }
  }, [selectedProspectId, activeProductId, loadProspectDetail]);

  const activeProduct = products.find((p) => p.id === activeProductId) || null;
  const ollamaOnline = Boolean(status?.ollama?.available && status?.ollama?.active_model_installed);

  // ── Actions ────────────────────────────────────────────────────────────

  async function runAction(key: string, fn: () => Promise<void>) {
    setBusyKey(key);
    try {
      await fn();
    } catch (e: any) {
      notify('err', e.message || 'Operation failed');
    } finally {
      setBusyKey('');
    }
  }

  const handleSaveBusinessDoc = () =>
    runAction('save_biz', async () => {
      const existingDocs = business?.raw_documents || [];
      const nextDocs =
        bizDocTitle.trim() && bizDocContent.trim()
          ? [...existingDocs, { title: bizDocTitle.trim(), content: bizDocContent.trim() }]
          : existingDocs;
      await apiRequest('/api/business', {
        method: 'PUT',
        body: JSON.stringify({
          id: business?.id,
          company_name: bizCompany || 'My Company',
          website: bizWebsite,
          raw_documents: nextDocs,
        }),
      });
      setBizDocTitle('');
      setBizDocContent('');
      await loadCore();
      notify('ok', 'Saved company info locally in SQLite.');
    });

  const handleGenerateBusinessProfile = () =>
    runAction('gen_biz', async () => {
      const res = await apiRequest('/api/business/generate', { method: 'POST' });
      await loadCore();
      if (res.status === 202) {
        notify('warn', `Ollama unavailable — queued task ${res.data.queued_task_id} (no cloud fallback).`);
      } else {
        notify('ok', `Generated Business Profile locally via ${res.data.model_used}.`);
      }
    });

  const handleCreateProduct = () =>
    runAction('create_prod', async () => {
      if (!newProdName.trim()) return;
      const res = await apiRequest('/api/products', {
        method: 'POST',
        body: JSON.stringify({
          business_profile_id: business?.id || '',
          name: newProdName.trim(),
          tagline: newProdTagline.trim(),
          description: newProdDesc.trim(),
          pricing: newProdPricing.trim(),
          offer_entry: newProdOffer.trim(),
          key_benefits: newProdBenefits
            .split('\n')
            .map((s) => s.trim())
            .filter(Boolean),
        }),
      });
      setNewProdName('');
      setNewProdTagline('');
      setNewProdDesc('');
      setNewProdPricing('');
      setNewProdOffer('');
      setNewProdBenefits('');
      await loadCore();
      setActiveProductId(res.data.product.id);
      notify('ok', `Created product "${res.data.product.name}".`);
    });

  const handleGenerateICP = (productId: string) =>
    runAction(`icp_${productId}`, async () => {
      const res = await apiRequest(`/api/products/${encodeURIComponent(productId)}/generate-icp`, {
        method: 'POST',
      });
      await loadCore();
      if (res.status === 202) {
        notify('warn', `Ollama unavailable — queued ICP task ${res.data.queued_task_id}.`);
      } else {
        notify('ok', `Generated product-specific ICP & local embedding via ${res.data.model_used}.`);
      }
    });

  const handleProspectWorkflow = (prospectId: string, step: string) =>
    runAction(`wf_${prospectId}_${step}`, async () => {
      if (!activeProductId) return;
      const res = await apiRequest(`/api/workflows/prospect/${step}`, {
        method: 'POST',
        body: JSON.stringify({ product_id: activeProductId, prospect_id: prospectId }),
      });
      await Promise.all([
        loadCore(),
        loadProductScoped(activeProductId),
        loadProspectDetail(prospectId, activeProductId),
      ]);
      if (res.status === 202) {
        notify(
          'warn',
          `Ollama offline: deterministic fallback applied & task ${res.data.queued_task_id} queued (zero cloud fallback).`
        );
      } else {
        notify('ok', `Completed local AI "${step}" workflow via ${res.data.model_used}.`);
      }
    });

  const handleDeterministicScoreAll = () =>
    runAction('det_score_all', async () => {
      if (!activeProductId) return;
      await apiRequest(`/api/workflows/deterministic-score/${encodeURIComponent(activeProductId)}`, {
        method: 'POST',
      });
      await loadProductScoped(activeProductId);
      if (selectedProspectId) await loadProspectDetail(selectedProspectId, activeProductId);
      notify('ok', 'Scored all prospects deterministically using rules + local Sentence-Transformers (no LLM required).');
    });

  const handleAddProspect = () =>
    runAction('add_prospect', async () => {
      if (!newProspCompany.trim()) return;
      const res = await apiRequest('/api/prospects', {
        method: 'POST',
        body: JSON.stringify({
          company_name: newProspCompany.trim(),
          domain: newProspDomain.trim(),
          website: newProspDomain.trim() ? `https://${newProspDomain.trim()}` : '',
          industry: newProspIndustry.trim(),
          company_size: newProspSize.trim(),
          contact_name: newProspContact.trim(),
          contact_title: newProspTitle.trim(),
          contact_email: newProspEmail.trim(),
          source: 'manual_local_entry',
        }),
      });
      setNewProspCompany('');
      setNewProspDomain('');
      setNewProspIndustry('');
      setNewProspSize('');
      setNewProspContact('');
      setNewProspTitle('');
      setNewProspEmail('');
      await loadProductScoped(activeProductId);
      setSelectedProspectId(res.data.prospect.id);
      notify('ok', `Added prospect "${res.data.prospect.company_name}" locally.`);
    });

  const handleAddLocalDoc = () =>
    runAction('add_doc', async () => {
      if (!selectedProspectId || !newNoteTitle.trim() || !newNoteBody.trim()) return;
      await apiRequest(`/api/prospects/${encodeURIComponent(selectedProspectId)}/documents`, {
        method: 'POST',
        body: JSON.stringify({
          title: newNoteTitle.trim(),
          raw_text: newNoteBody.trim(),
          collector_type: 'local_manual_note',
        }),
      });
      setNewNoteTitle('');
      setNewNoteBody('');
      await Promise.all([
        loadProductScoped(activeProductId),
        loadProspectDetail(selectedProspectId, activeProductId),
      ]);
      notify('ok', 'Stored local prospect document in SQLite.');
    });

  const handleWebCollect = () =>
    runAction('web_collect', async () => {
      if (!selectedProspectId || !webUrl.trim()) return;
      await apiRequest(`/api/prospects/${encodeURIComponent(selectedProspectId)}/collect-web`, {
        method: 'POST',
        body: JSON.stringify({ url: webUrl.trim(), method: webMethod }),
      });
      setWebUrl('');
      await Promise.all([
        loadProductScoped(activeProductId),
        loadProspectDetail(selectedProspectId, activeProductId),
      ]);
      notify('ok', `Collected public page via ${webMethod} and saved snapshot locally for offline AI.`);
    });

  const handleClassifyReply = (convId: string) =>
    runAction(`reply_${convId}`, async () => {
      const res = await apiRequest(`/api/conversations/${encodeURIComponent(convId)}/classify`, {
        method: 'POST',
      });
      await Promise.all([loadCore(), loadProductScoped(activeProductId)]);
      if (res.status === 202) {
        notify(
          'warn',
          `Ollama offline: deterministic reply triage saved & task ${res.data.queued_task_id} queued.`
        );
      } else {
        notify('ok', `Classified reply as "${res.data.classification?.classified_intent}" via local Ollama.`);
      }
    });

  const handleSwitchProfile = (profile: string, model?: string) =>
    runAction(`cfg_${profile}`, async () => {
      await apiRequest('/api/system/config', {
        method: 'POST',
        body: JSON.stringify({ profile, model }),
      });
      await loadCore();
      notify('ok', `Switched local configuration to ${profile}${model ? ` (${model})` : ''}.`);
    });

  const handleSwitchModel = (model: string) =>
    runAction(`model_${model}`, async () => {
      await apiRequest('/api/system/config', {
        method: 'POST',
        body: JSON.stringify({ model }),
      });
      await loadCore();
      notify('ok', `Active local Ollama model set to ${model}.`);
    });

  const handleProcessQueue = () =>
    runAction('process_queue', async () => {
      const res = await apiRequest('/api/system/queue/process', { method: 'POST' });
      await Promise.all([loadCore(), loadProductScoped(activeProductId)]);
      if (!res.data.ollama_ready) {
        notify('warn', `Ollama still unavailable: ${res.data.error}`);
      } else {
        notify('ok', `Queue processed: ${res.data.completed} completed, ${res.data.remaining_queued} remaining.`);
      }
    });

  const handleSeedDemo = () =>
    runAction('seed_demo', async () => {
      await apiRequest('/api/system/seed', { method: 'POST' });
      await loadCore();
      if (activeProductId) await loadProductScoped(activeProductId);
      notify('ok', 'Loaded multi-product local demo dataset.');
    });

  const handleDraftStatus = (draftId: string, nextStatus: string) =>
    runAction(`draft_${draftId}`, async () => {
      await apiRequest(`/api/drafts/${encodeURIComponent(draftId)}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: nextStatus }),
      });
      await loadProductScoped(activeProductId);
      notify('ok', `Draft marked as "${nextStatus}".`);
    });

  const navItems: Array<{ id: Tab; label: string; icon: React.ReactNode }> = [
    { id: 'business', label: '1. Business Profile', icon: <Building2 className="w-4 h-4" /> },
    { id: 'products', label: '2. Products & ICP', icon: <Layers className="w-4 h-4" /> },
    { id: 'prospects', label: '3. Prospects & Research', icon: <Target className="w-4 h-4" /> },
    { id: 'pipeline', label: '4. Scored Pipeline', icon: <TrendingUp className="w-4 h-4" /> },
    { id: 'outreach', label: '5. Outreach Studio', icon: <Mail className="w-4 h-4" /> },
    { id: 'replies', label: '6. Reply Triage', icon: <MessageSquare className="w-4 h-4" /> },
    { id: 'system', label: '7. System & Audit Logs', icon: <Cpu className="w-4 h-4" /> },
  ];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Top Status Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-900/95 backdrop-blur px-5 py-3">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-white shadow">
              H
            </div>
            <div>
              <h1 className="text-base font-semibold tracking-tight text-white">
                Harvey Local AI Sales Agent
              </h1>
              <p className="text-xs text-slate-400">
                Multi-Product • 100% Local Ollama + LangGraph + SQLite • $0.00 LLM Cost
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {/* Active Product Switcher */}
            <div className="flex items-center gap-2 bg-slate-800 border border-slate-700 rounded-lg px-2.5 py-1.5">
              <span className="text-xs text-slate-400">Active Product:</span>
              <select
                value={activeProductId}
                onChange={(e) => setActiveProductId(e.target.value)}
                className="bg-transparent text-sm font-medium text-indigo-300 focus:outline-none"
              >
                {products.map((p) => (
                  <option key={p.id} value={p.id} className="bg-slate-900 text-slate-100">
                    {p.name}
                  </option>
                ))}
              </select>
            </div>

            {/* Ollama Live Health Pill */}
            <button
              onClick={() => setTab('system')}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-medium transition ${
                ollamaOnline
                  ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                  : 'bg-rose-500/15 border-rose-500/40 text-rose-300'
              }`}
            >
              {ollamaOnline ? (
                <CheckCircle2 className="w-3.5 h-3.5" />
              ) : (
                <AlertTriangle className="w-3.5 h-3.5" />
              )}
              {ollamaOnline
                ? `Ollama Local: ${status?.active_model}`
                : `Ollama Offline (Queue: ${status?.queue_pending_count || 0})`}
            </button>

            {/* Zero Cost Verification Pill */}
            <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-xs text-slate-200">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
              <span>
                Calls: {status?.inference_summary?.total_calls ?? 0} | Cost: $0.00
              </span>
            </div>

            <button
              onClick={() => loadCore()}
              className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300"
              title="Refresh status"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </header>

      {/* Ollama Unavailable Prominent Banner (Section 6) */}
      {status && !ollamaOnline && (
        <div className="bg-rose-950/80 border-b border-rose-700/60 px-5 py-2.5 text-sm text-rose-100">
          <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <WifiOff className="w-4 h-4 text-rose-400 shrink-0" />
              <span>
                <strong>Local Ollama Unavailable:</strong> {status.ollama?.error}{' '}
                <span className="text-rose-200/90">
                  Cloud fallback is permanently disabled. Deterministic features remain available and LLM tasks are queued ({status.queue_pending_count} pending).
                </span>
              </span>
            </div>
            <button
              onClick={handleProcessQueue}
              disabled={busyKey === 'process_queue'}
              className="px-3 py-1 rounded bg-rose-700 hover:bg-rose-600 text-xs font-medium text-white"
            >
              Retry Ollama &amp; Drain Queue
            </button>
          </div>
        </div>
      )}

      {/* Toast Notification */}
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 max-w-md px-4 py-3 rounded-lg border shadow-xl text-sm flex items-center gap-2 bg-slate-900 border-slate-700">
          <span
            className={`w-2.5 h-2.5 rounded-full shrink-0 ${
              toast.kind === 'ok'
                ? 'bg-emerald-400'
                : toast.kind === 'warn'
                ? 'bg-amber-400'
                : 'bg-rose-400'
            }`}
          />
          <span>{toast.text}</span>
        </div>
      )}

      {/* Navigation Tabs */}
      <nav className="border-b border-slate-800 bg-slate-900/50 px-5">
        <div className="max-w-7xl mx-auto flex overflow-x-auto gap-1 py-2">
          {navItems.map((item) => (
            <button
              key={item.id}
              onClick={() => setTab(item.id)}
              className={`flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-medium whitespace-nowrap transition ${
                tab === item.id
                  ? 'bg-indigo-600 text-white shadow'
                  : 'text-slate-300 hover:bg-slate-800'
              }`}
            >
              {item.icon}
              {item.label}
            </button>
          ))}
        </div>
      </nav>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-5 py-6 space-y-6">
        {/* ── TAB 1: BUSINESS PROFILE ─────────────────────────────────── */}
        {tab === 'business' && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold">Local Company Information</h2>
                  <p className="text-xs text-slate-400">
                    Stored in SQLite — Business Profile Generation works 100% offline.
                  </p>
                </div>
                <button
                  onClick={handleSeedDemo}
                  disabled={busyKey === 'seed_demo'}
                  className="text-xs px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700"
                >
                  Reset Demo Data
                </button>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Company Name</label>
                  <input
                    value={bizCompany}
                    onChange={(e) => setBizCompany(e.target.value)}
                    className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Website</label>
                  <input
                    value={bizWebsite}
                    onChange={(e) => setBizWebsite(e.target.value)}
                    className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="space-y-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Stored Local Company Documents ({business?.raw_documents?.length || 0})
                </h3>
                {(business?.raw_documents || []).map((doc: any, idx: number) => (
                  <div key={idx} className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                    <div className="text-xs font-semibold text-indigo-300">{doc.title}</div>
                    <p className="text-xs text-slate-300 mt-1 leading-relaxed">{doc.content}</p>
                  </div>
                ))}
              </div>

              <div className="border-t border-slate-800 pt-3 space-y-2">
                <div className="text-xs font-medium text-slate-300">Add Additional Local Document</div>
                <input
                  placeholder="Document title (e.g., Case Study / Positioning Notes)"
                  value={bizDocTitle}
                  onChange={(e) => setBizDocTitle(e.target.value)}
                  className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-1.5 text-xs"
                />
                <textarea
                  rows={3}
                  placeholder="Paste local company info, proof points, or product overview..."
                  value={bizDocContent}
                  onChange={(e) => setBizDocContent(e.target.value)}
                  className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-1.5 text-xs"
                />
                <div className="flex gap-2">
                  <button
                    onClick={handleSaveBusinessDoc}
                    disabled={busyKey === 'save_biz'}
                    className="px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium"
                  >
                    Save Company Info
                  </button>
                  <button
                    onClick={handleGenerateBusinessProfile}
                    disabled={busyKey === 'gen_biz'}
                    className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-medium text-white"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    {busyKey === 'gen_biz' ? 'Generating locally...' : 'Generate Business Profile (Local AI)'}
                  </button>
                </div>
              </div>
            </section>

            <section className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Generated Business Profile</h2>
                {business?.model_used && (
                  <span className="text-xs px-2.5 py-1 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/40">
                    Model: {business.model_used}
                  </span>
                )}
              </div>

              {business?.generated_profile?.summary ? (
                <div className="space-y-3 text-sm">
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-3.5">
                    <div className="text-xs text-slate-400 uppercase mb-1">Executive Summary</div>
                    <p className="text-slate-200">{business.generated_profile.summary}</p>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                      <div className="text-xs text-slate-400 uppercase mb-1">Mission</div>
                      <p className="text-xs text-slate-200">{business.generated_profile.mission}</p>
                    </div>
                    <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                      <div className="text-xs text-slate-400 uppercase mb-1">Value Proposition</div>
                      <p className="text-xs text-slate-200">{business.generated_profile.value_proposition}</p>
                    </div>
                  </div>
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                    <div className="text-xs text-slate-400 uppercase mb-1.5">Core Capabilities</div>
                    <ul className="list-disc list-inside text-xs text-slate-200 space-y-1">
                      {(business.generated_profile.core_capabilities || []).map((c: string, i: number) => (
                        <li key={i}>{c}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                    <div className="text-xs text-slate-400 uppercase mb-1.5">Proof Points</div>
                    <ul className="list-disc list-inside text-xs text-emerald-300/90 space-y-1">
                      {(business.generated_profile.proof_points || []).map((c: string, i: number) => (
                        <li key={i}>{c}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-3 text-xs text-slate-300">
                    <strong className="text-slate-400">Brand Voice:</strong> {business.generated_profile.brand_voice}
                  </div>
                </div>
              ) : (
                <div className="text-sm text-slate-400 bg-slate-950 border border-dashed border-slate-800 rounded-lg p-8 text-center">
                  Click <strong>Generate Business Profile (Local AI)</strong> to synthesize a structured profile from local SQLite documents using Ollama Qwen3.
                </div>
              )}
            </section>
          </div>
        )}

        {/* ── TAB 2: MULTI-PRODUCT & ICP STUDIO ───────────────────────── */}
        {tab === 'products' && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <section className="lg:col-span-2 space-y-4">
              {products.map((p) => (
                <div
                  key={p.id}
                  className={`bg-slate-900 border rounded-xl p-5 space-y-4 ${
                    p.id === activeProductId ? 'border-indigo-500/70' : 'border-slate-800'
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="text-base font-semibold text-white">{p.name}</h3>
                        {p.id === activeProductId && (
                          <span className="text-[11px] px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/40">
                            Active Workspace Product
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-indigo-300 mt-0.5">{p.tagline}</p>
                    </div>
                    <div className="flex gap-2">
                      {p.id !== activeProductId && (
                        <button
                          onClick={() => setActiveProductId(p.id)}
                          className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs"
                        >
                          Switch Active
                        </button>
                      )}
                      <button
                        onClick={() => handleGenerateICP(p.id)}
                        disabled={busyKey === `icp_${p.id}`}
                        className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-medium text-white"
                      >
                        <Sparkles className="w-3.5 h-3.5" />
                        {busyKey === `icp_${p.id}` ? 'Generating ICP...' : 'Generate Product ICP'}
                      </button>
                    </div>
                  </div>

                  <p className="text-xs text-slate-300 leading-relaxed">{p.description}</p>
                  <div className="flex flex-wrap gap-3 text-xs text-slate-400">
                    <span><strong>Pricing:</strong> {p.pricing || 'N/A'}</span>
                    <span><strong>Entry Offer:</strong> {p.offer_entry || 'N/A'}</span>
                  </div>

                  {p.icp ? (
                    <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold uppercase text-emerald-400">
                          Product-Specific ICP ({p.icp.model_used})
                        </span>
                        <span className="text-[11px] text-slate-400">
                          Local Sentence-Transformer Embedding: {p.icp.has_embedding ? 'Ready' : 'Pending'}
                        </span>
                      </div>
                      <p className="text-xs text-slate-200">{p.icp.icp_summary}</p>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                        <div>
                          <div className="text-slate-400 font-medium mb-1">Target Industries</div>
                          <div className="flex flex-wrap gap-1.5">
                            {p.icp.target_industries.map((x, i) => (
                              <span key={i} className="px-2 py-0.5 rounded bg-slate-800 text-slate-200">{x}</span>
                            ))}
                          </div>
                        </div>
                        <div>
                          <div className="text-slate-400 font-medium mb-1">Decision-Maker Titles</div>
                          <div className="flex flex-wrap gap-1.5">
                            {p.icp.decision_maker_titles.map((x, i) => (
                              <span key={i} className="px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-300">{x}</span>
                            ))}
                          </div>
                        </div>
                        <div>
                          <div className="text-slate-400 font-medium mb-1">Buying Triggers</div>
                          <ul className="list-disc list-inside text-emerald-300/90 space-y-0.5">
                            {p.icp.buying_triggers.map((x, i) => <li key={i}>{x}</li>)}
                          </ul>
                        </div>
                        <div>
                          <div className="text-slate-400 font-medium mb-1">Pain Points &amp; Disqualifiers</div>
                          <ul className="list-disc list-inside text-slate-300 space-y-0.5">
                            {p.icp.pain_points.slice(0, 3).map((x, i) => <li key={i}>{x}</li>)}
                          </ul>
                          {p.icp.disqualifiers.length > 0 && (
                            <div className="mt-1.5 text-rose-300/90">
                              <strong>Disqualifiers:</strong> {p.icp.disqualifiers.join('; ')}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="text-xs text-slate-400 bg-slate-950 border border-dashed border-slate-800 rounded-lg p-4">
                      No ICP generated yet for <strong>{p.name}</strong>. Click <strong>Generate Product ICP</strong> above.
                    </div>
                  )}
                </div>
              ))}
            </section>

            {/* Add New Product Form */}
            <section className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3 h-fit">
              <div className="flex items-center gap-2">
                <Plus className="w-4 h-4 text-indigo-400" />
                <h3 className="text-sm font-semibold">Add New Product</h3>
              </div>
              <input
                placeholder="Product name *"
                value={newProdName}
                onChange={(e) => setNewProdName(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs"
              />
              <input
                placeholder="Short tagline"
                value={newProdTagline}
                onChange={(e) => setNewProdTagline(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs"
              />
              <textarea
                rows={3}
                placeholder="Product description"
                value={newProdDesc}
                onChange={(e) => setNewProdDesc(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs"
              />
              <input
                placeholder="Pricing (e.g., $1,500/mo)"
                value={newProdPricing}
                onChange={(e) => setNewProdPricing(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs"
              />
              <input
                placeholder="Free entry offer for cold emails"
                value={newProdOffer}
                onChange={(e) => setNewProdOffer(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs"
              />
              <textarea
                rows={3}
                placeholder="Key benefits (one per line)"
                value={newProdBenefits}
                onChange={(e) => setNewProdBenefits(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs"
              />
              <button
                onClick={handleCreateProduct}
                disabled={busyKey === 'create_prod'}
                className="w-full py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-medium text-white"
              >
                Create Product
              </button>
            </section>
          </div>
        )}

        {/* ── TAB 3: PROSPECTS, LOCAL RESEARCH & SIGNALS ──────────────── */}
        {tab === 'prospects' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Prospect List Sidebar */}
            <aside className="lg:col-span-4 space-y-4">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2.5">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold">
                    Prospects ({prospects.length})
                  </h2>
                  <button
                    onClick={handleDeterministicScoreAll}
                    disabled={busyKey === 'det_score_all'}
                    className="text-[11px] px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200"
                    title="Works even when Ollama is stopped"
                  >
                    Deterministic Score All
                  </button>
                </div>
                <p className="text-[11px] text-slate-400">
                  Viewing intelligence scoped to <strong className="text-indigo-300">{activeProduct?.name}</strong>
                </p>

                <div className="space-y-2 max-h-[420px] overflow-y-auto pr-1">
                  {prospects.map((p) => {
                    const sc = p.intelligence?.score_total;
                    const tier = p.intelligence?.priority_tier || 'unscored';
                    return (
                      <button
                        key={p.id}
                        onClick={() => setSelectedProspectId(p.id)}
                        className={`w-full text-left p-3 rounded-lg border transition ${
                          selectedProspectId === p.id
                            ? 'bg-indigo-600/15 border-indigo-500'
                            : 'bg-slate-950 border-slate-800 hover:border-slate-700'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-medium text-white">{p.company_name}</span>
                          <span
                            className={`text-[11px] px-2 py-0.5 rounded border font-semibold ${
                              TIER_STYLES[tier] || TIER_STYLES.unscored
                            }`}
                          >
                            {sc !== null && sc !== undefined ? `${sc}/100` : 'Unscored'}
                          </span>
                        </div>
                        <div className="text-xs text-slate-400 mt-0.5">
                          {p.contact_name} • {p.contact_title}
                        </div>
                        <div className="text-[11px] text-slate-500 mt-1 flex justify-between">
                          <span>{p.industry}</span>
                          <span>{p.doc_count} local doc(s)</span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Add Prospect Form */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2">
                <div className="text-xs font-semibold text-slate-200">Add Prospect Locally</div>
                <input
                  placeholder="Company name *"
                  value={newProspCompany}
                  onChange={(e) => setNewProspCompany(e.target.value)}
                  className="w-full rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    placeholder="Domain (acme.com)"
                    value={newProspDomain}
                    onChange={(e) => setNewProspDomain(e.target.value)}
                    className="rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs"
                  />
                  <input
                    placeholder="Industry"
                    value={newProspIndustry}
                    onChange={(e) => setNewProspIndustry(e.target.value)}
                    className="rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    placeholder="Contact name"
                    value={newProspContact}
                    onChange={(e) => setNewProspContact(e.target.value)}
                    className="rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs"
                  />
                  <input
                    placeholder="Title (VP Eng, CISO...)"
                    value={newProspTitle}
                    onChange={(e) => setNewProspTitle(e.target.value)}
                    className="rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    placeholder="Company size"
                    value={newProspSize}
                    onChange={(e) => setNewProspSize(e.target.value)}
                    className="rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs"
                  />
                  <input
                    placeholder="Email"
                    value={newProspEmail}
                    onChange={(e) => setNewProspEmail(e.target.value)}
                    className="rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs"
                  />
                </div>
                <button
                  onClick={handleAddProspect}
                  disabled={busyKey === 'add_prospect'}
                  className="w-full py-1.5 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium"
                >
                  Save Prospect
                </button>
              </div>
            </aside>

            {/* Selected Prospect Intelligence Workspace */}
            <section className="lg:col-span-8 space-y-4">
              {selectedProspectDetail ? (
                <>
                  <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h2 className="text-lg font-semibold text-white">
                          {selectedProspectDetail.company_name}
                        </h2>
                        <p className="text-xs text-slate-400">
                          {selectedProspectDetail.industry} • {selectedProspectDetail.company_size} •{' '}
                          {selectedProspectDetail.location}
                        </p>
                        <p className="text-xs text-indigo-300 mt-1">
                          Contact: {selectedProspectDetail.contact_name} ({selectedProspectDetail.contact_title}) —{' '}
                          {selectedProspectDetail.contact_email}
                        </p>
                      </div>

                      <button
                        onClick={() => handleProspectWorkflow(selectedProspectDetail.id, 'full')}
                        disabled={Boolean(busyKey)}
                        className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white shadow"
                      >
                        <Play className="w-3.5 h-3.5" />
                        {busyKey === `wf_${selectedProspectDetail.id}_full`
                          ? 'Running LangGraph Pipeline...'
                          : `Run Full Offline Pipeline for ${activeProduct?.name}`}
                      </button>
                    </div>

                    {/* Step-by-step Local AI Workflow Buttons */}
                    <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-800">
                      {[
                        { step: 'research', label: '3. Research (Local Docs)' },
                        { step: 'signals', label: '4. Classify Signals' },
                        { step: 'problem_statement', label: '5. Problem Statement' },
                        { step: 'score', label: '7. Hybrid Score' },
                        { step: 'email', label: '6. Generate Email' },
                      ].map((b) => (
                        <button
                          key={b.step}
                          onClick={() => handleProspectWorkflow(selectedProspectDetail.id, b.step)}
                          disabled={Boolean(busyKey)}
                          className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200 disabled:opacity-50"
                        >
                          {busyKey === `wf_${selectedProspectDetail.id}_${b.step}`
                            ? 'Running...'
                            : b.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Research Brief, Buying Signals, Problem Statement, Score */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2">
                      <div className="text-xs font-semibold uppercase text-indigo-300">
                        Research Brief (Local Data)
                      </div>
                      {selectedProspectDetail.intelligence?.research_brief?.company_overview ? (
                        <div className="space-y-2 text-xs text-slate-300">
                          <p>{selectedProspectDetail.intelligence.research_brief.company_overview}</p>
                          {(selectedProspectDetail.intelligence.research_brief.tech_stack_observed || []).length > 0 && (
                            <div className="flex flex-wrap gap-1">
                              {selectedProspectDetail.intelligence.research_brief.tech_stack_observed.map(
                                (t: string, i: number) => (
                                  <span key={i} className="px-2 py-0.5 rounded bg-slate-800 text-sky-300">
                                    {t}
                                  </span>
                                )
                              )}
                            </div>
                          )}
                          <ul className="list-disc list-inside space-y-1 text-slate-400">
                            {(selectedProspectDetail.intelligence.research_brief.key_facts || []).map(
                              (f: string, i: number) => (
                                <li key={i}>{f}</li>
                              )
                            )}
                          </ul>
                        </div>
                      ) : (
                        <p className="text-xs text-slate-500">Not researched yet for {activeProduct?.name}.</p>
                      )}
                    </div>

                    <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2">
                      <div className="text-xs font-semibold uppercase text-emerald-400">
                        Problem Statement ({activeProduct?.name})
                      </div>
                      {selectedProspectDetail.intelligence?.problem_statement?.headline ? (
                        <div className="space-y-2 text-xs">
                          <div className="font-semibold text-white">
                            {selectedProspectDetail.intelligence.problem_statement.headline}
                          </div>
                          <p className="text-slate-300">
                            {selectedProspectDetail.intelligence.problem_statement.problem_statement}
                          </p>
                          <div className="text-amber-300/90">
                            <strong>Impact:</strong>{' '}
                            {selectedProspectDetail.intelligence.problem_statement.business_impact}
                          </div>
                          <div className="text-emerald-300/90">
                            <strong>Product Fit:</strong>{' '}
                            {selectedProspectDetail.intelligence.problem_statement.product_fit_angle}
                          </div>
                        </div>
                      ) : (
                        <p className="text-xs text-slate-500">Not generated yet.</p>
                      )}
                    </div>
                  </div>

                  {/* Buying Signals */}
                  <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2.5">
                    <div className="flex items-center justify-between">
                      <div className="text-xs font-semibold uppercase text-amber-300">
                        Buying Signals ({selectedProspectDetail.intelligence?.buying_signals?.length || 0})
                      </div>
                      {selectedProspectDetail.intelligence?.generation_mode && (
                        <span className="text-[11px] text-slate-400">
                          Mode: {selectedProspectDetail.intelligence.generation_mode}
                        </span>
                      )}
                    </div>
                    {(selectedProspectDetail.intelligence?.buying_signals || []).length > 0 ? (
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                        {selectedProspectDetail.intelligence!.buying_signals.map((sig, i) => (
                          <div key={i} className="bg-slate-950 border border-slate-800 rounded-lg p-3 text-xs space-y-1">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-semibold text-white">{sig.label}</span>
                              <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 uppercase text-[10px]">
                                {sig.strength} ({Math.round((sig.confidence || 0) * 100)}%)
                              </span>
                            </div>
                            <p className="text-slate-400">Evidence: {sig.evidence}</p>
                            <p className="text-indigo-300/90">{sig.relevance}</p>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-slate-500">No signals classified yet for {activeProduct?.name}.</p>
                    )}
                  </div>

                  {/* Local Stored Documents + Optional Isolated Online Web Collector */}
                  <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-300">
                        <Database className="w-3.5 h-3.5 text-indigo-400" />
                        Locally Stored Prospect Documents ({selectedProspectDetail.documents?.length || 0})
                      </div>
                    </div>
                    {(selectedProspectDetail.documents || []).map((doc) => (
                      <div key={doc.id} className="bg-slate-950 border border-slate-800 rounded-lg p-3 text-xs space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-slate-200">{doc.title}</span>
                          <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-400">
                            {doc.collector_type}
                          </span>
                        </div>
                        <p className="text-slate-400 leading-relaxed whitespace-pre-wrap">{doc.raw_text}</p>
                      </div>
                    ))}

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-3 border-t border-slate-800">
                      {/* Offline Manual Local Document */}
                      <div className="space-y-2">
                        <div className="text-xs font-medium text-emerald-300">
                          Add Local Document (100% Offline)
                        </div>
                        <input
                          placeholder="Document title"
                          value={newNoteTitle}
                          onChange={(e) => setNewNoteTitle(e.target.value)}
                          className="w-full rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs"
                        />
                        <textarea
                          rows={2}
                          placeholder="Paste local notes, job listing, or press release..."
                          value={newNoteBody}
                          onChange={(e) => setNewNoteBody(e.target.value)}
                          className="w-full rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs"
                        />
                        <button
                          onClick={handleAddLocalDoc}
                          disabled={busyKey === 'add_doc'}
                          className="px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs"
                        >
                          Store Locally
                        </button>
                      </div>

                      {/* Isolated Online Public-Web Collector */}
                      <div className="space-y-2">
                        <div className="flex items-center gap-1.5 text-xs font-medium text-sky-300">
                          <Globe className="w-3.5 h-3.5" />
                          Optional Public-Web Collector (Requires Internet — No LLM)
                        </div>
                        <input
                          placeholder="https://example.com"
                          value={webUrl}
                          onChange={(e) => setWebUrl(e.target.value)}
                          className="w-full rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs"
                        />
                        <div className="flex gap-2">
                          <select
                            value={webMethod}
                            onChange={(e) => setWebMethod(e.target.value as any)}
                            className="rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs"
                          >
                            <option value="beautifulsoup4">BeautifulSoup4 (Fast HTML)</option>
                            <option value="playwright">Playwright (JS Rendered)</option>
                            <option value="scrapy">Scrapy (Multi-Page robots.txt)</option>
                          </select>
                          <button
                            onClick={handleWebCollect}
                            disabled={busyKey === 'web_collect'}
                            className="px-3 py-1.5 rounded bg-sky-700 hover:bg-sky-600 text-xs text-white font-medium"
                          >
                            {busyKey === 'web_collect' ? 'Collecting...' : 'Collect & Save Snapshot'}
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                </>
              ) : (
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-10 text-center text-slate-400">
                  Select a prospect to inspect local research and run multi-product workflows.
                </div>
              )}
            </section>
          </div>
        )}

        {/* ── TAB 4: SCORED & PRIORITISED PIPELINE ────────────────────── */}
        {tab === 'pipeline' && (
          <section className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold">
                  Prioritised Prospect Pipeline — {activeProduct?.name}
                </h2>
                <p className="text-xs text-slate-400">
                  Switch Active Product in the header to verify the same prospects receive product-specific scores &amp; rankings.
                </p>
              </div>
              <button
                onClick={handleDeterministicScoreAll}
                disabled={busyKey === 'det_score_all'}
                className="px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium"
              >
                Run Deterministic + Embedding Score All
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-2.5 pr-3">Rank</th>
                    <th className="py-2.5 pr-3">Prospect</th>
                    <th className="py-2.5 pr-3">Score</th>
                    <th className="py-2.5 pr-3">Rule (/30)</th>
                    <th className="py-2.5 pr-3">Embeddings (/30)</th>
                    <th className="py-2.5 pr-3">Signals (/25)</th>
                    <th className="py-2.5 pr-3">LLM Fit (/15)</th>
                    <th className="py-2.5">Rationale</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80">
                  {prospects.map((p, idx) => {
                    const sb = p.intelligence?.score_breakdown || {};
                    const tier = p.intelligence?.priority_tier || 'unscored';
                    return (
                      <tr key={p.id} className="hover:bg-slate-800/40">
                        <td className="py-3 pr-3 font-mono text-slate-400">#{idx + 1}</td>
                        <td className="py-3 pr-3">
                          <div className="font-semibold text-white">{p.company_name}</div>
                          <div className="text-slate-400">{p.contact_name} ({p.contact_title})</div>
                        </td>
                        <td className="py-3 pr-3">
                          <span className={`px-2 py-0.5 rounded border font-semibold ${TIER_STYLES[tier]}`}>
                            {p.intelligence?.score_total ?? '—'} ({tier})
                          </span>
                        </td>
                        <td className="py-3 pr-3 font-mono">{sb.rule_icp_score ?? '—'}</td>
                        <td className="py-3 pr-3 font-mono">
                          {sb.semantic_similarity_score ?? '—'}
                          {sb.semantic_cosine_raw !== undefined && (
                            <span className="text-slate-500 ml-1">({sb.semantic_cosine_raw})</span>
                          )}
                        </td>
                        <td className="py-3 pr-3 font-mono">{sb.buying_signal_score ?? '—'}</td>
                        <td className="py-3 pr-3 font-mono">{sb.llm_qualification_score ?? '—'}</td>
                        <td className="py-3 text-slate-300 max-w-md">
                          {(sb.reasons || []).slice(0, 3).join(' • ') || 'Not scored yet'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {/* ── TAB 5: OUTREACH STUDIO ──────────────────────────────────── */}
        {tab === 'outreach' && (
          <section className="space-y-4">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold">
                  Personalised Outreach Drafts — {activeProduct?.name}
                </h2>
                <p className="text-xs text-slate-400">
                  Generated locally by Ollama Qwen3 from verified local research &amp; signals. Outbound sending is explicitly simulated for safe offline demos.
                </p>
              </div>
              <span className="text-xs px-2.5 py-1 rounded bg-amber-500/15 border border-amber-500/40 text-amber-300">
                Simulated Sending Mode (No External Email Sent)
              </span>
            </div>

            {drafts.length === 0 ? (
              <div className="bg-slate-900 border border-dashed border-slate-800 rounded-xl p-10 text-center text-sm text-slate-400">
                No drafts generated yet for <strong>{activeProduct?.name}</strong>. Go to <strong>3. Prospects &amp; Research</strong> and run <strong>Generate Email</strong> or <strong>Full Offline Pipeline</strong>.
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {drafts.map((d) => (
                  <div key={d.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="text-sm font-semibold text-white">
                          To: {d.contact_name} ({d.company_name})
                        </div>
                        <div className="text-xs text-slate-400">{d.contact_email} • Model: {d.model_used}</div>
                      </div>
                      <span className="text-[11px] px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 uppercase">
                        {d.status}
                      </span>
                    </div>

                    <div className="bg-slate-950 border border-slate-800 rounded-lg p-3.5 space-y-2">
                      <div className="text-xs font-semibold text-indigo-300">Subject: {d.subject}</div>
                      <pre className="text-xs text-slate-200 whitespace-pre-wrap font-sans leading-relaxed">
                        {d.body}
                      </pre>
                    </div>

                    {(d.evidence_citations || []).length > 0 && (
                      <div className="text-xs">
                        <div className="text-slate-400 font-medium mb-1">Grounded Local Evidence Citations:</div>
                        <ul className="list-disc list-inside text-emerald-300/90 space-y-0.5">
                          {d.evidence_citations.map((c: string, i: number) => (
                            <li key={i}>{c}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    <div className="flex gap-2 pt-2 border-t border-slate-800">
                      <button
                        onClick={() => handleDraftStatus(d.id, 'approved')}
                        className="px-3 py-1.5 rounded bg-emerald-600/20 hover:bg-emerald-600/30 border border-emerald-500/40 text-xs text-emerald-300"
                      >
                        Approve Draft
                      </button>
                      <button
                        onClick={() => handleDraftStatus(d.id, 'simulated_sent')}
                        className="px-3 py-1.5 rounded bg-indigo-600/20 hover:bg-indigo-600/30 border border-indigo-500/40 text-xs text-indigo-300"
                      >
                        Mark Simulated Sent
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {/* ── TAB 6: REPLY CLASSIFICATION (SAMPLE CONVERSATIONS) ─────── */}
        {tab === 'replies' && (
          <section className="space-y-4">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold">
                  Sample Conversations &amp; Reply Classification — {activeProduct?.name}
                </h2>
                <p className="text-xs text-slate-400">
                  Workflow #8: Classifies prospect replies locally into intent, sentiment, recommended pipeline stage, and suggested response.
                </p>
              </div>
              <span className="text-xs px-2.5 py-1 rounded bg-slate-800 border border-slate-700 text-slate-300">
                Sample Conversations (Simulated Inbox)
              </span>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {conversations.map((c) => (
                <div key={c.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-sm font-semibold text-white">
                        {c.prospect_name} — {c.prospect_company}
                      </div>
                      <div className="text-xs text-slate-400">Subject: {c.subject}</div>
                    </div>
                    <button
                      onClick={() => handleClassifyReply(c.id)}
                      disabled={busyKey === `reply_${c.id}`}
                      className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-medium text-white"
                    >
                      <Sparkles className="w-3.5 h-3.5" />
                      {busyKey === `reply_${c.id}` ? 'Classifying...' : 'Classify Reply'}
                    </button>
                  </div>

                  <div className="space-y-2">
                    {(c.messages || []).map((m: any, i: number) => (
                      <div
                        key={i}
                        className={`p-3 rounded-lg text-xs border ${
                          m.sender === 'prospect'
                            ? 'bg-slate-950 border-indigo-500/40 text-slate-100'
                            : 'bg-slate-950/60 border-slate-800 text-slate-400'
                        }`}
                      >
                        <div className="font-semibold uppercase text-[10px] mb-1 text-slate-400">
                          {m.sender === 'prospect' ? `${c.prospect_name} (Prospect Reply)` : 'Harvey Outbound'}
                        </div>
                        {m.content}
                      </div>
                    ))}
                  </div>

                  {c.classified_intent && (
                    <div className="bg-slate-950 border border-slate-800 rounded-lg p-3.5 space-y-2 text-xs">
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`px-2.5 py-0.5 rounded border font-semibold uppercase ${
                            INTENT_STYLES[c.classified_intent] || INTENT_STYLES.objection
                          }`}
                        >
                          {c.classified_intent} ({Math.round((c.confidence || 0) * 100)}%)
                        </span>
                        <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                          Sentiment: {c.sentiment}
                        </span>
                        <span className="px-2 py-0.5 rounded bg-slate-800 text-indigo-300">
                          Stage: {c.recommended_stage}
                        </span>
                        <span className="text-slate-500 ml-auto">
                          {c.model_used} ({c.generation_mode})
                        </span>
                      </div>
                      {(c.key_points || []).length > 0 && (
                        <ul className="list-disc list-inside text-slate-300 space-y-0.5">
                          {c.key_points.map((kp: string, idx: number) => (
                            <li key={idx}>{kp}</li>
                          ))}
                        </ul>
                      )}
                      {c.suggested_reply && (
                        <div className="p-2.5 rounded bg-slate-900 border border-slate-800 text-emerald-300/90">
                          <strong>Suggested Next Reply:</strong> {c.suggested_reply}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}

        {/* ── TAB 7: SYSTEM, HARDWARE, FAILURE QUEUE & AUDIT LOGS ─────── */}
        {tab === 'system' && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Hardware Awareness Panel (§5) */}
              <section className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Cpu className="w-4 h-4 text-indigo-400" />
                    <h2 className="text-base font-semibold">Hardware Detection &amp; Model Profiles</h2>
                  </div>
                  <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300">
                    Recommended: {hardware?.hardware?.recommended_profile}
                  </span>
                </div>

                {hardware?.hardware && (
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                      <div className="text-slate-400">CPU</div>
                      <div className="font-semibold text-white mt-0.5">{hardware.hardware.cpu_model}</div>
                      <div className="text-slate-400">
                        {hardware.hardware.cpu_physical_cores} physical / {hardware.hardware.cpu_logical_cores} logical
                      </div>
                    </div>
                    <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                      <div className="text-slate-400">Memory (RAM)</div>
                      <div className="font-semibold text-white mt-0.5">
                        {hardware.hardware.ram_total_gb} GB Total
                      </div>
                      <div className="text-slate-400">{hardware.hardware.ram_available_gb} GB Available</div>
                    </div>
                    <div className="bg-slate-950 border border-slate-800 rounded-lg p-3 col-span-2">
                      <div className="text-slate-400">GPU / Acceleration</div>
                      <div className="font-semibold text-white mt-0.5">
                        {(hardware.hardware.gpus || []).map((g: any) => g.name).join(', ') || 'CPU-only (No GPU)'}
                      </div>
                      <div className="text-slate-400">
                        Dedicated GPU: {hardware.hardware.has_dedicated_gpu ? 'Yes' : 'No (CPU / iGPU mode supported)'}
                      </div>
                    </div>
                  </div>
                )}

                <p className="text-xs text-emerald-300/90 bg-emerald-500/10 border border-emerald-500/30 rounded-lg p-3">
                  {hardware?.hardware?.recommendation_reason}
                </p>

                {/* Standard vs High-Performance Profile Switcher */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {(['standard', 'high_performance'] as const).map((profKey) => {
                    const prof = hardware?.hardware?.profiles?.[profKey];
                    const active = status?.active_profile === profKey;
                    return (
                      <div
                        key={profKey}
                        className={`p-3 rounded-lg border text-xs space-y-2 ${
                          active
                            ? 'bg-indigo-600/15 border-indigo-500'
                            : 'bg-slate-950 border-slate-800'
                        }`}
                      >
                        <div className="font-semibold text-white">{prof?.name || profKey}</div>
                        <p className="text-slate-400">{prof?.description}</p>
                        <button
                          onClick={() => handleSwitchProfile(profKey)}
                          className="w-full py-1.5 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium"
                        >
                          {active ? 'Active Profile' : `Activate ${profKey === 'standard' ? 'Standard' : 'High-Perf'}`}
                        </button>
                      </div>
                    );
                  })}
                </div>

                {/* Installed Local Ollama Models */}
                <div className="space-y-1.5">
                  <div className="text-xs font-medium text-slate-300">
                    Installed Local Ollama Models ({status?.ollama?.installed_models?.length || 0})
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {(status?.ollama?.installed_models || []).map((m: string) => (
                      <button
                        key={m}
                        onClick={() => handleSwitchModel(m)}
                        className={`px-3 py-1.5 rounded-lg border text-xs font-mono ${
                          status?.active_model === m
                            ? 'bg-emerald-500/20 border-emerald-500 text-emerald-300'
                            : 'bg-slate-950 border-slate-700 text-slate-300 hover:border-slate-500'
                        }`}
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                </div>
              </section>

              {/* Failure Handling & Deferred Task Queue (§6) */}
              <section className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-base font-semibold">Failure Handling &amp; Deferred AI Queue</h2>
                    <p className="text-xs text-slate-400">
                      Tasks queued while Ollama is stopped resume here once local Ollama is back online.
                    </p>
                  </div>
                  <button
                    onClick={handleProcessQueue}
                    disabled={busyKey === 'process_queue'}
                    className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-medium text-white"
                  >
                    {busyKey === 'process_queue' ? 'Processing...' : 'Process Queue Now'}
                  </button>
                </div>

                <div className="bg-slate-950 border border-slate-800 rounded-lg p-3 text-xs space-y-1">
                  <div className="flex justify-between">
                    <span className="text-slate-400">Local Endpoint</span>
                    <span className="font-mono text-emerald-300">{status?.ollama?.endpoint}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Cloud Fallback Permitted</span>
                    <span className="font-mono text-rose-300">FALSE (Hard-Blocked)</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Local Embeddings</span>
                    <span className="font-mono text-indigo-300">
                      {status?.embeddings?.model_name} ({status?.embeddings?.active_backend})
                    </span>
                  </div>
                </div>

                <div className="space-y-2 max-h-72 overflow-y-auto">
                  {queueTasks.length === 0 ? (
                    <div className="text-xs text-slate-500 bg-slate-950 border border-dashed border-slate-800 rounded-lg p-6 text-center">
                      No queued tasks. To test failure handling: stop Ollama, trigger any workflow, observe deterministic fallback + queued job here, then restart Ollama and click <strong>Process Queue Now</strong>.
                    </div>
                  ) : (
                    queueTasks.map((t) => (
                      <div key={t.id} className="bg-slate-950 border border-slate-800 rounded-lg p-3 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-semibold text-white">{t.workflow_type}</span>
                          <span
                            className={`px-2 py-0.5 rounded uppercase text-[10px] ${
                              t.status === 'completed'
                                ? 'bg-emerald-500/20 text-emerald-300'
                                : t.status === 'queued'
                                ? 'bg-amber-500/20 text-amber-300'
                                : 'bg-rose-500/20 text-rose-300'
                            }`}
                          >
                            {t.status}
                          </span>
                        </div>
                        <div className="text-slate-400 mt-1">
                          Task ID: {t.id} • Attempts: {t.attempts}
                        </div>
                        {t.result_summary && <div className="text-emerald-300 mt-1">{t.result_summary}</div>}
                        {t.error_message && <div className="text-rose-300 mt-1">{t.error_message}</div>}
                      </div>
                    ))
                  )}
                </div>
              </section>
            </div>

            {/* Verifiable Local Model Inference Audit Log (§4 & §11) */}
            <section className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Activity className="w-4 h-4 text-emerald-400" />
                  <h2 className="text-base font-semibold">
                    Local Model Inference Audit Log (Zero-Cost Proof)
                  </h2>
                </div>
                {logSummary && (
                  <div className="flex flex-wrap gap-2 text-xs">
                    <span className="px-2.5 py-1 rounded bg-slate-800">
                      Total Local Calls: <strong>{logSummary.total_calls}</strong>
                    </span>
                    <span className="px-2.5 py-1 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                      External LLM Calls: <strong>{logSummary.external_llm_calls}</strong>
                    </span>
                    <span className="px-2.5 py-1 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                      Total Cost: <strong>${logSummary.total_cost_usd.toFixed(2)}</strong>
                    </span>
                    <span className="px-2.5 py-1 rounded bg-slate-800">
                      Avg Latency: <strong>{logSummary.avg_latency_ms} ms</strong>
                    </span>
                  </div>
                )}
              </div>

              <div className="overflow-x-auto max-h-96 overflow-y-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400">
                      <th className="py-2 pr-3">Timestamp (UTC)</th>
                      <th className="py-2 pr-3">Workflow / Node</th>
                      <th className="py-2 pr-3">Model</th>
                      <th className="py-2 pr-3">Local Endpoint</th>
                      <th className="py-2 pr-3">Tokens</th>
                      <th className="py-2 pr-3">Latency</th>
                      <th className="py-2 pr-3">Cost</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70 font-mono">
                    {logs.map((l) => (
                      <tr key={l.id} className="hover:bg-slate-800/30">
                        <td className="py-2 pr-3 text-slate-400">{String(l.timestamp).slice(0, 19)}</td>
                        <td className="py-2 pr-3 text-slate-200">
                          {l.workflow_type}/{l.node_name}
                        </td>
                        <td className="py-2 pr-3 text-indigo-300">{l.model}</td>
                        <td className="py-2 pr-3 text-emerald-300">{l.endpoint}</td>
                        <td className="py-2 pr-3 text-slate-300">
                          {l.prompt_tokens}+{l.completion_tokens}
                        </td>
                        <td className="py-2 pr-3 text-slate-300">{l.latency_ms}ms</td>
                        <td className="py-2 pr-3 text-emerald-400">$0.00</td>
                        <td className="py-2">
                          <span
                            className={`px-1.5 py-0.5 rounded text-[10px] ${
                              l.status === 'ok'
                                ? 'bg-emerald-500/20 text-emerald-300'
                                : 'bg-rose-500/20 text-rose-300'
                            }`}
                          >
                            {l.status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
