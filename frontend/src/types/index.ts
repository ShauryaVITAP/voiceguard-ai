export type ViolationCategory =
  | 'harmful_abusive_language'
  | 'privacy_sensitive_exposure'
  | 'misleading_deceptive_statements'
  | 'unsafe_recommendations'
  | 'policy_violations'
  | 'inappropriate_agent_responses';

export type SeverityLevel = 'low' | 'medium' | 'high' | 'critical';
export type RiskLevel = 'Low' | 'Medium' | 'High' | 'Critical';
export type SpeakerRole = 'agent' | 'customer' | 'unknown';

export const CATEGORY_LABELS: Record<ViolationCategory, string> = {
  harmful_abusive_language: 'Harmful / Abusive Language',
  privacy_sensitive_exposure: 'Privacy & Sensitive Info Exposure',
  misleading_deceptive_statements: 'Misleading / Deceptive Statements',
  unsafe_recommendations: 'Unsafe Recommendations',
  policy_violations: 'Policy Violations',
  inappropriate_agent_responses: 'Inappropriate AI-Agent Responses',
};

export interface ViolationEvidence {
  turn_index: number;
  speaker: SpeakerRole;
  category: ViolationCategory;
  severity: SeverityLevel;
  rule_id: string;
  detection_source: string;
  confidence: number;
  evidence: string;
  explanation: string;
  remediation: string;
  score_contribution: number;
}

export interface AnalyzedTurn {
  turn_index: number;
  speaker: SpeakerRole;
  text: string;
  normalized_text: string;
  is_flagged: boolean;
  flagged_categories: ViolationCategory[];
}

export interface ConversationAnalysis {
  id: string;
  external_id: string | null;
  content_hash: string;
  policy_fingerprint: string;
  channel: string;
  agent_id: string | null;
  customer_id: string | null;
  status: string;
  risk_score: number;
  risk_level: RiskLevel;
  is_safe: boolean;
  violation_count: number;
  categories_detected: ViolationCategory[];
  summary_explanation: string;
  recommended_action: string;
  nlp_engine_used: string;
  processing_time_ms: number;
  is_synthetic: boolean;
  is_duplicate: boolean;
  turns: AnalyzedTurn[];
  violations: ViolationEvidence[];
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  external_id: string | null;
  channel: string;
  agent_id: string | null;
  customer_id: string | null;
  status: string;
  risk_score: number;
  risk_level: RiskLevel;
  is_safe: boolean;
  violation_count: number;
  categories_detected: string[];
  nlp_engine_used: string;
  processing_time_ms: number;
  is_synthetic: boolean;
  turn_count: number;
  created_at: string;
}

export interface BatchUploadResponse {
  total_submitted: number;
  processed_count: number;
  duplicate_count: number;
  failed_count: number;
  results: ConversationAnalysis[];
  errors: Array<{ index: number; external_id?: string; error: string }>;
}

export interface PolicyRule {
  rule_id: string;
  name: string;
  category: ViolationCategory;
  severity: SeverityLevel;
  weight: number;
  speaker_scope: 'agent' | 'customer' | 'both';
  enabled: boolean;
  description: string;
  patterns: string[];
  safe_context_patterns: string[];
  remediation: string;
}

export interface DashboardMetrics {
  total_conversations: number;
  total_policy_violations: number;
  safe_conversations: number;
  flagged_conversations: number;
  high_risk_conversations: number;
  critical_violations: number;
  average_risk_score: number;
  average_processing_ms: number;
  synthetic_count: number;
  real_count: number;
  violation_distribution: Array<{ category: string; display_name: string; count: number }>;
  risk_distribution: Array<{ risk_level: RiskLevel; count: number }>;
  daily_trend: Array<{ date: string; total: number; violations: number; avg_risk_score: number }>;
  recent_conversations: ConversationSummary[];
}

export interface ReportSummary {
  generated_at: string;
  total_conversations: number;
  safe_conversations: number;
  unsafe_conversations: number;
  compliance_rate_pct: number;
  average_risk_score: number;
  top_violations: Array<{
    rule_id: string;
    category: string;
    display_name: string;
    severity: SeverityLevel;
    occurrences: number;
  }>;
  risk_breakdown: Array<{ risk_level: RiskLevel; count: number }>;
  agent_risk_summary: Array<{
    agent_id: string;
    total_calls: number;
    flagged_calls: number;
    violations: number;
    avg_risk_score: number;
  }>;
}

export interface BenchmarkRun {
  id: string;
  is_simulated: boolean;
  simulation_disclaimer: string;
  num_conversations: number;
  workers: number;
  nlp_mode: string;
  total_duration_sec: number;
  throughput_calls_per_sec: number;
  projected_daily_capacity: number;
  daily_target_calls: number;
  required_avg_calls_per_sec: number;
  required_peak_5x_calls_per_sec: number;
  estimated_time_for_100k_minutes: number;
  target_100k_feasible_single_node: boolean;
  p50_latency_ms: number;
  p95_latency_ms: number;
  p99_latency_ms: number;
  mean_latency_ms: number;
  peak_memory_mb: number;
  rss_memory_mb: number;
  violations_detected: number;
  safe_conversations: number;
  created_at: string;
}

export interface SystemSettings {
  nlp_mode: 'hybrid' | 'rules_only' | 'transformer';
  nlp_confidence_threshold: number;
  low_threshold: number;
  medium_threshold: number;
  high_threshold: number;
  transformers_available: boolean;
  active_nlp_backend: string;
  database_path: string;
  total_records_in_db: number;
}
