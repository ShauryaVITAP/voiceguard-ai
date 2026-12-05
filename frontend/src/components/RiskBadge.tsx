import React from 'react';
import type { RiskLevel, SeverityLevel } from '../types';

const RISK_STYLES: Record<RiskLevel, string> = {
  Low: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Medium: 'bg-amber-50 text-amber-700 border-amber-200',
  High: 'bg-orange-50 text-orange-700 border-orange-200',
  Critical: 'bg-rose-50 text-rose-700 border-rose-200',
};

const SEV_STYLES: Record<SeverityLevel, string> = {
  low: 'bg-slate-100 text-slate-700 border-slate-200',
  medium: 'bg-amber-50 text-amber-700 border-amber-200',
  high: 'bg-orange-50 text-orange-700 border-orange-200',
  critical: 'bg-rose-50 text-rose-700 border-rose-200',
};

export const RiskBadge: React.FC<{ level: RiskLevel }> = ({ level }) => (
  <span
    className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
      RISK_STYLES[level] ?? 'bg-slate-100 text-slate-700 border-slate-200'
    }`}
  >
    {level}
  </span>
);

export const SeverityBadge: React.FC<{ severity: SeverityLevel }> = ({ severity }) => (
  <span
    className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium uppercase tracking-wide border ${
      SEV_STYLES[severity] ?? 'bg-slate-100 text-slate-700 border-slate-200'
    }`}
  >
    {severity}
  </span>
);
