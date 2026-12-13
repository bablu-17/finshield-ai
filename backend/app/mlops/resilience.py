"""Circuit breaker and deterministic financial safety fallback rules."""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass

from app.config import (
    CAUTION_BUFFER_DAYS,
    CAUTION_EMI_RATIO,
    CIRCUIT_BREAKER_COOLDOWN_SECONDS,
    CIRCUIT_BREAKER_FAILURE_THRESHOLD,
    SAFE_BUFFER_DAYS,
    SAFE_EMI_RATIO,
)
from app.schemas import ChaosState, ReasonItem


@dataclass
class CircuitBreaker:
    state: str = "CLOSED"
    consecutive_failures: int = 0
    opened_at: float = 0.0
    chaos: ChaosState = None  # type: ignore

    def __post_init__(self) -> None:
        if self.chaos is None:
            self.chaos = ChaosState()

    def allow_ml(self) -> bool:
        if self.chaos.force_model_failure:
            self.record_failure()
            return False

        if self.state == "OPEN":
            if (time.time() - self.opened_at) >= CIRCUIT_BREAKER_COOLDOWN_SECONDS:
                # Half-open recovery probe
                self.state = "CLOSED"
                self.consecutive_failures = 0
                return True
            return False
        return True

    def record_success(self) -> None:
        self.consecutive_failures = 0
        self.state = "CLOSED"

    def record_failure(self) -> None:
        self.consecutive_failures += 1
        if self.consecutive_failures >= CIRCUIT_BREAKER_FAILURE_THRESHOLD:
            self.state = "OPEN"
            self.opened_at = time.time()

    def reset(self) -> None:
        self.state = "CLOSED"
        self.consecutive_failures = 0
        self.opened_at = 0.0


def prediction_entropy(prob: float) -> float:
    """Binary Shannon entropy normalized to [0, 1] for uncertainty checks."""
    p = min(max(prob, 1e-6), 1.0 - 1e-6)
    entropy = -(p * math.log2(p) + (1.0 - p) * math.log2(1.0 - p))
    return float(entropy)


def fallback_money_health_score(
    emi_ratio: float,
    spend_ratio: float,
    buffer_days: float,
    savings_rate: float,
) -> float:
    """Deterministic personal-finance safety score (0-100 risk) when ML is unavailable."""
    score = 15.0
    if emi_ratio > CAUTION_EMI_RATIO:
        score += 32.0
    elif emi_ratio > SAFE_EMI_RATIO:
        score += 18.0

    if spend_ratio > 1.0:
        score += 30.0
    elif spend_ratio > 0.88:
        score += 15.0

    if buffer_days < CAUTION_BUFFER_DAYS:
        score += 28.0
    elif buffer_days < SAFE_BUFFER_DAYS:
        score += 14.0

    if savings_rate < 0:
        score += 15.0

    return float(min(max(score, 4.0), 96.0))


SCAM_URL_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "rb.gy", "cutt.ly", ".xyz", ".top", ".click", "-apk")
SCAM_HIGH_RISK_PHRASES = (
    ("kyc", "Fake KYC suspension urgency"),
    ("account will be blocked", "Account-block scare tactic"),
    ("account frozen", "Fake account freeze threat"),
    ("disconnected tonight", "Fake utility disconnection threat"),
    ("share otp", "Asks for confidential OTP"),
    ("enter your upi pin", "Asks for UPI PIN (never needed to receive money!)"),
    ("enter upi pin", "Asks for UPI PIN to receive money"),
    ("receive", "Claims you must approve/scan to receive money"),
    ("qr code", "QR scan trap"),
    ("anydesk", "Asks to install remote screen-sharing app"),
    ("teamviewer", "Asks to install remote access app"),
    ("lucky draw", "Lottery / prize trap"),
    ("processing fee", "Upfront fee before prize/loan"),
    ("customs", "Fake parcel/customs arrest threat"),
    ("guaranteed", "Unrealistic guaranteed return promise"),
    ("200%", "Unrealistic profit guarantee"),
    ("collect request", "Suspicious UPI collect request"),
)


def extract_urls(text: str) -> list[str]:
    return re.findall(r"(?:https?://|bit\.ly/|tinyurl\.com/)[^\s,;]+", text, flags=re.IGNORECASE)


def deterministic_scam_signals(
    message_text: str,
    requested_amount_inr: float,
    unknown_sender: bool,
) -> tuple[float, list[ReasonItem], list[str]]:
    """Rule-based Indian UPI/SMS scam signal detector used both as explainability and fallback."""
    lower = message_text.lower()
    urls = extract_urls(message_text)
    red_flags: list[ReasonItem] = []
    rule_score = 8.0

    matched_titles: set[str] = set()
    for keyword, label in SCAM_HIGH_RISK_PHRASES:
        if keyword in lower and label not in matched_titles:
            matched_titles.add(label)
            rule_score += 22.0
            red_flags.append(
                ReasonItem(
                    title=label,
                    detail=f"Detected high-risk scam phrase ('{keyword}') commonly used in UPI/SMS fraud.",
                    impact="danger",
                )
            )

    if urls:
        suspicious_url = any(tok in u.lower() for u in urls for tok in SCAM_URL_SHORTENERS)
        if suspicious_url:
            rule_score += 28.0
            red_flags.append(
                ReasonItem(
                    title="Unverified / shortened link",
                    detail=f"Link ({urls[0]}) uses a shortener or suspicious domain instead of an official bank domain.",
                    impact="danger",
                )
            )
        else:
            rule_score += 10.0
            red_flags.append(
                ReasonItem(
                    title="External link in message",
                    detail="Always open your official bank/UPI app directly instead of clicking links in SMS/WhatsApp.",
                    impact="warning",
                )
            )

    if unknown_sender and requested_amount_inr > 0:
        rule_score += 18.0
        red_flags.append(
            ReasonItem(
                title="Unknown sender asking for money",
                detail=f"Payment request of ₹{requested_amount_inr:,.0f} from an unverified sender.",
                impact="warning",
            )
        )

    if "never share otp" in lower and not any(k in lower for k in ("bit.ly", ".xyz", ".top", "blocked")):
        rule_score = max(5.0, rule_score - 15.0)
        red_flags.append(
            ReasonItem(
                title="Official security reminder present",
                detail="Message includes standard bank warning not to share your OTP.",
                impact="positive",
            )
        )

    return float(min(max(rule_score, 3.0), 98.0)), red_flags, urls
