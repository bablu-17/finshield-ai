"""Integration and resilience tests for FinShield AI backend."""

from __future__ import annotations

import io
import wave

from fastapi.testclient import TestClient

from app.main import app


def test_end_to_end_everyday_checks_and_mlops_resilience() -> None:
    with TestClient(app) as client:
        # 1. Health & samples
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"

        # 2. Safe salaried money health check
        safe_res = client.post(
            "/api/check/money-health",
            json={
                "monthly_income_inr": 60000,
                "fixed_bills_inr": 20000,
                "existing_emis_inr": 5000,
                "discretionary_spend_inr": 8000,
                "current_savings_inr": 95000,
                "upcoming_shock_inr": 0,
                "income_type": "salaried",
                "days_to_payday": 10,
            },
        )
        assert safe_res.status_code == 200
        safe_body = safe_res.json()
        assert safe_body["risk_level"] == "SAFE"
        assert safe_body["engine_used"] == "ML_CHAMPION"

        # 3. High-risk distorted input -> data gate sanitizes negative savings & still evaluates
        risky_res = client.post(
            "/api/check/money-health",
            json={
                "monthly_income_inr": 30000,
                "fixed_bills_inr": 18000,
                "existing_emis_inr": 15000,
                "discretionary_spend_inr": 7000,
                "current_savings_inr": -500,
                "upcoming_shock_inr": 5000,
                "income_type": "freelancer",
                "days_to_payday": 20,
            },
        )
        assert risky_res.status_code == 200
        risky_body = risky_res.json()
        assert risky_body["risk_level"] == "HIGH_RISK"
        assert len(risky_body["data_quality_warnings"]) >= 1

        # 4. Scam detection (UPI PIN trap vs genuine alert)
        scam_res = client.post(
            "/api/check/scam",
            json={
                "message_text": "URGENT: Your SBI KYC is expired! Update at http://sbi-kyc.xyz or account blocked.",
                "channel": "sms",
                "requested_amount_inr": 0,
                "unknown_sender": True,
            },
        )
        assert scam_res.status_code == 200
        assert scam_res.json()["risk_level"] == "HIGH_RISK"

        ok_sms = client.post(
            "/api/check/scam",
            json={
                "message_text": "Rs 450 debited from A/c XX4821 to Zomato via UPI Ref 634819204512. Never share OTP with anyone.",
                "channel": "sms",
                "requested_amount_inr": 0,
                "unknown_sender": False,
            },
        )
        assert ok_sms.status_code == 200
        assert ok_sms.json()["risk_level"] == "SAFE"

        # 5. EMI check + What-If relief
        emi_res = client.post(
            "/api/check/emi",
            json={
                "monthly_income_inr": 40000,
                "fixed_bills_inr": 18000,
                "existing_emis_inr": 10000,
                "current_savings_inr": 25000,
                "item_price_inr": 60000,
                "down_payment_inr": 5000,
                "tenure_months": 6,
                "annual_interest_pct": 15,
            },
        )
        assert emi_res.status_code == 200
        assert emi_res.json()["new_emi_inr"] > 8000

        # 6. CSV scanner with bad rows quarantined
        csv_res = client.post("/api/scan/csv-sample")
        assert csv_res.status_code == 200
        csv_body = csv_res.json()
        assert csv_body["valid_rows"] >= 10
        assert csv_body["quarantined_rows"] == 2

        # 7. Chaos fault injection -> triggers SAFETY_FALLBACK seamlessly
        chaos_on = client.post("/api/mlops/chaos", json={"force_model_failure": True})
        assert chaos_on.status_code == 200
        assert chaos_on.json()["circuit_breaker_state"] == "OPEN"
        fb_res = client.post(
            "/api/check/money-health",
            json={
                "monthly_income_inr": 50000,
                "fixed_bills_inr": 20000,
                "existing_emis_inr": 5000,
                "discretionary_spend_inr": 8000,
                "current_savings_inr": 40000,
                "upcoming_shock_inr": 0,
                "income_type": "salaried",
                "days_to_payday": 10,
            },
        )
        assert fb_res.status_code == 200
        assert fb_res.json()["engine_used"] == "SAFETY_FALLBACK"

        # Recover from chaos
        chaos_off = client.post("/api/mlops/chaos", json={"force_model_failure": False})
        assert chaos_off.status_code == 200

        # 8. Drift simulation + automated retrain + rollback
        drift_res = client.post("/api/mlops/simulate-traffic?drifted=true")
        assert drift_res.status_code == 200
        assert drift_res.json()["drift_status"] in ("WARNING", "CRITICAL")

        retrain_res = client.post("/api/mlops/retrain")
        assert retrain_res.status_code == 200
        retrain_body = retrain_res.json()
        assert retrain_body["metrics"]["roc_auc"] > 0.80

        if retrain_body["promoted_automatically"]:
            rb_res = client.post("/api/mlops/rollback")
            assert rb_res.status_code == 200

        # 9. Remembered Profile + 1-Tap Daily Log + Multilingual Voice/Chat Assistant
        prof_res = client.put(
            "/api/daily/profile",
            json={
                "name": "Ramesh",
                "preferred_language": "hi",
                "monthly_income_inr": 40000,
                "fixed_bills_inr": 15000,
                "existing_emis_inr": 4000,
                "current_savings_inr": 25000,
                "income_type": "salaried",
                "days_to_payday": 14,
            },
        )
        assert prof_res.status_code == 200
        assert prof_res.json()["profile"]["name"] == "Ramesh"

        tap_res = client.post(
            "/api/daily/quick-tap",
            json={
                "entry_type": "expense",
                "amount_inr": 350,
                "category": "Groceries & Daily Needs",
                "note": "Sabzi & milk",
                "language": "hi",
            },
        )
        assert tap_res.status_code == 200
        assert tap_res.json()["total_logged_expenses_inr"] >= 350

        voice_exp = client.post(
            "/api/assistant/voice-chat",
            json={"text": "Spent 500 on groceries", "language": "hi"},
        )
        assert voice_exp.status_code == 200
        assert voice_exp.json()["intent"] == "LOG_EXPENSE"
        assert voice_exp.json()["speech_locale"] == "hi-IN"

        voice_emi = client.post(
            "/api/assistant/voice-chat",
            json={"text": "Can I buy a 22000 phone on 6 month EMI?", "language": "te"},
        )
        assert voice_emi.status_code == 200
        assert voice_emi.json()["intent"] == "EMI_CHECK"
        assert voice_emi.json()["speech_locale"] == "te-IN"
        assert voice_emi.json()["emi_result"] is not None

        # 10. Full backend persistence: language, chat history, and saved reports across tabs
        lang_res = client.patch("/api/daily/language", json={"language": "ta"})
        assert lang_res.status_code == 200
        assert lang_res.json()["profile"]["preferred_language"] == "ta"

        hist_res = client.get("/api/history")
        assert hist_res.status_code == 200
        hist = hist_res.json()
        assert len(hist["chat_history"]) >= 2
        areas = {r["feature_area"] for r in hist["reports"]}
        assert {"money_health", "scam_guard", "emi_advisor", "csv_scanner"}.issubset(areas)

        # 11. Voice audio upload -> saved on disk + SQLite + audio stream playback
        wav_buf = io.BytesIO()
        with wave.open(wav_buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(b"\x00\x00" * 16000)
        wav_buf.seek(0)

        audio_res = client.post(
            "/api/assistant/voice-audio",
            data={"language": "en", "transcript_hint": "Spent 250 on groceries"},
            files={"audio": ("test_voice.wav", wav_buf.read(), "audio/wav")},
        )
        assert audio_res.status_code == 200
        audio_body = audio_res.json()
        assert audio_body["transcript"] == "Spent 250 on groceries"
        assert audio_body["voice_recording"] is not None
        audio_url = audio_body["voice_recording"]["audio_url"]

        stream_res = client.get(audio_url)
        assert stream_res.status_code == 200
        assert len(stream_res.content) > 100

        # 12. OTP Create Account / Login, Session Token, and Per-User Isolation
        # Login before signup is rejected cleanly
        unreg_login = client.post(
            "/api/auth/request-otp",
            json={"contact": "9876543210", "channel": "instant", "mode": "login"},
        )
        assert unreg_login.status_code == 400

        # Signup OTP
        otp_req = client.post(
            "/api/auth/request-otp",
            json={"contact": "9876543210", "channel": "instant", "mode": "signup"},
        )
        assert otp_req.status_code == 200
        otp_code = otp_req.json()["instant_otp"]
        assert len(otp_code) == 6

        # Wrong OTP is rejected
        bad_verify = client.post(
            "/api/auth/verify-otp",
            json={"contact": "9876543210", "otp": "000000", "name": "Priya", "mode": "signup"},
        )
        assert bad_verify.status_code == 400

        # Correct OTP creates account & issues session token
        good_verify = client.post(
            "/api/auth/verify-otp",
            json={"contact": "9876543210", "otp": otp_code, "name": "Priya", "mode": "signup"},
        )
        assert good_verify.status_code == 200
        tok = good_verify.json()["token"]
        assert good_verify.json()["user"]["name"] == "Priya"

        # Existing user can now request Login OTP (signup again rejected)
        dup_signup = client.post(
            "/api/auth/request-otp",
            json={"contact": "9876543210", "channel": "instant", "mode": "signup"},
        )
        assert dup_signup.status_code == 400

        login_otp_req = client.post(
            "/api/auth/request-otp",
            json={"contact": "9876543210", "channel": "instant", "mode": "login"},
        )
        assert login_otp_req.status_code == 200

        me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
        assert me_res.status_code == 200
        assert me_res.json()["contact"] == "+919876543210"

        priya_snap = client.get("/api/daily/snapshot", headers={"Authorization": f"Bearer {tok}"})
        assert priya_snap.status_code == 200
        assert priya_snap.json()["profile"]["name"] == "Priya"
        assert priya_snap.json()["total_logged_expenses_inr"] == 0.0
