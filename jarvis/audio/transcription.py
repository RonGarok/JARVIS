"""Cloud speech-to-text worker (OpenAI Whisper API)."""
import io
import wave

import requests
from PySide6.QtCore import QThread, Signal


class TranscriptionWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, pcm_audio: bytes, api_key: str, parent=None):
        super().__init__(parent)
        self.pcm_audio = pcm_audio
        self.api_key = api_key

    def run(self):
        if not self.api_key:
            self.failed.emit(
                "Clé OPENAI_API_KEY manquante. Configurez-la dans le fichier .env."
            )
            return

        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(16000)
            wav_file.writeframes(self.pcm_audio)
        wav_buffer.seek(0)

        try:
            response = requests.post(
                "https://api.openai.com/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                files={"file": ("jarvis-command.wav", wav_buffer, "audio/wav")},
                data={"model": "whisper-1", "language": "fr"},
                timeout=45,
            )
            response.raise_for_status()
            text = response.json().get("text", "").strip()
            if not text:
                self.failed.emit("Je n'ai pas réussi à comprendre la commande.")
                return
            self.completed.emit(text)
        except requests.RequestException as exc:
            self.failed.emit(f"Erreur de transcription : {exc}")
        except (ValueError, KeyError) as exc:
            self.failed.emit(f"Réponse de transcription invalide : {exc}")
