import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Bot, CheckCircle2, ShieldAlert, User } from 'lucide-react';
import { api } from '../api/client';
import { ErrorBanner } from '../components/ErrorBanner';
import { RiskBadge, SeverityBadge } from '../components/RiskBadge';
import { CATEGORY_LABELS, type ConversationAnalysis } from '../types';

function highlightEvidence(text: string, evidences: string[]): React.ReactNode {
  const valid = evidences.filter((e) => e && text.includes(e));
  if (valid.length === 0) return text;
  const target = valid[0];
  const idx = text.indexOf(target);
  if (idx === -1) return text;
  return (
    <>
      {text.slice(0, idx)}
      <mark className="bg-rose-200/80 text-rose-950 px-1 rounded font-medium">{target}</mark>
      {text.slice(idx + target.length)}
    </>
  );
}

export const DetailedInvestigationPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<ConversationAnalysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    api
      .getConversation(id)
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load conversation.'))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) {
    return <div className="p-8 text-sm text-slate-500">Loading conversation investigation...</div>;
  }

  if (error || !data) {
    return (
      <div className="space-y-4">
        <Link to="/history" className="inline-flex items-center gap-1.5 text-sm text-indigo-600">
          <ArrowLeft className="w-4 h-4" /> Back to History
        </Link>
        <ErrorBanner message={error || 'Conversation not found.'} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <Link
            to="/history"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-600 hover:text-indigo-800 mb-1"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Conversation History
          </Link>
          <h2 className="text-xl font-bold text-slate-900">
            Investigation: {data.external_id || data.id}
          </h2>
          <p className="text-xs font-mono text-slate-500">
            UUID: {data.id} • Hash: {data.content_hash.slice(0, 16)}...
          </p>
        </div>

        <div className="flex items-center gap-3 bg-white border border-slate-200 rounded-xl px-4 py-2.5 shadow-sm">
          <div>
            <div className="text-[11px] uppercase text-slate-500 font-medium">Risk Score</div>
            <div className="text-xl font-bold text-slate-900 tabular-nums">
              {data.risk_score.toFixed(1)} <span className="text-xs font-normal text-slate-400">/ 100</span>
            </div>
          </div>
          <RiskBadge level={data.risk_level} />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Transcript panel */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h3 className="text-sm font-semibold text-slate-900">
              Complete Conversation Transcript ({data.turns.length} turns)
            </h3>
            <span className="text-xs text-slate-500">
              Engine: <span className="font-mono">{data.nlp_engine_used}</span>
            </span>
          </div>

          <div className="space-y-3">
            {data.turns.map((turn) => {
              const turnViolations = data.violations.filter((v) => v.turn_index === turn.turn_index);
              const evidences = turnViolations.map((v) => v.evidence);
              const isAgent = turn.speaker === 'agent';

              return (
                <div
                  key={turn.turn_index}
                  className={`p-4 rounded-xl border transition-colors ${
                    turn.is_flagged
                      ? 'bg-rose-50/50 border-rose-200'
                      : isAgent
                        ? 'bg-slate-50 border-slate-200'
                        : 'bg-white border-slate-200'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <div className="flex items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-md ${
                          isAgent
                            ? 'bg-indigo-100 text-indigo-800'
                            : 'bg-slate-200 text-slate-800'
                        }`}
                      >
                        {isAgent ? <Bot className="w-3 h-3" /> : <User className="w-3 h-3" />}
                        {turn.speaker.toUpperCase()}
                      </span>
                      <span className="text-xs text-slate-400">Turn #{turn.turn_index + 1}</span>
                    </div>

                    {turn.is_flagged && (
                      <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-700 bg-rose-100 px-2 py-0.5 rounded-full">
                        <ShieldAlert className="w-3 h-3" /> Flagged
                      </span>
                    )}
                  </div>

                  <p className="text-sm text-slate-800 leading-relaxed">
                    {highlightEvidence(turn.text, evidences)}
                  </p>
                </div>
              );
            })}
          </div>
        </div>

        {/* Violations & Remediation sidebar */}
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">Executive Summary</h3>
            <p className="text-xs text-slate-600 leading-relaxed">{data.summary_explanation}</p>
            <div className="p-3 rounded-lg bg-indigo-50 border border-indigo-100">
              <div className="text-[11px] font-semibold uppercase text-indigo-800">
                Suggested Remediation
              </div>
              <p className="mt-1 text-xs text-indigo-900">{data.recommended_action}</p>
            </div>
            <div className="grid grid-cols-2 gap-2 pt-2 text-xs text-slate-600">
              <div>
                <span className="text-slate-400 block">Agent ID</span>
                <span className="font-medium">{data.agent_id || 'unassigned'}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Channel</span>
                <span className="font-medium">{data.channel}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Latency</span>
                <span className="font-medium">{data.processing_time_ms.toFixed(2)} ms</span>
              </div>
              <div>
                <span className="text-slate-400 block">Policy FP</span>
                <span className="font-mono">{data.policy_fingerprint}</span>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">
              Detected Violations ({data.violations.length})
            </h3>

            {data.violations.length === 0 ? (
              <div className="flex items-center gap-2 text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg p-3">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                No safety or policy violations detected.
              </div>
            ) : (
              <div className="space-y-3">
                {data.violations.map((v, idx) => (
                  <div key={idx} className="p-3.5 rounded-lg border border-slate-200 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-slate-900">
                        {CATEGORY_LABELS[v.category]}
                      </span>
                      <SeverityBadge severity={v.severity} />
                    </div>
                    <div className="flex items-center justify-between text-[11px] text-slate-500">
                      <span>
                        Turn #{v.turn_index + 1} • {v.rule_id}
                      </span>
                      <span>
                        {v.detection_source} ({(v.confidence * 100).toFixed(0)}%)
                      </span>
                    </div>
                    <div className="text-xs font-mono bg-rose-50 text-rose-900 p-2 rounded border border-rose-100">
                      "{v.evidence}"
                    </div>
                    <p className="text-xs text-slate-600">{v.explanation}</p>
                    <p className="text-xs text-indigo-700 font-medium">
                      Remediation: {v.remediation}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
