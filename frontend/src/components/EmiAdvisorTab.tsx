"use client";

import { useEffect, useState } from "react";
import { Calculator, SlidersHorizontal, Lightbulb } from "lucide-react";
import {
  checkEmi,
  deleteSavedReport,
  fetchBackendHistory,
  fetchDailySnapshot,
  formatInr,
} from "@/lib/api";
import type {
  EmiCheckRequest,
  EmiCheckResponse,
  LanguageCode,
  SavedReport,
} from "@/lib/types";
import { EngineTag, ReasonList, RiskPill } from "./RiskBadge";
import { SavedHistoryCard } from "./SavedHistoryCard";

const INITIAL_EMI: EmiCheckRequest = {
  monthly_income_inr: 45000,
  fixed_bills_inr: 19000,
  existing_emis_inr: 6000,
  current_savings_inr: 28000,
  item_price_inr: 65000,
  down_payment_inr: 10000,
  tenure_months: 9,
  annual_interest_pct: 15,
  cut_wants_inr: 0,
  delay_months: 0,
  extra_monthly_saving_inr: 5000,
};

export function EmiAdvisorTab({
  language,
  profileSyncKey,
  onEvaluated,
}: {
  language: LanguageCode;
  profileSyncKey: number;
  onEvaluated: () => void;
}) {
  const [form, setForm] = useState<EmiCheckRequest>(INITIAL_EMI);
  const [result, setResult] = useState<EmiCheckResponse | null>(null);
  const [savedReports, setSavedReports] = useState<SavedReport[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = async () => {
    try {
      const h = await fetchBackendHistory("emi_advisor", 8);
      setSavedReports(h.reports);
      return h.reports;
    } catch {
      return [];
    }
  };

  const syncSavedProfileToEmi = async () => {
    try {
      const snap = await fetchDailySnapshot(language);
      const next: EmiCheckRequest = {
        ...form,
        monthly_income_inr: Math.max(1000, snap.profile.monthly_income_inr + snap.total_logged_income_inr),
        fixed_bills_inr: snap.profile.fixed_bills_inr,
        existing_emis_inr: snap.profile.existing_emis_inr,
        current_savings_inr: Math.max(
          0,
          snap.profile.current_savings_inr + snap.total_logged_income_inr - snap.total_logged_expenses_inr
        ),
      };
      setForm(next);
      await evaluate(next);
    } catch {
      await evaluate(form);
    }
  };

  const evaluate = async (payload: EmiCheckRequest) => {
    setLoading(true);
    setError(null);
    try {
      const res = await checkEmi({ ...payload, language });
      setResult(res);
      await loadHistory();
      onEvaluated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not calculate EMI affordability.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void (async () => {
      const reps = await loadHistory();
      if (reps.length > 0 && !result) {
        setForm(reps[0].request_data as unknown as EmiCheckRequest);
        setResult(reps[0].response_data as unknown as EmiCheckResponse);
      } else {
        await syncSavedProfileToEmi();
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [language, profileSyncKey]);

  const setNum = (key: keyof EmiCheckRequest, v: number) => {
    const next = { ...form, [key]: v };
    setForm(next);
    return next;
  };

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <div className="min-w-0 space-y-4 lg:col-span-5">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-slate-900">Can I Afford This Purchase?</h2>
              <p className="text-xs text-slate-500">Test a phone, bike, or loan EMI before committing</p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => void syncSavedProfileToEmi()}
                className="rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
              >
                Use Saved Profile
              </button>
              <Calculator className="h-5 w-5 text-indigo-600" />
            </div>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block">
              <span className="text-xs font-medium text-slate-700">Item / Loan Price (₹)</span>
              <input
                type="number"
                value={form.item_price_inr}
                onChange={(e) => setNum("item_price_inr", Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-700">Down Payment (₹)</span>
              <input
                type="number"
                value={form.down_payment_inr}
                onChange={(e) => setNum("down_payment_inr", Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-700">EMI Tenure (Months)</span>
              <input
                type="number"
                min={1}
                max={240}
                value={form.tenure_months}
                onChange={(e) => setNum("tenure_months", Math.max(1, Number(e.target.value) || 1))}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-700">Interest Rate (% / yr)</span>
              <input
                type="number"
                step="0.5"
                value={form.annual_interest_pct}
                onChange={(e) => setNum("annual_interest_pct", Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-700">Monthly Income (₹)</span>
              <input
                type="number"
                value={form.monthly_income_inr}
                onChange={(e) => setNum("monthly_income_inr", Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-700">Bills &amp; Living (₹)</span>
              <input
                type="number"
                value={form.fixed_bills_inr}
                onChange={(e) => setNum("fixed_bills_inr", Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-700">Existing EMIs (₹)</span>
              <input
                type="number"
                value={form.existing_emis_inr}
                onChange={(e) => setNum("existing_emis_inr", Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-700">Current Savings (₹)</span>
              <input
                type="number"
                value={form.current_savings_inr}
                onChange={(e) => setNum("current_savings_inr", Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </label>
          </div>

          <button
            type="button"
            disabled={loading}
            onClick={() => void evaluate(form)}
            className="finshield-primary-btn mt-4 w-full rounded-xl px-4 py-2.5 text-sm font-semibold"
          >
            {loading ? "Calculating..." : "Test Affordability"}
          </button>
          {error && (
            <p className="mt-3 rounded-lg bg-rose-50 p-2.5 text-xs text-rose-700">{error}</p>
          )}
        </div>

        {/* What-If Sliders */}
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50/50 p-5">
          <div className="flex items-center gap-2 text-indigo-900">
            <SlidersHorizontal className="h-4 w-4" />
            <h3 className="text-sm font-bold">&ldquo;What If&rdquo; Safety Sliders</h3>
          </div>
          <p className="mt-0.5 text-xs text-slate-600">
            Move a slider to see how waiting or cutting wants lowers your risk live
          </p>

          <div className="mt-4 space-y-3">
            <div>
              <div className="flex justify-between text-xs font-medium text-slate-700">
                <span>Wait before buying</span>
                <span className="font-bold text-indigo-700">{form.delay_months} months</span>
              </div>
              <input
                type="range"
                min={0}
                max={6}
                value={form.delay_months}
                onChange={(e) => {
                  const next = setNum("delay_months", Number(e.target.value));
                  void evaluate(next);
                }}
                className="mt-1 w-full accent-indigo-600"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs font-medium text-slate-700">
                <span>Save extra while waiting</span>
                <span className="font-bold text-indigo-700">
                  {formatInr(form.extra_monthly_saving_inr)}/mo
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={20000}
                step={1000}
                value={form.extra_monthly_saving_inr}
                onChange={(e) => {
                  const next = setNum("extra_monthly_saving_inr", Number(e.target.value));
                  void evaluate(next);
                }}
                className="mt-1 w-full accent-indigo-600"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs font-medium text-slate-700">
                <span>Trim dining/shopping</span>
                <span className="font-bold text-indigo-700">{formatInr(form.cut_wants_inr)}/mo</span>
              </div>
              <input
                type="range"
                min={0}
                max={12000}
                step={500}
                value={form.cut_wants_inr}
                onChange={(e) => {
                  const next = setNum("cut_wants_inr", Number(e.target.value));
                  void evaluate(next);
                }}
                className="mt-1 w-full accent-indigo-600"
              />
            </div>
          </div>
        </div>
      </div>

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

            <h3 className="mt-4 text-xl font-bold text-slate-900">{result.verdict}</h3>

            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-[11px] font-medium text-slate-500">New Monthly EMI</p>
                <p className="mt-1 text-lg font-bold text-slate-900">{formatInr(result.new_emi_inr)}</p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-[11px] font-medium text-slate-500">Total EMI Load</p>
                <p className="mt-1 text-lg font-bold text-slate-900">{result.emi_to_income_pct}%</p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-[11px] font-medium text-slate-500">Extra Interest Cost</p>
                <p className="mt-1 text-lg font-bold text-amber-700">
                  {formatInr(result.total_interest_inr)}
                </p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-[11px] font-medium text-slate-500">Safety Cushion Left</p>
                <p className="mt-1 text-lg font-bold text-slate-900">
                  {result.buffer_days_after_purchase} days
                </p>
              </div>
            </div>

            <div className="mt-6">
              <h4 className="mb-2.5 text-xs font-bold uppercase tracking-wide text-slate-500">
                Impact Breakdown
              </h4>
              <ReasonList items={result.reasons} />
            </div>

            <div className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50/60 p-4">
              <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-emerald-800">
                <Lightbulb className="h-4 w-4" />
                Smart Alternatives
              </div>
              <ul className="mt-2 space-y-1 text-xs text-slate-700">
                {result.smart_alternatives.map((alt, i) => (
                  <li key={i}>• {alt}</li>
                ))}
              </ul>
            </div>
          </div>
        )}

        <SavedHistoryCard
          title="Saved EMI Checks"
          reports={savedReports}
          onSelect={(rep) => {
            setForm(rep.request_data as unknown as EmiCheckRequest);
            setResult(rep.response_data as unknown as EmiCheckResponse);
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
