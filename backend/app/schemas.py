"""Pydantic request/response schemas for FinShield AI."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


RiskLevel = Literal["SAFE", "CAUTION", "HIGH_RISK"]
EngineMode = Literal["ML_CHAMPION", "SAFETY_FALLBACK"]
LanguageCode = Literal["en", "hi", "te", "ta", "kn", "mr"]


class MoneyHealthRequest(BaseModel):
    monthly_income_inr: float = Field(..., description="Monthly take-home income in INR")
    fixed_bills_inr: float = Field(0.0, description="Rent, utilities, school fees, groceries in INR")
    existing_emis_inr: float = Field(0.0, description="Current monthly EMIs in INR")
    discretionary_spend_inr: float = Field(0.0, description="Dining, shopping, entertainment, impulse spend")
    current_savings_inr: float = Field(0.0, description="Liquid bank/UPI balance & emergency fund in INR")
    upcoming_shock_inr: float = Field(0.0, description="Expected one-time expense this month (medical, travel, etc.)")
    income_type: Literal["salaried", "freelancer", "student", "small_business"] = "salaried"
    days_to_payday: int = Field(15, ge=0, le=31)
    language: LanguageCode = "en"


class ReasonItem(BaseModel):
    title: str
    detail: str
    impact: Literal["positive", "warning", "danger"]


class MoneyHealthResponse(BaseModel):
    risk_level: RiskLevel
    risk_score: float = Field(..., ge=0.0, le=100.0)
    headline: str
    plain_summary: str
    cash_buffer_days: float
    monthly_surplus_inr: float
    emi_to_income_pct: float
    savings_rate_pct: float
    reasons: list[ReasonItem]
    action_tips: list[str]
    engine_used: EngineMode
    model_version: str
    data_quality_warnings: list[str]
    latency_ms: float


class ScamCheckRequest(BaseModel):
    message_text: str = Field(..., min_length=3, max_length=4000)
    channel: Literal["sms", "whatsapp", "upi_request", "email", "other"] = "sms"
    requested_amount_inr: float = Field(0.0, ge=0.0)
    unknown_sender: bool = True
    language: LanguageCode = "en"


class ScamCheckResponse(BaseModel):
    risk_level: RiskLevel
    scam_probability_pct: float = Field(..., ge=0.0, le=100.0)
    verdict: str
    plain_summary: str
    red_flags: list[ReasonItem]
    what_to_do: list[str]
    detected_urls: list[str]
    engine_used: EngineMode
    model_version: str
    latency_ms: float


class EmiCheckRequest(BaseModel):
    monthly_income_inr: float = Field(..., gt=0)
    fixed_bills_inr: float = Field(..., ge=0)
    existing_emis_inr: float = Field(0.0, ge=0)
    current_savings_inr: float = Field(..., ge=0)
    item_price_inr: float = Field(..., gt=0)
    down_payment_inr: float = Field(0.0, ge=0)
    tenure_months: int = Field(12, ge=1, le=240)
    annual_interest_pct: float = Field(14.0, ge=0.0, le=60.0)
    # What-if adjustments
    cut_wants_inr: float = Field(0.0, ge=0)
    delay_months: int = Field(0, ge=0, le=12)
    extra_monthly_saving_inr: float = Field(0.0, ge=0)
    language: LanguageCode = "en"


class EmiCheckResponse(BaseModel):
    risk_level: RiskLevel
    risk_score: float = Field(..., ge=0.0, le=100.0)
    verdict: str
    new_emi_inr: float
    total_emi_inr: float
    emi_to_income_pct: float
    total_interest_inr: float
    post_emi_monthly_leftover_inr: float
    projected_savings_after_down_payment_inr: float
    buffer_days_after_purchase: float
    reasons: list[ReasonItem]
    smart_alternatives: list[str]
    engine_used: EngineMode
    model_version: str
    latency_ms: float


class TransactionCategorySummary(BaseModel):
    category: str
    amount_inr: float
    pct_of_spend: float
    count: int


class RecurringDrain(BaseModel):
    merchant: str
    monthly_cost_inr: float
    occurrences: int
    note: str


class CsvScanResponse(BaseModel):
    risk_level: RiskLevel
    headline: str
    total_credits_inr: float
    total_debits_inr: float
    net_cashflow_inr: float
    month_end_crunch_probability_pct: float
    valid_rows: int
    quarantined_rows: int
    quarantine_reasons: list[str]
    categories: list[TransactionCategorySummary]
    recurring_drains: list[RecurringDrain]
    plain_insights: list[str]
    engine_used: EngineMode
    model_version: str


class ModelCandidateMetrics(BaseModel):
    version: str
    algorithm: str
    role: Literal["champion", "challenger", "archived"]
    roc_auc: float
    f1_score: float
    brier_score: float
    stress_test_pass_rate: float
    trained_at: str
    mlflow_run_id: str


class AuditRecord(BaseModel):
    id: int
    timestamp: str
    feature_area: str
    risk_level: str
    score: float
    engine_used: str
    model_version: str
    latency_ms: float
    summary: str


class ChaosState(BaseModel):
    force_model_failure: bool = False
    inject_data_drift: bool = False
    inject_corrupt_inputs: bool = False


class MlopsStatusResponse(BaseModel):
    pipeline_health: Literal["HEALTHY", "DEGRADED_FALLBACK", "DRIFT_ALERT"]
    circuit_breaker_state: Literal["CLOSED", "OPEN"]
    consecutive_failures: int
    champion_version: str
    challenger_version: Optional[str]
    active_scam_model_version: str
    psi_drift_score: float
    ks_drift_pvalue: float
    drift_status: Literal["STABLE", "WARNING", "CRITICAL"]
    total_predictions: int
    fallback_predictions: int
    quarantined_records_total: int
    models: list[ModelCandidateMetrics]
    chaos_state: ChaosState
    recent_audit_logs: list[AuditRecord]


class ChaosToggleRequest(BaseModel):
    force_model_failure: Optional[bool] = None
    inject_data_drift: Optional[bool] = None
    inject_corrupt_inputs: Optional[bool] = None


class RetrainResponse(BaseModel):
    status: str
    challenger_version: str
    promoted_automatically: bool
    reason: str
    metrics: ModelCandidateMetrics


class UserProfileSchema(BaseModel):
    name: str = "Friend"
    preferred_language: LanguageCode = "en"
    monthly_income_inr: float = 35000.0
    fixed_bills_inr: float = 14000.0
    existing_emis_inr: float = 4500.0
    current_savings_inr: float = 22000.0
    income_type: Literal["salaried", "freelancer", "student", "small_business"] = "salaried"
    days_to_payday: int = 15
    updated_at: Optional[str] = None


class DailyEntrySchema(BaseModel):
    id: int
    timestamp: str
    entry_type: Literal["expense", "income"]
    amount_inr: float
    category: str
    note: str
    source: str


class QuickTapRequest(BaseModel):
    entry_type: Literal["expense", "income"] = "expense"
    amount_inr: float = Field(..., gt=0)
    category: str = "Daily Spend"
    note: str = "Quick tap log"
    language: LanguageCode = "en"


class DailySnapshotResponse(BaseModel):
    profile: UserProfileSchema
    entries: list[DailyEntrySchema]
    total_logged_expenses_inr: float
    total_logged_income_inr: float
    money_health: MoneyHealthResponse


class VoiceChatRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    language: LanguageCode = "en"


class VoiceRecordingSchema(BaseModel):
    id: int
    timestamp: str
    filename: str
    mime_type: str
    size_bytes: int
    language: str
    transcript: str
    transcription_engine: str
    chat_id: Optional[int] = None
    audio_url: str


class VoiceChatResponse(BaseModel):
    intent: Literal["LOG_EXPENSE", "LOG_INCOME", "EMI_CHECK", "SCAM_CHECK", "HEALTH_CHECK"]
    language: LanguageCode
    speech_locale: str
    understood_summary: str
    voice_reply: str
    risk_level: RiskLevel
    engine_used: EngineMode
    model_version: str
    money_health: Optional[MoneyHealthResponse] = None
    scam_result: Optional[ScamCheckResponse] = None
    emi_result: Optional[EmiCheckResponse] = None
    logged_entry: Optional[DailyEntrySchema] = None
    transcript: Optional[str] = None
    voice_recording: Optional[VoiceRecordingSchema] = None


class LanguageUpdateRequest(BaseModel):
    language: LanguageCode


class SavedReportSchema(BaseModel):
    id: int
    timestamp: str
    feature_area: str
    risk_level: str
    title: str
    request_data: dict[str, Any]
    response_data: dict[str, Any]


class ChatMessageSchema(BaseModel):
    id: int
    timestamp: str
    user_text: str
    language: str
    intent: str
    risk_level: str
    voice_reply: str
    response_data: dict[str, Any]


class BackendHistoryResponse(BaseModel):
    reports: list[SavedReportSchema]
    chat_history: list[ChatMessageSchema]
    voice_recordings: list[VoiceRecordingSchema] = []


class OtpRequestSchema(BaseModel):
    contact: str = Field(..., min_length=4, max_length=160)
    channel: Literal["auto", "sms", "email", "ntfy", "instant"] = "auto"
    ntfy_topic: str = ""
    mode: Literal["auto", "login", "signup"] = "auto"


class OtpRequestResponse(BaseModel):
    contact: str
    delivery_channel: str
    message: str
    ntfy_url: Optional[str] = None
    email_preview: Optional[str] = None
    instant_otp: Optional[str] = None
    expires_in_seconds: int


class OtpVerifySchema(BaseModel):
    contact: str = Field(..., min_length=4, max_length=160)
    otp: str = Field(..., min_length=4, max_length=10)
    name: str = "Friend"
    mode: Literal["auto", "login", "signup"] = "auto"


class AuthUserSchema(BaseModel):
    id: int
    contact: str
    name: str


class AuthSessionResponse(BaseModel):
    token: str
    user: AuthUserSchema

