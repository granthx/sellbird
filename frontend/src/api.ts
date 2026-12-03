export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<{ status: number; data: T }> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  const text = await res.text();
  let data: any = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { raw: text };
  }
  if (!res.ok && res.status !== 202) {
    throw new Error(data?.detail || data?.error || `Request failed (${res.status})`);
  }
  return { status: res.status, data };
}

export interface Product {
  id: string;
  business_profile_id: string;
  name: string;
  tagline: string;
  description: string;
  pricing: string;
  key_benefits: string[];
  differentiators: string[];
  offer_entry: string;
  status: string;
  icp: {
    id: string;
    icp_summary: string;
    target_industries: string[];
    company_sizes: string[];
    decision_maker_titles: string[];
    pain_points: string[];
    buying_triggers: string[];
    disqualifiers: string[];
    has_embedding: boolean;
    model_used: string;
    generation_mode: string;
    updated_at: string;
  } | null;
}

export interface Prospect {
  id: string;
  company_name: string;
  domain: string;
  website: string;
  industry: string;
  company_size: string;
  location: string;
  contact_name: string;
  contact_title: string;
  contact_email: string;
  source: string;
  notes: string;
  doc_count: number;
  documents?: Array<{
    id: string;
    title: string;
    source_url: string;
    collector_type: string;
    raw_text: string;
    extracted_facts: string[];
    collected_at: string;
  }>;
  intelligence?: {
    research_brief: Record<string, any>;
    buying_signals: Array<{
      category: string;
      label: string;
      strength: string;
      confidence: number;
      evidence: string;
      relevance: string;
    }>;
    problem_statement: Record<string, any>;
    score_total: number | null;
    score_breakdown: Record<string, any>;
    priority_tier: string;
    generation_mode: string;
    model_used: string;
    updated_at: string;
  };
}
