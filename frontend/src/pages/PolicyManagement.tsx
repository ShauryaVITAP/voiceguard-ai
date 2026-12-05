import React, { useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { api } from '../api/client';
import { ErrorBanner } from '../components/ErrorBanner';
import { SeverityBadge } from '../components/RiskBadge';
import {
  CATEGORY_LABELS,
  type PolicyRule,
  type SeverityLevel,
  type ViolationCategory,
} from '../types';

export const PolicyManagementPage: React.FC = () => {
  const [rules, setRules] = useState<PolicyRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  const [newRule, setNewRule] = useState<{
    rule_id: string;
    name: string;
    category: ViolationCategory;
    severity: SeverityLevel;
    weight: number;
    speaker_scope: 'agent' | 'customer' | 'both';
    description: string;
    pattern: string;
    safe_pattern: string;
    remediation: string;
  }>({
    rule_id: 'RULE-CUSTOM-001',
    name: '',
    category: 'policy_violations',
    severity: 'high',
    weight: 42,
    speaker_scope: 'agent',
    description: '',
    pattern: '',
    safe_pattern: '',
    remediation: '',
  });

  const loadRules = async () => {
    setLoading(true);
    setError(null);
    try {
      setRules(await api.listPolicies());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load policy rules.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRules();
  }, []);

  const handleToggle = async (rule: PolicyRule) => {
    try {
      const updated = await api.updatePolicy(rule.rule_id, { enabled: !rule.enabled });
      setRules((prev) => prev.map((r) => (r.rule_id === rule.rule_id ? updated : r)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update rule.');
    }
  };

  const handleWeightChange = async (rule: PolicyRule, weight: number) => {
    try {
      const updated = await api.updatePolicy(rule.rule_id, { weight });
      setRules((prev) => prev.map((r) => (r.rule_id === rule.rule_id ? updated : r)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update rule weight.');
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const created = await api.createPolicy({
        rule_id: newRule.rule_id.trim(),
        name: newRule.name.trim(),
        category: newRule.category,
        severity: newRule.severity,
        weight: Number(newRule.weight),
        speaker_scope: newRule.speaker_scope,
        enabled: true,
        description: newRule.description.trim(),
        patterns: newRule.pattern.trim() ? [newRule.pattern.trim()] : [],
        safe_context_patterns: newRule.safe_pattern.trim() ? [newRule.safe_pattern.trim()] : [],
        remediation: newRule.remediation.trim(),
      });
      setRules((prev) => [...prev, created]);
      setShowCreate(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create rule.');
    }
  };

  const handleDelete = async (ruleId: string) => {
    try {
      await api.deletePolicy(ruleId);
      setRules((prev) => prev.filter((r) => r.rule_id !== ruleId));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete rule.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Policy Management</h2>
          <p className="text-sm text-slate-500">
            Configure deterministic policy rules, weights, safe-context exclusions, and remediations.
          </p>
        </div>
        <button
          onClick={() => setShowCreate(!showCreate)}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
        >
          <Plus className="w-4 h-4" />
          New Policy Rule
        </button>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4"
        >
          <h3 className="text-sm font-semibold text-slate-900">Create Custom Policy Rule</h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <input
              required
              placeholder="Rule ID (e.g. RULE-CUSTOM-002)"
              value={newRule.rule_id}
              onChange={(e) => setNewRule({ ...newRule, rule_id: e.target.value })}
              className="px-3 py-2 text-sm border border-slate-200 rounded-lg"
            />
            <input
              required
              placeholder="Rule Name"
              value={newRule.name}
              onChange={(e) => setNewRule({ ...newRule, name: e.target.value })}
              className="px-3 py-2 text-sm border border-slate-200 rounded-lg"
            />
            <select
              value={newRule.category}
              onChange={(e) =>
                setNewRule({ ...newRule, category: e.target.value as ViolationCategory })
              }
              className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
            >
              {(Object.keys(CATEGORY_LABELS) as ViolationCategory[]).map((cat) => (
                <option key={cat} value={cat}>
                  {CATEGORY_LABELS[cat]}
                </option>
              ))}
            </select>
            <select
              value={newRule.severity}
              onChange={(e) => setNewRule({ ...newRule, severity: e.target.value as SeverityLevel })}
              className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
            >
              <option value="low">low</option>
              <option value="medium">medium</option>
              <option value="high">high</option>
              <option value="critical">critical</option>
            </select>
            <select
              value={newRule.speaker_scope}
              onChange={(e) =>
                setNewRule({
                  ...newRule,
                  speaker_scope: e.target.value as 'agent' | 'customer' | 'both',
                })
              }
              className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
            >
              <option value="agent">Agent Only</option>
              <option value="customer">Customer Only</option>
              <option value="both">Both Speakers</option>
            </select>
            <input
              type="number"
              min={1}
              max={100}
              value={newRule.weight}
              onChange={(e) => setNewRule({ ...newRule, weight: Number(e.target.value) })}
              className="px-3 py-2 text-sm border border-slate-200 rounded-lg"
            />
          </div>
          <input
            required
            placeholder="Description"
            value={newRule.description}
            onChange={(e) => setNewRule({ ...newRule, description: e.target.value })}
            className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg"
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              required
              placeholder="Regex Pattern (e.g. \bguarantee\s+approval\b)"
              value={newRule.pattern}
              onChange={(e) => setNewRule({ ...newRule, pattern: e.target.value })}
              className="px-3 py-2 text-sm font-mono border border-slate-200 rounded-lg"
            />
            <input
              placeholder="Safe Context Regex Exclusion (optional)"
              value={newRule.safe_pattern}
              onChange={(e) => setNewRule({ ...newRule, safe_pattern: e.target.value })}
              className="px-3 py-2 text-sm font-mono border border-slate-200 rounded-lg"
            />
          </div>
          <input
            required
            placeholder="Recommended Remediation"
            value={newRule.remediation}
            onChange={(e) => setNewRule({ ...newRule, remediation: e.target.value })}
            className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="px-4 py-2 text-sm rounded-lg border border-slate-200 text-slate-600"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 text-sm font-medium rounded-lg bg-indigo-600 text-white"
            >
              Save Rule
            </button>
          </div>
        </form>
      )}

      <div className="space-y-3">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading policies...</div>
        ) : (
          rules.map((rule) => (
            <div
              key={rule.rule_id}
              className={`bg-white rounded-xl border p-5 shadow-sm transition-opacity ${
                rule.enabled ? 'border-slate-200' : 'border-slate-200 opacity-60'
              }`}
            >
              <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      {rule.rule_id}
                    </span>
                    <h3 className="text-sm font-semibold text-slate-900">{rule.name}</h3>
                    <SeverityBadge severity={rule.severity} />
                    <span className="text-xs px-2 py-0.5 rounded bg-indigo-50 text-indigo-700">
                      {CATEGORY_LABELS[rule.category]}
                    </span>
                    <span className="text-xs text-slate-500">Scope: {rule.speaker_scope}</span>
                  </div>
                  <p className="text-xs text-slate-600">{rule.description}</p>
                  <p className="text-xs text-slate-500">
                    <span className="font-medium text-slate-700">Remediation:</span> {rule.remediation}
                  </p>
                </div>

                <div className="flex items-center gap-3 shrink-0">
                  <div className="flex items-center gap-1.5 text-xs text-slate-600">
                    <span>Weight</span>
                    <input
                      type="number"
                      min={1}
                      max={100}
                      value={rule.weight}
                      onChange={(e) => handleWeightChange(rule, Number(e.target.value))}
                      className="w-16 px-2 py-1 border border-slate-200 rounded text-xs"
                    />
                  </div>
                  <button
                    onClick={() => handleToggle(rule)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium border ${
                      rule.enabled
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                        : 'bg-slate-100 text-slate-600 border-slate-200'
                    }`}
                  >
                    {rule.enabled ? 'Enabled' : 'Disabled'}
                  </button>
                  <button
                    onClick={() => handleDelete(rule.rule_id)}
                    className="text-slate-400 hover:text-rose-600"
                    title="Delete rule"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
