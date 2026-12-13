import type {
  AuthSessionResponse,
  AuthUser,
  BackendHistoryResponse,
  ChaosState,
  CsvScanResponse,
  DailySnapshotResponse,
  EmiCheckRequest,
  EmiCheckResponse,
  LanguageCode,
  MlopsStatusResponse,
  MoneyHealthRequest,
  MoneyHealthResponse,
  OtpRequestResponse,
  RetrainResponse,
  SamplesPayload,
  ScamCheckRequest,
  ScamCheckResponse,
  UserProfile,
  VoiceChatResponse,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";
const TOKEN_KEY = "finshield_auth_token";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(TOKEN_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_KEY);
  }
}

function authHeaders(): Record<string, string> {
  const tok = getStoredToken();
  return tok ? { Authorization: `Bearer ${tok}` } : {};
}

async function apiJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const errText = await res.text();
    try {
      const parsed = JSON.parse(errText) as { detail?: string };
      if (parsed.detail) throw new Error(parsed.detail);
    } catch (inner) {
      if (inner instanceof Error && inner.message && errText.includes(inner.message)) {
        throw inner;
      }
    }
    throw new Error(errText || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export function formatInr(amount: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(amount);
}

export const fetchSamples = () => apiJson<SamplesPayload>("/api/samples");

export const checkMoneyHealth = (payload: MoneyHealthRequest) =>
  apiJson<MoneyHealthResponse>("/api/check/money-health", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const checkScam = (payload: ScamCheckRequest) =>
  apiJson<ScamCheckResponse>("/api/check/scam", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const checkEmi = (payload: EmiCheckRequest) =>
  apiJson<EmiCheckResponse>("/api/check/emi", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export async function scanCsvFile(file: File, language: LanguageCode = "en"): Promise<CsvScanResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/api/scan/csv?language=${language}`, {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  if (!res.ok) {
    throw new Error(await res.text());
  }
  return res.json() as Promise<CsvScanResponse>;
}

export const scanSampleCsv = (language: LanguageCode = "en") =>
  apiJson<CsvScanResponse>(`/api/scan/csv-sample?language=${language}`, { method: "POST" });

export const fetchMlopsStatus = () =>
  apiJson<MlopsStatusResponse>("/api/mlops/status");

export const toggleChaos = (patch: Partial<ChaosState>) =>
  apiJson<MlopsStatusResponse>("/api/mlops/chaos", {
    method: "POST",
    body: JSON.stringify(patch),
  });

export const simulateTraffic = (drifted: boolean) =>
  apiJson<MlopsStatusResponse>(`/api/mlops/simulate-traffic?drifted=${drifted}`, {
    method: "POST",
  });

export const resetDriftBaseline = () =>
  apiJson<MlopsStatusResponse>("/api/mlops/reset-drift", {
    method: "POST",
  });

export const triggerRetrain = () =>
  apiJson<RetrainResponse>("/api/mlops/retrain", { method: "POST" });

export const promoteModelVersion = (version: string) =>
  apiJson<{ message: string }>(`/api/mlops/promote/${encodeURIComponent(version)}`, {
    method: "POST",
  });

export const rollbackModel = () =>
  apiJson<{ message: string }>("/api/mlops/rollback", { method: "POST" });

export const fetchDailySnapshot = (language?: LanguageCode) =>
  apiJson<DailySnapshotResponse>(
    language ? `/api/daily/snapshot?language=${language}` : "/api/daily/snapshot"
  );

export const updateProfile = (profile: UserProfile) =>
  apiJson<DailySnapshotResponse>("/api/daily/profile", {
    method: "PUT",
    body: JSON.stringify(profile),
  });

export const quickTapLog = (payload: {
  entry_type: "expense" | "income";
  amount_inr: number;
  category: string;
  note: string;
  language: LanguageCode;
}) =>
  apiJson<DailySnapshotResponse>("/api/daily/quick-tap", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const deleteDailyEntry = (id: number, language: LanguageCode) =>
  apiJson<DailySnapshotResponse>(`/api/daily/entry/${id}?language=${language}`, {
    method: "DELETE",
  });

export const resetDailyEntries = (language: LanguageCode) =>
  apiJson<DailySnapshotResponse>(`/api/daily/reset?language=${language}`, {
    method: "POST",
  });

export const sendVoiceChat = (text: string, language: LanguageCode) =>
  apiJson<VoiceChatResponse>("/api/assistant/voice-chat", {
    method: "POST",
    body: JSON.stringify({ text, language }),
  });

export async function sendVoiceAudio(
  audioBlob: Blob,
  filename: string,
  language: LanguageCode,
  transcriptHint = ""
): Promise<VoiceChatResponse> {
  const form = new FormData();
  form.append("audio", audioBlob, filename);
  form.append("language", language);
  form.append("transcript_hint", transcriptHint);
  const res = await fetch(`${API_BASE}/api/assistant/voice-audio`, {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  if (!res.ok) {
    const errText = await res.text();
    try {
      const parsed = JSON.parse(errText) as { detail?: string };
      if (parsed.detail) throw new Error(parsed.detail);
    } catch (inner) {
      if (inner instanceof Error && inner.message && errText.includes(inner.message)) {
        throw inner;
      }
    }
    throw new Error(errText || `Voice upload failed (${res.status})`);
  }
  return res.json() as Promise<VoiceChatResponse>;
}

export const saveLanguagePreference = (language: LanguageCode) =>
  apiJson<DailySnapshotResponse>("/api/daily/language", {
    method: "PATCH",
    body: JSON.stringify({ language }),
  });

export const fetchBackendHistory = (featureArea?: string, limit = 12) => {
  const params = new URLSearchParams({ limit: String(limit) });
  if (featureArea) params.set("feature_area", featureArea);
  return apiJson<BackendHistoryResponse>(`/api/history?${params.toString()}`);
};

export const deleteSavedReport = (id: number) =>
  apiJson<{ status: string }>(`/api/history/report/${id}`, { method: "DELETE" });

export const requestOtp = (
  contact: string,
  channel: "auto" | "sms" | "email" | "ntfy" | "instant" = "auto",
  ntfy_topic = "",
  mode: "auto" | "login" | "signup" = "auto"
) =>
  apiJson<OtpRequestResponse>("/api/auth/request-otp", {
    method: "POST",
    body: JSON.stringify({ contact, channel, ntfy_topic, mode }),
  });

export const verifyOtp = (
  contact: string,
  otp: string,
  name = "Friend",
  mode: "auto" | "login" | "signup" = "auto"
) =>
  apiJson<AuthSessionResponse>("/api/auth/verify-otp", {
    method: "POST",
    body: JSON.stringify({ contact, otp, name, mode }),
  });

export const fetchMe = () => apiJson<AuthUser>("/api/auth/me");

export const logoutUser = () =>
  apiJson<{ status: string }>("/api/auth/logout", { method: "POST" });
