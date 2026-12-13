"use client";

import { useEffect, useState } from "react";
import { Sparkles, Wallet, AlertCircle, ArrowRight } from "lucide-react";
import {
  checkMoneyHealth,
  deleteSavedReport,
  fetchBackendHistory,
  fetchDailySnapshot,
  formatInr,
} from "@/lib/api";
import type {
  LanguageCode,
  MoneyHealthRequest,
  MoneyHealthResponse,
  SamplesPayload,
  SavedReport,
} from "@/lib/types";
import { EngineTag, ReasonList, RiskPill } from "./RiskBadge";
import { SavedHistoryCard } from "./SavedHistoryCard";

const DEFAULT_FORM: MoneyHealthRequest = {
  monthly_income_inr: 45000,
  fixed_bills_inr: 19500,
  existing_emis_inr: 9500,
  discretionary_spend_inr: 7500,
  current_savings_inr: 32000,
  upcoming_shock_inr: 0,
  income_type: "salaried",
  days_to_payday: 14,
};

export function MoneyHealthTab({
  samples,
  language,
  profileSyncKey,
  onEvaluated,
}: {
  samples: SamplesPayload | null;
  language: LanguageCode;
  profileSyncKey: number;
  onEvaluated: () => void;
}) {
  const [form, setForm] = useState<MoneyHealthRequest>(DEFAULT_FORM);
  const [result, setResult] = useState<MoneyHealthResponse | null>(null);
  const [savedReports, setSavedReports] = useState<SavedReport[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = async () => {
    try {
      const h = await fetchBackendHistory("money_health", 8);
      setSavedReports(h.reports);
      return h.reports;
    } catch {
      return [];
    }
  };

  const loadFromSavedProfile = async () => {
    setLoading(true);
    setError(null);
    try {
      const snap = await fetchDailySnapshot(language);
      const nextForm: MoneyHealthRequest = {
        monthly_income_inr: snap.profile.monthly_income_inr + snap.total_logged_income_inr,
        fixed_bills_inr: snap.profile.fixed_bills_inr,
        existing_emis_inr: snap.profile.existing_emis_inr,
        discretionary_spend_inr: snap.total_logged_expenses_inr,
        current_savings_inr: Math.max(
          0,
          snap.profile.current_savings_inr + snap.total_logged_income_inr - snap.total_logged_expenses_inr
        ),
        upcoming_shock_inr: 0,
        income_type: snap.profile.income_type,
        days_to_payday: snap.profile.days_to_payday,
      };
      setForm(nextForm);
      setResult(snap.money_health);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load saved profile.");
    } finally {
      setLoading(false);
    }
  };

  const runCheck = async (payload: MoneyHealthRequest) => {
    setLoading(true);
    setError(null);
    try {
      const res = await checkMoneyHealth({ ...payload, language });
      setResult(res);
      await loadHistory();
      onEvaluated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not check money health.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void (async () => {
      const reps = await loadHistory();
      if (reps.length > 0 && !result) {
        setForm(reps[0].request_data as unknown as MoneyHealthRequest);
        setResult(reps[0].response_data as unknown as MoneyHealthResponse);
      } else {
        await loadFromSavedProfile();
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [language, profileSyncKey]);

  const updateNum = (key: keyof MoneyHealthRequest, val: string) => {
    const parsed = Number(val);
    setForm((prev) => ({ ...prev, [key]: Number.isFinite(parsed) ? parsed : 0 }));
  };

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Left: Everyday Inputs */}
      <div className="min-w-0 space-y-4 lg:col-span-5">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-slate-900">Your Monthly Snapshot</h2>
              <p className="text-xs text-slate-500">Enter rough numbers in ₹ — takes 20 seconds</p>
            </div>
            <Wallet className="h-5 w-5 text-indigo-600" />
          </div>

          {samples && (
            <div className="mt-4">
              <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                Try a real-life example
              </p>
              <div className="flex flex-wrap gap-1.5">
                <button
                  type="button"
                  onClick={() => void loadFromSavedProfile()}
                  className="rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100"
                >
                  Use My Saved Profile
                </button>
                {samples.personas.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => {
                      setForm(p.data);
                      void runCheck(p.data);
                    }}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block">
              <span className="text-xs font-medium text-slate-700">Monthly Income (₹)</span>
              <input
                type="number"
                value={form.monthly_income_inr}
                onChange={(e) => updateNum("monthly_income_inr", e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">Work Type</span>
              <select
                value={form.income_type}
                onChange={(e) =>
                  setForm((prev) => ({
                    ...prev,
                    income_type: e.target.value as MoneyHealthRequest["income_type"],
                  }))
                }
                className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              >
                <option value="salaried">Salaried Job</option>
                <option value="freelancer">Freelancer / Gig</option>
                <option value="small_business">Shop / Small Business</option>
                <option value="student">Student Allowance</option>
              </select>
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">Rent, Bills &amp; Groceries (₹)</span>
              <input
                type="number"
                value={form.fixed_bills_inr}
                onChange={(e) => updateNum("fixed_bills_inr", e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">Current EMIs / Loans (₹)</span>
              <input
                type="number"
                value={form.existing_emis_inr}
                onChange={(e) => updateNum("existing_emis_inr", e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">Shopping &amp; Dining Out (₹)</span>
              <input
                type="number"
                value={form.discretionary_spend_inr}
                onChange={(e) => updateNum("discretionary_spend_inr", e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">Bank / Cash Savings (₹)</span>
              <input
                type="number"
                value={form.current_savings_inr}
                onChange={(e) => updateNum("current_savings_inr", e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">Upcoming Big Expense (₹)</span>
              <input
                type="number"
                value={form.upcoming_shock_inr}
                onChange={(e) => updateNum("upcoming_shock_inr", e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">Days Until Next Payday</span>
              <input
                type="number"
                min={0}
                max={31}
                value={form.days_to_payday}
                onChange={(e) => updateNum("days_to_payday", e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </label>
          </div>

          <button
            type="button"
            disabled={loading}
            onClick={() => void runCheck(form)}
            className="finshield-primary-btn mt-5 flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {loading ? "Checking..." : "Check My Money Safety"}
          </button>

          {error && (
            <p className="mt-3 rounded-lg bg-rose-50 p-2.5 text-xs text-rose-700">{error}</p>
          )}
        </div>
      </div>

      {/* Right: Plain-English Assessment */}
      <div className="min-w-0 space-y-4 lg:col-span-7">
        {result && (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <RiskPill level={result.risk_level} />
              <EngineTag
                engine={result.engine_used}
                version={result.model_version}
                latencyMs={result.latency_ms}
              />
            </div>

            <h3 className="mt-4 text-xl font-bold text-slate-900">{result.headline}</h3>
            <p className="mt-1 text-sm text-slate-600">{result.plain_summary}</p>

            {result.data_quality_warnings.length > 0 && (
              <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <div className="flex items-center gap-1.5 font-semibold">
                  <AlertCircle className="h-4 w-4" />
                  Input Safety Gate Caught &amp; Cleaned Issues:
                </div>
                <ul className="mt-1 list-disc pl-5">
                  {result.data_quality_warnings.map((w, i) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-[11px] font-medium text-slate-500">Cash Buffer</p>
                <p className="mt-1 text-lg font-bold text-slate-900">{result.cash_buffer_days} days</p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-[11px] font-medium text-slate-500">Monthly Surplus</p>
                <p
                  className={`mt-1 text-lg font-bold ${
                    result.monthly_surplus_inr >= 0 ? "text-emerald-700" : "text-rose-700"
                  }`}
                >
                  {formatInr(result.monthly_surplus_inr)}
                </p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-[11px] font-medium text-slate-500">EMI Burden</p>
                <p className="mt-1 text-lg font-bold text-slate-900">{result.emi_to_income_pct}%</p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-[11px] font-medium text-slate-500">Stress Score</p>
                <p className="mt-1 text-lg font-bold text-slate-900">{result.risk_score}/100</p>
              </div>
            </div>

            <div className="mt-6">
              <h4 className="mb-2.5 text-xs font-bold uppercase tracking-wide text-slate-500">
                Why We Gave This Rating
              </h4>
              <ReasonList items={result.reasons} />
            </div>

            <div className="mt-5 rounded-xl border border-indigo-100 bg-indigo-50/70 p-4">
              <h4 className="text-xs font-bold uppercase tracking-wide text-indigo-800">
                Simple Next Steps
              </h4>
              <ul className="mt-2 space-y-1.5">
                {result.action_tips.map((tip, idx) => (
                  <li key={idx} className="flex items-start gap-2 text-xs text-slate-700">
                    <ArrowRight className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-600" />
                    <span>{tip}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}

        <SavedHistoryCard
          title="Saved Simulations"
          reports={savedReports}
          onSelect={(rep) => {
            setForm(rep.request_data as unknown as MoneyHealthRequest);
            setResult(rep.response_data as unknown as MoneyHealthResponse);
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
