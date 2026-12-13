"use client";

import { useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Zap,
} from "lucide-react";
import {
  promoteModelVersion,
  resetDriftBaseline,
  rollbackModel,
  simulateTraffic,
  toggleChaos,
  triggerRetrain,
} from "@/lib/api";
import type { MlopsStatusResponse } from "@/lib/types";

export function MlopsDashboardTab({
  status,
  onStatusChange,
}: {
  status: MlopsStatusResponse | null;
  onStatusChange: (next: MlopsStatusResponse) => void;
}) {
  const [banner, setBanner] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!status) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Loading MLOps pipeline telemetry...
      </div>
    );
  }

  const runAction = async (fn: () => Promise<void>) => {
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      setBanner(e instanceof Error ? e.message : "Action failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      {banner && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-xs font-medium text-indigo-900">
          {banner}
        </div>
      )}

      {/* Top Resilient Pipeline Strip */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            Pipeline Health
          </p>
          <div className="mt-2 flex items-center gap-2">
            {status.pipeline_health === "HEALTHY" ? (
              <CheckCircle2 className="h-5 w-5 text-emerald-600" />
            ) : (
              <AlertTriangle className="h-5 w-5 text-amber-600" />
            )}
            <span className="text-base font-bold text-slate-900">
              {status.pipeline_health.replace("_", " ")}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Circuit Breaker: <strong>{status.circuit_breaker_state}</strong>
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            Production Champion
          </p>
          <div className="mt-2 flex items-center gap-2">
            <Cpu className="h-5 w-5 text-indigo-600" />
            <span className="text-base font-bold text-slate-900">{status.champion_version}</span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Scam NLP: <strong>{status.active_scam_model_version}</strong>
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            Data Drift (PSI / KS)
          </p>
          <div className="mt-2 flex items-center gap-2">
            <Activity
              className={`h-5 w-5 ${
                status.drift_status === "STABLE"
                  ? "text-emerald-600"
                  : status.drift_status === "WARNING"
                  ? "text-amber-600"
                  : "text-rose-600"
              }`}
            />
            <span className="text-base font-bold text-slate-900">
              PSI {status.psi_drift_score.toFixed(3)} ({status.drift_status})
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">KS p-value: {status.ks_drift_pvalue}</p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            Safety &amp; Quarantine
          </p>
          <div className="mt-2 flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-emerald-600" />
            <span className="text-base font-bold text-slate-900">
              {status.total_predictions} checks
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {status.fallback_predictions} safe-rule fallbacks • {status.quarantined_records_total} quarantined
          </p>
        </div>
      </div>

      {/* Resilience Lab: Test Failure, Drift & Self-Healing */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Zap className="h-4 w-4 text-amber-500" />
              Live Resilience &amp; Chaos Testing Controls
            </h3>
            <p className="text-xs text-slate-500">
              Prove how FinShield protects everyday users even when AI models fail or inflation shifts spending patterns
            </p>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2.5">
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void runAction(async () => {
                const next = await toggleChaos({
                  force_model_failure: !status.chaos_state.force_model_failure,
                });
                onStatusChange(next);
                setBanner(
                  next.chaos_state.force_model_failure
                    ? "Simulated AI model outage ON — Circuit breaker now routes users safely to Deterministic Rules."
                    : "AI model restored — Circuit breaker CLOSED."
                );
              })
            }
            className={`rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
              status.chaos_state.force_model_failure
                ? "border-rose-300 bg-rose-600 text-white"
                : "border-slate-200 bg-slate-50 text-slate-800 hover:bg-slate-100"
            }`}
          >
            {status.chaos_state.force_model_failure
              ? "Restore AI Model (Exit Fallback)"
              : "Simulate Model Outage (Trigger Fallback)"}
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void runAction(async () => {
                const next = await simulateTraffic(true);
                onStatusChange(next);
                setBanner(
                  `Injected inflation/festival spending shift. PSI jumped to ${next.psi_drift_score.toFixed(3)} (${next.drift_status}).`
                );
              })
            }
            className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs font-semibold text-amber-900 transition hover:bg-amber-100"
          >
            Simulate Inflation / Festival Drift
          </button>

          {status.drift_status !== "STABLE" && (
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                void runAction(async () => {
                  const next = await resetDriftBaseline();
                  onStatusChange(next);
                  setBanner("Drift baseline reset — PSI returned to STABLE.");
                })
              }
              className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-800 transition hover:bg-emerald-100"
            >
              Reset Drift Baseline
            </button>
          )}

          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void runAction(async () => {
                const res = await triggerRetrain();
                const refreshed = await toggleChaos({ inject_data_drift: false });
                onStatusChange(refreshed);
                setBanner(`${res.status}: ${res.reason}`);
              })
            }
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${busy ? "animate-spin" : ""}`} />
            Retrain &amp; Validate Challenger (MLflow)
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void runAction(async () => {
                const res = await rollbackModel();
                const refreshed = await toggleChaos({});
                onStatusChange(refreshed);
                setBanner(res.message);
              })
            }
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            One-Click Rollback
          </button>
        </div>
      </div>

      {/* Champion / Challenger Registry Table */}
      <div className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-sm font-bold text-slate-900">
          MLflow Model Registry (Champion vs. Challenger Gates)
        </h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-3">Version</th>
                <th className="py-2 pr-3">Role</th>
                <th className="py-2 pr-3">Algorithm</th>
                <th className="py-2 pr-3">ROC-AUC</th>
                <th className="py-2 pr-3">F1</th>
                <th className="py-2 pr-3">Brier</th>
                <th className="py-2 pr-3">Stress Pass</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {status.models.map((m) => (
                <tr key={m.version}>
                  <td className="py-2.5 pr-3 font-semibold text-slate-900">{m.version}</td>
                  <td className="py-2.5 pr-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ${
                        m.role === "champion"
                          ? "bg-emerald-100 text-emerald-800"
                          : m.role === "challenger"
                          ? "bg-indigo-100 text-indigo-800"
                          : "bg-slate-100 text-slate-600"
                      }`}
                    >
                      {m.role}
                    </span>
                  </td>
                  <td className="py-2.5 pr-3 text-slate-700">{m.algorithm}</td>
                  <td className="py-2.5 pr-3 font-mono">{m.roc_auc.toFixed(4)}</td>
                  <td className="py-2.5 pr-3 font-mono">{m.f1_score.toFixed(4)}</td>
                  <td className="py-2.5 pr-3 font-mono">{m.brier_score.toFixed(4)}</td>
                  <td className="py-2.5 pr-3 font-mono">
                    {(m.stress_test_pass_rate * 100).toFixed(1)}%
                  </td>
                  <td className="py-2.5">
                    {m.role !== "champion" && (
                      <button
                        type="button"
                        onClick={() =>
                          void runAction(async () => {
                            const r = await promoteModelVersion(m.version);
                            const refreshed = await toggleChaos({});
                            onStatusChange(refreshed);
                            setBanner(r.message);
                          })
                        }
                        className="rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                      >
                        Promote
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Audit Log */}
      <div className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-sm font-bold text-slate-900">Immutable Decision Audit Trail</h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-3">Area</th>
                <th className="py-2 pr-3">Verdict</th>
                <th className="py-2 pr-3">Engine Used</th>
                <th className="py-2 pr-3">Latency</th>
                <th className="py-2">Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {status.recent_audit_logs.map((log) => (
                <tr key={log.id}>
                  <td className="py-2 pr-3 font-medium text-slate-800">{log.feature_area}</td>
                  <td className="py-2 pr-3 font-semibold">{log.risk_level}</td>
                  <td className="py-2 pr-3">
                    <span
                      className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${
                        log.engine_used === "ML_CHAMPION"
                          ? "bg-indigo-50 text-indigo-700"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {log.engine_used}
                    </span>
                  </td>
                  <td className="py-2 pr-3 font-mono text-slate-500">{log.latency_ms}ms</td>
                  <td className="py-2 text-slate-600">{log.summary}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
