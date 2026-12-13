"""Application configuration and MLOps resilience thresholds."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_ROOT = Path(os.environ.get("FINSHIELD_STATE_DIR", str(BASE_DIR)))
DATA_DIR = STATE_ROOT / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
VOICE_DIR = DATA_DIR / "voice_recordings"
ARTIFACTS_DIR = STATE_ROOT / "artifacts"
WHISPER_CACHE_DIR = Path(
    os.environ.get("FINSHIELD_WHISPER_DIR", str(BASE_DIR / "artifacts" / "whisper_models"))
)
DB_PATH = DATA_DIR / "finshield_audit.db"
MLFLOW_TRACKING_DIR = STATE_ROOT / "mlruns"
REGISTRY_STATE_PATH = ARTIFACTS_DIR / "registry_state.json"

DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
VOICE_DIR.mkdir(parents=True, exist_ok=True)
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
WHISPER_CACHE_DIR.mkdir(parents=True, exist_ok=True)
MLFLOW_TRACKING_DIR.mkdir(parents=True, exist_ok=True)

# MLOps thresholds
PSI_WARNING_THRESHOLD = 0.15
PSI_CRITICAL_THRESHOLD = 0.25
MAX_UNCERTAINTY_ENTROPY = 0.65
CIRCUIT_BREAKER_FAILURE_THRESHOLD = 3
CIRCUIT_BREAKER_COOLDOWN_SECONDS = 45

# Everyday Indian personal finance guardrails (fallback & safety net)
SAFE_EMI_RATIO = 0.35
CAUTION_EMI_RATIO = 0.45
SAFE_BUFFER_DAYS = 15
CAUTION_BUFFER_DAYS = 7
