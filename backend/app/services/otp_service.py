"""Multi-channel OTP generation, hashing, delivery (SMTP / Ethereal / ntfy.sh / Instant), and session auth."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any

import httpx

from app.mlops.audit_db import (
    create_auth_session,
    get_latest_active_otp,
    get_user_by_contact,
    increment_otp_attempts,
    mark_otp_verified,
    store_otp_code,
    upsert_user,
)


def normalize_contact(raw: str) -> str:
    cleaned = raw.strip()
    if "@" in cleaned:
        return cleaned.lower()
    digits = re.sub(r"[^\d+]", "", cleaned)
    if len(digits) == 10 and digits.isdigit():
        return f"+91{digits}"
    return digits or cleaned.lower()


def _hash_otp(salt: str, otp: str) -> str:
    return hashlib.sha256(f"{salt}:{otp}".encode("utf-8")).hexdigest()


def _send_via_configured_smtp(to_email: str, otp: str) -> bool:
    host = os.environ.get("SMTP_HOST", "").strip()
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASS", "").strip()
    port = int(os.environ.get("SMTP_PORT", "587"))
    if not (host and user and password):
        return False

    msg = EmailMessage()
    msg["Subject"] = f"FinShield AI Login OTP: {otp}"
    msg["From"] = os.environ.get("SMTP_FROM", user)
    msg["To"] = to_email
    msg.set_content(
        f"Hello,\n\nYour 6-digit FinShield AI verification code is: {otp}\n\n"
        f"This OTP expires in 5 minutes. Never share it with anyone.\n"
    )

    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=10) as server:
            server.login(user, password)
            server.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=10) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
    return True


def _send_via_ethereal(to_email: str, otp: str) -> str | None:
    """Create a real disposable SMTP test account at Ethereal and return its web inbox URL."""
    try:
        with httpx.Client(timeout=8.0) as client:
            acc_res = client.post(
                "https://api.nodemailer.com/user",
                json={"requestor": "FinShieldAI", "version": "1.0.0"},
            )
            if acc_res.status_code != 200:
                return None
            acc = acc_res.json()

        msg = EmailMessage()
        msg["Subject"] = f"FinShield AI Login OTP: {otp}"
        msg["From"] = acc["user"]
        msg["To"] = to_email
        msg.set_content(
            f"Your FinShield AI 6-digit OTP is: {otp}\nValid for 5 minutes."
        )

        with smtplib.SMTP(acc["smtp"]["host"], int(acc["smtp"]["port"]), timeout=10) as server:
            if not acc["smtp"].get("secure", False):
                server.starttls()
            server.login(acc["user"], acc["pass"])
            server.send_message(msg)

        # Ethereal web inbox login URL
        return f"https://ethereal.email/messages (user: {acc['user']})"
    except Exception:
        return None


def _send_via_ntfy(topic: str, otp: str, contact: str) -> str | None:
    clean_topic = re.sub(r"[^a-zA-Z0-9_-]", "", topic.strip()) or f"finshield-{secrets.token_hex(3)}"
    url = f"https://ntfy.sh/{clean_topic}"
    try:
        with httpx.Client(timeout=8.0) as client:
            res = client.post(
                url,
                content=f"Your FinShield AI OTP for {contact} is: {otp} (valid 5 mins)",
                headers={
                    "Title": "FinShield AI Login OTP",
                    "Priority": "high",
                    "Tags": "lock,shield",
                },
            )
            if 200 <= res.status_code < 300:
                return url
    except Exception:
        return None
    return None


def request_login_otp(
    raw_contact: str,
    channel: str = "auto",
    ntfy_topic: str = "",
    mode: str = "auto",
) -> dict[str, Any]:
    contact = normalize_contact(raw_contact)
    if len(contact) < 5:
        raise ValueError("Please enter a valid 10-digit mobile number or email address.")

    existing = get_user_by_contact(contact)
    if mode == "login" and not existing:
        raise ValueError(f"No account found for {contact}. Please switch to Create Account first.")
    if mode == "signup" and existing:
        raise ValueError(f"An account already exists for {contact}. Please switch to Login.")

    otp = f"{secrets.randbelow(900000) + 100000}"
    salt = secrets.token_hex(8)
    otp_hash = _hash_otp(salt, otp)
    expires_at = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()

    chosen_channel = channel
    if chosen_channel == "auto":
        chosen_channel = "email" if "@" in contact else "ntfy"

    delivery_channel = "instant_inbox"
    message = "OTP generated and delivered to the Instant OTP Box below."
    ntfy_url: str | None = None
    email_preview: str | None = None
    instant_otp: str | None = otp

    if chosen_channel == "email" and "@" in contact:
        if _send_via_configured_smtp(contact, otp):
            delivery_channel = "email_smtp"
            message = f"Real OTP email sent to {contact} via SMTP."
            instant_otp = None
        else:
            ethereal_info = _send_via_ethereal(contact, otp)
            if ethereal_info:
                delivery_channel = "ethereal_email"
                email_preview = ethereal_info
                message = f"Real SMTP test email dispatched for {contact}. View inbox or use OTP below."
            else:
                delivery_channel = "instant_inbox"
                message = "SMTP offline — OTP delivered instantly in the secure demo inbox below."
    elif chosen_channel == "ntfy":
        topic = ntfy_topic.strip() or f"finshield-{hashlib.sha1(contact.encode()).hexdigest()[:8]}"
        sent_url = _send_via_ntfy(topic, otp, contact)
        if sent_url:
            delivery_channel = "ntfy_push"
            ntfy_url = sent_url
            message = f"Push notification sent to ntfy topic! Open {sent_url} on your phone to see the OTP."
        else:
            delivery_channel = "instant_inbox"
            message = "Push network unreachable — OTP delivered instantly in the secure inbox below."

    store_otp_code(contact, otp_hash, salt, delivery_channel, expires_at)

    return {
        "contact": contact,
        "delivery_channel": delivery_channel,
        "message": message,
        "ntfy_url": ntfy_url,
        "email_preview": email_preview,
        "instant_otp": instant_otp,
        "expires_in_seconds": 300,
    }


def verify_login_otp(
    raw_contact: str,
    otp: str,
    name: str = "Friend",
    mode: str = "auto",
) -> dict[str, Any]:
    contact = normalize_contact(raw_contact)
    clean_otp = otp.strip()
    record = get_latest_active_otp(contact)
    if not record:
        raise ValueError("No active OTP found for this number/email. Please request a new OTP.")

    if datetime.fromisoformat(record["expires_at"]) < datetime.now(timezone.utc):
        raise ValueError("OTP has expired (5 min limit). Please request a fresh OTP.")

    if int(record["attempts"]) >= 5:
        raise ValueError("Too many wrong OTP attempts. Please request a new OTP.")

    expected = record["otp_hash"]
    actual = _hash_otp(record["salt"], clean_otp)
    if not hmac.compare_digest(expected, actual):
        increment_otp_attempts(int(record["id"]))
        remaining = max(0, 4 - int(record["attempts"]))
        raise ValueError(f"Incorrect OTP. {remaining} attempts remaining.")

    if mode == "login" and not get_user_by_contact(contact):
        raise ValueError(f"No account found for {contact}. Please create an account first.")

    mark_otp_verified(int(record["id"]))
    user = upsert_user(contact, name=name)
    token = secrets.token_urlsafe(32)
    sess_expiry = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    create_auth_session(token, int(user["id"]), contact, sess_expiry)

    return {
        "token": token,
        "user": {
            "id": int(user["id"]),
            "contact": user["contact"],
            "name": user["name"],
        },
    }
