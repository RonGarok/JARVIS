"""French speech synthesis worker using Edge TTS."""
import asyncio
import tempfile
from pathlib import Path

from PySide6.QtCore import QThread, Signal


class SpeechSynthesisWorker(QThread):
    audio_ready = Signal(str)
    failed = Signal(str)

    def __init__(self, text: str, voice: str, parent=None):
        super().__init__(parent)
        self.text = text
        self.voice = voice

    def run(self):
        try:
            import edge_tts

            async def synthesize():
                target = Path(tempfile.gettempdir()) / "jarvis_response.mp3"
                communicate = edge_tts.Communicate(self.text, self.voice)
                await communicate.save(str(target))
                return str(target)

            path = asyncio.run(synthesize())
            self.audio_ready.emit(path)
        except Exception as exc:
            self.failed.emit(f"Synthèse vocale indisponible : {exc}")
