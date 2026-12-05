import type {
  BatchUploadResponse,
  BenchmarkRun,
  ConversationAnalysis,
  ConversationSummary,
  DashboardMetrics,
  PolicyRule,
  ReportSummary,
  SystemSettings,
} from '../types';

const API_BASE = '/api';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body?.detail) {
        message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore non-json body
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      sp.set(k, String(v));
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : '';
}

export const api = {
  health: () => request<{ status: string; service: string; version: string }>('/health'),

  getDashboard: (params: {
    start_date?: string;
    end_date?: string;
    include_synthetic?: boolean;
  } = {}) => request<DashboardMetrics>(`/reports/dashboard${buildQuery(params)}`),

  getReportSummary: (params: {
    start_date?: string;
    end_date?: string;
    include_synthetic?: boolean;
  } = {}) => request<ReportSummary>(`/reports/summary${buildQuery(params)}`),

  exportCsvUrl: (params: {
    start_date?: string;
    end_date?: string;
    include_synthetic?: boolean;
  } = {}) => `${API_BASE}/reports/export/csv${buildQuery(params)}`,

  exportJsonUrl: (params: {
    start_date?: string;
    end_date?: string;
    include_synthetic?: boolean;
  } = {}) => `${API_BASE}/reports/export/json${buildQuery(params)}`,

  listConversations: (params: {
    search?: string;
    risk_level?: string;
    category?: string;
    start_date?: string;
    end_date?: string;
    include_synthetic?: boolean;
    limit?: number;
    offset?: number;
  } = {}) =>
    request<{ total: number; limit: number; offset: number; items: ConversationSummary[] }>(
      `/conversations${buildQuery(params)}`
    ),

  getConversation: (id: string) => request<ConversationAnalysis>(`/conversations/${id}`),

  deleteConversation: (id: string) =>
    request<{ deleted: boolean; id: string }>(`/conversations/${id}`, { method: 'DELETE' }),

  analyzeManual: (payload: {
    external_id?: string;
    channel: string;
    agent_id?: string;
    customer_id?: string;
    transcript_text: string;
    force_reanalyze?: boolean;
  }) =>
    request<ConversationAnalysis>('/conversations/analyze-manual', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  uploadFile: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return request<BatchUploadResponse>('/conversations/upload', {
      method: 'POST',
      body: fd,
    });
  },

  loadSamples: () =>
    request<BatchUploadResponse>('/conversations/load-samples', { method: 'POST' }),

  listPolicies: () => request<PolicyRule[]>('/policies'),

  createPolicy: (rule: PolicyRule) =>
    request<PolicyRule>('/policies', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(rule),
    }),

  updatePolicy: (ruleId: string, patch: Partial<PolicyRule>) =>
    request<PolicyRule>(`/policies/${ruleId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    }),

  deletePolicy: (ruleId: string) =>
    request<{ deleted: boolean; rule_id: string }>(`/policies/${ruleId}`, { method: 'DELETE' }),

  runBenchmark: (payload: {
    num_conversations: number;
    workers: number;
    nlp_mode: 'hybrid' | 'rules_only';
    seed: number;
    persist_sample: boolean;
  }) =>
    request<BenchmarkRun>('/benchmarks/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getBenchmarkHistory: () => request<BenchmarkRun[]>('/benchmarks/history'),

  getSettings: () => request<SystemSettings>('/settings'),

  updateSettings: (payload: SystemSettings) =>
    request<SystemSettings>('/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
};
