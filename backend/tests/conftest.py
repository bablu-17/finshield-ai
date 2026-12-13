"""Ensure backend root is on sys.path and isolate test storage from live app data."""

import os
import sys
import tempfile
from pathlib import Path

_TEST_STATE_DIR = tempfile.mkdtemp(prefix="finshield_pytest_")
os.environ["FINSHIELD_STATE_DIR"] = _TEST_STATE_DIR

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))
