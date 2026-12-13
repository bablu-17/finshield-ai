"use client";

import { useState } from "react";
import {
  ArrowRight,
  BellRing,
  CheckCircle2,
  ChevronDown,
  KeyRound,
  Lock,
  Mail,
  Mic,
  Shield,
  ShieldCheck,
} from "lucide-react";
import { requestOtp, setStoredToken, verifyOtp } from "@/lib/api";
import type { AuthUser, OtpRequestResponse } from "@/lib/types";

export function LoginView({
  onAuthenticated,
}: {
  onAuthenticated: (user: AuthUser) => void;
}) {
  const [authMode, setAuthMode] = useState<"signup" | "login">("signup");
  const [name, setName] = useState("");
  const [contact, setContact] = useState("");
  const [channel, setChannel] = useState<"auto" | "sms" | "ntfy" | "email" | "instant">("auto");
  const [showDeliveryOptions, setShowDeliveryOptions] = useState(false);
  const [ntfyTopic, setNtfyTopic] = useState("finshield-otp-demo");
  const [otpInfo, setOtpInfo] = useState<OtpRequestResponse | null>(null);
  const [otpCode, setOtpCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const switchMode = (nextMode: "signup" | "login") => {
    setAuthMode(nextMode);
    setOtpInfo(null);
    setOtpCode("");
    setError(null);
  };

  const handleRequestOtp = async () => {
    if (authMode === "signup" && name.trim().length < 2) {
      setError("Please enter your full name to create an account.");
      return;
    }
    if (!contact.trim()) {
      setError("Please enter your mobile number or email address.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await requestOtp(contact.trim(), channel, ntfyTopic, authMode);
      setOtpInfo(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not send OTP.");
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async () => {
    if (!otpCode.trim()) {
      setError("Please enter the 6-digit OTP.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await verifyOtp(
        contact.trim(),
        otpCode.trim(),
        name.trim() || "Friend",
        authMode
      );
      setStoredToken(res.token);
      onAuthenticated(res.user);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Invalid OTP.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="finshield-bg relative flex min-h-screen flex-col items-center justify-center overflow-x-hidden px-4 py-10">
      {/* Subtle decorative ambient orbs */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -top-24 left-1/4 h-72 w-72 rounded-full bg-indigo-400/20 blur-3xl" />
        <div className="absolute -bottom-24 right-1/4 h-80 w-80 rounded-full bg-teal-400/20 blur-3xl" />
      </div>

      <div className="relative z-10 w-full max-w-[440px]">
        {/* Brand Header */}
        <div className="mb-6 text-center">
          <div className="finshield-logo-badge mx-auto flex h-14 w-14 items-center justify-center rounded-2xl text-white">
            <Shield className="h-7 w-7" />
          </div>
          <h1 className="mt-3.5 text-2xl font-extrabold tracking-tight text-slate-900">
            FinShield AI
          </h1>
          <p className="mt-1 text-xs font-medium text-slate-500">
            Safe Money, Scam Guard &amp; Smart EMIs — OTP Access
          </p>
        </div>

        {/* Main Glass Card */}
        <div className="finshield-hero-card rounded-3xl p-6 sm:p-8">
          {/* Segmented Switch */}
          <div className="grid grid-cols-2 gap-1 rounded-2xl bg-slate-100/90 p-1">
            <button
              type="button"
              onClick={() => switchMode("signup")}
              className={`rounded-xl py-2.5 text-xs font-bold transition ${
                authMode === "signup"
                  ? "bg-white text-indigo-700 shadow-sm"
                  : "text-slate-500 hover:text-slate-900"
              }`}
            >
              Create Account
            </button>
            <button
              type="button"
              onClick={() => switchMode("login")}
              className={`rounded-xl py-2.5 text-xs font-bold transition ${
                authMode === "login"
                  ? "bg-white text-indigo-700 shadow-sm"
                  : "text-slate-500 hover:text-slate-900"
              }`}
            >
              Login (OTP)
            </button>
          </div>

          {!otpInfo ? (
            <div className="mt-6 space-y-4">
              {authMode === "signup" && (
                <label className="block">
                  <span className="text-xs font-semibold text-slate-700">Full Name</span>
                  <input
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Enter your name"
                    className="mt-1.5 w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-900 shadow-2xs transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 focus:outline-none"
                  />
                </label>
              )}

              <label className="block">
                <span className="text-xs font-semibold text-slate-700">
                  Mobile Number or Email
                </span>
                <input
                  type="text"
                  value={contact}
                  onChange={(e) => setContact(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") void handleRequestOtp();
                  }}
                  placeholder="9876543210 or name@gmail.com"
                  className="mt-1.5 w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-900 shadow-2xs transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 focus:outline-none"
                />
              </label>

              {/* Collapsible Delivery Options */}
              <div>
                <button
                  type="button"
                  onClick={() => setShowDeliveryOptions((v) => !v)}
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-500 hover:text-indigo-700"
                >
                  <span>
                    OTP Delivery:{" "}
                    <strong className="text-slate-700">
                      {channel === "auto"
                        ? "Auto (Mobile SMS / Email)"
                        : channel === "sms"
                        ? "Mobile SMS"
                        : channel === "ntfy"
                        ? "Phone Push"
                        : channel === "email"
                        ? "Email"
                        : "Quick OTP"}
                    </strong>
                  </span>
                  <ChevronDown
                    className={`h-3.5 w-3.5 transition-transform ${
                      showDeliveryOptions ? "rotate-180" : ""
                    }`}
                  />
                </button>

                {showDeliveryOptions && (
                  <div className="mt-2 space-y-2.5 rounded-2xl border border-slate-200/80 bg-slate-50/80 p-3">
                    <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
                      <button
                        type="button"
                        onClick={() => setChannel("sms")}
                        className={`flex items-center justify-center gap-1 rounded-xl border px-2 py-2 text-xs font-semibold transition ${
                          channel === "sms" || channel === "auto"
                            ? "border-indigo-500 bg-white text-indigo-700 shadow-xs"
                            : "border-transparent text-slate-600 hover:bg-white/70"
                        }`}
                      >
                        <KeyRound className="h-3.5 w-3.5" /> Mobile SMS
                      </button>
                      <button
                        type="button"
                        onClick={() => setChannel("ntfy")}
                        className={`flex items-center justify-center gap-1 rounded-xl border px-2 py-2 text-xs font-semibold transition ${
                          channel === "ntfy"
                            ? "border-indigo-500 bg-white text-indigo-700 shadow-xs"
                            : "border-transparent text-slate-600 hover:bg-white/70"
                        }`}
                      >
                        <BellRing className="h-3.5 w-3.5" /> Phone Push
                      </button>
                      <button
                        type="button"
                        onClick={() => setChannel("email")}
                        className={`flex items-center justify-center gap-1 rounded-xl border px-2 py-2 text-xs font-semibold transition ${
                          channel === "email"
                            ? "border-indigo-500 bg-white text-indigo-700 shadow-xs"
                            : "border-transparent text-slate-600 hover:bg-white/70"
                        }`}
                      >
                        <Mail className="h-3.5 w-3.5" /> Email
                      </button>
                      <button
                        type="button"
                        onClick={() => setChannel("instant")}
                        className={`flex items-center justify-center gap-1 rounded-xl border px-2 py-2 text-xs font-semibold transition ${
                          channel === "instant"
                            ? "border-indigo-500 bg-white text-indigo-700 shadow-xs"
                            : "border-transparent text-slate-600 hover:bg-white/70"
                        }`}
                      >
                        <KeyRound className="h-3.5 w-3.5" /> Instant Box
                      </button>
                    </div>

                    {channel === "ntfy" && (
                      <label className="block">
                        <span className="text-[11px] font-medium text-slate-600">
                          ntfy.sh Topic (open ntfy.sh/{ntfyTopic || "finshield-otp-demo"})
                        </span>
                        <input
                          type="text"
                          value={ntfyTopic}
                          onChange={(e) => setNtfyTopic(e.target.value)}
                          className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs"
                        />
                      </label>
                    )}
                  </div>
                )}
              </div>

              {error && (
                <div className="rounded-2xl bg-rose-50 p-3 text-xs text-rose-700">
                  <p>{error}</p>
                  {authMode === "login" && error.toLowerCase().includes("create account") && (
                    <button
                      type="button"
                      onClick={() => switchMode("signup")}
                      className="mt-1.5 font-bold text-indigo-700 underline"
                    >
                      Switch to Create Account →
                    </button>
                  )}
                  {authMode === "signup" && error.toLowerCase().includes("already exists") && (
                    <button
                      type="button"
                      onClick={() => switchMode("login")}
                      className="mt-1.5 font-bold text-indigo-700 underline"
                    >
                      Switch to Login (OTP) →
                    </button>
                  )}
                </div>
              )}

              <button
                type="button"
                disabled={loading}
                onClick={() => void handleRequestOtp()}
                className="finshield-primary-btn flex w-full items-center justify-center gap-2 rounded-2xl py-3.5 text-sm font-bold disabled:opacity-50"
              >
                {loading
                  ? "Sending OTP..."
                  : authMode === "signup"
                  ? "Send OTP & Create Account"
                  : "Continue with OTP"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <div className="mt-6 space-y-4">
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/90 p-4 text-xs text-emerald-900">
                <div className="flex items-center gap-1.5 font-bold">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  {otpInfo.message}
                </div>

                {otpInfo.instant_otp && (
                  <div className="mt-3 flex items-center justify-between rounded-xl border border-emerald-200 bg-white px-4 py-2.5 shadow-2xs">
                    <span className="font-semibold text-slate-600">OTP Code:</span>
                    <span className="font-mono text-xl font-extrabold tracking-[0.22em] text-indigo-700">
                      {otpInfo.instant_otp}
                    </span>
                  </div>
                )}

                {otpInfo.ntfy_url && (
                  <p className="mt-2">
                    Phone Push:{" "}
                    <a
                      href={otpInfo.ntfy_url}
                      target="_blank"
                      rel="noreferrer"
                      className="font-semibold underline"
                    >
                      {otpInfo.ntfy_url}
                    </a>
                  </p>
                )}

                {otpInfo.email_preview && (
                  <p className="mt-2 break-all text-[11px]">{otpInfo.email_preview}</p>
                )}
              </div>

              <label className="block">
                <span className="text-xs font-semibold text-slate-700">
                  Enter 6-Digit OTP sent to {otpInfo.contact}
                </span>
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") void handleVerify();
                  }}
                  placeholder="• • • • • •"
                  className="mt-1.5 w-full rounded-2xl border border-slate-200 bg-white px-4 py-3.5 text-center font-mono text-2xl font-bold tracking-[0.42em] text-slate-900 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 focus:outline-none"
                />
              </label>

              {error && <p className="rounded-2xl bg-rose-50 p-3 text-xs text-rose-700">{error}</p>}

              <button
                type="button"
                disabled={loading}
                onClick={() => void handleVerify()}
                className="finshield-primary-btn w-full rounded-2xl py-3.5 text-sm font-bold disabled:opacity-50"
              >
                {loading
                  ? "Verifying..."
                  : authMode === "signup"
                  ? "Verify OTP & Finish Sign Up"
                  : "Verify OTP & Login"}
              </button>

              <div className="flex items-center justify-between pt-1 text-xs">
                <button
                  type="button"
                  onClick={() => void handleRequestOtp()}
                  className="font-semibold text-indigo-700 hover:underline"
                >
                  Resend OTP
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setOtpInfo(null);
                    setOtpCode("");
                    setError(null);
                  }}
                  className="font-medium text-slate-500 hover:text-slate-800"
                >
                  Change Number / Email
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Minimal Trust Strip */}
        <div className="mt-5 flex flex-wrap items-center justify-center gap-4 text-[11px] font-medium text-slate-500">
          <span className="inline-flex items-center gap-1">
            <Lock className="h-3 w-3 text-indigo-600" /> Private Storage
          </span>
          <span className="inline-flex items-center gap-1">
            <Mic className="h-3 w-3 text-teal-600" /> 6 Languages
          </span>
          <span className="inline-flex items-center gap-1">
            <ShieldCheck className="h-3 w-3 text-emerald-600" /> OTP Secured
          </span>
        </div>
      </div>
    </div>
  );
}
