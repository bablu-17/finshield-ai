import { AlertTriangle, CheckCircle2, ShieldAlert, Cpu, ShieldCheck } from "lucide-react";
import type { EngineMode, ReasonItem, RiskLevel } from "@/lib/types";

export function RiskPill({ level }: { level: RiskLevel }) {
  if (level === "SAFE") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-800">
        <CheckCircle2 className="h-3.5 w-3.5" />
        Safe &amp; Healthy
      </span>
    );
  }
  if (level === "CAUTION") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 px-3 py-1 text-xs font-semibold text-amber-800">
        <AlertTriangle className="h-3.5 w-3.5" />
        Be Careful
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-100 px-3 py-1 text-xs font-semibold text-rose-800">
      <ShieldAlert className="h-3.5 w-3.5" />
      High Risk
    </span>
  );
}

export function EngineTag({
  engine,
  version,
  latencyMs,
}: {
  engine: EngineMode;
  version: string;
  latencyMs?: number;
}) {
  const isMl = engine === "ML_CHAMPION";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium ${
        isMl
          ? "border-indigo-200 bg-indigo-50 text-indigo-800"
          : "border-amber-300 bg-amber-50 text-amber-900"
      }`}
    >
      {isMl ? <Cpu className="h-3.5 w-3.5" /> : <ShieldCheck className="h-3.5 w-3.5" />}
      {isMl ? `AI Model (${version})` : `Safety Fallback Rules (${version})`}
      {typeof latencyMs === "number" ? ` • ${latencyMs}ms` : ""}
    </span>
  );
}

export function ReasonList({ items }: { items: ReasonItem[] }) {
  return (
    <div className="space-y-2.5">
      {items.map((r, i) => {
        const tone =
          r.impact === "positive"
            ? "border-emerald-200 bg-emerald-50/60"
            : r.impact === "warning"
            ? "border-amber-200 bg-amber-50/60"
            : "border-rose-200 bg-rose-50/70";
        const iconColor =
          r.impact === "positive"
            ? "text-emerald-600"
            : r.impact === "warning"
            ? "text-amber-600"
            : "text-rose-600";
        return (
          <div key={i} className={`rounded-xl border p-3 ${tone}`}>
            <div className="flex items-start gap-2.5">
              {r.impact === "positive" ? (
                <CheckCircle2 className={`mt-0.5 h-4 w-4 shrink-0 ${iconColor}`} />
              ) : r.impact === "warning" ? (
                <AlertTriangle className={`mt-0.5 h-4 w-4 shrink-0 ${iconColor}`} />
              ) : (
                <ShieldAlert className={`mt-0.5 h-4 w-4 shrink-0 ${iconColor}`} />
              )}
              <div>
                <p className="text-sm font-semibold text-slate-900">{r.title}</p>
                <p className="mt-0.5 text-xs leading-relaxed text-slate-600">{r.detail}</p>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
