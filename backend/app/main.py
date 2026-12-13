"""FastAPI entrypoint for FinShield AI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse

from app.mlops.audit_db import delete_auth_session, get_session_user, init_db
from app.schemas import (
    AuthSessionResponse,
    AuthUserSchema,
    BackendHistoryResponse,
    ChaosToggleRequest,
    CsvScanResponse,
    DailySnapshotResponse,
    EmiCheckRequest,
    EmiCheckResponse,
    LanguageCode,
    LanguageUpdateRequest,
    MlopsStatusResponse,
    MoneyHealthRequest,
    MoneyHealthResponse,
    OtpRequestResponse,
    OtpRequestSchema,
    OtpVerifySchema,
    QuickTapRequest,
    RetrainResponse,
    ScamCheckRequest,
    ScamCheckResponse,
    UserProfileSchema,
    VoiceChatRequest,
    VoiceChatResponse,
)
from app.services.otp_service import request_login_otp, verify_login_otp
from app.services.risk_engine import FinShieldEngine

engine = FinShieldEngine()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    engine.startup()
    yield


app = FastAPI(
    title="FinShield AI — Everyday Money, Scam & EMI Safety Co-Pilot",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _extract_token(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.headers.get("x-auth-token", "").strip()


def get_current_user_id(request: Request) -> int:
    token = _extract_token(request)
    if token:
        sess = get_session_user(token)
        if sess:
            return int(sess["user_id"])
    return 1


SAMPLE_PERSONAS = [
    {
        "id": "ramesh_salaried",
        "label": "Ramesh (Salaried ₹45,000)",
        "description": "Office worker in Pune with rent, bike EMI, and moderate savings",
        "data": {
            "monthly_income_inr": 45000,
            "fixed_bills_inr": 19500,
            "existing_emis_inr": 9500,
            "discretionary_spend_inr": 7500,
            "current_savings_inr": 32000,
            "upcoming_shock_inr": 0,
            "income_type": "salaried",
            "days_to_payday": 14,
        },
    },
    {
        "id": "ananya_student",
        "label": "Ananya (College Student ₹14,000)",
        "description": "Hostel allowance + part-time tutoring, tight month-end buffer",
        "data": {
            "monthly_income_inr": 14000,
            "fixed_bills_inr": 7500,
            "existing_emis_inr": 1800,
            "discretionary_spend_inr": 4200,
            "current_savings_inr": 3500,
            "upcoming_shock_inr": 2000,
            "income_type": "student",
            "days_to_payday": 12,
        },
    },
    {
        "id": "suresh_shop",
        "label": "Suresh (Shop Owner ₹72,000)",
        "description": "Kirana & general store owner with high EMI load & medical bill",
        "data": {
            "monthly_income_inr": 72000,
            "fixed_bills_inr": 26000,
            "existing_emis_inr": 34000,
            "discretionary_spend_inr": 11000,
            "current_savings_inr": 15000,
            "upcoming_shock_inr": 12000,
            "income_type": "small_business",
            "days_to_payday": 18,
        },
    },
]

SAMPLE_SCAM_MESSAGES = [
    {
        "id": "kyc_scam",
        "label": "Fake Bank KYC Block",
        "channel": "sms",
        "requested_amount_inr": 0,
        "unknown_sender": True,
        "message_text": "URGENT: Your SBI KYC is expired! Update immediately at http://sbi-kyc-verify.xyz or your account will be blocked in 2 hours.",
    },
    {
        "id": "upi_qr_trap",
        "label": "OLX / UPI PIN Receive Trap",
        "channel": "upi_request",
        "requested_amount_inr": 15000,
        "unknown_sender": True,
        "message_text": "Scan this QR code and enter your UPI PIN to receive Rs 15,000 refund for your marketplace order.",
    },
    {
        "id": "electricity_scam",
        "label": "Fake Electricity Disconnect",
        "channel": "whatsapp",
        "requested_amount_inr": 2450,
        "unknown_sender": True,
        "message_text": "Dear consumer, your electricity connection will be disconnected tonight at 9:30 PM due to unpaid bill. Call officer 9876543210 or pay via bit.ly/bill-fast.",
    },
    {
        "id": "real_bank_alert",
        "label": "Genuine Bank Debit SMS",
        "channel": "sms",
        "requested_amount_inr": 0,
        "unknown_sender": False,
        "message_text": "Rs 450.00 debited from A/c XX4821 on 12-Dec-26 to Zomato via UPI Ref 634819204512. Never share OTP with anyone.",
    },
]

SAMPLE_STATEMENT_CSV = """date,description,debit,credit
2026-12-01,Salary Credit Dec 2026,,48000
2026-12-02,House Rent Transfer UPI,14000,
2026-12-03,Bajaj Finserv Phone EMI,4800,
2026-12-04,DMart Groceries UPI,3450,
2026-12-05,BESCOM Electricity Bill,1320,
2026-12-06,Zomato Dinner Order,680,
2026-12-07,Netflix Monthly Subscription,649,
2026-12-09,Swiggy Lunch Order,540,
2026-12-10,Airtel Broadband Fiber,942,
2026-12-11,Uber Auto Commute,390,
2026-12-12,Zomato Snacks Order,490,
2026-12-14,Spotify Premium Autopay,119,
2026-12-15,Ramesh Kirana Store,1250,
2026-12-16,Swiggy Late Night Order,720,
2026-12-18,Amazon Shopping Electronics,3999,
2026-12-19,Bad Row Missing Amount,,
2026-12-20,Corrupt Negative Entry,-500,
"""


@app.get("/", response_class=HTMLResponse)
def root_redirect() -> str:
    return """<!doctype html>
<html>
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width,initial-scale=1" />
    <meta http-equiv="refresh" content="0; url=https://finshield-web.onrender.com" />
    <title>FinShield AI API</title>
  </head>
  <body style="font-family:system-ui,sans-serif;padding:32px;text-align:center">
    <h2>FinShield AI Backend API is running</h2>
    <p>Opening the mobile web app: <a href="https://finshield-web.onrender.com">https://finshield-web.onrender.com</a></p>
  </body>
</html>"""


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": "FinShield AI"}


@app.post("/api/auth/request-otp", response_model=OtpRequestResponse)
def auth_request_otp(req: OtpRequestSchema) -> OtpRequestResponse:
    try:
        res = request_login_otp(
            req.contact,
            channel=req.channel,
            ntfy_topic=req.ntfy_topic,
            mode=req.mode,
        )
        return OtpRequestResponse(**res)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/auth/verify-otp", response_model=AuthSessionResponse)
def auth_verify_otp(req: OtpVerifySchema) -> AuthSessionResponse:
    try:
        res = verify_login_otp(req.contact, req.otp, name=req.name, mode=req.mode)
        return AuthSessionResponse(
            token=res["token"],
            user=AuthUserSchema(**res["user"]),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/auth/me", response_model=AuthUserSchema)
def auth_me(request: Request) -> AuthUserSchema:
    token = _extract_token(request)
    sess = get_session_user(token) if token else None
    if not sess:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return AuthUserSchema(id=int(sess["user_id"]), contact=sess["contact"], name=sess["name"])


@app.post("/api/auth/logout")
def auth_logout(request: Request) -> dict[str, str]:
    token = _extract_token(request)
    if token:
        delete_auth_session(token)
    return {"status": "logged_out"}


@app.get("/api/samples")
def get_samples() -> dict[str, object]:
    return {
        "personas": SAMPLE_PERSONAS,
        "scam_messages": SAMPLE_SCAM_MESSAGES,
        "sample_csv": SAMPLE_STATEMENT_CSV,
    }


@app.post("/api/check/money-health", response_model=MoneyHealthResponse)
def check_money_health(
    req: MoneyHealthRequest,
    user_id: int = Depends(get_current_user_id),
) -> MoneyHealthResponse:
    return engine.evaluate_money_health(req, user_id=user_id)


@app.post("/api/check/scam", response_model=ScamCheckResponse)
def check_scam(
    req: ScamCheckRequest,
    user_id: int = Depends(get_current_user_id),
) -> ScamCheckResponse:
    return engine.evaluate_scam_check(req, user_id=user_id)


@app.post("/api/check/emi", response_model=EmiCheckResponse)
def check_emi(
    req: EmiCheckRequest,
    user_id: int = Depends(get_current_user_id),
) -> EmiCheckResponse:
    return engine.evaluate_emi_check(req, user_id=user_id)


@app.post("/api/scan/csv", response_model=CsvScanResponse)
async def scan_csv(
    file: UploadFile = File(...),
    language: LanguageCode = "en",
    user_id: int = Depends(get_current_user_id),
) -> CsvScanResponse:
    raw = await file.read()
    try:
        return engine.scan_csv_statement(
            raw,
            filename=file.filename or "uploaded_statement.csv",
            language=language,
            user_id=user_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/scan/csv-sample", response_model=CsvScanResponse)
def scan_sample_csv(
    language: LanguageCode = "en",
    user_id: int = Depends(get_current_user_id),
) -> CsvScanResponse:
    return engine.scan_csv_statement(
        SAMPLE_STATEMENT_CSV.encode("utf-8"),
        filename="sample_household_statement.csv",
        language=language,
        user_id=user_id,
    )


@app.get("/api/mlops/status", response_model=MlopsStatusResponse)
def mlops_status() -> MlopsStatusResponse:
    return engine.get_mlops_status()


@app.post("/api/mlops/chaos", response_model=MlopsStatusResponse)
def toggle_chaos(req: ChaosToggleRequest) -> MlopsStatusResponse:
    return engine.toggle_chaos(req)


@app.post("/api/mlops/simulate-traffic", response_model=MlopsStatusResponse)
def simulate_traffic(drifted: bool = False) -> MlopsStatusResponse:
    return engine.simulate_traffic_batch(drifted=drifted)


@app.post("/api/mlops/reset-drift", response_model=MlopsStatusResponse)
def reset_drift() -> MlopsStatusResponse:
    return engine.reset_drift_baseline()


@app.post("/api/mlops/retrain", response_model=RetrainResponse)
def retrain() -> RetrainResponse:
    return engine.retrain_pipeline()


@app.post("/api/mlops/promote/{version}")
def promote_model(version: str) -> dict[str, str]:
    try:
        msg = engine.registry.promote_version(version)
        return {"message": msg}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/mlops/rollback")
def rollback_model() -> dict[str, str]:
    try:
        msg = engine.registry.rollback_to_previous()
        return {"message": msg}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/daily/snapshot", response_model=DailySnapshotResponse)
def daily_snapshot(
    language: LanguageCode | None = None,
    user_id: int = Depends(get_current_user_id),
) -> DailySnapshotResponse:
    return engine.get_daily_snapshot(language=language, user_id=user_id)


@app.put("/api/daily/profile", response_model=DailySnapshotResponse)
def update_profile(
    req: UserProfileSchema,
    user_id: int = Depends(get_current_user_id),
) -> DailySnapshotResponse:
    return engine.update_profile(req, user_id=user_id)


@app.post("/api/daily/quick-tap", response_model=DailySnapshotResponse)
def quick_tap(
    req: QuickTapRequest,
    user_id: int = Depends(get_current_user_id),
) -> DailySnapshotResponse:
    return engine.quick_tap_entry(req, user_id=user_id)


@app.delete("/api/daily/entry/{entry_id}", response_model=DailySnapshotResponse)
def delete_entry(
    entry_id: int,
    language: LanguageCode = "en",
    user_id: int = Depends(get_current_user_id),
) -> DailySnapshotResponse:
    return engine.remove_daily_entry(entry_id, language=language, user_id=user_id)


@app.post("/api/daily/reset", response_model=DailySnapshotResponse)
def reset_entries(
    language: LanguageCode = "en",
    user_id: int = Depends(get_current_user_id),
) -> DailySnapshotResponse:
    return engine.reset_daily_entries(language=language, user_id=user_id)


@app.post("/api/assistant/voice-chat", response_model=VoiceChatResponse)
def voice_chat(
    req: VoiceChatRequest,
    user_id: int = Depends(get_current_user_id),
) -> VoiceChatResponse:
    return engine.process_voice_chat(req, user_id=user_id)


@app.post("/api/assistant/voice-audio", response_model=VoiceChatResponse)
async def voice_audio(
    audio: UploadFile = File(...),
    language: LanguageCode = Form("en"),
    transcript_hint: str = Form(""),
    user_id: int = Depends(get_current_user_id),
) -> VoiceChatResponse:
    raw = await audio.read()
    try:
        return engine.process_voice_audio(
            raw_bytes=raw,
            filename=audio.filename or "recording.webm",
            mime_type=audio.content_type or "audio/webm",
            language=language,
            transcript_hint=transcript_hint,
            user_id=user_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Voice transcription error: {exc}") from exc


@app.get("/api/assistant/voice-recordings/{recording_id}/audio")
def stream_voice_recording(recording_id: int) -> FileResponse:
    try:
        path, mime_type = engine.get_voice_recording_file(recording_id)
        return FileResponse(path, media_type=mime_type)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.patch("/api/daily/language", response_model=DailySnapshotResponse)
def update_language(
    req: LanguageUpdateRequest,
    user_id: int = Depends(get_current_user_id),
) -> DailySnapshotResponse:
    return engine.set_language(req.language, user_id=user_id)


@app.get("/api/history", response_model=BackendHistoryResponse)
def get_history(
    feature_area: str | None = None,
    limit: int = 15,
    user_id: int = Depends(get_current_user_id),
) -> BackendHistoryResponse:
    return engine.get_backend_history(feature_area=feature_area, limit=limit, user_id=user_id)


@app.delete("/api/history/report/{report_id}")
def delete_history_report(
    report_id: int,
    user_id: int = Depends(get_current_user_id),
) -> dict[str, str]:
    engine.remove_saved_report(report_id, user_id=user_id)
    return {"status": "deleted"}
