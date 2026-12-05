import React, { useEffect, useState } from 'react';
import { Download, FileSpreadsheet, FileText } from 'lucide-react';
import { api } from '../api/client';
import { ErrorBanner } from '../components/ErrorBanner';
import { RiskBadge, SeverityBadge } from '../components/RiskBadge';
import type { ReportSummary } from '../types';

export const ReportsExportsPage: React.FC = () => {
  const [summary, setSummary] = useState<ReportSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [includeSynthetic, setIncludeSynthetic] = useState(true);

  const loadSummary = async () => {
    setLoading(true);
    setError(null);
    try {
      setSummary(await api.getReportSummary({ include_synthetic: includeSynthetic }));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load compliance report.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSummary();
  }, [includeSynthetic]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Reports & Exports</h2>
          <p className="text-sm text-slate-500">
            Generate administrator safety summaries and export audit logs to CSV or JSON.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <label className="inline-flex items-center gap-1.5 text-xs text-slate-600 bg-white border border-slate-200 rounded-lg px-3 py-2 cursor-pointer">
            <input
              type="checkbox"
              checked={includeSynthetic}
              onChange={(e) => setIncludeSynthetic(e.target.checked)}
              className="rounded text-indigo-600"
            />
            Include Synthetic
          </label>
          <a
            href={api.exportCsvUrl({ include_synthetic: includeSynthetic })}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700"
          >
            <FileSpreadsheet className="w-4 h-4" />
            Export CSV
          </a>
          <a
            href={api.exportJsonUrl({ include_synthetic: includeSynthetic })}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white border border-slate-200 text-slate-700 text-xs font-medium hover:bg-slate-50"
          >
            <Download className="w-4 h-4" />
            Export JSON
          </a>
        </div>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {loading || !summary ? (
        <div className="p-8 text-sm text-slate-500">Generating report summary...</div>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
            <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <div className="text-xs text-slate-500 uppercase font-medium">Total Audited</div>
              <div className="mt-2 text-2xl font-bold text-slate-900">{summary.total_conversations}</div>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <div className="text-xs text-slate-500 uppercase font-medium">Compliance Rate</div>
              <div className="mt-2 text-2xl font-bold text-emerald-600">
                {summary.compliance_rate_pct.toFixed(1)}%
              </div>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <div className="text-xs text-slate-500 uppercase font-medium">Flagged Calls</div>
              <div className="mt-2 text-2xl font-bold text-rose-600">
                {summary.unsafe_conversations}
              </div>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <div className="text-xs text-slate-500 uppercase font-medium">Avg Risk Score</div>
              <div className="mt-2 text-2xl font-bold text-slate-900">
                {summary.average_risk_score.toFixed(1)}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-5 py-4 border-b border-slate-200 flex items-center gap-2">
                <FileText className="w-4 h-4 text-indigo-600" />
                <h3 className="text-sm font-semibold text-slate-900">
                  Frequently Occurring Policy Violations
                </h3>
              </div>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Rule ID</th>
                    <th className="px-4 py-3">Category</th>
                    <th className="px-4 py-3">Severity</th>
                    <th className="px-4 py-3 text-right">Count</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {summary.top_violations.map((v) => (
                    <tr key={`${v.rule_id}-${v.category}`}>
                      <td className="px-4 py-3 font-mono">{v.rule_id}</td>
                      <td className="px-4 py-3">{v.display_name}</td>
                      <td className="px-4 py-3">
                        <SeverityBadge severity={v.severity} />
                      </td>
                      <td className="px-4 py-3 text-right font-bold">{v.occurrences}</td>
                    </tr>
                  ))}
                  {summary.top_violations.length === 0 && (
                    <tr>
                      <td colSpan={4} className="px-4 py-6 text-center text-slate-400">
                        No violations recorded yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-5 py-4 border-b border-slate-200">
                <h3 className="text-sm font-semibold text-slate-900">
                  AI Agent Risk Breakdown
                </h3>
              </div>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Agent ID</th>
                    <th className="px-4 py-3">Calls</th>
                    <th className="px-4 py-3">Flagged</th>
                    <th className="px-4 py-3">Violations</th>
                    <th className="px-4 py-3 text-right">Avg Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {summary.agent_risk_summary.map((a) => (
                    <tr key={a.agent_id}>
                      <td className="px-4 py-3 font-mono font-medium">{a.agent_id}</td>
                      <td className="px-4 py-3">{a.total_calls}</td>
                      <td className="px-4 py-3">{a.flagged_calls}</td>
                      <td className="px-4 py-3">{a.violations}</td>
                      <td className="px-4 py-3 text-right font-semibold">{a.avg_risk_score.toFixed(1)}</td>
                    </tr>
                  ))}
                  {summary.agent_risk_summary.length === 0 && (
                    <tr>
                      <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                        No agent data available.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>

              <div className="p-4 border-t border-slate-200 bg-slate-50 flex flex-wrap gap-3">
                {summary.risk_breakdown.map((r) => (
                  <div key={r.risk_level} className="flex items-center gap-1.5 text-xs">
                    <RiskBadge level={r.risk_level} />
                    <span className="font-semibold text-slate-800">{r.count}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
