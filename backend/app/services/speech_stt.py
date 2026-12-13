"""Server-side offline Speech-to-Text engine using faster-whisper."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import av
import numpy as np

from app.config import WHISPER_CACHE_DIR
from app.schemas import LanguageCode

_WHISPER_MODEL: Any = None


def _get_whisper_model() -> Any:
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        from faster_whisper import WhisperModel

        model_size = os.environ.get("WHISPER_MODEL_SIZE", "base").strip() or "base"
        _WHISPER_MODEL = WhisperModel(
            model_size,
            device="cpu",
            compute_type="int8",
            download_root=str(WHISPER_CACHE_DIR),
        )
    return _WHISPER_MODEL


def _decode_audio_to_16k_mono(audio_path: Path) -> np.ndarray:
    """Decode .webm/.ogg/.wav/.mp3 into 16kHz mono float32 PCM using PyAV."""
    resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
    chunks: list[np.ndarray] = []

    with av.open(str(audio_path), mode="r") as container:
        audio_streams = [s for s in container.streams if s.type == "audio"]
        if not audio_streams:
            return np.zeros(0, dtype=np.float32)

        for frame in container.decode(audio_streams[0]):
            for resampled in resampler.resample(frame):
                arr = resampled.to_ndarray().astype(np.float32).reshape(-1)
                if arr.size > 0:
                    chunks.append(arr)

        for resampled in resampler.resample(None):
            arr = resampled.to_ndarray().astype(np.float32).reshape(-1)
            if arr.size > 0:
                chunks.append(arr)

    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks)


def transcribe_audio_file(
    audio_path: Path,
    language: LanguageCode = "en",
    transcript_hint: str = "",
) -> tuple[str, str]:
    """Transcribe an audio file (.webm/.wav/.ogg/.mp3) locally and return (transcript, engine)."""
    hint = transcript_hint.strip()
    try:
        audio_pcm = _decode_audio_to_16k_mono(audio_path)
        if audio_pcm.size > 0:
            model = _get_whisper_model()
            segments, _ = model.transcribe(
                audio_pcm,
                language=language,
                beam_size=3,
                vad_filter=True,
            )
            text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            if text:
                return text, "faster-whisper-base"
    except Exception:
        if hint:
            return hint, "browser-speech-hint"
        raise

    if hint:
        return hint, "browser-speech-hint"

    raise ValueError(
        "No speech detected in the recorded audio. Please speak clearly into the mic or type below."
    )
