"""Speech-to-text worker using Fish Audio through OpenRouter."""
import base64
import io
import wave

import requests
from PySide6.QtCore import QThread, Signal

from jarvis.config import (
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    TRANSCRIPTION_MODEL,
)


class TranscriptionWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, pcm_audio: bytes, parent=None):
        super().__init__(parent)
        self.pcm_audio = pcm_audio

    def run(self):
        if not OPENROUTER_API_KEY:
            self.failed.emit(
                "Clé OPENROUTER_API_KEY manquante. Configurez-la dans le fichier .env."
            )
            return

        try:
            wav_buffer = io.BytesIO()
            with wave.open(wav_buffer, "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(16000)
                wav_file.writeframes(self.pcm_audio)

            audio_b64 = base64.b64encode(wav_buffer.getvalue()).decode("ascii")
            response = requests.post(
                f"{OPENROUTER_BASE_URL}/audio/transcriptions",
                headers={
                    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                    "X-OpenRouter-Title": "JARVIS",
                },
                json={
                    "model": TRANSCRIPTION_MODEL,
                    "input_audio": {"data": audio_b64, "format": "wav"},
                    "language": "fr",
                },
                timeout=90,
            )
            response.raise_for_status()
            payload = response.json()
            transcript = payload.get("text", "").strip()
            if not transcript:
                self.failed.emit("Je n'ai pas réussi à comprendre la commande.")
                return
            self.completed.emit(transcript)
        except requests.HTTPError as exc:
            detail = ""
            if exc.response is not None:
                detail = exc.response.text[:500]
            self.failed.emit(
                f"OpenRouter a refusé la transcription ({exc}). {detail}"
            )
        except (requests.RequestException, ValueError, KeyError) as exc:
            self.failed.emit(f"Erreur de transcription OpenRouter : {exc}")
