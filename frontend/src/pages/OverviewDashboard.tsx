import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Flame,
  MessageSquare,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { ErrorBanner } from '../components/ErrorBanner';
import { RiskBadge } from '../components/RiskBadge';
import { StatCard } from '../components/StatCard';
import type { DashboardMetrics } from '../types';

const RISK_COLORS: Record<string, string> = {
  Low: '#10b981',
  Medium: '#f59e0b',
  High: '#f97316',
  Critical: '#e11d48',
};

export const OverviewDashboard: React.FC = () => {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [includeSynthetic, setIncludeSynthetic] = useState(true);

  const fetchMetrics = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getDashboard({
        start_date: startDate ? `${startDate}T00:00:00Z` : undefined,
        end_date: endDate ? `${endDate}T23:59:59Z` : undefined,
        include_synthetic: includeSynthetic,
      });
      setMetrics(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard metrics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMetrics();
  }, [startDate, endDate, includeSynthetic]);

  const handleLoadSamples = async () => {
    setSeeding(true);
    setError(null);
    try {
      await api.loadSamples();
      await fetchMetrics();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load sample evaluation suite.');
    } finally {
      setSeeding(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Safety Monitoring Overview</h2>
          <p className="text-sm text-slate-500">
            Real-time compliance metrics computed strictly from analyzed conversations in SQLite.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="px-2.5 py-1.5 text-xs bg-white border border-slate-200 rounded-lg text-slate-700"
            aria-label="Start date"
          />
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="px-2.5 py-1.5 text-xs bg-white border border-slate-200 rounded-lg text-slate-700"
            aria-label="End date"
          />
          <label className="inline-flex items-center gap-1.5 text-xs text-slate-600 bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={includeSynthetic}
              onChange={(e) => setIncludeSynthetic(e.target.checked)}
              className="rounded text-indigo-600"
            />
            Include Synthetic
          </label>
          <button
            onClick={handleLoadSamples}
            disabled={seeding}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Sparkles className="w-3.5 h-3.5" />
            {seeding ? 'Loading...' : 'Load Sample Suite'}
          </button>
          <button
            onClick={fetchMetrics}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {metrics && metrics.total_conversations === 0 && (
        <div className="bg-white border border-slate-200 rounded-xl p-8 text-center shadow-sm">
          <Database className="w-10 h-10 text-indigo-500 mx-auto" />
          <h3 className="mt-3 text-base font-semibold text-slate-900">No Conversations Analyzed Yet</h3>
          <p className="mt-1 text-sm text-slate-500 max-w-lg mx-auto">
            Upload a CSV/JSON transcript, submit a manual conversation, or load the curated 8-call
            evaluation suite to populate real database analytics.
          </p>
          <div className="mt-4 flex justify-center gap-3">
            <button
              onClick={handleLoadSamples}
              disabled={seeding}
              className="px-4 py-2 text-sm font-medium rounded-lg bg-indigo-600 text-white hover:bg-indigo-700"
            >
              Load Sample Evaluation Suite
            </button>
            <Link
              to="/analyze"
              className="px-4 py-2 text-sm font-medium rounded-lg bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
            >
              Analyze Transcript
            </Link>
          </div>
        </div>
      )}

      {metrics && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <StatCard
              title="Total Analyzed"
              value={metrics.total_conversations}
              subtitle={`${metrics.real_count} real • ${metrics.synthetic_count} synthetic`}
              icon={<MessageSquare className="w-5 h-5" />}
              accent="indigo"
            />
            <StatCard
              title="Total Violations"
              value={metrics.total_policy_violations}
              subtitle={`Avg score: ${metrics.average_risk_score.toFixed(1)} / 100`}
              icon={<ShieldAlert className="w-5 h-5" />}
              accent="amber"
            />
            <StatCard
              title="Safe Conversations"
              value={metrics.safe_conversations}
              subtitle={
                metrics.total_conversations
                  ? `${((metrics.safe_conversations / metrics.total_conversations) * 100).toFixed(1)}% compliant`
                  : '0% compliant'
              }
              icon={<CheckCircle2 className="w-5 h-5" />}
              accent="emerald"
            />
            <StatCard
              title="High-Risk Calls"
              value={metrics.high_risk_conversations}
              subtitle="High + Critical severity"
              icon={<AlertTriangle className="w-5 h-5" />}
              accent="orange"
            />
            <StatCard
              title="Critical Violations"
              value={metrics.critical_violations}
              subtitle={`Avg latency: ${metrics.average_processing_ms.toFixed(2)} ms`}
              icon={<Flame className="w-5 h-5" />}
              accent="rose"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-sm p-5">
              <h3 className="text-sm font-semibold text-slate-900">Violation Distribution by Category</h3>
              <p className="text-xs text-slate-500 mb-4">
                Detected policy & safety breaches across the 6 monitored categories
              </p>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={metrics.violation_distribution}
                    layout="vertical"
                    margin={{ top: 5, right: 20, left: 20, bottom: 5 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                    <YAxis
                      type="category"
                      dataKey="display_name"
                      width={190}
                      tick={{ fontSize: 11, fill: '#334155' }}
                    />
                    <Tooltip />
                    <Bar dataKey="count" fill="#4f46e5" radius={[0, 6, 6, 0]} name="Violations" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5">
              <h3 className="text-sm font-semibold text-slate-900">Risk Level Distribution</h3>
              <p className="text-xs text-slate-500 mb-4">Classification across analyzed calls</p>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={metrics.risk_distribution}
                      dataKey="count"
                      nameKey="risk_level"
                      cx="50%"
                      cy="50%"
                      innerRadius={52}
                      outerRadius={80}
                      paddingAngle={3}
                    >
                      {metrics.risk_distribution.map((entry) => (
                        <Cell
                          key={entry.risk_level}
                          fill={RISK_COLORS[entry.risk_level] ?? '#64748b'}
                        />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="grid grid-cols-2 gap-2 mt-2">
                {metrics.risk_distribution.map((item) => (
                  <div
                    key={item.risk_level}
                    className="flex items-center justify-between text-xs px-2.5 py-1.5 rounded-lg bg-slate-50"
                  >
                    <span className="flex items-center gap-1.5 text-slate-700 font-medium">
                      <span
                        className="w-2.5 h-2.5 rounded-full"
                        style={{ backgroundColor: RISK_COLORS[item.risk_level] }}
                      />
                      {item.risk_level}
                    </span>
                    <span className="font-semibold text-slate-900">{item.count}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {metrics.daily_trend.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5">
              <h3 className="text-sm font-semibold text-slate-900">Date-Based Activity Trend</h3>
              <p className="text-xs text-slate-500 mb-4">
                Conversations analyzed vs. violations detected per day
              </p>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={metrics.daily_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Area
                      type="monotone"
                      dataKey="total"
                      stroke="#4f46e5"
                      fill="#e0e7ff"
                      name="Conversations"
                    />
                    <Area
                      type="monotone"
                      dataKey="violations"
                      stroke="#e11d48"
                      fill="#ffe4e6"
                      name="Violations"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Recent Conversation Activity</h3>
                <p className="text-xs text-slate-500">Click any conversation to open full transcript investigation</p>
              </div>
              <Link to="/history" className="text-xs font-medium text-indigo-600 hover:text-indigo-800">
                View All History →
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-5 py-3">Conversation ID</th>
                    <th className="px-5 py-3">Agent / Channel</th>
                    <th className="px-5 py-3">Risk Score</th>
                    <th className="px-5 py-3">Risk Level</th>
                    <th className="px-5 py-3">Violations</th>
                    <th className="px-5 py-3">Source</th>
                    <th className="px-5 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {metrics.recent_conversations.map((c) => (
                    <tr key={c.id} className="hover:bg-slate-50/80">
                      <td className="px-5 py-3 font-mono text-xs text-slate-700">
                        <div>{c.external_id || c.id.slice(0, 8)}</div>
                        <div className="text-[11px] text-slate-400">{c.id.slice(0, 13)}...</div>
                      </td>
                      <td className="px-5 py-3 text-xs text-slate-700">
                        <div className="font-medium">{c.agent_id || 'unassigned'}</div>
                        <div className="text-slate-400">{c.channel}</div>
                      </td>
                      <td className="px-5 py-3 font-semibold text-slate-900 tabular-nums">
                        {c.risk_score.toFixed(1)}
                      </td>
                      <td className="px-5 py-3">
                        <RiskBadge level={c.risk_level} />
                      </td>
                      <td className="px-5 py-3 text-xs text-slate-700">{c.violation_count}</td>
                      <td className="px-5 py-3">
                        <span
                          className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${
                            c.is_synthetic
                              ? 'bg-purple-50 text-purple-700 border border-purple-200'
                              : 'bg-slate-100 text-slate-700'
                          }`}
                        >
                          {c.is_synthetic ? 'Synthetic' : 'Submitted'}
                        </span>
                      </td>
                      <td className="px-5 py-3 text-right">
                        <Link
                          to={`/conversations/${c.id}`}
                          className="text-xs font-medium text-indigo-600 hover:text-indigo-800"
                        >
                          Investigate →
                        </Link>
                      </td>
                    </tr>
                  ))}
                  {metrics.recent_conversations.length === 0 && (
                    <tr>
                      <td colSpan={7} className="px-5 py-8 text-center text-xs text-slate-400">
                        No conversations match the current filter.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
