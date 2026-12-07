"""Configuration loading for JARVIS."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

APP_NAME = "J.A.R.V.I.S."
APP_VERSION = "0.2.0"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
WAKEWORD_MODEL = os.getenv("JARVIS_WAKEWORD_MODEL", "hey_jarvis").strip()
TTS_VOICE = os.getenv("JARVIS_TTS_VOICE", "fr-FR-HenriNeural").strip()

try:
    WAKEWORD_THRESHOLD = float(os.getenv("JARVIS_WAKEWORD_THRESHOLD", "0.55"))
except ValueError:
    WAKEWORD_THRESHOLD = 0.55
WAKEWORD_THRESHOLD = min(0.99, max(0.05, WAKEWORD_THRESHOLD))
