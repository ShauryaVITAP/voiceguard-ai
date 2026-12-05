import React, { useEffect, useState } from 'react';
import { CheckCircle2, Save } from 'lucide-react';
import { api } from '../api/client';
import { ErrorBanner } from '../components/ErrorBanner';
import type { SystemSettings } from '../types';

export const SettingsPage: React.FC = () => {
  const [settings, setSettings] = useState<SystemSettings | null>(null);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSettings()
      .then(setSettings)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load settings.'));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setSaving(true);
    setSavedMsg(null);
    setError(null);
    try {
      const updated = await api.updateSettings(settings);
      setSettings(updated);
      setSavedMsg('Settings saved to database.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  if (!settings) {
    return (
      <div className="space-y-4">
        {error && <ErrorBanner message={error} />}
        <div className="p-6 text-sm text-slate-500">Loading settings...</div>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Engine & Scoring Settings</h2>
        <p className="text-sm text-slate-500">
          Configure NLP detection strategy, confidence thresholds, and risk classification bands.
        </p>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {savedMsg && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl px-4 py-3 text-sm flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4" />
          {savedMsg}
        </div>
      )}

      <form
        onSubmit={handleSave}
        className="bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-5"
      >
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Detection Engine Mode
          </label>
          <select
            value={settings.nlp_mode}
            onChange={(e) =>
              setSettings({
                ...settings,
                nlp_mode: e.target.value as SystemSettings['nlp_mode'],
              })
            }
            className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
          >
            <option value="hybrid">Hybrid (Deterministic Rules + Context + TF-IDF NLP)</option>
            <option value="rules_only">Deterministic Rules + Context Only</option>
            <option value="transformer">
              Hugging Face Transformer + Rules (auto-fallback if uncached)
            </option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            NLP Confidence Threshold ({settings.nlp_confidence_threshold.toFixed(2)})
          </label>
          <input
            type="range"
            min={0.35}
            max={0.95}
            step={0.01}
            value={settings.nlp_confidence_threshold}
            onChange={(e) =>
              setSettings({ ...settings, nlp_confidence_threshold: Number(e.target.value) })
            }
            className="w-full"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Medium Risk Min Score
            </label>
            <input
              type="number"
              min={5}
              max={50}
              value={settings.low_threshold}
              onChange={(e) => setSettings({ ...settings, low_threshold: Number(e.target.value) })}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              High Risk Min Score
            </label>
            <input
              type="number"
              min={25}
              max={75}
              value={settings.medium_threshold}
              onChange={(e) =>
                setSettings({ ...settings, medium_threshold: Number(e.target.value) })
              }
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Critical Risk Min Score
            </label>
            <input
              type="number"
              min={50}
              max={95}
              value={settings.high_threshold}
              onChange={(e) => setSettings({ ...settings, high_threshold: Number(e.target.value) })}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg"
            />
          </div>
        </div>

        <div className="p-4 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1.5">
          <div>
            <span className="text-slate-500">Active NLP Backend:</span>{' '}
            <span className="font-mono font-medium text-slate-800">{settings.active_nlp_backend}</span>
          </div>
          <div>
            <span className="text-slate-500">Local Hugging Face Cache Ready:</span>{' '}
            <span className="font-medium text-slate-800">
              {settings.transformers_available ? 'Yes' : 'No (using deterministic offline NLP)'}
            </span>
          </div>
          <div>
            <span className="text-slate-500">Database Connection:</span>{' '}
            <span className="font-mono text-slate-700">{settings.database_path}</span>
          </div>
          <div>
            <span className="text-slate-500">Persisted Conversations:</span>{' '}
            <span className="font-semibold text-slate-900">{settings.total_records_in_db}</span>
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Saving...' : 'Save Settings'}
          </button>
        </div>
      </form>
    </div>
  );
};
