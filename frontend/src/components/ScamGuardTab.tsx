"use client";

import { useEffect, useState } from "react";
import { ShieldAlert, CheckCircle, Link2 } from "lucide-react";
import { checkScam, deleteSavedReport, fetchBackendHistory } from "@/lib/api";
import type {
  LanguageCode,
  SamplesPayload,
  SavedReport,
  ScamCheckRequest,
  ScamCheckResponse,
} from "@/lib/types";
import { EngineTag, ReasonList, RiskPill } from "./RiskBadge";
import { SavedHistoryCard } from "./SavedHistoryCard";

export function ScamGuardTab({
  samples,
  language,
  onEvaluated,
}: {
  samples: SamplesPayload | null;
  language: LanguageCode;
  onEvaluated: () => void;
}) {
  const [req, setReq] = useState<ScamCheckRequest>({
    message_text:
      "URGENT: Your SBI KYC is expired! Update immediately at http://sbi-kyc-verify.xyz or your account will be blocked in 2 hours.",
    channel: "sms",
    requested_amount_inr: 0,
    unknown_sender: true,
  });
  const [result, setResult] = useState<ScamCheckResponse | null>(null);
  const [savedReports, setSavedReports] = useState<SavedReport[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = async () => {
    try {
      const h = await fetchBackendHistory("scam_guard", 8);
      setSavedReports(h.reports);
      return h.reports;
    } catch {
      return [];
    }
  };

  useEffect(() => {
    void (async () => {
      const reps = await loadHistory();
      if (reps.length > 0 && !result) {
        setReq(reps[0].request_data as unknown as ScamCheckRequest);
        setResult(reps[0].response_data as unknown as ScamCheckResponse);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const runScamCheck = async (payload: ScamCheckRequest) => {
    setLoading(true);
    setError(null);
    try {
      const res = await checkScam({ ...payload, language });
      setResult(res);
      await loadHistory();
      onEvaluated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not check message right now.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <div className="min-w-0 space-y-4 lg:col-span-5">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-slate-900">Scam &amp; UPI Message Checker</h2>
              <p className="text-xs text-slate-500">
                Paste any suspicious SMS, WhatsApp forward, or payment collect request
              </p>
            </div>
            <ShieldAlert className="h-5 w-5 text-rose-600" />
          </div>

          {samples && (
            <div className="mt-4">
              <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                Test common real-world messages
              </p>
              <div className="flex flex-wrap gap-1.5">
                {samples.scam_messages.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => {
                      const next: ScamCheckRequest = {
                        message_text: m.message_text,
                        channel: m.channel,
                        requested_amount_inr: m.requested_amount_inr,
                        unknown_sender: m.unknown_sender,
                      };
                      setReq(next);
                      void runScamCheck(next);
                    }}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50"
                  >
                    {m.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="mt-4 space-y-3">
            <label className="block">
              <span className="text-xs font-medium text-slate-700">Message / Payment Request Text</span>
              <textarea
                rows={5}
                value={req.message_text}
                onChange={(e) => setReq((p) => ({ ...p, message_text: e.target.value }))}
                placeholder="Paste SMS, WhatsApp message, or link here..."
                className="mt-1 w-full rounded-xl border border-slate-200 p-3 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </label>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 sm:items-end">
              <label className="block">
                <span className="text-xs font-medium text-slate-700">Channel</span>
                <select
                  value={req.channel}
                  onChange={(e) =>
                    setReq((p) => ({ ...p, channel: e.target.value as ScamCheckRequest["channel"] }))
                  }
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                >
                  <option value="sms">SMS</option>
                  <option value="whatsapp">WhatsApp</option>
                  <option value="upi_request">UPI Collect / QR</option>
                  <option value="email">Email</option>
                  <option value="other">Other</option>
                </select>
              </label>

              <label className="block">
                <span className="text-xs font-medium text-slate-700">Amount Asked (₹)</span>
                <input
                  type="number"
                  min={0}
                  value={req.requested_amount_inr}
                  onChange={(e) =>
                    setReq((p) => ({ ...p, requested_amount_inr: Number(e.target.value) || 0 }))
                  }
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                />
              </label>
            </div>

            <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={req.unknown_sender}
                onChange={(e) => setReq((p) => ({ ...p, unknown_sender: e.target.checked }))}
                className="h-4 w-4 rounded border-slate-300 text-indigo-600"
              />
              Sender is unknown or unverified number
            </label>
          </div>

          <button
            type="button"
            disabled={loading || req.message_text.trim().length < 3}
            onClick={() => void runScamCheck(req)}
            className="mt-5 w-full rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:opacity-50"
          >
            {loading ? "Scanning..." : "Scan for Scam Red Flags"}
          </button>
          {error && (
            <p className="mt-3 rounded-lg bg-rose-50 p-2.5 text-xs text-rose-700">{error}</p>
          )}
        </div>
      </div>

      <div className="min-w-0 space-y-4 lg:col-span-7">
        {result ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <RiskPill level={result.risk_level} />
              <EngineTag
                engine={result.engine_used}
                version={result.model_version}
                latencyMs={result.latency_ms}
              />
            </div>

            <div className="mt-4 flex items-baseline justify-between gap-4">
              <h3 className="text-xl font-bold text-slate-900">{result.verdict}</h3>
              <span className="shrink-0 text-sm font-bold text-slate-700">
                Scam Risk: {result.scam_probability_pct}%
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-600">{result.plain_summary}</p>

            {result.detected_urls.length > 0 && (
              <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
                <Link2 className="h-4 w-4" />
                <span className="font-semibold">Links found:</span>
                {result.detected_urls.map((u, i) => (
                  <code key={i} className="break-all rounded bg-white px-1.5 py-0.5 font-mono text-[11px]">
                    {u}
                  </code>
                ))}
              </div>
            )}

            <div className="mt-5">
              <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                Detected Signals
              </h4>
              <ReasonList items={result.red_flags} />
            </div>

            <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">
              <h4 className="text-xs font-bold uppercase tracking-wide text-slate-700">
                What You Should Do
              </h4>
              <ul className="mt-2 space-y-1.5">
                {result.what_to_do.map((step, i) => (
                  <li key={i} className="flex items-start gap-2 text-xs text-slate-700">
                    <CheckCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                    <span>{step}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        ) : (
          <div className="flex h-full min-h-[280px] flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white/70 p-8 text-center">
            <ShieldAlert className="h-10 w-10 text-slate-300" />
            <p className="mt-3 text-sm font-semibold text-slate-700">
              Click any sample message or paste your own SMS
            </p>
            <p className="mt-1 max-w-sm text-xs text-slate-500">
              FinShield checks both AI language patterns and strict UPI/link safety rules to protect you in milliseconds.
            </p>
          </div>
        )}

        <SavedHistoryCard
          title="Saved Scam Checks"
          reports={savedReports}
          onSelect={(rep) => {
            setReq(rep.request_data as unknown as ScamCheckRequest);
            setResult(rep.response_data as unknown as ScamCheckResponse);
          }}
          onDelete={(id) =>
            void (async () => {
              await deleteSavedReport(id);
              await loadHistory();
            })()
          }
        />
      </div>
    </div>
  );
}
