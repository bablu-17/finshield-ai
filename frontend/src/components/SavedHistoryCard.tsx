"use client";

import { History, Trash2 } from "lucide-react";
import type { SavedReport } from "@/lib/types";
import { RiskPill } from "./RiskBadge";

export function SavedHistoryCard({
  title,
  reports,
  onSelect,
  onDelete,
}: {
  title: string;
  reports: SavedReport[];
  onSelect: (report: SavedReport) => void;
  onDelete: (id: number) => void;
}) {
  if (reports.length === 0) return null;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500">
        <History className="h-3.5 w-3.5 text-indigo-600" />
        {title} ({reports.length} saved in backend)
      </div>
      <div className="mt-3 space-y-2">
        {reports.slice(0, 6).map((rep) => (
          <div
            key={rep.id}
            className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 px-3 py-2"
          >
            <button
              type="button"
              onClick={() => onSelect(rep)}
              className="min-w-0 flex-1 text-left"
            >
              <p className="truncate text-xs font-semibold text-slate-900 hover:text-indigo-700">
                {rep.title}
              </p>
              <p className="text-[10px] text-slate-400">
                {new Date(rep.timestamp).toLocaleString()}
              </p>
            </button>
            <div className="flex shrink-0 items-center gap-2">
              <RiskPill level={rep.risk_level} />
              <button
                type="button"
                aria-label="Delete saved report"
                onClick={() => onDelete(rep.id)}
                className="text-slate-400 hover:text-rose-600"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
