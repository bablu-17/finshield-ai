"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Calculator,
  FileSpreadsheet,
  LogOut,
  Mic,
  Shield,
  ShieldAlert,
  UserCheck,
  Wallet,
} from "lucide-react";
import { CsvScannerTab } from "@/components/CsvScannerTab";
import { DailyAssistantTab, LANGUAGE_OPTIONS } from "@/components/DailyAssistantTab";
import { EmiAdvisorTab } from "@/components/EmiAdvisorTab";
import { LoginView } from "@/components/LoginView";
import { MlopsDashboardTab } from "@/components/MlopsDashboardTab";
import { MoneyHealthTab } from "@/components/MoneyHealthTab";
import { ScamGuardTab } from "@/components/ScamGuardTab";
import {
  fetchDailySnapshot,
  fetchMe,
  fetchMlopsStatus,
  fetchSamples,
  getStoredToken,
  logoutUser,
  saveLanguagePreference,
  setStoredToken,
} from "@/lib/api";
import { getUiText } from "@/lib/i18n";
import type { AuthUser, LanguageCode, MlopsStatusResponse, SamplesPayload } from "@/lib/types";

type TabId = "daily" | "money" | "scam" | "emi" | "csv" | "mlops";

export default function HomePage() {
  const [authChecked, setAuthChecked] = useState(false);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);

  const [activeTab, setActiveTab] = useState<TabId>("daily");
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [profileSyncKey, setProfileSyncKey] = useState(0);
  const [samples, setSamples] = useState<SamplesPayload | null>(null);
  const [mlopsStatus, setMlopsStatus] = useState<MlopsStatusResponse | null>(null);
  const [backendOffline, setBackendOffline] = useState(false);

  const ui = getUiText(language);

  const refreshStatus = useCallback(async () => {
    try {
      const status = await fetchMlopsStatus();
      setMlopsStatus(status);
      setBackendOffline(false);
    } catch {
      setBackendOffline(true);
    }
  }, []);

  const loadUserWorkspace = useCallback(async () => {
    try {
      const [s, snap] = await Promise.all([fetchSamples(), fetchDailySnapshot()]);
      setSamples(s);
      if (snap.profile?.preferred_language) {
        setLanguage(snap.profile.preferred_language);
      }
      setBackendOffline(false);
    } catch {
      setBackendOffline(true);
    }
    await refreshStatus();
  }, [refreshStatus]);

  useEffect(() => {
    void (async () => {
      const tok = getStoredToken();
      if (tok) {
        try {
          const me = await fetchMe();
          setAuthUser(me);
        } catch {
          setStoredToken(null);
        }
      }
      setAuthChecked(true);
    })();
  }, []);

  useEffect(() => {
    if (!authChecked) return;
    if (authUser) {
      void loadUserWorkspace();
    }
  }, [authChecked, authUser, loadUserWorkspace]);

  const handleLanguageChange = useCallback(async (nextLang: LanguageCode) => {
    setLanguage(nextLang);
    try {
      await saveLanguagePreference(nextLang);
    } catch {
      // handled silently if offline
    }
  }, []);

  const handleLogout = async () => {
    try {
      await logoutUser();
    } catch {
      // ignore
    }
    setStoredToken(null);
    setAuthUser(null);
  };

  if (!authChecked) {
    return (
      <div className="finshield-bg flex min-h-screen items-center justify-center text-sm font-semibold text-slate-600">
        Loading FinShield AI...
      </div>
    );
  }

  if (!authUser) {
    return (
      <LoginView
        onAuthenticated={(user) => {
          setAuthUser(user);
          setProfileSyncKey((k) => k + 1);
        }}
      />
    );
  }

  const navItems: { id: TabId; label: string; icon: React.ComponentType<{ className?: string }> }[] =
    [
      { id: "daily", label: ui.tabs.daily, icon: Mic },
      { id: "money", label: ui.tabs.money, icon: Wallet },
      { id: "scam", label: ui.tabs.scam, icon: ShieldAlert },
      { id: "emi", label: ui.tabs.emi, icon: Calculator },
      { id: "csv", label: ui.tabs.csv, icon: FileSpreadsheet },
      { id: "mlops", label: ui.tabs.mlops, icon: Activity },
    ];

  return (
    <div className="finshield-bg overflow-x-hidden">
      {/* Header */}
      <header className="finshield-header sticky top-0 z-20">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="finshield-logo-badge flex h-10 w-10 items-center justify-center rounded-xl text-white">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-extrabold tracking-tight text-slate-900 sm:text-lg">
                FinShield AI
              </h1>
              <p className="text-xs text-slate-500">{ui.tagline}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={language}
              onChange={(e) => void handleLanguageChange(e.target.value as LanguageCode)}
              aria-label="Global language selector"
              className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700"
            >
              {LANGUAGE_OPTIONS.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => setActiveTab("mlops")}
              className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
                backendOffline
                  ? "border-rose-200 bg-rose-50 text-rose-700"
                  : mlopsStatus?.pipeline_health === "DEGRADED_FALLBACK"
                  ? "border-amber-200 bg-amber-50 text-amber-800"
                  : mlopsStatus?.pipeline_health === "DRIFT_ALERT"
                  ? "border-amber-200 bg-amber-50 text-amber-800"
                  : "border-emerald-200 bg-emerald-50 text-emerald-800"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  backendOffline
                    ? "bg-rose-500"
                    : mlopsStatus?.pipeline_health === "HEALTHY"
                    ? "bg-emerald-500"
                    : "bg-amber-500"
                }`}
              />
              {backendOffline
                ? "Backend Offline"
                : mlopsStatus?.pipeline_health === "DEGRADED_FALLBACK"
                ? "Safety Fallback Rules Active"
                : mlopsStatus?.pipeline_health === "DRIFT_ALERT"
                ? "Drift Alert — Review MLOps"
                : `AI Protected (${mlopsStatus?.champion_version || "v1.0.0"})`}
            </button>

            <div className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-800">
              <UserCheck className="h-3.5 w-3.5" />
              <span>{authUser.name}</span>
              <button
                type="button"
                onClick={() => void handleLogout()}
                title="Logout"
                className="ml-1 inline-flex items-center gap-0.5 text-rose-600 hover:underline"
              >
                <LogOut className="h-3 w-3" />
                Exit
              </button>
            </div>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="finshield-scroll mx-auto max-w-6xl overflow-x-auto px-4 sm:px-6">
          <nav className="flex flex-wrap gap-1.5 pb-2.5">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveTab(item.id)}
                  className={`inline-flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                    active
                      ? "finshield-tab-active"
                      : "text-slate-600 hover:bg-white/80 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        {backendOffline && (
          <div className="mb-5 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
            <strong>Backend API is not reachable.</strong> Ensure the FastAPI server is running on port 8010 (or configured via{" "}
            <code className="rounded bg-white px-1.5 py-0.5 font-mono">BACKEND_INTERNAL_URL</code>).
          </div>
        )}

        {activeTab === "daily" && (
          <DailyAssistantTab
            language={language}
            onLanguageChange={(l) => void handleLanguageChange(l)}
            onEvaluated={() => {
              setProfileSyncKey((k) => k + 1);
              void refreshStatus();
            }}
          />
        )}
        {activeTab === "money" && (
          <MoneyHealthTab
            samples={samples}
            language={language}
            profileSyncKey={profileSyncKey}
            onEvaluated={() => void refreshStatus()}
          />
        )}
        {activeTab === "scam" && (
          <ScamGuardTab
            samples={samples}
            language={language}
            onEvaluated={() => void refreshStatus()}
          />
        )}
        {activeTab === "emi" && (
          <EmiAdvisorTab
            language={language}
            profileSyncKey={profileSyncKey}
            onEvaluated={() => void refreshStatus()}
          />
        )}
        {activeTab === "csv" && (
          <CsvScannerTab
            language={language}
            onProfileSynced={() => setProfileSyncKey((k) => k + 1)}
            onEvaluated={() => void refreshStatus()}
          />
        )}
        {activeTab === "mlops" && (
          <MlopsDashboardTab
            status={mlopsStatus}
            onStatusChange={(next) => setMlopsStatus(next)}
          />
        )}
      </main>
    </div>
  );
}
