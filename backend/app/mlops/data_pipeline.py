"""Data generation, data-contract validation, and CSV quarantine gate."""

from __future__ import annotations

import io
from typing import Any

import numpy as np
import pandas as pd

from app.mlops.audit_db import increment_quarantined
from app.schemas import MoneyHealthRequest


INCOME_TYPE_MAP = {
    "salaried": 0,
    "freelancer": 1,
    "student": 2,
    "small_business": 3,
}

FEATURE_COLUMNS = [
    "monthly_income_inr",
    "fixed_bills_inr",
    "existing_emis_inr",
    "discretionary_spend_inr",
    "current_savings_inr",
    "upcoming_shock_inr",
    "income_type_code",
    "days_to_payday",
    "emi_ratio",
    "spend_ratio",
    "buffer_days",
    "savings_rate",
]


def compute_derived_features(
    monthly_income_inr: float,
    fixed_bills_inr: float,
    existing_emis_inr: float,
    discretionary_spend_inr: float,
    current_savings_inr: float,
    upcoming_shock_inr: float,
    income_type: str,
    days_to_payday: int,
) -> dict[str, float]:
    """Compute consistent model features for both training and inference."""
    safe_income = max(monthly_income_inr, 1.0)
    total_monthly_outflow = fixed_bills_inr + existing_emis_inr + discretionary_spend_inr
    daily_burn = max(total_monthly_outflow / 30.0, 100.0)
    effective_savings = max(current_savings_inr - upcoming_shock_inr, 0.0)

    emi_ratio = existing_emis_inr / safe_income
    spend_ratio = total_monthly_outflow / safe_income
    buffer_days = min(effective_savings / daily_burn, 365.0)
    savings_rate = (monthly_income_inr - total_monthly_outflow) / safe_income

    return {
        "monthly_income_inr": float(monthly_income_inr),
        "fixed_bills_inr": float(fixed_bills_inr),
        "existing_emis_inr": float(existing_emis_inr),
        "discretionary_spend_inr": float(discretionary_spend_inr),
        "current_savings_inr": float(current_savings_inr),
        "upcoming_shock_inr": float(upcoming_shock_inr),
        "income_type_code": float(INCOME_TYPE_MAP.get(income_type, 0)),
        "days_to_payday": float(days_to_payday),
        "emi_ratio": float(emi_ratio),
        "spend_ratio": float(spend_ratio),
        "buffer_days": float(buffer_days),
        "savings_rate": float(savings_rate),
    }


def validate_money_health_input(
    req: MoneyHealthRequest,
    inject_corrupt: bool = False,
) -> tuple[MoneyHealthRequest, list[str]]:
    """Data-contract gate: sanitize anomalies and log quarantined inputs."""
    warnings: list[str] = []
    data = req.model_dump()

    if inject_corrupt:
        warnings.append(
            "Data-quality gate caught simulated corrupted sensor input (negative salary / extreme outlier) and sanitized it."
        )
        increment_quarantined(1)

    if data["monthly_income_inr"] <= 0:
        warnings.append("Monthly income was zero or negative; clamped to ₹1,000 safety floor.")
        data["monthly_income_inr"] = 1000.0
        increment_quarantined(1)

    for field_name, label in [
        ("fixed_bills_inr", "Fixed bills"),
        ("existing_emis_inr", "Existing EMIs"),
        ("discretionary_spend_inr", "Discretionary spend"),
        ("current_savings_inr", "Current savings"),
        ("upcoming_shock_inr", "Upcoming expense"),
    ]:
        if data[field_name] < 0 or np.isnan(data[field_name]) or np.isinf(data[field_name]):
            warnings.append(f"{label} had an invalid value and was reset to ₹0.")
            data[field_name] = 0.0
            increment_quarantined(1)

    if data["fixed_bills_inr"] > data["monthly_income_inr"] * 5:
        warnings.append(
            "Fixed bills look unusually high (>5x monthly income). Please double-check for an extra zero."
        )

    return MoneyHealthRequest(**data), warnings


def generate_household_risk_dataset(
    n_samples: int = 2400,
    seed: int = 42,
    drift_shift: bool = False,
) -> pd.DataFrame:
    """Generate realistic Indian everyday household finance training/drift data."""
    rng = np.random.default_rng(seed)
    rows: list[dict[str, Any]] = []
    income_types = ["salaried", "freelancer", "student", "small_business"]
    probs = [0.55, 0.18, 0.12, 0.15]

    for _ in range(n_samples):
        itype = str(rng.choice(income_types, p=probs))
        if itype == "student":
            income = float(rng.uniform(8000, 25000))
        elif itype == "freelancer":
            income = float(rng.uniform(18000, 110000))
        elif itype == "small_business":
            income = float(rng.uniform(22000, 140000))
        else:
            income = float(rng.uniform(18000, 160000))

        inflation_mult = 1.24 if drift_shift else 1.0
        fixed_bills = float(income * rng.uniform(0.28, 0.62) * inflation_mult)
        emi_ratio_raw = float(rng.choice([0.0, 0.12, 0.25, 0.38, 0.52], p=[0.28, 0.24, 0.22, 0.16, 0.10]))
        existing_emis = float(income * emi_ratio_raw * rng.uniform(0.85, 1.15))
        discretionary = float(income * rng.uniform(0.08, 0.36) * inflation_mult)
        savings = float(income * rng.uniform(0.05, 3.2) * (0.65 if drift_shift else 1.0))
        shock = float(rng.choice([0.0, 3000.0, 8000.0, 20000.0], p=[0.65, 0.18, 0.11, 0.06]))
        days_to_payday = int(rng.integers(1, 30))

        feats = compute_derived_features(
            income,
            fixed_bills,
            existing_emis,
            discretionary,
            savings,
            shock,
            itype,
            days_to_payday,
        )

        # Latent financial distress score -> realistic probabilistic target
        latent = (
            2.9 * (feats["spend_ratio"] - 0.85)
            + 3.4 * (feats["emi_ratio"] - 0.35)
            - 0.08 * (feats["buffer_days"] - 12.0)
            + (0.55 if itype in ("freelancer", "small_business") and feats["buffer_days"] < 15 else 0.0)
            + (0.45 if shock > 0 and savings < shock + fixed_bills * 0.5 else 0.0)
            + rng.normal(0, 0.35)
        )
        prob = 1.0 / (1.0 + np.exp(-latent))
        feats["distress_label"] = int(prob >= 0.52)
        rows.append(feats)

    return pd.DataFrame(rows)


def generate_scam_training_dataset() -> tuple[list[str], list[int]]:
    """Build Indian SMS/WhatsApp/UPI scam vs genuine financial message corpus."""
    scam_samples = [
        "URGENT: Your SBI KYC is expired! Update immediately at http://sbi-kyc-verify.xyz or account will be blocked in 2 hours.",
        "Dear customer, your electricity connection will be disconnected tonight at 9:30 PM. Call officer 9876543210 immediately.",
        "Congratulations! You won Rs 25,00,000 in KBC Lucky Draw. Pay Rs 2,500 processing fee via UPI to claim.",
        "Scan this QR code and enter your UPI PIN to receive Rs 15,000 refund for your failed OLX order.",
        "Your HDFC netbanking is suspended due to suspicious activity. Click bit.ly/hdfc-secure-login to verify PAN and OTP.",
        "Work from home part time job: earn Rs 5,000 daily liking YouTube videos. Join telegram @easyearn99 and deposit Rs 1,000.",
        "Customs Alert: Your FedEx parcel contains illegal items. Transfer Rs 18,000 clearance fee via UPI now to avoid arrest.",
        "PM Kisan Yojana Rs 6,000 credited! Click tinyurl.com/pmkisan-claim and share OTP to unlock transfer.",
        "You have received a UPI collect request of Rs 9,999 from cashback-rewards@ybl. Approve with PIN to get cashback.",
        "Final Warning: Your ICICI credit card reward points worth Rs 12,450 expire today. Redeem at http://icici-points.top.",
        "RBI Notice: Your PAN card is deactivated. Complete Aadhaar link at http://rbi-pan-update.in within 30 minutes.",
        "Dear user, Rs 4,999 loan approved instantly without documents! Pay Rs 499 verification fee first.",
        "Your Jio SIM will be blocked today! Download AnyDesk app and share 9-digit code with our executive.",
        "Airtel customer care: Share the 6-digit OTP sent to your phone to stop auto-debit of Rs 3,500.",
        "Congratulations! PhonePe Scratch Card winner of Rs 10,000. Enter UPI PIN on the collect link to receive money.",
        "Your bank account frozen due to non-compliance. Verify ATM PIN and CVV at secure-bank-portal.click.",
        "Crypto investment double your money in 48 hours! Guaranteed 200% return, send Rs 5,000 to start.",
        "Traffic e-challan unpaid Rs 2,000. Download challan-apk-pay.in immediately to avoid court summons.",
    ]

    safe_samples = [
        "Rs 450.00 debited from A/c XX4821 on 12-Dec-26 to Zomato via UPI Ref 634819204512. Not you? Call 18002586161.",
        "Your A/c XX9012 is credited with Rs 45,000.00 towards Salary for Dec 2026. Available Bal: Rs 58,420.50.",
        "OTP for HDFC Bank NetBanking txn of Rs 1,299 at Amazon is 482910. NEVER share OTP with anyone.",
        "Dear Customer, your BESCOM electricity bill of Rs 1,140 for Dec is due on 20-Dec-26. Pay via official BESCOM app.",
        "Paid Rs 120 to Ramesh Kirana Store via Google Pay UPI. Transaction ID: CICAgKDx92.",
        "Reminder: Your home loan EMI of Rs 14,500 will be auto-debited on 05-Jan-27. Please keep sufficient balance.",
        "Thank you for shopping at DMart! Bill No 44912 for Rs 2,340 paid via UPI.",
        "Your Swiggy order is out for delivery. Contactless drop requested.",
        "SIP installment of Rs 3,000 for Nifty 50 Index Fund processed successfully. Folio XX8812.",
        "IRCTC Ticket Confirmed: PNR 4829104412, Train 12951, 18-Dec-26. Happy Journey!",
        "Your Airtel broadband bill of Rs 942 has been paid via auto-pay. Thank you.",
        "LIC premium receipt: Rs 6,200 received for Policy XX7712. Next due date 15-Jun-27.",
        "Received Rs 500 from Priya Sharma via PhonePe UPI. Available balance updated.",
        "Monthly statement for ICICI Credit Card XX1004 is ready. Total due: Rs 6,450 by 28-Dec-26.",
        "Your Aadhaar authentication was performed at e-Hospital on 10-Dec-26.",
        "Gas cylinder booking confirmed. Cash memo Rs 853. Pay delivery person only after checking bill.",
        "Flipkart order #OD482910 delivered. Rate your experience inside the Flipkart app.",
        "Reminder: School tuition fee of Rs 8,500 due next Monday. Pay at school portal or office.",
    ]

    # Expand with mild variations for robust generalization
    texts: list[str] = []
    labels: list[int] = []
    for s in scam_samples:
        texts.append(s)
        labels.append(1)
        texts.append(s.lower())
        labels.append(1)
    for s in safe_samples:
        texts.append(s)
        labels.append(0)
        texts.append(s.lower())
        labels.append(0)
    return texts, labels


def validate_and_parse_csv(raw_bytes: bytes) -> tuple[pd.DataFrame, int, list[str]]:
    """Parse bank/UPI CSV statement and quarantine corrupt or impossible rows."""
    text = raw_bytes.decode("utf-8", errors="replace")
    df_raw = pd.read_csv(io.StringIO(text))
    df_raw.columns = [str(c).strip().lower() for c in df_raw.columns]

    quarantined = 0
    quarantine_reasons: list[str] = []
    valid_rows: list[dict[str, Any]] = []

    for idx, row in df_raw.iterrows():
        row_num = int(idx) + 2  # 1-indexed + header
        desc = str(row.get("description") or row.get("narration") or row.get("merchant") or "").strip()
        if not desc or desc.lower() == "nan":
            quarantined += 1
            quarantine_reasons.append(f"Row {row_num}: Missing transaction description.")
            continue

        date_str = str(row.get("date") or row.get("txn_date") or "2026-12-01").strip()
        parsed_date = pd.to_datetime(date_str, errors="coerce")
        if pd.isna(parsed_date):
            quarantined += 1
            quarantine_reasons.append(f"Row {row_num}: Invalid date '{date_str}'.")
            continue

        debit = 0.0
        credit = 0.0
        try:
            if "debit" in df_raw.columns or "credit" in df_raw.columns:
                raw_d = row.get("debit", 0.0)
                raw_c = row.get("credit", 0.0)
                debit = float(0.0 if pd.isna(raw_d) or str(raw_d).strip() == "" else raw_d)
                credit = float(0.0 if pd.isna(raw_c) or str(raw_c).strip() == "" else raw_c)
            elif "amount" in df_raw.columns:
                amt = float(row.get("amount"))
                txn_type = str(row.get("type", "debit")).strip().lower()
                if txn_type in ("credit", "cr", "in", "income"):
                    credit = abs(amt)
                else:
                    debit = abs(amt)
            else:
                quarantined += 1
                quarantine_reasons.append(f"Row {row_num}: No debit/credit/amount column found.")
                continue
        except (ValueError, TypeError):
            quarantined += 1
            quarantine_reasons.append(f"Row {row_num}: Non-numeric amount.")
            continue

        if debit < 0 or credit < 0 or (debit == 0 and credit == 0):
            quarantined += 1
            quarantine_reasons.append(f"Row {row_num}: Negative or zero transaction amount.")
            continue

        if debit > 5_000_000 or credit > 10_000_000:
            quarantined += 1
            quarantine_reasons.append(f"Row {row_num}: Extreme outlier amount (>₹50L) quarantined for review.")
            continue

        valid_rows.append(
            {
                "date": parsed_date.strftime("%Y-%m-%d"),
                "description": desc,
                "debit": debit,
                "credit": credit,
            }
        )

    if quarantined > 0:
        increment_quarantined(quarantined)

    return pd.DataFrame(valid_rows), quarantined, quarantine_reasons[:8]
