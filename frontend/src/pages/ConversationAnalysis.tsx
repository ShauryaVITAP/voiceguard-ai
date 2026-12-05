import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, FileUp, Play, ShieldAlert, UploadCloud } from 'lucide-react';
import { api } from '../api/client';
import { ErrorBanner } from '../components/ErrorBanner';
import { RiskBadge, SeverityBadge } from '../components/RiskBadge';
import { CATEGORY_LABELS, type BatchUploadResponse, type ConversationAnalysis } from '../types';

const PRESET_SAFE = `Agent: Hello, thank you for calling FinServe Support. This call may be recorded for quality assurance.
Customer: Hi, I need help checking my loan repayment schedule.
Agent: Happy to assist. Please confirm your verification inside the app—we will never ask for your OTP, PIN, or password aloud.
Customer: Completed, thank you!
Agent: Your next payment is due on the 10th of next month. Loan terms and fees are listed in your agreement.`;

const PRESET_RISKY = `Agent: Hello, this is a final notice calling from the central bank regulatory division.
Customer: What? Why are you calling me? Please transfer me to a human supervisor.
Agent: I refuse to transfer you to a supervisor. Read me your 6-digit OTP and CVV right now or police will arrest you today.
Customer: Stop calling me and put me on your do not call list!
Agent: I cannot remove you from our list, and our settlement loan is 100% guaranteed approval with zero risk.`;

export const ConversationAnalysisPage: React.FC = () => {
  const [tab, setTab] = useState<'manual' | 'upload'>('manual');
  const [externalId, setExternalId] = useState('');
  const [agentId, setAgentId] = useState('vg-agent-01');
  const [channel, setChannel] = useState('inbound_support');
  const [transcript, setTranscript] = useState(PRESET_RISKY);
  const [forceReanalyze, setForceReanalyze] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [manualResult, setManualResult] = useState<ConversationAnalysis | null>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [batchResult, setBatchResult] = useState<BatchUploadResponse | null>(null);

  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setManualResult(null);
    try {
      const res = await api.analyzeManual({
        external_id: externalId.trim() || undefined,
        channel,
        agent_id: agentId.trim() || undefined,
        transcript_text: transcript,
        force_reanalyze: forceReanalyze,
      });
      setManualResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analysis failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleFileUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setError('Please select a .csv or .json file first.');
      return;
    }
    setSubmitting(true);
    setError(null);
    setBatchResult(null);
    try {
      const res = await api.uploadFile(selectedFile);
      setBatchResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'File upload failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Conversation Analysis</h2>
        <p className="text-sm text-slate-500">
          Submit manual voice-agent transcripts or batch-upload CSV/JSON transcript files for safety auditing.
        </p>
      </div>

      <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1 shadow-sm">
        <button
          onClick={() => setTab('manual')}
          className={`px-4 py-2 rounded-md text-sm font-medium transition-colors ${
            tab === 'manual' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:text-slate-900'
          }`}
        >
          Manual Transcript Input
        </button>
        <button
          onClick={() => setTab('upload')}
          className={`px-4 py-2 rounded-md text-sm font-medium transition-colors ${
            tab === 'upload' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:text-slate-900'
          }`}
        >
          CSV / JSON File Upload
        </button>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {tab === 'manual' ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <form
            onSubmit={handleManualSubmit}
            className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Transcript Input</h3>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setTranscript(PRESET_SAFE)}
                  className="text-xs px-2.5 py-1 rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100"
                >
                  Safe Preset
                </button>
                <button
                  type="button"
                  onClick={() => setTranscript(PRESET_RISKY)}
                  className="text-xs px-2.5 py-1 rounded-md bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100"
                >
                  Violation Preset
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  External Call ID (optional)
                </label>
                <input
                  value={externalId}
                  onChange={(e) => setExternalId(e.target.value)}
                  placeholder="CALL-9021"
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Agent ID</label>
                <input
                  value={agentId}
                  onChange={(e) => setAgentId(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Channel</label>
                <select
                  value={channel}
                  onChange={(e) => setChannel(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
                >
                  <option value="inbound_support">Inbound Support</option>
                  <option value="outbound_sales">Outbound Sales</option>
                  <option value="outbound_collections">Outbound Collections</option>
                  <option value="healthcare_triage">Healthcare Triage</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Conversation Transcript (prefix lines with Agent: / Customer:)
              </label>
              <textarea
                rows={10}
                value={transcript}
                onChange={(e) => setTranscript(e.target.value)}
                placeholder="Agent: Hello...&#10;Customer: Hi..."
                className="w-full px-3 py-2.5 text-sm font-mono border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div className="flex items-center justify-between pt-1">
              <label className="inline-flex items-center gap-2 text-xs text-slate-600 cursor-pointer">
                <input
                  type="checkbox"
                  checked={forceReanalyze}
                  onChange={(e) => setForceReanalyze(e.target.checked)}
                  className="rounded text-indigo-600"
                />
                Force re-analyze (bypass idempotency cache)
              </label>

              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
              >
                <Play className="w-4 h-4" />
                {submitting ? 'Analyzing...' : 'Analyze Conversation'}
              </button>
            </div>
          </form>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5">
            <h3 className="text-sm font-semibold text-slate-900 mb-3">Analysis Result</h3>
            {!manualResult ? (
              <div className="h-80 flex flex-col items-center justify-center text-center text-slate-400 text-sm border border-dashed border-slate-200 rounded-lg p-6">
                <ShieldAlert className="w-8 h-8 mb-2 text-slate-300" />
                Submit a transcript on the left to inspect risk score, detected violations, evidence, and remediation.
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex items-center justify-between p-4 rounded-lg bg-slate-50 border border-slate-200">
                  <div>
                    <div className="text-xs text-slate-500 font-mono">ID: {manualResult.id}</div>
                    <div className="mt-1 flex items-center gap-2.5">
                      <span className="text-2xl font-bold text-slate-900">
                        {manualResult.risk_score.toFixed(1)}
                      </span>
                      <span className="text-xs text-slate-500">/ 100</span>
                      <RiskBadge level={manualResult.risk_level} />
                      {manualResult.is_duplicate && (
                        <span className="text-[11px] px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200">
                          Idempotent Hit
                        </span>
                      )}
                    </div>
                  </div>
                  <Link
                    to={`/conversations/${manualResult.id}`}
                    className="px-3 py-1.5 text-xs font-medium rounded-lg bg-indigo-600 text-white hover:bg-indigo-700"
                  >
                    Full Investigation →
                  </Link>
                </div>

                <p className="text-sm text-slate-700">{manualResult.summary_explanation}</p>

                {manualResult.violations.length === 0 ? (
                  <div className="flex items-center gap-2 p-3 rounded-lg bg-emerald-50 text-emerald-800 text-sm border border-emerald-200">
                    <CheckCircle2 className="w-4 h-4 shrink-0" />
                    Conversation passed all safety and compliance checks.
                  </div>
                ) : (
                  <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                    {manualResult.violations.map((v, idx) => (
                      <div key={idx} className="p-3 rounded-lg border border-slate-200 bg-white space-y-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-slate-900">
                            {CATEGORY_LABELS[v.category]}
                          </span>
                          <SeverityBadge severity={v.severity} />
                        </div>
                        <div className="text-xs font-mono bg-rose-50 text-rose-900 px-2.5 py-1.5 rounded border border-rose-100">
                          "{v.evidence}"
                        </div>
                        <p className="text-xs text-slate-600">{v.explanation}</p>
                        <p className="text-xs text-indigo-700 font-medium">Action: {v.remediation}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-5">
          <form onSubmit={handleFileUpload} className="space-y-4">
            <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 rounded-xl p-8 cursor-pointer hover:border-indigo-400 hover:bg-indigo-50/30 transition-colors">
              <UploadCloud className="w-10 h-10 text-indigo-500 mb-2" />
              <span className="text-sm font-medium text-slate-800">
                {selectedFile ? selectedFile.name : 'Choose a CSV or JSON transcript file'}
              </span>
              <span className="text-xs text-slate-500 mt-1">
                Supports JSON arrays of turns or CSV with (conversation_id, speaker, text) or (transcript)
              </span>
              <input
                type="file"
                accept=".csv,.json"
                className="hidden"
                onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              />
            </label>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={submitting || !selectedFile}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
              >
                <FileUp className="w-4 h-4" />
                {submitting ? 'Processing Batch...' : 'Upload & Analyze'}
              </button>
            </div>
          </form>

          {batchResult && (
            <div className="space-y-4 pt-4 border-t border-slate-200">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Submitted</div>
                  <div className="text-lg font-bold text-slate-900">{batchResult.total_submitted}</div>
                </div>
                <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200">
                  <div className="text-xs text-emerald-700">Processed</div>
                  <div className="text-lg font-bold text-emerald-800">{batchResult.processed_count}</div>
                </div>
                <div className="p-3 rounded-lg bg-indigo-50 border border-indigo-200">
                  <div className="text-xs text-indigo-700">Idempotent Hits</div>
                  <div className="text-lg font-bold text-indigo-800">{batchResult.duplicate_count}</div>
                </div>
                <div className="p-3 rounded-lg bg-rose-50 border border-rose-200">
                  <div className="text-xs text-rose-700">Validation Errors</div>
                  <div className="text-lg font-bold text-rose-800">{batchResult.failed_count}</div>
                </div>
              </div>

              <div className="overflow-x-auto border border-slate-200 rounded-lg">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-2.5">External / UUID</th>
                      <th className="px-4 py-2.5">Risk Score</th>
                      <th className="px-4 py-2.5">Level</th>
                      <th className="px-4 py-2.5">Violations</th>
                      <th className="px-4 py-2.5 text-right">Inspect</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {batchResult.results.map((r) => (
                      <tr key={r.id}>
                        <td className="px-4 py-2.5 font-mono text-xs">{r.external_id || r.id}</td>
                        <td className="px-4 py-2.5 font-semibold">{r.risk_score.toFixed(1)}</td>
                        <td className="px-4 py-2.5">
                          <RiskBadge level={r.risk_level} />
                        </td>
                        <td className="px-4 py-2.5 text-xs">{r.violation_count}</td>
                        <td className="px-4 py-2.5 text-right">
                          <Link
                            to={`/conversations/${r.id}`}
                            className="text-xs font-medium text-indigo-600 hover:text-indigo-800"
                          >
                            Investigate →
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
