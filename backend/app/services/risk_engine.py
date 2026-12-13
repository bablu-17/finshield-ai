"""Orchestrates everyday consumer financial checks with resilient MLOps safeguards."""

from __future__ import annotations

import time
import uuid
from collections import defaultdict
from typing import Any

import pandas as pd

from app.config import (
    CAUTION_BUFFER_DAYS,
    CAUTION_EMI_RATIO,
    SAFE_BUFFER_DAYS,
    SAFE_EMI_RATIO,
    UPLOADS_DIR,
    VOICE_DIR,
)
from app.mlops.audit_db import (
    add_daily_entry,
    clear_daily_entries,
    clear_live_features,
    delete_daily_entry,
    delete_saved_report,
    get_chat_history,
    get_daily_entries,
    get_daily_totals,
    get_prediction_counts,
    get_quarantined_total,
    get_recent_audit_logs,
    get_saved_reports,
    get_user_profile,
    get_voice_recording_by_id,
    get_voice_recordings,
    record_audit,
    record_live_features,
    save_chat_message,
    save_report,
    save_user_profile,
    save_voice_recording,
    update_preferred_language,
)
from app.services.speech_stt import transcribe_audio_file
from app.services.assistant import (
    SPEECH_LOCALE_MAP,
    build_voice_reply,
    detect_voice_chat_intent,
    localize_csv_scan,
    localize_emi_check,
    localize_money_health,
    localize_scam_check,
    localize_understood_summary,
)
from app.mlops.data_pipeline import (
    FEATURE_COLUMNS,
    compute_derived_features,
    generate_household_risk_dataset,
    validate_and_parse_csv,
    validate_money_health_input,
)
from app.mlops.drift import compute_drift_report
from app.mlops.registry import ModelRegistryManager
from app.mlops.resilience import (
    CircuitBreaker,
    deterministic_scam_signals,
    fallback_money_health_score,
)
from app.schemas import (
    AuditRecord,
    BackendHistoryResponse,
    ChaosToggleRequest,
    ChatMessageSchema,
    CsvScanResponse,
    DailyEntrySchema,
    DailySnapshotResponse,
    EmiCheckRequest,
    EmiCheckResponse,
    LanguageCode,
    MlopsStatusResponse,
    MoneyHealthRequest,
    MoneyHealthResponse,
    QuickTapRequest,
    ReasonItem,
    RecurringDrain,
    RetrainResponse,
    RiskLevel,
    SavedReportSchema,
    ScamCheckRequest,
    ScamCheckResponse,
    TransactionCategorySummary,
    UserProfileSchema,
    VoiceChatRequest,
    VoiceChatResponse,
    VoiceRecordingSchema,
)


def _score_to_level(score: float) -> RiskLevel:
    if score >= 62.0:
        return "HIGH_RISK"
    if score >= 34.0:
        return "CAUTION"
    return "SAFE"


def _fmt_inr(amount: float) -> str:
    return f"₹{amount:,.0f}"


class FinShieldEngine:
    """Central runtime engine combining MLflow models, circuit breaker, and consumer advice."""

    def __init__(self) -> None:
        self.registry = ModelRegistryManager()
        self.breaker = CircuitBreaker()

    def startup(self) -> None:
        self.registry.initialize()

    def _predict_distress_score(self, features: dict[str, float]) -> tuple[float, str, str]:
        """Run Champion ML model with automatic Circuit Breaker fallback to safety rules."""
        is_ood = features["spend_ratio"] > 3.0 or features["emi_ratio"] > 1.2
        if self.breaker.allow_ml() and not is_ood:
            try:
                bundle = self.registry.get_champion_bundle()
                df = pd.DataFrame([[features[c] for c in FEATURE_COLUMNS]], columns=FEATURE_COLUMNS)
                prob = float(bundle.model.predict_proba(df)[0, 1])
                self.breaker.record_success()
                return round(prob * 100.0, 1), "ML_CHAMPION", bundle.version
            except Exception:
                self.breaker.record_failure()

        score = fallback_money_health_score(
            emi_ratio=features["emi_ratio"],
            spend_ratio=features["spend_ratio"],
            buffer_days=features["buffer_days"],
            savings_rate=features["savings_rate"],
        )
        return round(score, 1), "SAFETY_FALLBACK", "rule-safety-v1"

    def evaluate_money_health(
        self,
        req: MoneyHealthRequest,
        persist_report: bool = True,
        user_id: int = 1,
    ) -> MoneyHealthResponse:
        t0 = time.perf_counter()
        clean_req, data_warnings = validate_money_health_input(
            req, inject_corrupt=self.breaker.chaos.inject_corrupt_inputs
        )

        feats = compute_derived_features(
            clean_req.monthly_income_inr,
            clean_req.fixed_bills_inr,
            clean_req.existing_emis_inr,
            clean_req.discretionary_spend_inr,
            clean_req.current_savings_inr,
            clean_req.upcoming_shock_inr,
            clean_req.income_type,
            clean_req.days_to_payday,
        )

        record_live_features(
            feats["emi_ratio"],
            feats["buffer_days"],
            feats["spend_ratio"],
            feats["savings_rate"],
        )

        score, engine_used, model_version = self._predict_distress_score(feats)
        level = _score_to_level(score)

        total_outflow = (
            clean_req.fixed_bills_inr
            + clean_req.existing_emis_inr
            + clean_req.discretionary_spend_inr
        )
        surplus = clean_req.monthly_income_inr - total_outflow
        emi_pct = round(feats["emi_ratio"] * 100.0, 1)
        savings_pct = round(feats["savings_rate"] * 100.0, 1)
        buffer_days = round(feats["buffer_days"], 1)

        reasons: list[ReasonItem] = []
        tips: list[str] = []

        if emi_pct > CAUTION_EMI_RATIO * 100:
            reasons.append(
                ReasonItem(
                    title="Heavy EMI burden",
                    detail=f"EMIs take up {emi_pct}% of your income (safe limit is under 35%).",
                    impact="danger",
                )
            )
            tips.append("Avoid any new EMI/BNPL purchases until total EMIs drop below 35% of income.")
        elif emi_pct > SAFE_EMI_RATIO * 100:
            reasons.append(
                ReasonItem(
                    title="EMIs slightly above comfort zone",
                    detail=f"EMIs are {emi_pct}% of income; one unexpected bill could squeeze your month.",
                    impact="warning",
                )
            )
        else:
            reasons.append(
                ReasonItem(
                    title="Manageable loan & EMI load",
                    detail=f"EMIs are {emi_pct}% of income, which stays within the safe 35% ceiling.",
                    impact="positive",
                )
            )

        if buffer_days < CAUTION_BUFFER_DAYS:
            reasons.append(
                ReasonItem(
                    title="Very thin cash safety cushion",
                    detail=f"After expected expenses, savings cover only {buffer_days:.0f} days of spending.",
                    impact="danger",
                )
            )
            tips.append(f"Build an immediate mini-buffer of {_fmt_inr(max(5000, clean_req.fixed_bills_inr * 0.5))} before discretionary spending.")
        elif buffer_days < SAFE_BUFFER_DAYS:
            reasons.append(
                ReasonItem(
                    title="Moderate emergency buffer",
                    detail=f"Your liquid savings cover about {buffer_days:.0f} days; aim for at least 30–60 days.",
                    impact="warning",
                )
            )
            tips.append("Auto-move 10% of salary on payday into a separate emergency savings account.")
        else:
            reasons.append(
                ReasonItem(
                    title="Healthy emergency cash buffer",
                    detail=f"Liquid savings give you {buffer_days:.0f} days of breathing room.",
                    impact="positive",
                )
            )

        if surplus < 0:
            reasons.append(
                ReasonItem(
                    title="Monthly spending exceeds income",
                    detail=f"You are short by {_fmt_inr(abs(surplus))} every month at current spending.",
                    impact="danger",
                )
            )
            tips.append(f"Trim discretionary wants by {_fmt_inr(min(clean_req.discretionary_spend_inr, abs(surplus) + 2000))} to stop dipping into savings.")
        elif surplus < clean_req.monthly_income_inr * 0.12:
            reasons.append(
                ReasonItem(
                    title="Tight month-end leftover",
                    detail=f"Monthly surplus is {_fmt_inr(surplus)} ({savings_pct}% of income).",
                    impact="warning",
                )
            )
        else:
            reasons.append(
                ReasonItem(
                    title="Positive monthly savings",
                    detail=f"You save around {_fmt_inr(surplus)} ({savings_pct}%) each month.",
                    impact="positive",
                )
            )

        if clean_req.upcoming_shock_inr > 0:
            reasons.append(
                ReasonItem(
                    title="Upcoming one-time expense factored in",
                    detail=f"Expected expense of {_fmt_inr(clean_req.upcoming_shock_inr)} reduces your liquid cushion.",
                    impact="warning" if clean_req.current_savings_inr > clean_req.upcoming_shock_inr else "danger",
                )
            )

        if not tips:
            tips.append("Keep your current rhythm and park surplus cash in a liquid emergency fund or safe SIP.")

        if level == "SAFE":
            headline = "Your money health looks safe this month"
            plain_summary = f"You have a {buffer_days:.0f}-day buffer and {_fmt_inr(max(surplus, 0))} monthly surplus."
        elif level == "CAUTION":
            headline = "Tight month ahead — watch your buffer"
            plain_summary = f"Your cash buffer is {buffer_days:.0f} days and EMIs are {emi_pct}% of income."
        else:
            headline = "High cash-crunch risk detected"
            plain_summary = "Spending, EMIs, or low savings leave very little cushion before payday."

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        record_audit(
            "money_health",
            level,
            score,
            engine_used,
            model_version,
            latency_ms,
            f"Income {_fmt_inr(clean_req.monthly_income_inr)}, buffer {buffer_days:.0f}d -> {level}",
        )

        resp = MoneyHealthResponse(
            risk_level=level,
            risk_score=score,
            headline=headline,
            plain_summary=plain_summary,
            cash_buffer_days=buffer_days,
            monthly_surplus_inr=round(surplus, 2),
            emi_to_income_pct=emi_pct,
            savings_rate_pct=savings_pct,
            reasons=reasons,
            action_tips=tips[:4],
            engine_used=engine_used,
            model_version=model_version,
            data_quality_warnings=data_warnings,
            latency_ms=latency_ms,
        )
        localized = localize_money_health(resp, req.language)
        if persist_report:
            save_report(
                "money_health",
                localized.risk_level,
                f"Income {_fmt_inr(clean_req.monthly_income_inr)} • Buffer {buffer_days:.0f}d",
                req.model_dump(),
                localized.model_dump(),
                user_id=user_id,
            )
        return localized

    def evaluate_scam_check(
        self,
        req: ScamCheckRequest,
        persist_report: bool = True,
        user_id: int = 1,
    ) -> ScamCheckResponse:
        t0 = time.perf_counter()
        rule_score, red_flags, urls = deterministic_scam_signals(
            req.message_text, req.requested_amount_inr, req.unknown_sender
        )

        engine_used = "ML_CHAMPION"
        model_version = self.registry.scam_version
        final_prob = rule_score

        if self.breaker.allow_ml() and self.registry.scam_model is not None:
            try:
                ml_prob = float(self.registry.scam_model.predict_proba([req.message_text])[0, 1]) * 100.0
                # Combine NLP probability with deterministic safety rules (conservative max-blend)
                final_prob = round(max(0.55 * ml_prob + 0.45 * rule_score, rule_score * 0.9), 1)
                self.breaker.record_success()
            except Exception:
                self.breaker.record_failure()
                engine_used = "SAFETY_FALLBACK"
                model_version = "rule-scam-guard-v1"
        else:
            engine_used = "SAFETY_FALLBACK"
            model_version = "rule-scam-guard-v1"

        final_prob = round(min(max(final_prob, 2.0), 99.0), 1)
        level = _score_to_level(final_prob)

        if not red_flags:
            red_flags.append(
                ReasonItem(
                    title="No obvious scam patterns found",
                    detail="Message does not demand OTP/UPI PIN, remote apps, or suspicious shortened links.",
                    impact="positive",
                )
            )

        if level == "HIGH_RISK":
            verdict = "Likely Scam — Do NOT click, pay, or share PIN/OTP"
            plain_summary = "This message matches classic UPI/KYC fraud tactics designed to steal money or access your phone."
            what_to_do = [
                "Do NOT enter your UPI PIN or scan any QR code (PIN is never needed to receive money).",
                "Do NOT click links or call numbers written inside the SMS/WhatsApp message.",
                "Block and report the sender on Chakshu (sancharsaathi.gov.in) or call 1930 if money was lost.",
            ]
        elif level == "CAUTION":
            verdict = "Be Careful — Verify directly inside your official bank/UPI app"
            plain_summary = "Some signals look unusual or involve an unverified sender/link."
            what_to_do = [
                "Open your official bank/UPI app directly instead of tapping any link in the message.",
                "Verify with the person on a trusted phone call before approving any payment request.",
            ]
        else:
            verdict = "Looks Safe — Routine alert or normal message"
            plain_summary = "No urgent scam triggers detected, though you should always protect your OTP and UPI PIN."
            what_to_do = [
                "Never share OTP, CVV, or UPI PIN with anyone—even people claiming to be bank staff.",
            ]

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        record_audit(
            "scam_guard",
            level,
            final_prob,
            engine_used,
            model_version,
            latency_ms,
            f"Channel={req.channel}, prob={final_prob}% -> {level}",
        )

        resp = ScamCheckResponse(
            risk_level=level,
            scam_probability_pct=final_prob,
            verdict=verdict,
            plain_summary=plain_summary,
            red_flags=red_flags,
            what_to_do=what_to_do,
            detected_urls=urls,
            engine_used=engine_used,  # type: ignore
            model_version=model_version,
            latency_ms=latency_ms,
        )
        localized = localize_scam_check(resp, req.language)
        if persist_report:
            preview = req.message_text.strip().replace("\n", " ")[:48]
            save_report(
                "scam_guard",
                localized.risk_level,
                f"{req.channel.upper()}: {preview}",
                req.model_dump(),
                localized.model_dump(),
                user_id=user_id,
            )
        return localized

    def evaluate_emi_check(
        self,
        req: EmiCheckRequest,
        persist_report: bool = True,
        user_id: int = 1,
    ) -> EmiCheckResponse:
        t0 = time.perf_counter()
        extra_saved = req.delay_months * req.extra_monthly_saving_inr
        effective_down = min(req.item_price_inr, req.down_payment_inr + extra_saved)
        principal = max(req.item_price_inr - effective_down, 0.0)

        r = (req.annual_interest_pct / 12.0) / 100.0
        n = req.tenure_months
        if principal == 0:
            new_emi = 0.0
            total_interest = 0.0
        elif r == 0:
            new_emi = principal / n
            total_interest = 0.0
        else:
            factor = (1.0 + r) ** n
            new_emi = principal * r * factor / (factor - 1.0)
            total_interest = max(new_emi * n - principal, 0.0)

        total_emi = req.existing_emis_inr + new_emi
        adjusted_discretionary = max(0.0, req.monthly_income_inr * 0.18 - req.cut_wants_inr)
        projected_savings = max(0.0, req.current_savings_inr + extra_saved - effective_down)

        feats = compute_derived_features(
            req.monthly_income_inr,
            req.fixed_bills_inr,
            total_emi,
            adjusted_discretionary,
            projected_savings,
            0.0,
            "salaried",
            15,
        )
        score, engine_used, model_version = self._predict_distress_score(feats)
        level = _score_to_level(score)

        emi_pct = round((total_emi / req.monthly_income_inr) * 100.0, 1)
        leftover = req.monthly_income_inr - req.fixed_bills_inr - total_emi - adjusted_discretionary
        buffer_days = round(feats["buffer_days"], 1)

        reasons: list[ReasonItem] = []
        alternatives: list[str] = []

        if emi_pct > 45:
            reasons.append(
                ReasonItem(
                    title="Total EMIs cross danger mark",
                    detail=f"Combined EMIs become {_fmt_inr(total_emi)}/mo ({emi_pct}% of income).",
                    impact="danger",
                )
            )
            alternatives.append(f"Increase down payment by {_fmt_inr(principal * 0.25)} or choose a longer tenure to keep EMIs under 35%.")
        elif emi_pct > 35:
            reasons.append(
                ReasonItem(
                    title="EMIs enter tight zone",
                    detail=f"Combined EMIs take {emi_pct}% of monthly income.",
                    impact="warning",
                )
            )
        else:
            reasons.append(
                ReasonItem(
                    title="Comfortable EMI ratio",
                    detail=f"Combined EMIs stay at {emi_pct}% of your income.",
                    impact="positive",
                )
            )

        if buffer_days < 10:
            reasons.append(
                ReasonItem(
                    title="Down payment drains safety net",
                    detail=f"After paying {_fmt_inr(effective_down)} upfront, you only have {buffer_days:.0f} days of savings left.",
                    impact="danger",
                )
            )
            alternatives.append("Try waiting 2–3 months using the What-If slider so your emergency fund stays intact.")
        else:
            reasons.append(
                ReasonItem(
                    title="Emergency cushion stays intact",
                    detail=f"You keep {buffer_days:.0f} days of cash buffer after the down payment.",
                    impact="positive",
                )
            )

        if total_interest > principal * 0.20 and principal > 0:
            reasons.append(
                ReasonItem(
                    title="High interest cost",
                    detail=f"You will pay {_fmt_inr(total_interest)} extra just in interest over {n} months.",
                    impact="warning",
                )
            )
            alternatives.append("Check for 0% no-cost EMI or save upfront for 3 months to cut interest.")

        if not alternatives:
            alternatives.append("This purchase fits within your monthly budget without squeezing essentials.")

        if level == "SAFE":
            verdict = "Safe to Buy — Fits your budget & buffer"
        elif level == "CAUTION":
            verdict = "Tight Fit — Try tweaking down payment or waiting 1–2 months"
        else:
            verdict = "Risky Purchase — Could trigger a monthly cash crunch"

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        record_audit(
            "emi_advisor",
            level,
            score,
            engine_used,
            model_version,
            latency_ms,
            f"Item {_fmt_inr(req.item_price_inr)}, EMI {_fmt_inr(new_emi)}/mo -> {level}",
        )

        resp = EmiCheckResponse(
            risk_level=level,
            risk_score=score,
            verdict=verdict,
            new_emi_inr=round(new_emi, 2),
            total_emi_inr=round(total_emi, 2),
            emi_to_income_pct=emi_pct,
            total_interest_inr=round(total_interest, 2),
            post_emi_monthly_leftover_inr=round(leftover, 2),
            projected_savings_after_down_payment_inr=round(projected_savings, 2),
            buffer_days_after_purchase=buffer_days,
            reasons=reasons,
            smart_alternatives=alternatives,
            engine_used=engine_used,  # type: ignore
            model_version=model_version,
            latency_ms=latency_ms,
        )
        localized = localize_emi_check(resp, req.language)
        if persist_report:
            save_report(
                "emi_advisor",
                localized.risk_level,
                f"Item {_fmt_inr(req.item_price_inr)} • EMI {_fmt_inr(new_emi)}/mo",
                req.model_dump(),
                localized.model_dump(),
                user_id=user_id,
            )
        return localized

    @staticmethod
    def _categorize_description(desc: str) -> str:
        d = desc.lower()
        if any(k in d for k in ("salary", "freelance", "dividend", "refund", "cashback")):
            return "Income & Credits"
        if any(k in d for k in ("rent", "maintenance", "housing", "society")):
            return "Rent & Housing"
        if any(k in d for k in ("emi", "loan", "bajaj", "credit card", "slice", "simpl")):
            return "EMIs & Credit"
        if any(k in d for k in ("kirana", "dmart", "bigbasket", "blinkit", "zepto", "grocery", "milk")):
            return "Groceries & Daily Needs"
        if any(k in d for k in ("swiggy", "zomato", "chai", "cafe", "restaurant", "starbucks")):
            return "Food Delivery & Dining"
        if any(k in d for k in ("bescom", "electricity", "jio", "airtel", "broadband", "gas", "water", "recharge")):
            return "Bills & Recharges"
        if any(k in d for k in ("netflix", "spotify", "hotstar", "prime", "youtube", "gym", "subscription")):
            return "Subscriptions"
        if any(k in d for k in ("uber", "ola", "metro", "petrol", "fuel", "irctc")):
            return "Travel & Fuel"
        return "Shopping & Other"

    def scan_csv_statement(
        self,
        raw_bytes: bytes,
        filename: str = "statement.csv",
        language: LanguageCode = "en",
        user_id: int = 1,
    ) -> CsvScanResponse:
        t0 = time.perf_counter()
        df, quarantined, q_reasons = validate_and_parse_csv(raw_bytes)
        if df.empty:
            raise ValueError("No valid transactions found in CSV. Ensure columns include date, description, debit, credit.")

        safe_name = f"{int(time.time())}_{uuid.uuid4().hex[:8]}_{filename.replace(' ', '_')[-40:]}"
        (UPLOADS_DIR / safe_name).write_bytes(raw_bytes)

        total_credits = float(df["credit"].sum())
        total_debits = float(df["debit"].sum())
        net_cashflow = total_credits - total_debits

        cat_totals: dict[str, float] = defaultdict(float)
        cat_counts: dict[str, int] = defaultdict(int)
        merchant_totals: dict[str, list[float]] = defaultdict(list)

        for _, row in df.iterrows():
            debit = float(row["debit"])
            if debit <= 0:
                continue
            desc = str(row["description"])
            cat = self._categorize_description(desc)
            cat_totals[cat] += debit
            cat_counts[cat] += 1
            merchant_key = " ".join(desc.split()[:2]).title()
            merchant_totals[merchant_key].append(debit)

        categories = [
            TransactionCategorySummary(
                category=cat,
                amount_inr=round(amt, 2),
                pct_of_spend=round((amt / max(total_debits, 1.0)) * 100.0, 1),
                count=cat_counts[cat],
            )
            for cat, amt in sorted(cat_totals.items(), key=lambda x: x[1], reverse=True)
        ]

        recurring_drains: list[RecurringDrain] = []
        sub_keywords = ("netflix", "spotify", "hotstar", "prime", "youtube", "gym", "broadband", "jio", "airtel", "emi")
        for merch, amts in merchant_totals.items():
            if len(amts) >= 2 or any(k in merch.lower() for k in sub_keywords):
                recurring_drains.append(
                    RecurringDrain(
                        merchant=merch,
                        monthly_cost_inr=round(sum(amts), 2),
                        occurrences=len(amts),
                        note="Frequent or recurring auto-debit detected" if len(amts) >= 2 else "Subscription / fixed recurring charge",
                    )
                )
        recurring_drains.sort(key=lambda r: r.monthly_cost_inr, reverse=True)

        est_income = max(total_credits, 15000.0)
        emi_spend = cat_totals.get("EMIs & Credit", 0.0)
        fixed_spend = cat_totals.get("Rent & Housing", 0.0) + cat_totals.get("Groceries & Daily Needs", 0.0) + cat_totals.get("Bills & Recharges", 0.0)
        disc_spend = max(total_debits - emi_spend - fixed_spend, 0.0)

        feats = compute_derived_features(
            est_income,
            fixed_spend,
            emi_spend,
            disc_spend,
            max(net_cashflow, 2000.0),
            0.0,
            "salaried",
            15,
        )
        crunch_prob, engine_used, model_version = self._predict_distress_score(feats)
        level = _score_to_level(crunch_prob)

        insights: list[str] = []
        if net_cashflow < 0:
            insights.append(f"You spent {_fmt_inr(abs(net_cashflow))} more than your recorded credits in this statement.")
        else:
            insights.append(f"Net positive cashflow of {_fmt_inr(net_cashflow)} across {len(df)} valid transactions.")

        food_spend = cat_totals.get("Food Delivery & Dining", 0.0)
        if food_spend > est_income * 0.12:
            insights.append(f"Food delivery & dining took {_fmt_inr(food_spend)} ({(food_spend/est_income)*100:.0f}% of income) — biggest easy saving lever.")
        if recurring_drains:
            top_drain = sum(d.monthly_cost_inr for d in recurring_drains[:4])
            insights.append(f"Spotted {len(recurring_drains)} recurring/frequent drains totaling {_fmt_inr(top_drain)}.")
        if quarantined > 0:
            insights.append(f"Data-quality gate quarantined {quarantined} corrupt/malformed CSV rows automatically.")

        headline = (
            "Statement shows tight month-end pressure"
            if level != "SAFE"
            else "Statement spending looks balanced"
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        record_audit(
            "csv_scanner",
            level,
            crunch_prob,
            engine_used,
            model_version,
            latency_ms,
            f"Scanned {len(df)} txns ({quarantined} quarantined) -> {level}",
        )

        resp = CsvScanResponse(
            risk_level=level,
            headline=headline,
            total_credits_inr=round(total_credits, 2),
            total_debits_inr=round(total_debits, 2),
            net_cashflow_inr=round(net_cashflow, 2),
            month_end_crunch_probability_pct=crunch_prob,
            valid_rows=len(df),
            quarantined_rows=quarantined,
            quarantine_reasons=q_reasons,
            categories=categories,
            recurring_drains=recurring_drains[:6],
            plain_insights=insights,
            engine_used=engine_used,  # type: ignore
            model_version=model_version,
        )
        localized = localize_csv_scan(resp, language)
        save_report(
            "csv_scanner",
            localized.risk_level,
            f"{filename} • {localized.valid_rows} txns (Net {_fmt_inr(localized.net_cashflow_inr)})",
            {"filename": filename, "saved_file": safe_name},
            localized.model_dump(),
            user_id=user_id,
        )
        return localized

    def get_mlops_status(self) -> MlopsStatusResponse:
        psi, ks_pval, drift_status = compute_drift_report(
            force_drift=self.breaker.chaos.inject_data_drift
        )
        total_preds, fb_preds = get_prediction_counts()
        quarantined = get_quarantined_total()
        recent_logs = [AuditRecord(**r) for r in get_recent_audit_logs(limit=18)]

        if self.breaker.state == "OPEN" or self.breaker.chaos.force_model_failure:
            health = "DEGRADED_FALLBACK"
        elif drift_status in ("WARNING", "CRITICAL"):
            health = "DRIFT_ALERT"
        else:
            health = "HEALTHY"

        return MlopsStatusResponse(
            pipeline_health=health,  # type: ignore
            circuit_breaker_state=self.breaker.state,  # type: ignore
            consecutive_failures=self.breaker.consecutive_failures,
            champion_version=self.registry.state["champion_version"],
            challenger_version=self.registry.state.get("challenger_version"),
            active_scam_model_version=self.registry.scam_version,
            psi_drift_score=psi,
            ks_drift_pvalue=ks_pval,
            drift_status=drift_status,  # type: ignore
            total_predictions=total_preds,
            fallback_predictions=fb_preds,
            quarantined_records_total=quarantined,
            models=self.registry.get_models_metadata(),
            chaos_state=self.breaker.chaos,
            recent_audit_logs=recent_logs,
        )

    def toggle_chaos(self, req: ChaosToggleRequest) -> MlopsStatusResponse:
        if req.force_model_failure is not None:
            self.breaker.chaos.force_model_failure = req.force_model_failure
            if req.force_model_failure:
                self.breaker.state = "OPEN"
                self.breaker.consecutive_failures = 3
                self.breaker.opened_at = time.time()
            else:
                self.breaker.reset()
        if req.inject_data_drift is not None:
            self.breaker.chaos.inject_data_drift = req.inject_data_drift
            if not req.inject_data_drift:
                clear_live_features()
        if req.inject_corrupt_inputs is not None:
            self.breaker.chaos.inject_corrupt_inputs = req.inject_corrupt_inputs
        return self.get_mlops_status()

    def simulate_traffic_batch(self, drifted: bool = False) -> MlopsStatusResponse:
        """Send 25 realistic household profiles through the live pipeline."""
        df = generate_household_risk_dataset(n_samples=25, seed=int(time.time()) % 10000, drift_shift=drifted)
        if drifted:
            self.breaker.chaos.inject_data_drift = True
        for _, row in df.iterrows():
            record_live_features(
                float(row["emi_ratio"]),
                float(row["buffer_days"]),
                float(row["spend_ratio"]),
                float(row["savings_rate"]),
            )
        return self.get_mlops_status()

    def retrain_pipeline(self) -> RetrainResponse:
        meta, promoted, reason = self.registry.retrain_challenger(adapt_to_drift=True)
        # Reset simulated drift once model adapts
        if promoted:
            self.breaker.chaos.inject_data_drift = False
            clear_live_features()
        return RetrainResponse(
            status="PROMOTED" if promoted else "CHALLENGER_STAGED",
            challenger_version=meta.version,
            promoted_automatically=promoted,
            reason=reason,
            metrics=meta,
        )

    def get_daily_snapshot(
        self,
        language: LanguageCode | None = None,
        user_id: int = 1,
    ) -> DailySnapshotResponse:
        profile_dict = get_user_profile(user_id=user_id)
        profile = UserProfileSchema(**profile_dict)
        lang: LanguageCode = language or profile.preferred_language
        entries = [DailyEntrySchema(**e) for e in get_daily_entries(limit=25, user_id=user_id)]
        logged_expenses, logged_income = get_daily_totals(user_id=user_id)

        effective_savings = max(0.0, profile.current_savings_inr + logged_income - logged_expenses)
        health = self.evaluate_money_health(
            MoneyHealthRequest(
                monthly_income_inr=profile.monthly_income_inr + logged_income,
                fixed_bills_inr=profile.fixed_bills_inr,
                existing_emis_inr=profile.existing_emis_inr,
                discretionary_spend_inr=logged_expenses,
                current_savings_inr=effective_savings,
                upcoming_shock_inr=0.0,
                income_type=profile.income_type,
                days_to_payday=profile.days_to_payday,
                language=lang,
            ),
            persist_report=False,
            user_id=user_id,
        )
        return DailySnapshotResponse(
            profile=profile,
            entries=entries,
            total_logged_expenses_inr=round(logged_expenses, 2),
            total_logged_income_inr=round(logged_income, 2),
            money_health=health,
        )

    def update_profile(self, req: UserProfileSchema, user_id: int = 1) -> DailySnapshotResponse:
        save_user_profile(
            name=req.name,
            preferred_language=req.preferred_language,
            monthly_income_inr=req.monthly_income_inr,
            fixed_bills_inr=req.fixed_bills_inr,
            existing_emis_inr=req.existing_emis_inr,
            current_savings_inr=req.current_savings_inr,
            income_type=req.income_type,
            days_to_payday=req.days_to_payday,
            user_id=user_id,
        )
        return self.get_daily_snapshot(req.preferred_language, user_id=user_id)

    def quick_tap_entry(self, req: QuickTapRequest, user_id: int = 1) -> DailySnapshotResponse:
        add_daily_entry(
            entry_type=req.entry_type,
            amount_inr=req.amount_inr,
            category=req.category,
            note=req.note,
            source="quick_tap",
            user_id=user_id,
        )
        return self.get_daily_snapshot(req.language, user_id=user_id)

    def remove_daily_entry(
        self,
        entry_id: int,
        language: LanguageCode = "en",
        user_id: int = 1,
    ) -> DailySnapshotResponse:
        delete_daily_entry(entry_id, user_id=user_id)
        return self.get_daily_snapshot(language, user_id=user_id)

    def reset_daily_entries(self, language: LanguageCode = "en", user_id: int = 1) -> DailySnapshotResponse:
        clear_daily_entries(user_id=user_id)
        return self.get_daily_snapshot(language, user_id=user_id)

    def process_voice_chat(self, req: VoiceChatRequest, user_id: int = 1) -> VoiceChatResponse:
        parsed = detect_voice_chat_intent(req.text)
        intent = parsed["intent"]
        amount = float(parsed["amount"])
        lang = req.language
        locale = SPEECH_LOCALE_MAP[lang]

        if intent == "SCAM_CHECK":
            scam_res = self.evaluate_scam_check(
                ScamCheckRequest(
                    message_text=req.text,
                    channel="whatsapp",
                    requested_amount_inr=amount,
                    unknown_sender=True,
                    language=lang,
                ),
                persist_report=False,
                user_id=user_id,
            )
            reply = build_voice_reply(intent, lang, amount, scam_result=scam_res)
            resp = VoiceChatResponse(
                intent="SCAM_CHECK",
                language=lang,
                speech_locale=locale,
                understood_summary=localize_understood_summary("SCAM_CHECK", lang, amount),
                voice_reply=reply,
                risk_level=scam_res.risk_level,
                engine_used=scam_res.engine_used,
                model_version=scam_res.model_version,
                scam_result=scam_res,
            )
            save_chat_message(req.text, lang, resp.intent, resp.risk_level, resp.voice_reply, resp.model_dump(), user_id=user_id)
            return resp

        if intent == "EMI_CHECK":
            profile = UserProfileSchema(**get_user_profile(user_id=user_id))
            logged_expenses, logged_income = get_daily_totals(user_id=user_id)
            tenure = int(parsed["tenure"])
            emi_res = self.evaluate_emi_check(
                EmiCheckRequest(
                    monthly_income_inr=max(profile.monthly_income_inr + logged_income, 1000.0),
                    fixed_bills_inr=profile.fixed_bills_inr,
                    existing_emis_inr=profile.existing_emis_inr,
                    current_savings_inr=max(profile.current_savings_inr + logged_income - logged_expenses, 0.0),
                    item_price_inr=amount,
                    down_payment_inr=0.0,
                    tenure_months=tenure,
                    annual_interest_pct=15.0,
                    language=lang,
                ),
                persist_report=False,
                user_id=user_id,
            )
            reply = build_voice_reply(intent, lang, amount, emi_result=emi_res)
            resp = VoiceChatResponse(
                intent="EMI_CHECK",
                language=lang,
                speech_locale=locale,
                understood_summary=localize_understood_summary("EMI_CHECK", lang, amount, tenure=tenure),
                voice_reply=reply,
                risk_level=emi_res.risk_level,
                engine_used=emi_res.engine_used,
                model_version=emi_res.model_version,
                emi_result=emi_res,
            )
            save_chat_message(req.text, lang, resp.intent, resp.risk_level, resp.voice_reply, resp.model_dump(), user_id=user_id)
            return resp

        logged_entry: DailyEntrySchema | None = None
        if intent == "LOG_EXPENSE" and amount > 0:
            row = add_daily_entry("expense", amount, parsed["category"], req.text, source="voice_chat", user_id=user_id)
            logged_entry = DailyEntrySchema(**row)
        elif intent == "LOG_INCOME" and amount > 0:
            row = add_daily_entry("income", amount, parsed["category"], req.text, source="voice_chat", user_id=user_id)
            logged_entry = DailyEntrySchema(**row)

        snap = self.get_daily_snapshot(lang, user_id=user_id)
        health = snap.money_health
        reply = build_voice_reply(intent, lang, amount, money_health=health)
        summary_label = localize_understood_summary(intent, lang, amount, category=parsed["category"])
        resp = VoiceChatResponse(
            intent=intent,
            language=lang,
            speech_locale=locale,
            understood_summary=summary_label,
            voice_reply=reply,
            risk_level=health.risk_level,
            engine_used=health.engine_used,
            model_version=health.model_version,
            money_health=health,
            logged_entry=logged_entry,
        )
        chat_row = save_chat_message(req.text, lang, resp.intent, resp.risk_level, resp.voice_reply, resp.model_dump(), user_id=user_id)
        self._last_chat_id = int(chat_row["id"])
        return resp

    def process_voice_audio(
        self,
        raw_bytes: bytes,
        filename: str,
        mime_type: str,
        language: LanguageCode,
        transcript_hint: str = "",
        user_id: int = 1,
    ) -> VoiceChatResponse:
        if not raw_bytes:
            raise ValueError("Uploaded audio clip is empty.")

        ext = ".webm"
        if "." in filename:
            candidate = "." + filename.rsplit(".", 1)[-1].lower()
            if candidate in (".webm", ".wav", ".ogg", ".mp3", ".m4a", ".mp4"):
                ext = candidate

        safe_filename = f"voice_{int(time.time())}_{uuid.uuid4().hex[:8]}{ext}"
        file_path = VOICE_DIR / safe_filename
        file_path.write_bytes(raw_bytes)

        transcript, stt_engine = transcribe_audio_file(
            file_path, language=language, transcript_hint=transcript_hint
        )
        chat_resp = self.process_voice_chat(
            VoiceChatRequest(text=transcript, language=language),
            user_id=user_id,
        )
        chat_id = getattr(self, "_last_chat_id", None)

        rec_row = save_voice_recording(
            filename=safe_filename,
            mime_type=mime_type or "audio/webm",
            size_bytes=len(raw_bytes),
            language=language,
            transcript=transcript,
            transcription_engine=stt_engine,
            chat_id=chat_id,
            user_id=user_id,
        )
        rec_schema = VoiceRecordingSchema(
            **rec_row,
            audio_url=f"/api/assistant/voice-recordings/{rec_row['id']}/audio",
        )
        return chat_resp.model_copy(
            update={
                "transcript": transcript,
                "voice_recording": rec_schema,
            }
        )

    def set_language(self, language: LanguageCode, user_id: int = 1) -> DailySnapshotResponse:
        update_preferred_language(language, user_id=user_id)
        return self.get_daily_snapshot(language, user_id=user_id)

    def get_backend_history(
        self,
        feature_area: str | None = None,
        limit: int = 15,
        user_id: int = 1,
    ) -> BackendHistoryResponse:
        reports = [SavedReportSchema(**r) for r in get_saved_reports(feature_area=feature_area, limit=limit, user_id=user_id)]
        chats = [ChatMessageSchema(**c) for c in get_chat_history(limit=limit, user_id=user_id)]
        recs = [
            VoiceRecordingSchema(
                **r,
                audio_url=f"/api/assistant/voice-recordings/{r['id']}/audio",
            )
            for r in get_voice_recordings(limit=limit, user_id=user_id)
        ]
        return BackendHistoryResponse(reports=reports, chat_history=chats, voice_recordings=recs)

    def get_voice_recording_file(self, recording_id: int) -> tuple[str, str]:
        row = get_voice_recording_by_id(recording_id)
        if not row:
            raise ValueError("Voice recording not found.")
        path = VOICE_DIR / row["filename"]
        if not path.exists():
            raise ValueError("Voice audio file missing from disk.")
        return str(path), row["mime_type"]

    def remove_saved_report(self, report_id: int, user_id: int = 1) -> None:
        delete_saved_report(report_id, user_id=user_id)

    def reset_drift_baseline(self) -> MlopsStatusResponse:
        self.breaker.chaos.inject_data_drift = False
        clear_live_features()
        return self.get_mlops_status()
