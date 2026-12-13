"use client";

import { useEffect, useState } from "react";
import { FileSpreadsheet, Upload, ShieldCheck, AlertTriangle } from "lucide-react";
import {
  deleteSavedReport,
  fetchBackendHistory,
  fetchDailySnapshot,
  formatInr,
  scanCsvFile,
  scanSampleCsv,
  updateProfile,
} from "@/lib/api";
import type { CsvScanResponse, LanguageCode, SavedReport } from "@/lib/types";
import { EngineTag, RiskPill } from "./RiskBadge";
import { SavedHistoryCard } from "./SavedHistoryCard";

export function CsvScannerTab({
  language,
  onProfileSynced,
  onEvaluated,
}: {
  language: LanguageCode;
  onProfileSynced: () => void;
  onEvaluated: () => void;
}) {
  const [result, setResult] = useState<CsvScanResponse | null>(null);
  const [savedReports, setSavedReports] = useState<SavedReport[]>([]);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = async () => {
    try {
      const h = await fetchBackendHistory("csv_scanner", 8);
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
        setResult(reps[0].response_data as unknown as CsvScanResponse);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSample = async () => {
    setLoading(true);
    setError(null);
    setSyncMsg(null);
    try {
      const res = await scanSampleCsv(language);
      setResult(res);
      await loadHistory();
      onEvaluated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to scan sample CSV.");
    } finally {
      setLoading(false);
    }
  };

  const handleFile = async (file: File) => {
    setLoading(true);
    setError(null);
    setSyncMsg(null);
    try {
      const res = await scanCsvFile(file, language);
      setResult(res);
      await loadHistory();
      onEvaluated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to parse uploaded CSV.");
    } finally {
      setLoading(false);
    }
  };

  const applyToSavedProfile = async () => {
    if (!result) return;
    setLoading(true);
    setError(null);
    try {
      const snap = await fetchDailySnapshot(language);
      const getCat = (name: string) =>
        result.categories.find((c) => c.category === name)?.amount_inr || 0;
      const fixedBills =
        getCat("Rent & Housing") + getCat("Groceries & Daily Needs") + getCat("Bills & Recharges");
      const emis = getCat("EMIs & Credit");
      await updateProfile({
        ...snap.profile,
        preferred_language: language,
        monthly_income_inr: Math.max(snap.profile.monthly_income_inr, result.total_credits_inr),
        fixed_bills_inr: fixedBills > 0 ? fixedBills : snap.profile.fixed_bills_inr,
        existing_emis_inr: emis > 0 ? emis : snap.profile.existing_emis_inr,
      });
      setSyncMsg("Synced statement income, bills & EMIs to your Saved Profile!");
      onProfileSynced();
      onEvaluated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not sync statement to profile.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              Bank / UPI Statement Leak Scanner
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Upload any CSV with columns <code className="rounded bg-slate-100 px-1">date, description, debit, credit</code> — messy rows are safely quarantined automatically.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50">
              <Upload className="h-4 w-4 text-indigo-600" />
              Upload CSV File
              <input
                type="file"
                accept=".csv"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) void handleFile(file);
                }}
              />
            </label>
            <button
              type="button"
              disabled={loading}
              onClick={() => void handleSample()}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-50"
            >
              <FileSpreadsheet className="h-4 w-4" />
              {loading ? "Scanning..." : "Scan Sample Household Statement"}
            </button>
          </div>
        </div>
        {error && <p className="mt-3 rounded-lg bg-rose-50 p-3 text-xs text-rose-700">{error}</p>}
      </div>

      {result && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="min-w-0 space-y-4 lg:col-span-7">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <RiskPill level={result.risk_level} />
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => void applyToSavedProfile()}
                    className="rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
                  >
                    Sync to My Profile
                  </button>
                  <EngineTag engine={result.engine_used} version={result.model_version} />
                </div>
              </div>
              {syncMsg && (
                <p className="mt-3 rounded-lg bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800">
                  {syncMsg}
                </p>
              )}

              <h3 className="mt-4 text-xl font-bold text-slate-900">{result.headline}</h3>

              <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">Money In</p>
                  <p className="mt-1 text-base font-bold text-emerald-700">
                    {formatInr(result.total_credits_inr)}
                  </p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">Money Spent</p>
                  <p className="mt-1 text-base font-bold text-slate-900">
                    {formatInr(result.total_debits_inr)}
                  </p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">Net Leftover</p>
                  <p
                    className={`mt-1 text-base font-bold ${
                      result.net_cashflow_inr >= 0 ? "text-emerald-700" : "text-rose-700"
                    }`}
                  >
                    {formatInr(result.net_cashflow_inr)}
                  </p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">Crunch Risk</p>
                  <p className="mt-1 text-base font-bold text-slate-900">
                    {result.month_end_crunch_probability_pct}%
                  </p>
                </div>
              </div>

              <div className="mt-5">
                <h4 className="mb-3 text-xs font-bold uppercase tracking-wide text-slate-500">
                  Where Your Money Went
                </h4>
                <div className="space-y-2.5">
                  {result.categories.map((cat) => (
                    <div key={cat.category}>
                      <div className="flex justify-between text-xs font-medium text-slate-700">
                        <span>
                          {cat.category} ({cat.count} txns)
                        </span>
                        <span>
                          {formatInr(cat.amount_inr)} ({cat.pct_of_spend}%)
                        </span>
                      </div>
                      <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-indigo-600"
                          style={{ width: `${Math.min(cat.pct_of_spend, 100)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          <div className="min-w-0 space-y-4 lg:col-span-5">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                Recurring Drains &amp; Subscriptions
              </h4>
              {result.recurring_drains.length === 0 ? (
                <p className="mt-3 text-xs text-slate-500">No recurring drains spotted.</p>
              ) : (
                <div className="mt-3 space-y-2">
                  {result.recurring_drains.map((d, i) => (
                    <div
                      key={i}
                      className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3 py-2"
                    >
                      <div>
                        <p className="text-xs font-semibold text-slate-900">{d.merchant}</p>
                        <p className="text-[11px] text-slate-500">
                          {d.occurrences}x • {d.note}
                        </p>
                      </div>
                      <span className="text-xs font-bold text-slate-900">
                        {formatInr(d.monthly_cost_inr)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                Plain-English Takeaways
              </h4>
              <ul className="mt-2.5 space-y-1.5 text-xs text-slate-700">
                {result.plain_insights.map((ins, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-600" />
                    <span>{ins}</span>
                  </li>
                ))}
              </ul>
            </div>

            {result.quarantined_rows > 0 && (
              <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4">
                <div className="flex items-center gap-2 text-xs font-bold text-amber-900">
                  <AlertTriangle className="h-4 w-4" />
                  Data Gate Quarantined {result.quarantined_rows} Corrupt Rows (Out of{" "}
                  {result.valid_rows + result.quarantined_rows})
                </div>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-[11px] text-amber-800">
                  {result.quarantine_reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      )}

      <SavedHistoryCard
        title="Saved Statement Scans"
        reports={savedReports}
        onSelect={(rep) => setResult(rep.response_data as unknown as CsvScanResponse)}
        onDelete={(id) =>
          void (async () => {
            await deleteSavedReport(id);
            await loadHistory();
          })()
        }
      />
    </div>
  );
}
