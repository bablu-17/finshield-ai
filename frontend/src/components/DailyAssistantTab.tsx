"use client";

import { useEffect, useRef, useState } from "react";
import {
  Mic,
  MicOff,
  Send,
  Volume2,
  BookmarkCheck,
  Edit3,
  Trash2,
  RotateCcw,
  Plus,
  Minus,
  Upload,
} from "lucide-react";
import {
  deleteDailyEntry,
  fetchBackendHistory,
  fetchDailySnapshot,
  formatInr,
  quickTapLog,
  resetDailyEntries,
  sendVoiceAudio,
  sendVoiceChat,
  updateProfile,
} from "@/lib/api";
import { getUiText } from "@/lib/i18n";
import type {
  ChatMessageRecord,
  DailySnapshotResponse,
  LanguageCode,
  UserProfile,
  VoiceChatResponse,
  VoiceRecordingRecord,
} from "@/lib/types";
import { EngineTag, ReasonList, RiskPill } from "./RiskBadge";

export const LANGUAGE_OPTIONS: {
  code: LanguageCode;
  label: string;
  locale: string;
  placeholder: string;
  examples: string[];
}[] = [
  {
    code: "en",
    label: "English",
    locale: "en-IN",
    placeholder: "Speak or type: 'Spent 350 on groceries' or 'Can I buy 22000 phone on 6 month EMI?'",
    examples: [
      "Spent 350 on groceries",
      "Got 15000 freelance payment",
      "Can I buy a 22000 phone on 6 month EMI?",
      "URGENT: Your SBI KYC expired, click http://sbi-kyc.xyz",
    ],
  },
  {
    code: "hi",
    label: "हिन्दी (Hindi)",
    locale: "hi-IN",
    placeholder: "बोलें या लिखें: 'सब्जी पर 350 खर्च हुए' या '22000 का फोन 6 महीने EMI पर ले सकता हूँ?'",
    examples: [
      "सब्जी पर 350 खर्च हुए",
      "15000 सैलरी मिली",
      "क्या 22000 का फोन 6 महीने की EMI पर खरीद सकता हूँ?",
      "URGENT: Your SBI KYC expired, click http://sbi-kyc.xyz",
    ],
  },
  {
    code: "te",
    label: "తెలుగు (Telugu)",
    locale: "te-IN",
    placeholder: "మాట్లాడండి లేదా టైప్ చేయండి: 'కూరగాయలకు 350 ఖర్చు అయింది' లేదా '22000 ఫోన్ EMI కొనవచ్చా?'",
    examples: [
      "కూరగాయలకు 350 ఖర్చు అయింది",
      "15000 జీతం వచ్చింది",
      "22000 ఫోన్ 6 నెలల EMI పై కొనవచ్చా?",
      "URGENT: Your SBI KYC expired, click http://sbi-kyc.xyz",
    ],
  },
  {
    code: "ta",
    label: "தமிழ் (Tamil)",
    locale: "ta-IN",
    placeholder: "பேசுங்கள் அல்லது தட்டச்சு செய்யுங்கள்: 'காய்கறிக்கு 350 செலவு' அல்லது '22000 போன் EMI வாங்கலாமா?'",
    examples: [
      "காய்கறிக்கு 350 செலவு",
      "15000 சம்பளம் வந்தது",
      "22000 போன் 6 மாதம் EMI-ல் வாங்கலாமா?",
      "URGENT: Your SBI KYC expired, click http://sbi-kyc.xyz",
    ],
  },
  {
    code: "kn",
    label: "ಕನ್ನಡ (Kannada)",
    locale: "kn-IN",
    placeholder: "ಮಾತನಾಡಿ ಅಥವಾ ಟೈಪ್ ಮಾಡಿ: 'ತರಕಾರಿಗೆ 350 ಖರ್ಚು' ಅಥವಾ '22000 ಫೋನ್ EMI ತೆಗೆದುಕೊಳ್ಳಬಹುದೇ?'",
    examples: [
      "ತರಕಾರಿಗೆ 350 ಖರ್ಚು",
      "15000 ಸಂಬಳ ಬಂದಿದೆ",
      "22000 ಫೋನ್ 6 ತಿಂಗಳ EMI ನಲ್ಲಿ ಖರೀದಿಸಬಹುದೇ?",
      "URGENT: Your SBI KYC expired, click http://sbi-kyc.xyz",
    ],
  },
  {
    code: "mr",
    label: "मराठी (Marathi)",
    locale: "mr-IN",
    placeholder: "बोला किंवा टाइप करा: 'भाजीवर 350 खर्च झाले' किंवा '22000 चा फोन 6 महिने EMI वर घेऊ का?'",
    examples: [
      "भाजीवर 350 खर्च झाले",
      "15000 पगार मिळाले",
      "22000 चा फोन 6 महिने EMI वर खरेदी करू शकतो का?",
      "URGENT: Your SBI KYC expired, click http://sbi-kyc.xyz",
    ],
  },
];

interface SpeechRecognitionAlternative {
  transcript: string;
}

interface SpeechRecognitionResult {
  0: SpeechRecognitionAlternative;
  isFinal: boolean;
}

interface SpeechRecognitionEvent {
  results: ArrayLike<SpeechRecognitionResult>;
}

interface SpeechRecognitionInstance {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((event: SpeechRecognitionEvent) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export function DailyAssistantTab({
  language,
  onLanguageChange,
  onEvaluated,
}: {
  language: LanguageCode;
  onLanguageChange: (lang: LanguageCode) => void;
  onEvaluated: () => void;
}) {
  const [snapshot, setSnapshot] = useState<DailySnapshotResponse | null>(null);
  const [editingProfile, setEditingProfile] = useState(false);
  const [profileForm, setProfileForm] = useState<UserProfile | null>(null);
  const [chatText, setChatText] = useState("");
  const [chatResponse, setChatResponse] = useState<VoiceChatResponse | null>(null);
  const [chatHistory, setChatHistory] = useState<ChatMessageRecord[]>([]);
  const [voiceRecordings, setVoiceRecordings] = useState<VoiceRecordingRecord[]>([]);
  const [listening, setListening] = useState(false);
  const [recordingSec, setRecordingSec] = useState(0);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [busy, setBusy] = useState(false);

  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const transcriptHintRef = useRef<string>("");
  const langConfig = LANGUAGE_OPTIONS.find((l) => l.code === language) || LANGUAGE_OPTIONS[0];
  const ui = getUiText(language);

  const loadSnapshot = async (lang: LanguageCode) => {
    try {
      const [snap, hist] = await Promise.all([
        fetchDailySnapshot(lang),
        fetchBackendHistory(undefined, 8),
      ]);
      setSnapshot(snap);
      setProfileForm(snap.profile);
      const historyList = hist.chat_history || [];
      setChatHistory(historyList);
      setVoiceRecordings(hist.voice_recordings || []);
      const matchingChat = historyList.find((c) => c.language === lang);
      if (matchingChat && !chatResponse) {
        setChatResponse(matchingChat.response_data);
      }
    } catch {
      // handled gracefully by header offline alert
    }
  };

  useEffect(() => {
    void loadSnapshot(language);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [language]);

  const speakOut = (text: string, locale: string) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = locale;
    utter.rate = 0.98;
    const voices = window.speechSynthesis.getVoices();
    const prefix = locale.split("-")[0].toLowerCase();
    const matched =
      voices.find((v) => v.lang.toLowerCase() === locale.toLowerCase()) ||
      voices.find((v) => v.lang.toLowerCase().startsWith(prefix));
    if (matched) {
      utter.voice = matched;
    }
    window.speechSynthesis.speak(utter);
  };

  const submitVoiceOrChat = async (rawText: string) => {
    const trimmed = rawText.trim();
    if (!trimmed) return;
    setBusy(true);
    setVoiceError(null);
    try {
      const res = await sendVoiceChat(trimmed, language);
      setChatResponse(res);
      await loadSnapshot(language);
      onEvaluated();
      if (autoSpeak) {
        speakOut(res.voice_reply, res.speech_locale);
      }
    } catch (e) {
      setVoiceError(e instanceof Error ? e.message : "Could not process message.");
    } finally {
      setBusy(false);
    }
  };

  const uploadVoiceBlob = async (blob: Blob, filename: string, hint: string) => {
    setBusy(true);
    setVoiceError(null);
    try {
      const res = await sendVoiceAudio(blob, filename, language, hint);
      if (res.transcript) {
        setChatText(res.transcript);
      }
      setChatResponse(res);
      await loadSnapshot(language);
      onEvaluated();
      if (autoSpeak) {
        speakOut(res.voice_reply, res.speech_locale);
      }
    } catch (e) {
      setVoiceError(e instanceof Error ? e.message : "Could not transcribe voice recording.");
    } finally {
      setBusy(false);
    }
  };

  const stopRecordingCleanup = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((t) => t.stop());
      mediaStreamRef.current = null;
    }
    setListening(false);
    setRecordingSec(0);
  };

  const toggleMic = async () => {
    if (listening) {
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
      } else {
        stopRecordingCleanup();
      }
      return;
    }

    setVoiceError(null);
    transcriptHintRef.current = "";

    // Primary path: Real microphone MediaRecorder -> uploads audio to backend for Whisper STT + storage
    if (
      typeof navigator !== "undefined" &&
      navigator.mediaDevices &&
      typeof navigator.mediaDevices.getUserMedia === "function" &&
      typeof MediaRecorder !== "undefined"
    ) {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaStreamRef.current = stream;
        audioChunksRef.current = [];

        const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
          ? "audio/webm;codecs=opus"
          : MediaRecorder.isTypeSupported("audio/webm")
          ? "audio/webm"
          : "";
        const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
        mediaRecorderRef.current = recorder;

        recorder.ondataavailable = (ev) => {
          if (ev.data && ev.data.size > 0) {
            audioChunksRef.current.push(ev.data);
          }
        };

        recorder.onstop = () => {
          const blob = new Blob(audioChunksRef.current, {
            type: recorder.mimeType || "audio/webm",
          });
          const hint = transcriptHintRef.current;
          stopRecordingCleanup();
          if (blob.size > 0) {
            void uploadVoiceBlob(blob, "voice_note.webm", hint);
          } else if (hint.trim()) {
            void submitVoiceOrChat(hint);
          }
        };

        // Run browser SpeechRecognition quietly in parallel as an optional live hint (never breaks recording)
        const win = window as unknown as {
          SpeechRecognition?: new () => SpeechRecognitionInstance;
          webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
        };
        const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
        if (SpeechRec) {
          try {
            const rec = new SpeechRec();
            rec.lang = langConfig.locale;
            rec.interimResults = true;
            rec.maxAlternatives = 1;
            rec.onresult = (event) => {
              const idx = event.results.length - 1;
              const txt = event.results[idx][0].transcript;
              transcriptHintRef.current = txt;
              setChatText(txt);
            };
            rec.onerror = () => {
              // Ignore cloud SpeechRecognition errors since MediaRecorder + backend Whisper handles transcription
            };
            recognitionRef.current = rec;
            rec.start();
          } catch {
            // ignore
          }
        }

        recorder.start(250);
        setListening(true);
        setRecordingSec(0);
        timerRef.current = setInterval(() => setRecordingSec((s) => s + 1), 1000);
        return;
      } catch (err) {
        const msg = err instanceof Error ? err.message : "";
        if (msg.toLowerCase().includes("denied") || msg.toLowerCase().includes("permission")) {
          setVoiceError(
            "Microphone permission denied. Allow microphone access in your browser, or upload an audio file / type below."
          );
          return;
        }
      }
    }

    setVoiceError(
      "Live microphone is unavailable in this browser context. You can upload a voice note (.wav/.mp3/.webm) or type below."
    );
  };

  const handleQuickTap = async (
    entry_type: "expense" | "income",
    amount_inr: number,
    category: string,
    note: string
  ) => {
    setBusy(true);
    setVoiceError(null);
    try {
      const snap = await quickTapLog({
        entry_type,
        amount_inr,
        category,
        note,
        language,
      });
      setSnapshot(snap);
      onEvaluated();
    } catch (e) {
      setVoiceError(e instanceof Error ? e.message : "Could not log quick tap.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveProfile = async () => {
    if (!profileForm) return;
    setBusy(true);
    setVoiceError(null);
    try {
      const updated = await updateProfile({ ...profileForm, preferred_language: language });
      setSnapshot(updated);
      setProfileForm(updated.profile);
      setEditingProfile(false);
      onEvaluated();
    } catch (e) {
      setVoiceError(e instanceof Error ? e.message : "Could not save profile.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Voice + Chat Bar + Language Switcher */}
      <div className="finshield-hero-card rounded-2xl p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-extrabold text-slate-900">
              {ui.voiceHeroTitle}
            </h2>
            <p className="text-xs text-slate-600">
              {ui.voiceHeroSub}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={language}
              onChange={(e) => onLanguageChange(e.target.value as LanguageCode)}
              aria-label="Spoken and explanation language"
              className="rounded-xl border border-indigo-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 shadow-xs focus:border-indigo-500 focus:outline-none"
            >
              {LANGUAGE_OPTIONS.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>

            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={autoSpeak}
                onChange={(e) => setAutoSpeak(e.target.checked)}
                className="h-3.5 w-3.5 rounded text-indigo-600"
              />
              <Volume2 className="h-3.5 w-3.5 text-indigo-600" />
              Speak Answer
            </label>
          </div>
        </div>

        {/* Input Row */}
        <div className="mt-4 flex flex-col gap-2.5 sm:flex-row">
          <button
            type="button"
            disabled={busy}
            onClick={() => void toggleMic()}
            className={`inline-flex shrink-0 items-center justify-center gap-2 rounded-xl px-4 py-3 text-xs font-bold shadow-sm transition ${
              listening
                ? "animate-pulse bg-rose-600 text-white"
                : "finshield-primary-btn"
            }`}
          >
            {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            {listening
              ? `Recording 0:${String(recordingSec).padStart(2, "0")} • Tap to Stop`
              : "Tap & Speak"}
          </button>

          <input
            type="text"
            value={chatText}
            onChange={(e) => setChatText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") void submitVoiceOrChat(chatText);
            }}
            placeholder={langConfig.placeholder}
            className="flex-1 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
          />

          <div className="flex shrink-0 gap-2">
            <label className="inline-flex cursor-pointer items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50">
              <Upload className="h-3.5 w-3.5 text-indigo-600" />
              Audio File
              <input
                type="file"
                accept="audio/*"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) {
                    void uploadVoiceBlob(file, file.name, "");
                  }
                }}
              />
            </label>

            <button
              type="button"
              disabled={busy || !chatText.trim()}
              onClick={() => void submitVoiceOrChat(chatText)}
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" />
              Ask / Log
            </button>
          </div>
        </div>

        {/* Quick Voice/Text Examples */}
        <div className="mt-3 flex flex-wrap gap-1.5">
          {langConfig.examples.map((ex, i) => (
            <button
              key={i}
              type="button"
              onClick={() => {
                setChatText(ex);
                void submitVoiceOrChat(ex);
              }}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50"
            >
              &ldquo;{ex}&rdquo;
            </button>
          ))}
        </div>

        {voiceError && (
          <p className="mt-2.5 rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">{voiceError}</p>
        )}

        {/* Spoken / Assistant Response Card */}
        {chatResponse && (
          <div className="mt-4 rounded-xl border border-indigo-200 bg-white p-4 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <RiskPill level={chatResponse.risk_level} />
                <span className="text-xs font-semibold text-slate-500">
                  {chatResponse.understood_summary}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => speakOut(chatResponse.voice_reply, chatResponse.speech_locale)}
                  className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                >
                  <Volume2 className="h-3.5 w-3.5" />
                  Listen
                </button>
                <EngineTag
                  engine={chatResponse.engine_used}
                  version={chatResponse.model_version}
                />
              </div>
            </div>
            <p className="mt-2.5 text-sm font-semibold leading-relaxed text-slate-900">
              {chatResponse.voice_reply}
            </p>
            {chatResponse.scam_result && (
              <div className="mt-3">
                <ReasonList items={chatResponse.scam_result.red_flags} />
              </div>
            )}
            {chatResponse.emi_result && (
              <div className="mt-3">
                <ReasonList items={chatResponse.emi_result.reasons} />
              </div>
            )}
          </div>
        )}

        {chatHistory.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-1.5 text-[11px] text-slate-500">
            <span className="font-semibold text-slate-600">Saved Voice/Chat History:</span>
            {chatHistory.slice(0, 4).map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setChatResponse(c.response_data)}
                className="max-w-[200px] truncate rounded-lg border border-slate-200 bg-white/80 px-2 py-0.5 text-[11px] text-slate-700 hover:border-indigo-300"
              >
                {c.user_text}
              </button>
            ))}
          </div>
        )}

        {voiceRecordings.length > 0 && (
          <div className="mt-3 rounded-xl border border-slate-200 bg-white/80 p-3">
            <p className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
              Saved Voice Audio Clips ({voiceRecordings.length} stored on backend)
            </p>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {voiceRecordings.slice(0, 4).map((rec) => (
                <div
                  key={rec.id}
                  className="rounded-lg border border-slate-100 bg-slate-50 p-2 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-semibold text-slate-800">{rec.transcript}</span>
                    <span className="shrink-0 text-[10px] text-slate-400">
                      {rec.transcription_engine}
                    </span>
                  </div>
                  <audio controls preload="none" src={rec.audio_url} className="mt-1.5 h-8 w-full" />
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* 1-Tap Daily Buttons + Remembered Profile */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="min-w-0 space-y-4 lg:col-span-5">
          {/* 1-Tap Quick Log */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="text-sm font-bold text-slate-900">{ui.quickLogTitle}</h3>
            <p className="mt-0.5 text-xs text-slate-500">
              Tap once after a payment — saved locally so you never type your budget again
            </p>
            <div className="mt-3 grid grid-cols-2 gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleQuickTap("expense", 50, "Food & Tea", "Tea / Auto")}
                className="flex items-center justify-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50/60 px-3 py-2 text-xs font-semibold text-rose-800 hover:bg-rose-100"
              >
                <Minus className="h-3.5 w-3.5" /> ₹50 Tea / Auto
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleQuickTap("expense", 150, "Food & Tea", "Snacks / Lunch")}
                className="flex items-center justify-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50/60 px-3 py-2 text-xs font-semibold text-rose-800 hover:bg-rose-100"
              >
                <Minus className="h-3.5 w-3.5" /> ₹150 Lunch
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  void handleQuickTap("expense", 350, "Groceries & Daily Needs", "Kirana / Sabzi")
                }
                className="flex items-center justify-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50/60 px-3 py-2 text-xs font-semibold text-rose-800 hover:bg-rose-100"
              >
                <Minus className="h-3.5 w-3.5" /> ₹350 Groceries
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleQuickTap("expense", 500, "Travel & Fuel", "Petrol / Travel")}
                className="flex items-center justify-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50/60 px-3 py-2 text-xs font-semibold text-rose-800 hover:bg-rose-100"
              >
                <Minus className="h-3.5 w-3.5" /> ₹500 Petrol
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleQuickTap("expense", 1000, "Bills & Rent", "Utility / Recharge")}
                className="flex items-center justify-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50/60 px-3 py-2 text-xs font-semibold text-rose-800 hover:bg-rose-100"
              >
                <Minus className="h-3.5 w-3.5" /> ₹1,000 Bill
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleQuickTap("income", 5000, "Extra Income", "Side income / Bonus")}
                className="flex items-center justify-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50/70 px-3 py-2 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
              >
                <Plus className="h-3.5 w-3.5" /> ₹5,000 Income
              </button>
            </div>
          </div>

          {/* Remembered Monthly Setup */}
          {snapshot && profileForm && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <BookmarkCheck className="h-4 w-4 text-emerald-600" />
                  <h3 className="text-sm font-bold text-slate-900">
                    Remembered Profile ({snapshot.profile.name})
                  </h3>
                </div>
                <button
                  type="button"
                  onClick={() => setEditingProfile((v) => !v)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Edit3 className="h-3 w-3" />
                  {editingProfile ? "Cancel" : "Edit Setup"}
                </button>
              </div>
              <p className="mt-1 text-[11px] text-slate-500">
                Saved locally in SQLite — set once, auto-updated by your daily taps &amp; voice logs
              </p>

              {!editingProfile ? (
                <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs">
                  <div className="rounded-xl bg-slate-50 p-2.5">
                    <span className="text-slate-500">Monthly Income</span>
                    <p className="font-bold text-slate-900">
                      {formatInr(snapshot.profile.monthly_income_inr)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-2.5">
                    <span className="text-slate-500">Rent &amp; Fixed Bills</span>
                    <p className="font-bold text-slate-900">
                      {formatInr(snapshot.profile.fixed_bills_inr)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-2.5">
                    <span className="text-slate-500">Existing EMIs</span>
                    <p className="font-bold text-slate-900">
                      {formatInr(snapshot.profile.existing_emis_inr)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-2.5">
                    <span className="text-slate-500">Starting Savings</span>
                    <p className="font-bold text-slate-900">
                      {formatInr(snapshot.profile.current_savings_inr)}
                    </p>
                  </div>
                </div>
              ) : (
                <div className="mt-3 grid grid-cols-2 gap-2.5">
                  <label className="col-span-2 block">
                    <span className="text-[11px] font-medium text-slate-600">Your Name</span>
                    <input
                      type="text"
                      value={profileForm.name}
                      onChange={(e) => setProfileForm({ ...profileForm, name: e.target.value })}
                      className="mt-0.5 w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs"
                    />
                  </label>
                  <label className="block">
                    <span className="text-[11px] font-medium text-slate-600">Monthly Income (₹)</span>
                    <input
                      type="number"
                      value={profileForm.monthly_income_inr}
                      onChange={(e) =>
                        setProfileForm({
                          ...profileForm,
                          monthly_income_inr: Number(e.target.value) || 0,
                        })
                      }
                      className="mt-0.5 w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs"
                    />
                  </label>
                  <label className="block">
                    <span className="text-[11px] font-medium text-slate-600">Rent &amp; Bills (₹)</span>
                    <input
                      type="number"
                      value={profileForm.fixed_bills_inr}
                      onChange={(e) =>
                        setProfileForm({
                          ...profileForm,
                          fixed_bills_inr: Number(e.target.value) || 0,
                        })
                      }
                      className="mt-0.5 w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs"
                    />
                  </label>
                  <label className="block">
                    <span className="text-[11px] font-medium text-slate-600">Existing EMIs (₹)</span>
                    <input
                      type="number"
                      value={profileForm.existing_emis_inr}
                      onChange={(e) =>
                        setProfileForm({
                          ...profileForm,
                          existing_emis_inr: Number(e.target.value) || 0,
                        })
                      }
                      className="mt-0.5 w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs"
                    />
                  </label>
                  <label className="block">
                    <span className="text-[11px] font-medium text-slate-600">Bank Savings (₹)</span>
                    <input
                      type="number"
                      value={profileForm.current_savings_inr}
                      onChange={(e) =>
                        setProfileForm({
                          ...profileForm,
                          current_savings_inr: Number(e.target.value) || 0,
                        })
                      }
                      className="mt-0.5 w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs"
                    />
                  </label>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleSaveProfile()}
                    className="col-span-2 mt-1 rounded-xl bg-indigo-600 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                  >
                    Save Setup Forever
                  </button>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right: Live Health + Daily Logged Feed */}
        <div className="min-w-0 space-y-4 lg:col-span-7">
          {snapshot && (
            <>
              <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <RiskPill level={snapshot.money_health.risk_level} />
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        speakOut(
                          `${snapshot.money_health.headline}. ${snapshot.money_health.plain_summary}`,
                          langConfig.locale
                        )
                      }
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Volume2 className="h-3.5 w-3.5 text-indigo-600" />
                      Listen
                    </button>
                    <EngineTag
                      engine={snapshot.money_health.engine_used}
                      version={snapshot.money_health.model_version}
                    />
                  </div>
                </div>

                <h3 className="mt-4 text-xl font-bold text-slate-900">
                  {snapshot.money_health.headline}
                </h3>
                <p className="mt-1 text-sm text-slate-600">
                  {snapshot.money_health.plain_summary}
                </p>

                <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-[11px] text-slate-500">Cash Buffer</p>
                    <p className="mt-1 text-base font-bold text-slate-900">
                      {snapshot.money_health.cash_buffer_days} days
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-[11px] text-slate-500">Logged Spend</p>
                    <p className="mt-1 text-base font-bold text-rose-700">
                      {formatInr(snapshot.total_logged_expenses_inr)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-[11px] text-slate-500">Extra Income</p>
                    <p className="mt-1 text-base font-bold text-emerald-700">
                      {formatInr(snapshot.total_logged_income_inr)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-[11px] text-slate-500">Monthly Surplus</p>
                    <p className="mt-1 text-base font-bold text-slate-900">
                      {formatInr(snapshot.money_health.monthly_surplus_inr)}
                    </p>
                  </div>
                </div>

                <div className="mt-5">
                  <ReasonList items={snapshot.money_health.reasons} />
                </div>
              </div>

              {/* Recent Daily Entries */}
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                    Today &amp; This Month&apos;s Logged Entries
                  </h4>
                  {snapshot.entries.length > 0 && (
                    <button
                      type="button"
                      onClick={() =>
                        void (async () => {
                          const s = await resetDailyEntries(language);
                          setSnapshot(s);
                        })()
                      }
                      className="inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-rose-600"
                    >
                      <RotateCcw className="h-3 w-3" />
                      Reset Month
                    </button>
                  )}
                </div>

                {snapshot.entries.length === 0 ? (
                  <p className="mt-3 text-xs text-slate-500">
                    No entries logged yet. Tap any quick button or speak/type an expense above!
                  </p>
                ) : (
                  <div className="mt-3 space-y-2">
                    {snapshot.entries.map((entry) => (
                      <div
                        key={entry.id}
                        className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3 py-2"
                      >
                        <div>
                          <p className="text-xs font-semibold text-slate-900">
                            {entry.category} — <span className="font-normal text-slate-600">{entry.note}</span>
                          </p>
                          <p className="text-[10px] text-slate-400">{entry.source}</p>
                        </div>
                        <div className="flex items-center gap-2.5">
                          <span
                            className={`text-xs font-bold ${
                              entry.entry_type === "income" ? "text-emerald-700" : "text-rose-700"
                            }`}
                          >
                            {entry.entry_type === "income" ? "+" : "-"}
                            {formatInr(entry.amount_inr)}
                          </span>
                          <button
                            type="button"
                            aria-label="Delete entry"
                            onClick={() =>
                              void (async () => {
                                const s = await deleteDailyEntry(entry.id, language);
                                setSnapshot(s);
                              })()
                            }
                            className="text-slate-400 hover:text-rose-600"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
