"""Local wake-word detection and short utterance capture."""
import time

import numpy as np
from PySide6.QtCore import QThread, Signal


class WakeWordWorker(QThread):
    status = Signal(str)
    activated = Signal()
    utterance_ready = Signal(bytes)
    failed = Signal(str)

    def __init__(self, model_name: str, threshold: float = 0.55, parent=None):
        super().__init__(parent)
        self.model_name = model_name
        self.threshold = threshold
        self._running = True
        self._paused = False

    def stop(self):
        self._running = False
        self.requestInterruption()

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False

    def run(self):
        try:
            import sounddevice as sd
            from openwakeword.model import Model

            self.status.emit("Initialisation du détecteur vocal…")
            model = Model(
                wakeword_models=[self.model_name],
                inference_framework="onnx",
            )
            self.status.emit('En veille — dites « Hey JARVIS »')
            with sd.InputStream(
                samplerate=16000,
                channels=1,
                dtype="int16",
                blocksize=1280,
            ) as stream:
                while self._running and not self.isInterruptionRequested():
                    if self._paused:
                        time.sleep(0.1)
                        continue

                    chunk, _ = stream.read(1280)
                    samples = np.asarray(chunk, dtype=np.int16).reshape(-1)
                    scores = model.predict(samples)
                    score = max(scores.values(), default=0.0)
                    if score < self.threshold:
                        continue

                    self.activated.emit()
                    self.status.emit("Activation détectée — je vous écoute")
                    captured = []
                    quiet_blocks = 0
                    for _ in range(150):  # Maximum 12 seconds
                        if not self._running:
                            break
                        audio, _ = stream.read(1280)
                        captured.append(audio.tobytes())
                        pcm = np.asarray(audio, dtype=np.int16).reshape(-1).astype(np.float32)
                        rms = float(np.sqrt(np.mean(pcm * pcm))) if pcm.size else 0.0
                        quiet_blocks = quiet_blocks + 1 if rms < 450 else 0
                        if quiet_blocks >= 12 and len(captured) >= 12:
                            break

                    if captured and self._running:
                        self.utterance_ready.emit(b"".join(captured))
                        self._paused = True
        except Exception as exc:
            self.failed.emit(
                "Microphone / wake word indisponible : "
                f"{exc}. Vérifiez les dépendances, le microphone et le modèle."
            )
