export type RiskLevel = "SAFE" | "CAUTION" | "HIGH_RISK";
export type EngineMode = "ML_CHAMPION" | "SAFETY_FALLBACK";
export type LanguageCode = "en" | "hi" | "te" | "ta" | "kn" | "mr";

export interface ReasonItem {
  title: string;
  detail: string;
  impact: "positive" | "warning" | "danger";
}

export interface MoneyHealthRequest {
  monthly_income_inr: number;
  fixed_bills_inr: number;
  existing_emis_inr: number;
  discretionary_spend_inr: number;
  current_savings_inr: number;
  upcoming_shock_inr: number;
  income_type: "salaried" | "freelancer" | "student" | "small_business";
  days_to_payday: number;
  language?: LanguageCode;
}

export interface MoneyHealthResponse {
  risk_level: RiskLevel;
  risk_score: number;
  headline: string;
  plain_summary: string;
  cash_buffer_days: number;
  monthly_surplus_inr: number;
  emi_to_income_pct: number;
  savings_rate_pct: number;
  reasons: ReasonItem[];
  action_tips: string[];
  engine_used: EngineMode;
  model_version: string;
  data_quality_warnings: string[];
  latency_ms: number;
}

export interface ScamCheckRequest {
  message_text: string;
  channel: "sms" | "whatsapp" | "upi_request" | "email" | "other";
  requested_amount_inr: number;
  unknown_sender: boolean;
  language?: LanguageCode;
}

export interface ScamCheckResponse {
  risk_level: RiskLevel;
  scam_probability_pct: number;
  verdict: string;
  plain_summary: string;
  red_flags: ReasonItem[];
  what_to_do: string[];
  detected_urls: string[];
  engine_used: EngineMode;
  model_version: string;
  latency_ms: number;
}

export interface EmiCheckRequest {
  monthly_income_inr: number;
  fixed_bills_inr: number;
  existing_emis_inr: number;
  current_savings_inr: number;
  item_price_inr: number;
  down_payment_inr: number;
  tenure_months: number;
  annual_interest_pct: number;
  cut_wants_inr: number;
  delay_months: number;
  extra_monthly_saving_inr: number;
  language?: LanguageCode;
}

export interface EmiCheckResponse {
  risk_level: RiskLevel;
  risk_score: number;
  verdict: string;
  new_emi_inr: number;
  total_emi_inr: number;
  emi_to_income_pct: number;
  total_interest_inr: number;
  post_emi_monthly_leftover_inr: number;
  projected_savings_after_down_payment_inr: number;
  buffer_days_after_purchase: number;
  reasons: ReasonItem[];
  smart_alternatives: string[];
  engine_used: EngineMode;
  model_version: string;
  latency_ms: number;
}

export interface TransactionCategorySummary {
  category: string;
  amount_inr: number;
  pct_of_spend: number;
  count: number;
}

export interface RecurringDrain {
  merchant: string;
  monthly_cost_inr: number;
  occurrences: number;
  note: string;
}

export interface CsvScanResponse {
  risk_level: RiskLevel;
  headline: string;
  total_credits_inr: number;
  total_debits_inr: number;
  net_cashflow_inr: number;
  month_end_crunch_probability_pct: number;
  valid_rows: number;
  quarantined_rows: number;
  quarantine_reasons: string[];
  categories: TransactionCategorySummary[];
  recurring_drains: RecurringDrain[];
  plain_insights: string[];
  engine_used: EngineMode;
  model_version: string;
}

export interface ModelCandidateMetrics {
  version: string;
  algorithm: string;
  role: "champion" | "challenger" | "archived";
  roc_auc: number;
  f1_score: number;
  brier_score: number;
  stress_test_pass_rate: number;
  trained_at: string;
  mlflow_run_id: string;
}

export interface AuditRecord {
  id: number;
  timestamp: string;
  feature_area: string;
  risk_level: string;
  score: number;
  engine_used: string;
  model_version: string;
  latency_ms: number;
  summary: string;
}

export interface ChaosState {
  force_model_failure: boolean;
  inject_data_drift: boolean;
  inject_corrupt_inputs: boolean;
}

export interface MlopsStatusResponse {
  pipeline_health: "HEALTHY" | "DEGRADED_FALLBACK" | "DRIFT_ALERT";
  circuit_breaker_state: "CLOSED" | "OPEN";
  consecutive_failures: number;
  champion_version: string;
  challenger_version: string | null;
  active_scam_model_version: string;
  psi_drift_score: number;
  ks_drift_pvalue: number;
  drift_status: "STABLE" | "WARNING" | "CRITICAL";
  total_predictions: number;
  fallback_predictions: number;
  quarantined_records_total: number;
  models: ModelCandidateMetrics[];
  chaos_state: ChaosState;
  recent_audit_logs: AuditRecord[];
}

export interface RetrainResponse {
  status: string;
  challenger_version: string;
  promoted_automatically: boolean;
  reason: string;
  metrics: ModelCandidateMetrics;
}

export interface SamplesPayload {
  personas: {
    id: string;
    label: string;
    description: string;
    data: MoneyHealthRequest;
  }[];
  scam_messages: {
    id: string;
    label: string;
    channel: ScamCheckRequest["channel"];
    requested_amount_inr: number;
    unknown_sender: boolean;
    message_text: string;
  }[];
  sample_csv: string;
}

export interface UserProfile {
  name: string;
  preferred_language: LanguageCode;
  monthly_income_inr: number;
  fixed_bills_inr: number;
  existing_emis_inr: number;
  current_savings_inr: number;
  income_type: "salaried" | "freelancer" | "student" | "small_business";
  days_to_payday: number;
  updated_at?: string;
}

export interface DailyEntry {
  id: number;
  timestamp: string;
  entry_type: "expense" | "income";
  amount_inr: number;
  category: string;
  note: string;
  source: string;
}

export interface DailySnapshotResponse {
  profile: UserProfile;
  entries: DailyEntry[];
  total_logged_expenses_inr: number;
  total_logged_income_inr: number;
  money_health: MoneyHealthResponse;
}

export interface VoiceRecordingRecord {
  id: number;
  timestamp: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  language: string;
  transcript: string;
  transcription_engine: string;
  chat_id?: number | null;
  audio_url: string;
}

export interface VoiceChatResponse {
  intent: "LOG_EXPENSE" | "LOG_INCOME" | "EMI_CHECK" | "SCAM_CHECK" | "HEALTH_CHECK";
  language: LanguageCode;
  speech_locale: string;
  understood_summary: string;
  voice_reply: string;
  risk_level: RiskLevel;
  engine_used: EngineMode;
  model_version: string;
  money_health?: MoneyHealthResponse | null;
  scam_result?: ScamCheckResponse | null;
  emi_result?: EmiCheckResponse | null;
  logged_entry?: DailyEntry | null;
  transcript?: string | null;
  voice_recording?: VoiceRecordingRecord | null;
}

export interface SavedReport {
  id: number;
  timestamp: string;
  feature_area: string;
  risk_level: RiskLevel;
  title: string;
  request_data: Record<string, unknown>;
  response_data: Record<string, unknown>;
}

export interface ChatMessageRecord {
  id: number;
  timestamp: string;
  user_text: string;
  language: LanguageCode;
  intent: string;
  risk_level: RiskLevel;
  voice_reply: string;
  response_data: VoiceChatResponse;
}

export interface BackendHistoryResponse {
  reports: SavedReport[];
  chat_history: ChatMessageRecord[];
  voice_recordings: VoiceRecordingRecord[];
}

export interface AuthUser {
  id: number;
  contact: string;
  name: string;
}

export interface OtpRequestResponse {
  contact: string;
  delivery_channel: string;
  message: string;
  ntfy_url?: string | null;
  email_preview?: string | null;
  instant_otp?: string | null;
  expires_in_seconds: number;
}

export interface AuthSessionResponse {
  token: string;
  user: AuthUser;
}
