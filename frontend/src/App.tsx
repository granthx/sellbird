import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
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
  hot: 'bg-[#774237] text-[#FAF9F5] border-[#774237]',
  warm: 'bg-[#C38264]/20 text-[#A05F47] border-[#C58066]/45',
  cold: 'bg-[#442721]/10 text-[#442721]/70 border-[#C7C3BD]',
  unscored: 'bg-[#442721]/5 text-[#442721]/50 border-[#C7C3BD]/70',
};

const INTENT_STYLES: Record<string, string> = {
  interested: 'bg-[#774237] text-[#FAF9F5] border-[#774237]',
  pricing_question: 'bg-[#C38264]/25 text-[#774237] border-[#C58066]/50',
  objection: 'bg-[#442721]/12 text-[#442721] border-[#442721]/25',
  timing_later: 'bg-[#8C655E]/15 text-[#442721] border-[#8C655E]/35',
  wrong_person: 'bg-[#C38264]/15 text-[#A05F47] border-[#C58066]/40',
  out_of_office: 'bg-[#442721]/8 text-[#442721]/70 border-[#C7C3BD]',
  not_interested: 'bg-[#442721]/15 text-[#774237] border-[#774237]/40',
};

const TAB_META: Record<
  Tab,
  { index: string; label: string; headline: string; subtitle: string }
> = {
  business: {
    index: '01',
    label: 'Business Profile',
    headline: 'Revenue intelligence at the pace of local AI',
    subtitle:
      'Synthesize your company positioning, value proposition, and proof points strictly from locally stored documents.',
  },
  products: {
    index: '02',
    label: 'Products & ICP',
    headline: 'Multi-product ICP studio',
    subtitle:
      'Maintain isolated product contexts, buyer personas, buying triggers, and local Sentence-Transformer embeddings.',
  },
  prospects: {
    index: '03',
    label: 'Prospects & Research',
    headline: 'Account research & buying signals',
    subtitle:
      'Analyze locally stored prospect snapshots through LangGraph to extract evidence, signals, and tailored problem statements.',
  },
  pipeline: {
    index: '04',
    label: 'Scored Pipeline',
    headline: 'Transparent prospect prioritisation',
    subtitle:
      'Explainable 0–100 hybrid scoring combining ICP rules, local semantic embeddings, buying signals, and Qwen3 qualification.',
  },
  outreach: {
    index: '05',
    label: 'Outreach Studio',
    headline: 'Evidence-grounded sales outreach',
    subtitle:
      'Every personalised email cites verified local facts and pairs with your product’s entry offer in simulated sending mode.',
  },
  replies: {
    index: '06',
    label: 'Reply Triage',
    headline: 'Conversation & intent classification',
    subtitle:
      'Classify prospect replies into pipeline stages, extract key objections, and draft contextual next responses offline.',
  },
  system: {
    index: '07',
    label: 'System & Audit',
    headline: 'Hardware, resilience & zero-cost audit',
    subtitle:
      'Verify local hardware profiles, deferred outage task queueing, and every local Ollama request logged at $0.00.',
  },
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
  const [pipelineLabel, setPipelineLabel] = useState<string>('');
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
  const currentMeta = TAB_META[tab];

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

  const handleRefreshAll = () =>
    runAction('refresh_all', async () => {
      await Promise.all([
        loadCore(),
        activeProductId ? loadProductScoped(activeProductId) : Promise.resolve(),
        selectedProspectId && activeProductId
          ? loadProspectDetail(selectedProspectId, activeProductId)
          : Promise.resolve(),
      ]);
      const st = await apiRequest('/api/system/status');
      setStatus(st.data);
      const isUp = Boolean(st.data?.ollama?.available && st.data?.ollama?.active_model_installed);
      if (isUp) {
        notify('ok', `Refreshed — Ollama online (${st.data.active_model}).`);
      } else {
        notify('warn', `Refreshed — Ollama unavailable (${st.data?.queue_pending_count || 0} queued).`);
      }
    });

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
      if (step === 'full') {
        const stages: Array<{ key: string; label: string }> = [
          { key: 'research', label: 'Step 1/5: Researching...' },
          { key: 'signals', label: 'Step 2/5: Classifying signals...' },
          { key: 'problem_statement', label: 'Step 3/5: Problem statement...' },
          { key: 'score', label: 'Step 4/5: Hybrid scoring...' },
          { key: 'email', label: 'Step 5/5: Writing email...' },
        ];
        try {
          let lastModel = '';
          for (const st of stages) {
            setPipelineLabel(st.label);
            const res = await apiRequest(`/api/workflows/prospect/${st.key}`, {
              method: 'POST',
              body: JSON.stringify({ product_id: activeProductId, prospect_id: prospectId }),
            });
            if (res.status === 202) {
              await Promise.all([
                loadCore(),
                loadProductScoped(activeProductId),
                loadProspectDetail(prospectId, activeProductId),
              ]);
              notify(
                'warn',
                `Ollama offline: deterministic fallback applied & task ${res.data.queued_task_id} queued (zero cloud fallback).`
              );
              return;
            }
            lastModel = res.data.model_used || lastModel;
            // Refresh card immediately after each stage so user sees live progress
            await Promise.all([
              loadProspectDetail(prospectId, activeProductId),
              loadProductScoped(activeProductId),
            ]);
          }
          await loadCore();
          notify('ok', `Full 5-stage offline pipeline completed via ${lastModel || status?.active_model}.`);
        } finally {
          setPipelineLabel('');
        }
        return;
      }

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
      notify('ok', 'Scored all prospects deterministically using rules + local Sentence-Transformers.');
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
      const res = await apiRequest('/api/system/config', {
        method: 'POST',
        body: JSON.stringify({ profile, model }),
      });
      setStatus(res.data);
      notify('ok', `Switched local configuration to ${profile} (${res.data.active_model}).`);
    });

  const handleSwitchModel = (model: string) =>
    runAction(`model_${model}`, async () => {
      const res = await apiRequest('/api/system/config', {
        method: 'POST',
        body: JSON.stringify({ model }),
      });
      setStatus(res.data);
      notify('ok', `Active local Ollama model set to ${res.data.active_model}.`);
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

  const navItems: Array<{ id: Tab; num: string; label: string; icon: React.ReactNode }> = [
    { id: 'business', num: '01', label: 'Business', icon: <Building2 className="w-3.5 h-3.5" /> },
    { id: 'products', num: '02', label: 'Products & ICP', icon: <Layers className="w-3.5 h-3.5" /> },
    { id: 'prospects', num: '03', label: 'Prospects', icon: <Target className="w-3.5 h-3.5" /> },
    { id: 'pipeline', num: '04', label: 'Pipeline', icon: <TrendingUp className="w-3.5 h-3.5" /> },
    { id: 'outreach', num: '05', label: 'Outreach', icon: <Mail className="w-3.5 h-3.5" /> },
    { id: 'replies', num: '06', label: 'Replies', icon: <MessageSquare className="w-3.5 h-3.5" /> },
    { id: 'system', num: '07', label: 'System & Audit', icon: <Cpu className="w-3.5 h-3.5" /> },
  ];

  return (
    <div className="min-h-screen bg-[#201A1A] text-[#FAF9F5] flex flex-col">
      {/* ── Thin 56px Sandstone Editorial Navbar ───────────────────────── */}
      <header className="sticky top-0 z-30 h-14 border-b border-[#F5F5F5]/10 bg-[#201A1A]/95 backdrop-blur px-6">
        <div className="max-w-7xl mx-auto h-full flex items-center justify-between gap-4">
          {/* Wordmark */}
          <button
            onClick={() => setTab('business')}
            className="flex items-center gap-2.5 text-left group"
          >
            <span className="w-6 h-6 rounded-[4px] bg-[#EFEDE4] text-[#442721] font-serif text-base font-medium flex items-center justify-center">
              H
            </span>
            <span className="font-serif text-xl tracking-tight text-[#FAF9F5]">Harvey</span>
            <span className="hidden sm:inline sand-mono-label px-2 py-0.5 rounded-[4px] bg-[#FAF9F5]/5 border border-[#F5F5F5]/10 text-[#EFEDE4]/70">
              Local OS
            </span>
          </button>

          {/* Center Product Switcher + Status */}
          <div className="flex items-center gap-2.5">
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-[5px] bg-[#FAF9F5]/[0.05] border border-[#F5F5F5]/10">
              <span className="sand-mono-label text-[#FAFAF6]/55">Product</span>
              <select
                value={activeProductId}
                onChange={(e) => setActiveProductId(e.target.value)}
                className="bg-transparent text-[13px] font-medium text-[#EFEDE4] focus:outline-none cursor-pointer"
              >
                {products.map((p) => (
                  <option key={p.id} value={p.id} className="bg-[#201A1A] text-[#FAF9F5]">
                    {p.name}
                  </option>
                ))}
              </select>
            </div>

            <button
              onClick={() => setTab('system')}
              className={`hidden md:flex items-center gap-2 px-3 py-1.5 rounded-[5px] border transition ${
                ollamaOnline
                  ? 'bg-[#FAF9F5]/[0.05] border-[#F5F5F5]/15 text-[#EFEDE4]'
                  : 'bg-[#774237]/30 border-[#C58066]/60 text-[#FAF9F5]'
              }`}
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  ollamaOnline ? 'bg-[#C58066]' : 'bg-rose-400 animate-pulse'
                }`}
              />
              <span className="sand-mono-label">
                {ollamaOnline
                  ? `Ollama · ${status?.active_model}`
                  : `Offline · ${status?.queue_pending_count || 0} Queued`}
              </span>
            </button>

            <div className="hidden lg:flex items-center gap-1.5 px-3 py-1.5 rounded-[5px] bg-[#FAF9F5]/[0.04] border border-[#F5F5F5]/10">
              <ShieldCheck className="w-3.5 h-3.5 text-[#C58066]" />
              <span className="sand-mono-label text-[#EFEDE4]/85">
                {status?.inference_summary?.total_calls ?? 0} Local · $0.00
              </span>
            </div>

            <button
              onClick={handleRefreshAll}
              disabled={busyKey === 'refresh_all'}
              className="p-2 rounded-[5px] border border-[#56524B] hover:border-[#EFEDE4]/40 text-[#EFEDE4]/80 hover:text-[#FAF9F5] transition disabled:opacity-60"
              title="Refresh local state & Ollama status"
            >
              <RefreshCw
                className={`w-3.5 h-3.5 ${busyKey === 'refresh_all' ? 'animate-spin text-[#C58066]' : ''}`}
              />
            </button>

            <button
              onClick={() => setTab('prospects')}
              className="hidden sm:inline-flex items-center gap-1.5 px-3.5 py-1.5 text-[13px] font-medium sand-btn-primary"
            >
              Run Agent
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </header>

      {/* ── Ollama Unavailable Prominent Alert Banner (§6) ─────────────── */}
      {status && !ollamaOnline && (
        <div className="bg-[#774237]/35 border-b border-[#C58066]/45 px-6 py-3">
          <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 text-[13px] text-[#FAF9F5]">
              <WifiOff className="w-4 h-4 text-[#C58066] shrink-0" />
              <span>
                <strong>Local Ollama unavailable:</strong> {status.ollama?.error}{' '}
                <span className="text-[#EFEDE4]/80">
                  Cloud fallback is permanently blocked. Deterministic features stay active and LLM jobs are queued ({status.queue_pending_count} pending).
                </span>
              </span>
            </div>
            <button
              onClick={handleProcessQueue}
              disabled={busyKey === 'process_queue'}
              className="px-3.5 py-1.5 text-xs font-medium sand-btn-primary"
            >
              Retry Ollama &amp; Drain Queue
            </button>
          </div>
        </div>
      )}

      {/* ── Editorial Dark-Canvas Hero & Section Navigation Band ───────── */}
      <section className="sandstone-hero border-b border-[#F5F5F5]/10 px-6 pt-10 pb-7">
        <div className="max-w-7xl mx-auto space-y-7">
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6">
            <div className="max-w-2xl space-y-2.5">
              <div className="flex items-center gap-2.5">
                <span className="sand-mono-label text-[#C58066]">
                  Section {currentMeta.index} / 07
                </span>
                <span className="text-[#F5F5F5]/20">·</span>
                <span className="sand-mono-label text-[#FAFAF6]/55">
                  Zero-LLM-Cost Local Architecture
                </span>
              </div>
              <h1 className="font-serif text-[34px] sm:text-[42px] leading-[1.08] tracking-[-0.02em] font-normal text-[#FAF9F5]">
                {currentMeta.headline}
              </h1>
              <p className="text-[15px] leading-[24px] text-[#F9F9F5]/75">
                {currentMeta.subtitle}
              </p>
            </div>

            {/* Quiet Sandstone Monospace Telemetry Strip */}
            <div className="grid grid-cols-3 gap-3 shrink-0">
              <div className="px-4 py-3 rounded-[6px] bg-[#FFFFEB]/[0.04] border border-[#F5F5F5]/10">
                <div className="sand-mono-label text-[#FAFAF6]/55">Workspace</div>
                <div className="text-[14px] font-medium text-[#FAF9F5] mt-1 truncate max-w-[140px]">
                  {activeProduct?.name || '—'}
                </div>
              </div>
              <div className="px-4 py-3 rounded-[6px] bg-[#FFFFEB]/[0.04] border border-[#F5F5F5]/10">
                <div className="sand-mono-label text-[#FAFAF6]/55">Local Calls</div>
                <div className="font-mono text-[15px] text-[#FAF9F5] mt-1">
                  {status?.inference_summary?.total_calls ?? 0}
                  <span className="text-[#C58066] text-xs ml-1.5">$0.00</span>
                </div>
              </div>
              <div className="px-4 py-3 rounded-[6px] bg-[#FFFFEB]/[0.04] border border-[#F5F5F5]/10">
                <div className="sand-mono-label text-[#FAFAF6]/55">External AI</div>
                <div className="font-mono text-[15px] text-[#FAF9F5] mt-1">
                  {status?.inference_summary?.external_llm_calls ?? 0}
                  <span className="text-[#FAFAF6]/45 text-xs ml-1.5">blocked</span>
                </div>
              </div>
            </div>
          </div>

          {/* Minimal Numbered Tab Bar */}
          <nav className="flex overflow-x-auto gap-1.5 pt-2">
            {navItems.map((item) => {
              const isActive = tab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  className={`flex items-center gap-2 px-3.5 py-2 rounded-[5px] text-[13px] whitespace-nowrap transition border ${
                    isActive
                      ? 'bg-[#EFEDE4] text-[#442721] border-[#EFEDE4] font-medium shadow-sm'
                      : 'bg-transparent text-[#EFEDE4]/75 border-[#F5F5F5]/10 hover:border-[#F5F5F5]/25 hover:text-[#FAF9F5]'
                  }`}
                >
                  <span
                    className={`font-mono text-[10px] tracking-wider ${
                      isActive ? 'text-[#774237]' : 'text-[#8C655E]'
                    }`}
                  >
                    {item.num}
                  </span>
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>
      </section>

      {/* ── Toast Notification ─────────────────────────────────────────── */}
      {toast && (
        <div className="fixed bottom-6 right-6 z-50 max-w-md px-4 py-3 rounded-[6px] border shadow-2xl text-[13px] flex items-center gap-2.5 bg-[#EFEDE4] text-[#442721] border-[#C7C3BD]">
          <span
            className={`w-2 h-2 rounded-full shrink-0 ${
              toast.kind === 'ok'
                ? 'bg-[#774237]'
                : toast.kind === 'warn'
                ? 'bg-[#C58066]'
                : 'bg-rose-700'
            }`}
          />
          <span>{toast.text}</span>
        </div>
      )}

      {/* ── Main Content: Floating Parchment Panels on Dark Canvas ─────── */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-6 py-9 space-y-8">
        {/* ══ TAB 1: BUSINESS PROFILE ══════════════════════════════════ */}
        {tab === 'business' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-7 items-start">
            {/* Left Floating Light Panel: Stored Local Documents */}
            <section className="lg:col-span-6 sand-panel p-6 space-y-5">
              <div className="flex items-start justify-between gap-3 pb-4 border-b border-[#C7C3BD]/55">
                <div>
                  <div className="sand-mono-label text-[#8C655E]">Repository / Company</div>
                  <h2 className="font-serif text-[26px] leading-tight text-[#442721] mt-1">
                    Local Company Information
                  </h2>
                  <p className="text-[13px] text-[#442621]/70 mt-1">
                    Stored in local SQLite — Business Profile generation works 100% offline.
                  </p>
                </div>
                <button
                  onClick={handleSeedDemo}
                  disabled={busyKey === 'seed_demo'}
                  className="sand-btn-outline-light px-3 py-1.5 text-xs font-medium shrink-0"
                >
                  Reset Demo Data
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="sand-mono-label text-[#442822]/60 block mb-1.5">
                    Company Name
                  </label>
                  <input
                    value={bizCompany}
                    onChange={(e) => setBizCompany(e.target.value)}
                    className="w-full px-3 py-2 text-[13px] sand-input"
                  />
                </div>
                <div>
                  <label className="sand-mono-label text-[#442822]/60 block mb-1.5">
                    Website
                  </label>
                  <input
                    value={bizWebsite}
                    onChange={(e) => setBizWebsite(e.target.value)}
                    className="w-full px-3 py-2 text-[13px] sand-input"
                  />
                </div>
              </div>

              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="sand-mono-label text-[#442822]/60">
                    Stored Local Documents
                  </span>
                  <span className="sand-mono-label text-[#A05F47]">
                    {business?.raw_documents?.length || 0} Records
                  </span>
                </div>
                {(business?.raw_documents || []).map((doc: any, idx: number) => (
                  <div key={idx} className="sand-card p-3.5">
                    <div className="text-[13px] font-medium text-[#442721]">{doc.title}</div>
                    <p className="text-[12.5px] text-[#442621]/75 mt-1.5 leading-relaxed">
                      {doc.content}
                    </p>
                  </div>
                ))}
              </div>

              <div className="pt-4 border-t border-[#C7C3BD]/55 space-y-2.5">
                <div className="sand-mono-label text-[#442822]/65">
                  Append Local Company Document
                </div>
                <input
                  placeholder="Document title (e.g., Case Study / Positioning Notes)"
                  value={bizDocTitle}
                  onChange={(e) => setBizDocTitle(e.target.value)}
                  className="w-full px-3 py-2 text-[13px] sand-input"
                />
                <textarea
                  rows={3}
                  placeholder="Paste local company details, metrics, or positioning notes..."
                  value={bizDocContent}
                  onChange={(e) => setBizDocContent(e.target.value)}
                  className="w-full px-3 py-2 text-[13px] sand-input"
                />
                <div className="flex flex-wrap gap-2.5 pt-1">
                  <button
                    onClick={handleSaveBusinessDoc}
                    disabled={busyKey === 'save_biz'}
                    className="sand-btn-outline-light px-4 py-2 text-[13px] font-medium"
                  >
                    Save Locally
                  </button>
                  <button
                    onClick={handleGenerateBusinessProfile}
                    disabled={busyKey === 'gen_biz'}
                    className="inline-flex items-center gap-2 px-4 py-2 text-[13px] font-medium sand-btn-primary"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    {busyKey === 'gen_biz'
                      ? 'Generating locally...'
                      : 'Generate Business Profile'}
                  </button>
                </div>
              </div>
            </section>

            {/* Right Floating Light Panel: Synthesized Business Profile */}
            <section className="lg:col-span-6 sand-panel p-6 space-y-5">
              <div className="flex items-start justify-between gap-3 pb-4 border-b border-[#C7C3BD]/55">
                <div>
                  <div className="sand-mono-label text-[#8C655E]">Workflow 01 / Output</div>
                  <h2 className="font-serif text-[26px] leading-tight text-[#442721] mt-1">
                    Generated Business Profile
                  </h2>
                </div>
                {business?.model_used && (
                  <span className="sand-mono-label px-2.5 py-1 rounded-[4px] bg-[#C38264]/20 text-[#A05F47]">
                    {business.model_used}
                  </span>
                )}
              </div>

              {business?.generated_profile?.summary ? (
                <div className="space-y-4">
                  <blockquote className="font-serif text-[20px] leading-[1.4] text-[#442721] sand-card p-4 border-l-2 border-l-[#774237]">
                    {business.generated_profile.summary}
                  </blockquote>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div className="sand-card p-3.5">
                      <div className="sand-mono-label text-[#8C655E] mb-1">Mission</div>
                      <p className="text-[13px] text-[#442721]/90 leading-relaxed">
                        {business.generated_profile.mission}
                      </p>
                    </div>
                    <div className="sand-card p-3.5">
                      <div className="sand-mono-label text-[#8C655E] mb-1">Value Proposition</div>
                      <p className="text-[13px] text-[#442721]/90 leading-relaxed">
                        {business.generated_profile.value_proposition}
                      </p>
                    </div>
                  </div>

                  <div className="sand-card p-4">
                    <div className="sand-mono-label text-[#8C655E] mb-2">Core Capabilities</div>
                    <ul className="space-y-1.5 text-[13px] text-[#442721]">
                      {(business.generated_profile.core_capabilities || []).map(
                        (c: string, i: number) => (
                          <li key={i} className="flex items-start gap-2">
                            <span className="font-mono text-[10px] text-[#A05F47] mt-1">
                              0{i + 1}
                            </span>
                            <span>{c}</span>
                          </li>
                        )
                      )}
                    </ul>
                  </div>

                  <div className="sand-card p-4">
                    <div className="sand-mono-label text-[#8C655E] mb-2">Verified Proof Points</div>
                    <ul className="space-y-1.5 text-[13px] text-[#442721]">
                      {(business.generated_profile.proof_points || []).map(
                        (c: string, i: number) => (
                          <li key={i} className="flex items-start gap-2">
                            <CheckCircle2 className="w-3.5 h-3.5 text-[#774237] shrink-0 mt-0.5" />
                            <span>{c}</span>
                          </li>
                        )
                      )}
                    </ul>
                  </div>

                  <div className="sand-card p-3.5 flex items-start gap-3">
                    <span className="sand-mono-label text-[#A05F47] shrink-0 mt-0.5">Voice</span>
                    <span className="text-[13px] text-[#442621]/85">
                      {business.generated_profile.brand_voice}
                    </span>
                  </div>
                </div>
              ) : (
                <div className="sand-card p-10 text-center space-y-2">
                  <div className="font-serif text-xl text-[#442721]">No profile generated yet</div>
                  <p className="text-[13px] text-[#442621]/65 max-w-sm mx-auto">
                    Click <strong>Generate Business Profile</strong> to synthesize structured company intelligence using local Ollama Qwen3.
                  </p>
                </div>
              )}
            </section>
          </div>
        )}

        {/* ══ TAB 2: MULTI-PRODUCT & ICP STUDIO ════════════════════════ */}
        {tab === 'products' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-7 items-start">
            <section className="lg:col-span-8 space-y-6">
              {products.map((p, pIdx) => (
                <article
                  key={p.id}
                  className={`sand-panel p-6 space-y-4 ${
                    p.id === activeProductId ? 'ring-2 ring-[#C58066]' : ''
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-4 pb-4 border-b border-[#C7C3BD]/55">
                    <div>
                      <div className="flex items-center gap-2.5">
                        <span className="sand-mono-label text-[#8C655E]">
                          Product 0{pIdx + 1}
                        </span>
                        {p.id === activeProductId && (
                          <span className="sand-mono-label px-2 py-0.5 rounded-[4px] bg-[#774237] text-[#FAF9F5]">
                            Active Workspace
                          </span>
                        )}
                      </div>
                      <h3 className="font-serif text-[28px] leading-tight text-[#442721] mt-1">
                        {p.name}
                      </h3>
                      <p className="text-[13.5px] text-[#774237] mt-0.5">{p.tagline}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      {p.id !== activeProductId && (
                        <button
                          onClick={() => setActiveProductId(p.id)}
                          className="sand-btn-outline-light px-3 py-1.5 text-xs font-medium"
                        >
                          Switch Active
                        </button>
                      )}
                      <button
                        onClick={() => handleGenerateICP(p.id)}
                        disabled={busyKey === `icp_${p.id}`}
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-medium sand-btn-primary"
                      >
                        <Sparkles className="w-3.5 h-3.5" />
                        {busyKey === `icp_${p.id}` ? 'Generating ICP...' : 'Generate Product ICP'}
                      </button>
                    </div>
                  </div>

                  <p className="text-[13.5px] text-[#442621]/85 leading-relaxed">{p.description}</p>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-[12.5px]">
                    <div className="sand-card px-3.5 py-2.5">
                      <span className="sand-mono-label text-[#8C655E] block">Pricing</span>
                      <span className="text-[#442721] font-medium">{p.pricing || 'N/A'}</span>
                    </div>
                    <div className="sand-card px-3.5 py-2.5">
                      <span className="sand-mono-label text-[#8C655E] block">Entry Offer</span>
                      <span className="text-[#442721]">{p.offer_entry || 'N/A'}</span>
                    </div>
                  </div>

                  {p.icp ? (
                    <div className="sand-card p-4 space-y-4">
                      <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-[#C7C3BD]/45">
                        <span className="sand-mono-label text-[#774237]">
                          Product-Specific ICP · {p.icp.model_used}
                        </span>
                        <span className="sand-mono-label px-2 py-0.5 rounded-[4px] bg-[#C38264]/20 text-[#A05F47]">
                          Local Embedding: {p.icp.has_embedding ? 'Ready' : 'Pending'}
                        </span>
                      </div>

                      <p className="text-[13.5px] text-[#442721] leading-relaxed">
                        {p.icp.icp_summary}
                      </p>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-[12.5px]">
                        <div>
                          <div className="sand-mono-label text-[#8C655E] mb-1.5">
                            Target Industries
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {p.icp.target_industries.map((x, i) => (
                              <span
                                key={i}
                                className="px-2.5 py-0.5 rounded-[4px] bg-[#EFEDE4] border border-[#C7C3BD]/70 text-[#442721]"
                              >
                                {x}
                              </span>
                            ))}
                          </div>
                        </div>
                        <div>
                          <div className="sand-mono-label text-[#8C655E] mb-1.5">
                            Decision-Maker Titles
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {p.icp.decision_maker_titles.map((x, i) => (
                              <span
                                key={i}
                                className="px-2.5 py-0.5 rounded-[4px] bg-[#C38264]/20 text-[#774237] font-medium"
                              >
                                {x}
                              </span>
                            ))}
                          </div>
                        </div>
                        <div>
                          <div className="sand-mono-label text-[#8C655E] mb-1.5">
                            Observable Buying Triggers
                          </div>
                          <ul className="space-y-1 text-[#442721]/85">
                            {p.icp.buying_triggers.map((x, i) => (
                              <li key={i} className="flex gap-2">
                                <span className="text-[#A05F47]">•</span>
                                <span>{x}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                        <div>
                          <div className="sand-mono-label text-[#8C655E] mb-1.5">
                            Pain Points &amp; Disqualifiers
                          </div>
                          <ul className="space-y-1 text-[#442721]/85">
                            {p.icp.pain_points.slice(0, 3).map((x, i) => (
                              <li key={i} className="flex gap-2">
                                <span className="text-[#8C655E]">•</span>
                                <span>{x}</span>
                              </li>
                            ))}
                          </ul>
                          {p.icp.disqualifiers.length > 0 && (
                            <div className="mt-2 pt-2 border-t border-[#C7C3BD]/40 text-[12px] text-[#774237]">
                              <strong>Disqualifiers:</strong> {p.icp.disqualifiers.join('; ')}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="sand-card p-5 text-center text-[13px] text-[#442621]/65">
                      No ICP generated yet for <strong>{p.name}</strong>. Click{' '}
                      <strong>Generate Product ICP</strong> above.
                    </div>
                  )}
                </article>
              ))}
            </section>

            {/* Right Floating Panel: Add Product */}
            <section className="lg:col-span-4 sand-panel p-6 space-y-3.5">
              <div className="pb-3 border-b border-[#C7C3BD]/55">
                <div className="sand-mono-label text-[#8C655E]">Catalog / New Entry</div>
                <h3 className="font-serif text-[22px] text-[#442721] mt-0.5 flex items-center gap-2">
                  <Plus className="w-4 h-4 text-[#774237]" />
                  Add Product
                </h3>
              </div>
              <input
                placeholder="Product name *"
                value={newProdName}
                onChange={(e) => setNewProdName(e.target.value)}
                className="w-full px-3 py-2 text-[13px] sand-input"
              />
              <input
                placeholder="Short tagline"
                value={newProdTagline}
                onChange={(e) => setNewProdTagline(e.target.value)}
                className="w-full px-3 py-2 text-[13px] sand-input"
              />
              <textarea
                rows={3}
                placeholder="Product description"
                value={newProdDesc}
                onChange={(e) => setNewProdDesc(e.target.value)}
                className="w-full px-3 py-2 text-[13px] sand-input"
              />
              <input
                placeholder="Pricing (e.g., $1,500/mo)"
                value={newProdPricing}
                onChange={(e) => setNewProdPricing(e.target.value)}
                className="w-full px-3 py-2 text-[13px] sand-input"
              />
              <input
                placeholder="Free entry offer for cold emails"
                value={newProdOffer}
                onChange={(e) => setNewProdOffer(e.target.value)}
                className="w-full px-3 py-2 text-[13px] sand-input"
              />
              <textarea
                rows={3}
                placeholder="Key benefits (one per line)"
                value={newProdBenefits}
                onChange={(e) => setNewProdBenefits(e.target.value)}
                className="w-full px-3 py-2 text-[13px] sand-input"
              />
              <button
                onClick={handleCreateProduct}
                disabled={busyKey === 'create_prod'}
                className="w-full py-2.5 text-[13px] font-medium sand-btn-primary"
              >
                Create Product
              </button>
            </section>
          </div>
        )}

        {/* ══ TAB 3: PROSPECTS, LOCAL RESEARCH & SIGNALS ═══════════════ */}
        {tab === 'prospects' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-7 items-start">
            {/* Left Sidebar: Prospect Directory + Add Form */}
            <aside className="lg:col-span-4 space-y-5">
              <div className="sand-panel p-5 space-y-3.5">
                <div className="flex items-center justify-between gap-2 pb-3 border-b border-[#C7C3BD]/55">
                  <div>
                    <div className="sand-mono-label text-[#8C655E]">
                      {prospects.length} Accounts
                    </div>
                    <h2 className="font-serif text-[22px] text-[#442721]">Prospects</h2>
                  </div>
                  <button
                    onClick={handleDeterministicScoreAll}
                    disabled={busyKey === 'det_score_all'}
                    className="sand-btn-outline-light px-2.5 py-1.5 text-[11px] font-medium"
                    title="Runs locally via rules + embeddings even when Ollama is stopped"
                  >
                    Score All (No LLM)
                  </button>
                </div>

                <p className="text-[12px] text-[#442621]/70">
                  Scoped to active product:{' '}
                  <strong className="text-[#774237]">{activeProduct?.name}</strong>
                </p>

                <div className="space-y-2 max-h-[440px] overflow-y-auto pr-1">
                  {prospects.map((p) => {
                    const sc = p.intelligence?.score_total;
                    const tier = p.intelligence?.priority_tier || 'unscored';
                    const selected = selectedProspectId === p.id;
                    return (
                      <button
                        key={p.id}
                        onClick={() => setSelectedProspectId(p.id)}
                        className={`w-full text-left p-3 rounded-[6px] border transition ${
                          selected
                            ? 'bg-[#FAF9F5] border-[#774237] shadow-sm'
                            : 'bg-[#FAF8F5]/60 border-[#C7C3BD]/50 hover:bg-[#FAF9F5]'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[13.5px] font-medium text-[#442721]">
                            {p.company_name}
                          </span>
                          <span
                            className={`sand-mono-label px-2 py-0.5 rounded-[4px] border ${
                              TIER_STYLES[tier] || TIER_STYLES.unscored
                            }`}
                          >
                            {sc !== null && sc !== undefined ? `${sc}` : '—'}
                          </span>
                        </div>
                        <div className="text-[12px] text-[#442621]/75 mt-0.5">
                          {p.contact_name} · {p.contact_title}
                        </div>
                        <div className="flex justify-between mt-1.5 sand-mono-label text-[#8C655E]">
                          <span className="truncate max-w-[160px]">{p.industry}</span>
                          <span>{p.doc_count} docs</span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Add Prospect Locally */}
              <div className="sand-panel p-5 space-y-2.5">
                <div className="sand-mono-label text-[#8C655E]">Add Account Locally</div>
                <input
                  placeholder="Company name *"
                  value={newProspCompany}
                  onChange={(e) => setNewProspCompany(e.target.value)}
                  className="w-full px-3 py-1.5 text-[12.5px] sand-input"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    placeholder="Domain (acme.com)"
                    value={newProspDomain}
                    onChange={(e) => setNewProspDomain(e.target.value)}
                    className="px-2.5 py-1.5 text-[12.5px] sand-input"
                  />
                  <input
                    placeholder="Industry"
                    value={newProspIndustry}
                    onChange={(e) => setNewProspIndustry(e.target.value)}
                    className="px-2.5 py-1.5 text-[12.5px] sand-input"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    placeholder="Contact name"
                    value={newProspContact}
                    onChange={(e) => setNewProspContact(e.target.value)}
                    className="px-2.5 py-1.5 text-[12.5px] sand-input"
                  />
                  <input
                    placeholder="Title (VP Eng, CISO)"
                    value={newProspTitle}
                    onChange={(e) => setNewProspTitle(e.target.value)}
                    className="px-2.5 py-1.5 text-[12.5px] sand-input"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    placeholder="Company size"
                    value={newProspSize}
                    onChange={(e) => setNewProspSize(e.target.value)}
                    className="px-2.5 py-1.5 text-[12.5px] sand-input"
                  />
                  <input
                    placeholder="Email"
                    value={newProspEmail}
                    onChange={(e) => setNewProspEmail(e.target.value)}
                    className="px-2.5 py-1.5 text-[12.5px] sand-input"
                  />
                </div>
                <button
                  onClick={handleAddProspect}
                  disabled={busyKey === 'add_prospect'}
                  className="w-full py-2 text-xs font-medium sand-btn-outline-light"
                >
                  Save Prospect
                </button>
              </div>
            </aside>

            {/* Right Main Floating Panel: Account Intelligence */}
            <section className="lg:col-span-8 space-y-5">
              {selectedProspectDetail ? (
                <>
                  <div className="sand-panel p-6 space-y-5">
                    <div className="flex flex-wrap items-start justify-between gap-4 pb-4 border-b border-[#C7C3BD]/55">
                      <div>
                        <div className="sand-mono-label text-[#8C655E]">
                          {selectedProspectDetail.industry} · {selectedProspectDetail.company_size}
                        </div>
                        <h2 className="font-serif text-[30px] leading-tight text-[#442721] mt-1">
                          {selectedProspectDetail.company_name}
                        </h2>
                        <p className="text-[13px] text-[#442621]/80 mt-1">
                          {selectedProspectDetail.contact_name} ({selectedProspectDetail.contact_title}) —{' '}
                          <span className="font-mono text-[12px] text-[#774237]">
                            {selectedProspectDetail.contact_email}
                          </span>
                        </p>
                      </div>

                      <button
                        onClick={() => handleProspectWorkflow(selectedProspectDetail.id, 'full')}
                        disabled={Boolean(busyKey)}
                        className="inline-flex items-center gap-2 px-4 py-2.5 text-[13px] font-medium sand-btn-primary"
                      >
                        <Play className="w-3.5 h-3.5" />
                        {busyKey === `wf_${selectedProspectDetail.id}_full`
                          ? pipelineLabel || 'Running LangGraph...'
                          : `Run Full Offline Pipeline`}
                      </button>
                    </div>

                    {/* Step-by-Step Workflow Buttons */}
                    <div className="flex flex-wrap gap-2">
                      {[
                        { step: 'research', label: '03 Research' },
                        { step: 'signals', label: '04 Buying Signals' },
                        { step: 'problem_statement', label: '05 Problem Statement' },
                        { step: 'score', label: '07 Hybrid Score' },
                        { step: 'email', label: '06 Generate Email' },
                      ].map((b) => (
                        <button
                          key={b.step}
                          onClick={() => handleProspectWorkflow(selectedProspectDetail.id, b.step)}
                          disabled={Boolean(busyKey)}
                          className="sand-btn-outline-light px-3 py-1.5 text-xs font-medium disabled:opacity-50"
                        >
                          {busyKey === `wf_${selectedProspectDetail.id}_${b.step}`
                            ? 'Running...'
                            : b.label}
                        </button>
                      ))}
                    </div>

                    {/* Research Brief + Problem Statement */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div className="sand-card p-4 space-y-2.5">
                        <div className="sand-mono-label text-[#8C655E]">
                          Research Brief (Local Data)
                        </div>
                        {selectedProspectDetail.intelligence?.research_brief?.company_overview ? (
                          <div className="space-y-2.5 text-[13px] text-[#442721]">
                            <p className="leading-relaxed">
                              {selectedProspectDetail.intelligence.research_brief.company_overview}
                            </p>
                            {(selectedProspectDetail.intelligence.research_brief.tech_stack_observed || []).length > 0 && (
                              <div className="flex flex-wrap gap-1.5">
                                {selectedProspectDetail.intelligence.research_brief.tech_stack_observed.map(
                                  (t: string, i: number) => (
                                    <span
                                      key={i}
                                      className="sand-mono-label px-2 py-0.5 rounded-[4px] bg-[#EFEDE4] border border-[#C7C3BD]/70 text-[#442721]"
                                    >
                                      {t}
                                    </span>
                                  )
                                )}
                              </div>
                            )}
                            <ul className="space-y-1 text-[12px] text-[#442621]/75">
                              {(selectedProspectDetail.intelligence.research_brief.key_facts || []).map(
                                (f: string, i: number) => (
                                  <li key={i} className="flex gap-1.5">
                                    <span className="text-[#A05F47]">•</span>
                                    <span>{f}</span>
                                  </li>
                                )
                              )}
                            </ul>
                          </div>
                        ) : (
                          <p className="text-[12.5px] text-[#442621]/55">
                            Not researched yet for {activeProduct?.name}.
                          </p>
                        )}
                      </div>

                      <div className="sand-card p-4 space-y-2.5">
                        <div className="sand-mono-label text-[#774237]">
                          Problem Statement · {activeProduct?.name}
                        </div>
                        {selectedProspectDetail.intelligence?.problem_statement?.headline ? (
                          <div className="space-y-2 text-[13px]">
                            <div className="font-serif text-[18px] leading-snug text-[#442721]">
                              {selectedProspectDetail.intelligence.problem_statement.headline}
                            </div>
                            <p className="text-[#442621]/85 leading-relaxed">
                              {selectedProspectDetail.intelligence.problem_statement.problem_statement}
                            </p>
                            <div className="text-[12px] text-[#774237] pt-1">
                              <strong>Business Impact:</strong>{' '}
                              {selectedProspectDetail.intelligence.problem_statement.business_impact}
                            </div>
                            <div className="text-[12px] text-[#442721]/80">
                              <strong>Product Fit:</strong>{' '}
                              {selectedProspectDetail.intelligence.problem_statement.product_fit_angle}
                            </div>
                          </div>
                        ) : (
                          <p className="text-[12.5px] text-[#442621]/55">Not generated yet.</p>
                        )}
                      </div>
                    </div>

                    {/* Buying Signals */}
                    <div className="space-y-2.5">
                      <div className="flex items-center justify-between">
                        <span className="sand-mono-label text-[#8C655E]">
                          Classified Buying Signals (
                          {selectedProspectDetail.intelligence?.buying_signals?.length || 0})
                        </span>
                        {selectedProspectDetail.intelligence?.generation_mode && (
                          <span className="sand-mono-label text-[#A05F47]">
                            {selectedProspectDetail.intelligence.generation_mode}
                          </span>
                        )}
                      </div>

                      {(selectedProspectDetail.intelligence?.buying_signals || []).length > 0 ? (
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                          {selectedProspectDetail.intelligence!.buying_signals.map((sig, i) => (
                            <div key={i} className="sand-card p-3.5 space-y-1.5">
                              <div className="flex items-start justify-between gap-2">
                                <span className="text-[13px] font-medium text-[#442721]">
                                  {sig.label}
                                </span>
                                <span className="sand-mono-label px-2 py-0.5 rounded-[4px] bg-[#C38264]/20 text-[#A05F47] shrink-0">
                                  {sig.strength} · {Math.round((sig.confidence || 0) * 100)}%
                                </span>
                              </div>
                              <p className="text-[12px] text-[#442621]/70">
                                Evidence: {sig.evidence}
                              </p>
                              <p className="text-[12px] text-[#774237]">{sig.relevance}</p>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="sand-card p-4 text-[12.5px] text-[#442621]/55">
                          No buying signals classified yet for {activeProduct?.name}.
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Local Documents + Isolated Online Web Collector */}
                  <div className="sand-panel p-6 space-y-4">
                    <div className="flex items-center justify-between pb-3 border-b border-[#C7C3BD]/55">
                      <div className="flex items-center gap-2">
                        <Database className="w-4 h-4 text-[#774237]" />
                        <h3 className="font-serif text-[21px] text-[#442721]">
                          Stored Local Prospect Documents ({selectedProspectDetail.documents?.length || 0})
                        </h3>
                      </div>
                      <span className="sand-mono-label text-[#8C655E]">Offline SQLite Store</span>
                    </div>

                    {(selectedProspectDetail.documents || []).map((doc) => (
                      <div key={doc.id} className="sand-card p-4 space-y-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[13px] font-medium text-[#442721]">
                            {doc.title}
                          </span>
                          <span className="sand-mono-label px-2 py-0.5 rounded-[4px] bg-[#EFEDE4] text-[#8C655E]">
                            {doc.collector_type}
                          </span>
                        </div>
                        <p className="text-[12.5px] text-[#442621]/80 leading-relaxed whitespace-pre-wrap">
                          {doc.raw_text}
                        </p>
                      </div>
                    ))}

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-3 border-t border-[#C7C3BD]/55">
                      <div className="space-y-2">
                        <div className="sand-mono-label text-[#774237]">
                          Add Local Document (100% Offline)
                        </div>
                        <input
                          placeholder="Document title"
                          value={newNoteTitle}
                          onChange={(e) => setNewNoteTitle(e.target.value)}
                          className="w-full px-3 py-1.5 text-[12.5px] sand-input"
                        />
                        <textarea
                          rows={2}
                          placeholder="Paste local notes, careers listing, or press release..."
                          value={newNoteBody}
                          onChange={(e) => setNewNoteBody(e.target.value)}
                          className="w-full px-3 py-1.5 text-[12.5px] sand-input"
                        />
                        <button
                          onClick={handleAddLocalDoc}
                          disabled={busyKey === 'add_doc'}
                          className="sand-btn-outline-light px-3.5 py-1.5 text-xs font-medium"
                        >
                          Store Locally
                        </button>
                      </div>

                      <div className="space-y-2">
                        <div className="flex items-center gap-1.5 sand-mono-label text-[#8C655E]">
                          <Globe className="w-3.5 h-3.5 text-[#774237]" />
                          Optional Web Collector (Online Only · No LLM)
                        </div>
                        <input
                          placeholder="https://example.com"
                          value={webUrl}
                          onChange={(e) => setWebUrl(e.target.value)}
                          className="w-full px-3 py-1.5 text-[12.5px] sand-input"
                        />
                        <div className="flex gap-2">
                          <select
                            value={webMethod}
                            onChange={(e) => setWebMethod(e.target.value as any)}
                            className="px-2.5 py-1.5 text-[12px] sand-input"
                          >
                            <option value="beautifulsoup4">BeautifulSoup4 (Fast HTML)</option>
                            <option value="playwright">Playwright (JS Rendered)</option>
                            <option value="scrapy">Scrapy (robots.txt Crawl)</option>
                          </select>
                          <button
                            onClick={handleWebCollect}
                            disabled={busyKey === 'web_collect'}
                            className="px-3.5 py-1.5 text-xs font-medium sand-btn-primary"
                          >
                            {busyKey === 'web_collect' ? 'Collecting...' : 'Collect Snapshot'}
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                </>
              ) : (
                <div className="sand-panel p-12 text-center text-[#442621]/65">
                  Select a prospect to inspect local research and run multi-product workflows.
                </div>
              )}
            </section>
          </div>
        )}

        {/* ══ TAB 4: SCORED & PRIORITISED PIPELINE ═════════════════════ */}
        {tab === 'pipeline' && (
          <section className="sand-panel p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-[#C7C3BD]/55">
              <div>
                <div className="sand-mono-label text-[#8C655E]">
                  Workflow 07 · Active Product: {activeProduct?.name}
                </div>
                <h2 className="font-serif text-[28px] text-[#442721] mt-0.5">
                  Prioritised Prospect Ranking
                </h2>
                <p className="text-[13px] text-[#442621]/70">
                  Switch Active Product in the top bar to compare how the same prospects rank differently per product.
                </p>
              </div>
              <button
                onClick={handleDeterministicScoreAll}
                disabled={busyKey === 'det_score_all'}
                className="px-4 py-2 text-xs font-medium sand-btn-primary"
              >
                Run Deterministic + Embedding Score All
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[#C7C3BD]/60 sand-mono-label text-[#8C655E]">
                    <th className="py-2.5 pr-4">Rank</th>
                    <th className="py-2.5 pr-4">Prospect</th>
                    <th className="py-2.5 pr-4">Score</th>
                    <th className="py-2.5 pr-4">Rule /30</th>
                    <th className="py-2.5 pr-4">Embed /30</th>
                    <th className="py-2.5 pr-4">Signals /25</th>
                    <th className="py-2.5 pr-4">LLM /15</th>
                    <th className="py-2.5">Rationale</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#C7C3BD]/40 text-[13px]">
                  {prospects.map((p, idx) => {
                    const sb = p.intelligence?.score_breakdown || {};
                    const score = p.intelligence?.score_total;
                    const tier = p.intelligence?.priority_tier || 'unscored';
                    return (
                      <tr key={p.id} className="hover:bg-[#FAF8F5]/65 transition">
                        <td className="py-3.5 pr-4 font-mono text-[12px] text-[#8C655E]">
                          0{idx + 1}
                        </td>
                        <td className="py-3.5 pr-4">
                          <div className="font-medium text-[#442721]">{p.company_name}</div>
                          <div className="text-[12px] text-[#442621]/65">
                            {p.contact_name} · {p.contact_title}
                          </div>
                        </td>
                        <td className="py-3.5 pr-4 min-w-[130px]">
                          <div className="flex items-center gap-2">
                            <span
                              className={`sand-mono-label px-2 py-0.5 rounded-[4px] border ${
                                TIER_STYLES[tier] || TIER_STYLES.unscored
                              }`}
                            >
                              {score ?? '—'} · {tier}
                            </span>
                          </div>
                          {score !== null && score !== undefined && (
                            <div className="w-24 h-1.5 bg-[#C7C3BB]/40 rounded-full mt-1.5 overflow-hidden">
                              <div
                                className="h-full bg-[#C58066] rounded-full"
                                style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
                              />
                            </div>
                          )}
                        </td>
                        <td className="py-3.5 pr-4 font-mono text-[12px]">{sb.rule_icp_score ?? '—'}</td>
                        <td className="py-3.5 pr-4 font-mono text-[12px]">
                          {sb.semantic_similarity_score ?? '—'}
                          {sb.semantic_cosine_raw !== undefined && (
                            <span className="text-[#8C655E] ml-1">({sb.semantic_cosine_raw})</span>
                          )}
                        </td>
                        <td className="py-3.5 pr-4 font-mono text-[12px]">
                          {sb.buying_signal_score ?? '—'}
                        </td>
                        <td className="py-3.5 pr-4 font-mono text-[12px]">
                          {sb.llm_qualification_score ?? '—'}
                        </td>
                        <td className="py-3.5 text-[12px] text-[#442621]/80 max-w-md">
                          {(sb.reasons || []).slice(0, 3).join(' · ') || 'Not scored yet'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {/* ══ TAB 5: OUTREACH STUDIO ═══════════════════════════════════ */}
        {tab === 'outreach' && (
          <section className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3 px-1">
              <div>
                <div className="sand-mono-label text-[#C58066]">
                  Workflow 06 · {activeProduct?.name}
                </div>
                <h2 className="font-serif text-[26px] text-[#FAF9F5]">
                  Personalised Outreach Drafts
                </h2>
              </div>
              <span className="sand-mono-label px-3 py-1.5 rounded-[4px] bg-[#C38264]/20 border border-[#C58066]/40 text-[#EFEDE4]">
                Simulated Sending Mode · Zero External Emails Sent
              </span>
            </div>

            {drafts.length === 0 ? (
              <div className="sand-panel p-12 text-center space-y-2">
                <div className="font-serif text-xl text-[#442721]">
                  No outreach drafts for {activeProduct?.name} yet
                </div>
                <p className="text-[13px] text-[#442621]/70">
                  Open <strong>03 Prospects</strong> and run <strong>06 Generate Email</strong> or{' '}
                  <strong>Run Full Offline Pipeline</strong>.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {drafts.map((d) => (
                  <article key={d.id} className="sand-panel p-6 space-y-4">
                    <div className="flex items-start justify-between gap-3 pb-3 border-b border-[#C7C3BD]/55">
                      <div>
                        <div className="text-[15px] font-medium text-[#442721]">
                          {d.contact_name} · {d.company_name}
                        </div>
                        <div className="font-mono text-[11px] text-[#8C655E] mt-0.5">
                          {d.contact_email} · {d.model_used}
                        </div>
                      </div>
                      <span className="sand-mono-label px-2.5 py-0.5 rounded-[4px] bg-[#C38264]/20 text-[#A05F47]">
                        {d.status}
                      </span>
                    </div>

                    <div className="sand-card p-4 space-y-2.5">
                      <div className="text-[13px] font-semibold text-[#774237]">
                        Subject: {d.subject}
                      </div>
                      <pre className="text-[13px] text-[#442721] whitespace-pre-wrap font-sans leading-relaxed">
                        {d.body}
                      </pre>
                    </div>

                    {(d.evidence_citations || []).length > 0 && (
                      <div className="space-y-1.5">
                        <div className="sand-mono-label text-[#8C655E]">
                          Grounded Local Evidence Citations
                        </div>
                        <ul className="space-y-1 text-[12px] text-[#442621]/85">
                          {d.evidence_citations.map((c: string, i: number) => (
                            <li key={i} className="flex gap-2">
                              <span className="font-mono text-[10px] text-[#A05F47] mt-0.5">
                                [{i + 1}]
                              </span>
                              <span>{c}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    <div className="flex gap-2.5 pt-3 border-t border-[#C7C3BD]/50">
                      <button
                        onClick={() => handleDraftStatus(d.id, 'approved')}
                        className="sand-btn-outline-light px-3.5 py-1.5 text-xs font-medium"
                      >
                        Approve Draft
                      </button>
                      <button
                        onClick={() => handleDraftStatus(d.id, 'simulated_sent')}
                        className="px-3.5 py-1.5 text-xs font-medium sand-btn-primary"
                      >
                        Mark Simulated Sent
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}

        {/* ══ TAB 6: REPLY CLASSIFICATION ══════════════════════════════ */}
        {tab === 'replies' && (
          <section className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3 px-1">
              <div>
                <div className="sand-mono-label text-[#C58066]">
                  Workflow 08 · {activeProduct?.name}
                </div>
                <h2 className="font-serif text-[26px] text-[#FAF9F5]">
                  Sample Conversations &amp; Reply Classification
                </h2>
              </div>
              <span className="sand-mono-label px-3 py-1.5 rounded-[4px] bg-[#FAF9F5]/[0.06] border border-[#F5F5F5]/15 text-[#EFEDE4]">
                Simulated Inbox Threads
              </span>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {conversations.map((c) => (
                <article key={c.id} className="sand-panel p-6 space-y-4">
                  <div className="flex items-start justify-between gap-3 pb-3 border-b border-[#C7C3BD]/55">
                    <div>
                      <div className="text-[15px] font-medium text-[#442721]">
                        {c.prospect_name} — {c.prospect_company}
                      </div>
                      <div className="text-[12px] text-[#8C655E] mt-0.5">Subject: {c.subject}</div>
                    </div>
                    <button
                      onClick={() => handleClassifyReply(c.id)}
                      disabled={busyKey === `reply_${c.id}`}
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-medium sand-btn-primary shrink-0"
                    >
                      <Sparkles className="w-3.5 h-3.5" />
                      {busyKey === `reply_${c.id}` ? 'Classifying...' : 'Classify Reply'}
                    </button>
                  </div>

                  <div className="space-y-2.5">
                    {(c.messages || []).map((m: any, i: number) => (
                      <div
                        key={i}
                        className={`p-3.5 rounded-[6px] text-[12.5px] leading-relaxed border ${
                          m.sender === 'prospect'
                            ? 'bg-[#FAF9F5] border-[#774237]/40 text-[#442721]'
                            : 'bg-[#FAF8F5]/45 border-[#C7C3BD]/50 text-[#442621]/70'
                        }`}
                      >
                        <div className="sand-mono-label text-[#8C655E] mb-1">
                          {m.sender === 'prospect'
                            ? `${c.prospect_name} · Prospect Reply`
                            : 'Harvey Outbound'}
                        </div>
                        {m.content}
                      </div>
                    ))}
                  </div>

                  {c.classified_intent && (
                    <div className="sand-card p-4 space-y-2.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`sand-mono-label px-2.5 py-0.5 rounded-[4px] border ${
                            INTENT_STYLES[c.classified_intent] || INTENT_STYLES.objection
                          }`}
                        >
                          {c.classified_intent} · {Math.round((c.confidence || 0) * 100)}%
                        </span>
                        <span className="sand-mono-label px-2 py-0.5 rounded-[4px] bg-[#EFEDE4] text-[#442721]">
                          {c.sentiment}
                        </span>
                        <span className="sand-mono-label px-2 py-0.5 rounded-[4px] bg-[#C38264]/20 text-[#A05F47]">
                          Stage: {c.recommended_stage}
                        </span>
                        <span className="font-mono text-[10px] text-[#8C655E] ml-auto">
                          {c.model_used}
                        </span>
                      </div>

                      {(c.key_points || []).length > 0 && (
                        <ul className="space-y-1 text-[12px] text-[#442721]/85">
                          {c.key_points.map((kp: string, idx: number) => (
                            <li key={idx} className="flex gap-1.5">
                              <span className="text-[#A05F47]">•</span>
                              <span>{kp}</span>
                            </li>
                          ))}
                        </ul>
                      )}

                      {c.suggested_reply && (
                        <div className="p-3 rounded-[5px] bg-[#EFEDE4] border border-[#C7C3BD]/60 text-[12.5px] text-[#442721]">
                          <span className="sand-mono-label text-[#774237] block mb-1">
                            Suggested Next Response
                          </span>
                          {c.suggested_reply}
                        </div>
                      )}
                    </div>
                  )}
                </article>
              ))}
            </div>
          </section>
        )}

        {/* ══ TAB 7: SYSTEM, HARDWARE, QUEUE & AUDIT LOGS ══════════════ */}
        {tab === 'system' && (
          <div className="space-y-7">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-7">
              {/* Hardware Awareness Panel (§5) */}
              <section className="sand-panel p-6 space-y-5">
                <div className="flex items-start justify-between gap-2 pb-4 border-b border-[#C7C3BD]/55">
                  <div>
                    <div className="sand-mono-label text-[#8C655E]">Hardware Awareness</div>
                    <h2 className="font-serif text-[24px] text-[#442721] mt-0.5">
                      System Resources &amp; Profiles
                    </h2>
                  </div>
                  <span className="sand-mono-label px-2.5 py-1 rounded-[4px] bg-[#C38264]/20 text-[#A05F47]">
                    Rec: {hardware?.hardware?.recommended_profile}
                  </span>
                </div>

                {hardware?.hardware && (
                  <div className="grid grid-cols-2 gap-3 text-[12.5px]">
                    <div className="sand-card p-3.5">
                      <div className="sand-mono-label text-[#8C655E]">Processor</div>
                      <div className="font-medium text-[#442721] mt-1">
                        {hardware.hardware.cpu_model}
                      </div>
                      <div className="text-[11.5px] text-[#442621]/65 mt-0.5">
                        {hardware.hardware.cpu_physical_cores} physical /{' '}
                        {hardware.hardware.cpu_logical_cores} logical
                      </div>
                    </div>
                    <div className="sand-card p-3.5">
                      <div className="sand-mono-label text-[#8C655E]">Memory</div>
                      <div className="font-mono text-[17px] text-[#442721] mt-1">
                        {hardware.hardware.ram_total_gb} GB
                      </div>
                      <div className="text-[11.5px] text-[#442621]/65">
                        {hardware.hardware.ram_available_gb} GB available
                      </div>
                    </div>
                    <div className="sand-card p-3.5 col-span-2">
                      <div className="sand-mono-label text-[#8C655E]">GPU / Compute Mode</div>
                      <div className="font-medium text-[#442721] mt-1">
                        {(hardware.hardware.gpus || []).map((g: any) => g.name).join(', ') ||
                          'CPU-Only (No dedicated GPU)'}
                      </div>
                      <div className="text-[11.5px] text-[#442621]/65 mt-0.5">
                        Dedicated GPU:{' '}
                        {hardware.hardware.has_dedicated_gpu
                          ? 'Yes'
                          : 'No (CPU / iGPU mode fully supported)'}
                      </div>
                    </div>
                  </div>
                )}

                <div className="p-3.5 rounded-[6px] bg-[#C38264]/15 border border-[#C58066]/40 text-[12.5px] text-[#442721]">
                  {hardware?.hardware?.recommendation_reason}
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {(['standard', 'high_performance'] as const).map((profKey) => {
                    const prof = hardware?.hardware?.profiles?.[profKey];
                    const active = status?.active_profile === profKey;
                    return (
                      <div
                        key={profKey}
                        className={`p-3.5 rounded-[6px] border space-y-2.5 ${
                          active
                            ? 'bg-[#FAF9F5] border-[#774237]'
                            : 'bg-[#FAF8F5]/55 border-[#C7C3BD]/60'
                        }`}
                      >
                        <div className="text-[13px] font-medium text-[#442721]">
                          {prof?.name || profKey}
                        </div>
                        <p className="text-[11.5px] text-[#442621]/70 leading-relaxed">
                          {prof?.description}
                        </p>
                        <button
                          onClick={() => handleSwitchProfile(profKey)}
                          className={`w-full py-1.5 text-xs font-medium ${
                            active ? 'sand-btn-primary' : 'sand-btn-outline-light'
                          }`}
                        >
                          {active
                            ? 'Active Profile'
                            : `Activate ${profKey === 'standard' ? 'Standard' : 'High-Perf'}`}
                        </button>
                      </div>
                    );
                  })}
                </div>

                <div className="space-y-2">
                  <div className="sand-mono-label text-[#8C655E]">
                    Installed Local Ollama Models ({status?.ollama?.installed_models?.length || 0})
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {(status?.ollama?.installed_models || []).map((m: string) => (
                      <button
                        key={m}
                        onClick={() => handleSwitchModel(m)}
                        className={`px-3 py-1.5 rounded-[5px] border font-mono text-xs transition ${
                          status?.active_model === m
                            ? 'bg-[#774237] border-[#774237] text-[#FAF9F5]'
                            : 'bg-[#FAF9F5] border-[#C7C3BD] text-[#442721] hover:border-[#774237]'
                        }`}
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                </div>
              </section>

              {/* Failure Handling & Deferred Task Queue (§6) */}
              <section className="sand-panel p-6 space-y-5">
                <div className="flex items-start justify-between gap-2 pb-4 border-b border-[#C7C3BD]/55">
                  <div>
                    <div className="sand-mono-label text-[#8C655E]">Outage Resilience</div>
                    <h2 className="font-serif text-[24px] text-[#442721] mt-0.5">
                      Failure Handling &amp; AI Queue
                    </h2>
                  </div>
                  <button
                    onClick={handleProcessQueue}
                    disabled={busyKey === 'process_queue'}
                    className="px-3.5 py-1.5 text-xs font-medium sand-btn-primary"
                  >
                    {busyKey === 'process_queue' ? 'Processing...' : 'Process Queue Now'}
                  </button>
                </div>

                <div className="sand-card p-4 space-y-2 text-[12px]">
                  <div className="flex justify-between gap-2">
                    <span className="sand-mono-label text-[#8C655E]">Local Endpoint</span>
                    <span className="font-mono text-[#774237]">{status?.ollama?.endpoint}</span>
                  </div>
                  <div className="flex justify-between gap-2">
                    <span className="sand-mono-label text-[#8C655E]">Cloud Fallback</span>
                    <span className="font-mono font-medium text-[#774237]">
                      DISABLED (Hard-Blocked)
                    </span>
                  </div>
                  <div className="flex justify-between gap-2">
                    <span className="sand-mono-label text-[#8C655E]">Local Embeddings</span>
                    <span className="font-mono text-[#442721]">
                      {status?.embeddings?.model_name}
                    </span>
                  </div>
                </div>

                <div className="space-y-2.5 max-h-80 overflow-y-auto">
                  {queueTasks.length === 0 ? (
                    <div className="sand-card p-7 text-center text-[12.5px] text-[#442621]/65 leading-relaxed">
                      No queued tasks. To verify outage handling: stop Ollama, trigger any AI
                      workflow, observe deterministic fallback + queued task here, then restart
                      Ollama and click <strong>Process Queue Now</strong>.
                    </div>
                  ) : (
                    queueTasks.map((t) => (
                      <div key={t.id} className="sand-card p-3.5 text-[12px] space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-medium text-[#442721]">
                            {t.workflow_type}
                          </span>
                          <span className="sand-mono-label px-2 py-0.5 rounded-[4px] bg-[#C38264]/20 text-[#A05F47]">
                            {t.status}
                          </span>
                        </div>
                        <div className="font-mono text-[11px] text-[#8C655E]">
                          {t.id} · attempts: {t.attempts}
                        </div>
                        {t.result_summary && (
                          <div className="text-[#442721]">{t.result_summary}</div>
                        )}
                        {t.error_message && (
                          <div className="text-[#774237]">{t.error_message}</div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              </section>
            </div>

            {/* Verifiable Local Inference Audit Log (§4 & §11) */}
            <section className="sand-panel p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[#C7C3BD]/55">
                <div className="flex items-center gap-2.5">
                  <Activity className="w-4 h-4 text-[#774237]" />
                  <div>
                    <div className="sand-mono-label text-[#8C655E]">Zero-Cost Verification</div>
                    <h2 className="font-serif text-[24px] text-[#442721]">
                      Local Model Inference Audit Log
                    </h2>
                  </div>
                </div>
                {logSummary && (
                  <div className="flex flex-wrap gap-2">
                    <span className="sand-mono-label px-2.5 py-1 rounded-[4px] bg-[#FAF9F5] border border-[#C7C3BD] text-[#442721]">
                      Calls: {logSummary.total_calls}
                    </span>
                    <span className="sand-mono-label px-2.5 py-1 rounded-[4px] bg-[#C38264]/20 text-[#A05F47]">
                      External: {logSummary.external_llm_calls}
                    </span>
                    <span className="sand-mono-label px-2.5 py-1 rounded-[4px] bg-[#774237] text-[#FAF9F5]">
                      Total Cost: ${logSummary.total_cost_usd.toFixed(2)}
                    </span>
                    <span className="sand-mono-label px-2.5 py-1 rounded-[4px] bg-[#FAF9F5] border border-[#C7C3BD] text-[#442721]">
                      Avg: {logSummary.avg_latency_ms} ms
                    </span>
                  </div>
                )}
              </div>

              <div className="overflow-x-auto max-h-96 overflow-y-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-[#C7C3BD]/60 sand-mono-label text-[#8C655E]">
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
                  <tbody className="divide-y divide-[#C7C3BD]/35 font-mono text-[11.5px]">
                    {logs.map((l) => (
                      <tr key={l.id} className="hover:bg-[#FAF8F5]/65">
                        <td className="py-2.5 pr-3 text-[#8C655E]">
                          {String(l.timestamp).slice(0, 19)}
                        </td>
                        <td className="py-2.5 pr-3 text-[#442721]">
                          {l.workflow_type}/{l.node_name}
                        </td>
                        <td className="py-2.5 pr-3 text-[#774237] font-medium">{l.model}</td>
                        <td className="py-2.5 pr-3 text-[#442721]/85">{l.endpoint}</td>
                        <td className="py-2.5 pr-3 text-[#442721]">
                          {l.prompt_tokens}+{l.completion_tokens}
                        </td>
                        <td className="py-2.5 pr-3 text-[#442721]">{l.latency_ms}ms</td>
                        <td className="py-2.5 pr-3 text-[#A05F47] font-medium">$0.00</td>
                        <td className="py-2.5">
                          <span
                            className={`sand-mono-label px-1.5 py-0.5 rounded-[3px] ${
                              l.status === 'ok'
                                ? 'bg-[#C38264]/20 text-[#774237]'
                                : 'bg-rose-200 text-rose-900'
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

      {/* ── Quiet Sandstone Editorial Footer with Oversized Wordmark ───── */}
      <footer className="mt-12 border-t border-[#F5F5F5]/10 bg-[#1B1616] px-6 pt-12 pb-8 overflow-hidden">
        <div className="max-w-7xl mx-auto space-y-10">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-8 text-[13px]">
            <div className="space-y-2.5">
              <div className="sand-mono-label text-[#8C655E]">Workflows</div>
              <button
                onClick={() => setTab('business')}
                className="flex items-center gap-2 text-[#EFEDE4]/80 hover:text-[#FAF9F5]"
              >
                <span className="font-mono text-[11px] text-[#8C655E]">1.1</span> Business Profile
              </button>
              <button
                onClick={() => setTab('products')}
                className="flex items-center gap-2 text-[#EFEDE4]/80 hover:text-[#FAF9F5]"
              >
                <span className="font-mono text-[11px] text-[#8C655E]">1.2</span> Product ICPs
              </button>
              <button
                onClick={() => setTab('prospects')}
                className="flex items-center gap-2 text-[#EFEDE4]/80 hover:text-[#FAF9F5]"
              >
                <span className="font-mono text-[11px] text-[#8C655E]">1.3</span> Local Research
              </button>
            </div>
            <div className="space-y-2.5">
              <div className="sand-mono-label text-[#8C655E]">Execution</div>
              <button
                onClick={() => setTab('pipeline')}
                className="flex items-center gap-2 text-[#EFEDE4]/80 hover:text-[#FAF9F5]"
              >
                <span className="font-mono text-[11px] text-[#8C655E]">2.1</span> Hybrid Scoring
              </button>
              <button
                onClick={() => setTab('outreach')}
                className="flex items-center gap-2 text-[#EFEDE4]/80 hover:text-[#FAF9F5]"
              >
                <span className="font-mono text-[11px] text-[#8C655E]">2.2</span> Outreach Studio
              </button>
              <button
                onClick={() => setTab('replies')}
                className="flex items-center gap-2 text-[#EFEDE4]/80 hover:text-[#FAF9F5]"
              >
                <span className="font-mono text-[11px] text-[#8C655E]">2.3</span> Reply Triage
              </button>
            </div>
            <div className="space-y-2.5">
              <div className="sand-mono-label text-[#8C655E]">Verification</div>
              <button
                onClick={() => setTab('system')}
                className="flex items-center gap-2 text-[#EFEDE4]/80 hover:text-[#FAF9F5]"
              >
                <span className="font-mono text-[11px] text-[#8C655E]">3.1</span> Hardware &amp; Queue
              </button>
              <a
                href="/docs"
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-1.5 text-[#EFEDE4]/80 hover:text-[#FAF9F5]"
              >
                <span className="font-mono text-[11px] text-[#8C655E]">3.2</span> FastAPI OpenAPI
                <ArrowUpRight className="w-3 h-3 text-[#8C655E]" />
              </a>
            </div>
            <div className="space-y-2">
              <div className="sand-mono-label text-[#8C655E]">Local Guarantee</div>
              <p className="text-[12px] text-[#EFEDE4]/65 leading-relaxed">
                100% local Ollama + Qwen3 (Apache-2.0) + Sentence-Transformers + SQLite. Zero paid
                LLM APIs, zero external telemetry.
              </p>
            </div>
          </div>

          <div className="pt-4 border-t border-[#F5F5F5]/10 flex items-end justify-between">
            <div className="font-serif text-[56px] sm:text-[84px] leading-none tracking-[-0.03em] text-[#FAF9F5]/[0.07] select-none">
              Harvey
            </div>
            <div className="sand-mono-label text-[#8C655E] pb-2">
              Offline-Ready · Zero Cloud Fallback
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
