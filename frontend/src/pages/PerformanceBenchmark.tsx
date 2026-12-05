import React, { useEffect, useState } from 'react';
import { Activity, Cpu, Gauge, Info, Play, Zap } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { ErrorBanner } from '../components/ErrorBanner';
import { StatCard } from '../components/StatCard';
import type { BenchmarkRun } from '../types';

export const PerformanceBenchmarkPage: React.FC = () => {
  const [numConversations, setNumConversations] = useState(1000);
  const [workers, setWorkers] = useState(4);
  const [nlpMode, setNlpMode] = useState<'hybrid' | 'rules_only'>('hybrid');
  const [seed, setSeed] = useState(42);
  const [persistSample, setPersistSample] = useState(false);

  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<BenchmarkRun[]>([]);

  const loadHistory = async () => {
    try {
      setHistory(await api.getBenchmarkHistory());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load benchmark history.');
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const latest = await api.runBenchmark({
        num_conversations: numConversations,
        workers,
        nlp_mode: nlpMode,
        seed,
        persist_sample: persistSample,
      });
      setHistory((prev) => [latest, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Benchmark failed.');
    } finally {
      setRunning(false);
    }
  };

  const latest = history[0] ?? null;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Performance & 100k-Call Scale Simulation</h2>
        <p className="text-sm text-slate-500">
          Empirical throughput, latency percentiles, and memory profiling using synthetic workloads.
        </p>
      </div>

      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex items-start gap-3 text-xs text-amber-900">
        <Info className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold">Simulation Notice:</span> Benchmarks generate synthetic
          conversations in-memory and extrapolate measured single-node throughput across 86,400
          seconds/day to evaluate readiness for 100,000 daily calls (~1.16 calls/sec avg, ~5.79
          calls/sec at 5x peak). This does not claim 100,000 real production calls have been processed.
        </div>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      <form
        onSubmit={handleRun}
        className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-4 items-end"
      >
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Synthetic Calls</label>
          <select
            value={numConversations}
            onChange={(e) => setNumConversations(Number(e.target.value))}
            className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
          >
            <option value={100}>100 calls</option>
            <option value={500}>500 calls</option>
            <option value={1000}>1,000 calls</option>
            <option value={2500}>2,500 calls</option>
            <option value={5000}>5,000 calls</option>
            <option value={10000}>10,000 calls</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Worker Threads</label>
          <select
            value={workers}
            onChange={(e) => setWorkers(Number(e.target.value))}
            className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
          >
            <option value={1}>1 worker</option>
            <option value={2}>2 workers</option>
            <option value={4}>4 workers</option>
            <option value={8}>8 workers</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Detection Mode</label>
          <select
            value={nlpMode}
            onChange={(e) => setNlpMode(e.target.value as 'hybrid' | 'rules_only')}
            className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
          >
            <option value="hybrid">Hybrid (Rules + NLP)</option>
            <option value="rules_only">Rules + Context Only</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">RNG Seed</label>
          <input
            type="number"
            value={seed}
            onChange={(e) => setSeed(Number(e.target.value))}
            className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg"
          />
        </div>

        <label className="inline-flex items-center gap-2 text-xs text-slate-600 py-2 cursor-pointer">
          <input
            type="checkbox"
            checked={persistSample}
            onChange={(e) => setPersistSample(e.target.checked)}
            className="rounded text-indigo-600"
          />
          Save 25 sample rows to DB
        </label>

        <button
          type="submit"
          disabled={running}
          className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
        >
          <Play className="w-4 h-4" />
          {running ? 'Running...' : 'Run Benchmark'}
        </button>
      </form>

      {latest && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              title="Measured Throughput"
              value={`${latest.throughput_calls_per_sec} calls/s`}
              subtitle={`Target avg: ${latest.required_avg_calls_per_sec} • 5x peak: ${latest.required_peak_5x_calls_per_sec}`}
              icon={<Zap className="w-5 h-5" />}
              accent="indigo"
            />
            <StatCard
              title="Projected Daily Capacity"
              value={latest.projected_daily_capacity.toLocaleString()}
              subtitle={`100k batch time: ~${latest.estimated_time_for_100k_minutes} min`}
              icon={<Gauge className="w-5 h-5" />}
              accent={latest.target_100k_feasible_single_node ? 'emerald' : 'orange'}
            />
            <StatCard
              title="P95 / P99 Latency"
              value={`${latest.p95_latency_ms} / ${latest.p99_latency_ms} ms`}
              subtitle={`Mean: ${latest.mean_latency_ms} ms • P50: ${latest.p50_latency_ms} ms`}
              icon={<Activity className="w-5 h-5" />}
              accent="amber"
            />
            <StatCard
              title="Memory Footprint"
              value={`${latest.rss_memory_mb} MB RSS`}
              subtitle={`Peak traced alloc: ${latest.peak_memory_mb} MB`}
              icon={<Cpu className="w-5 h-5" />}
              accent="slate"
            />
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5">
            <h3 className="text-sm font-semibold text-slate-900 mb-4">
              Benchmark Run History (Throughput: Calls/sec)
            </h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={[...history]
                    .slice(0, 10)
                    .reverse()
                    .map((h, i) => ({
                      label: `Run #${i + 1} (${h.num_conversations}/${h.workers}w)`,
                      throughput: h.throughput_calls_per_sec,
                      p95: h.p95_latency_ms,
                    }))}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="throughput" fill="#4f46e5" radius={[6, 6, 0, 0]} name="Calls / sec" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200">
          <h3 className="text-sm font-semibold text-slate-900">Recorded Simulated Benchmark Runs</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Calls / Workers</th>
                <th className="px-4 py-3">Mode</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3">Throughput</th>
                <th className="px-4 py-3">Projected / Day</th>
                <th className="px-4 py-3">P50 / P95 / P99 (ms)</th>
                <th className="px-4 py-3">Peak / RSS MB</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {history.map((h) => (
                <tr key={h.id}>
                  <td className="px-4 py-3 text-slate-500">
                    {new Date(h.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 font-medium">
                    {h.num_conversations.toLocaleString()} / {h.workers}w
                  </td>
                  <td className="px-4 py-3 font-mono">{h.nlp_mode}</td>
                  <td className="px-4 py-3">{h.total_duration_sec}s</td>
                  <td className="px-4 py-3 font-semibold text-indigo-700">
                    {h.throughput_calls_per_sec} /s
                  </td>
                  <td className="px-4 py-3 font-medium">
                    {h.projected_daily_capacity.toLocaleString()}
                  </td>
                  <td className="px-4 py-3 font-mono">
                    {h.p50_latency_ms} / {h.p95_latency_ms} / {h.p99_latency_ms}
                  </td>
                  <td className="px-4 py-3">
                    {h.peak_memory_mb} / {h.rss_memory_mb} MB
                  </td>
                </tr>
              ))}
              {history.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-400">
                    No simulated benchmarks recorded yet. Run one above to gather empirical metrics.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
