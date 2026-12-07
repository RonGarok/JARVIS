"""Local wake-word detection and robust microphone capture."""
import os
import time
from collections import deque

import numpy as np
from PySide6.QtCore import QThread, Signal

TARGET_RATE = 16000
BLOCK_SECONDS = 0.08
BLOCK_SAMPLES = int(TARGET_RATE * BLOCK_SECONDS)


def _resample_mono(samples: np.ndarray, source_rate: int) -> np.ndarray:
    """Convert mono float/int samples to 16 kHz using linear interpolation."""
    samples = np.asarray(samples).reshape(-1)
    if source_rate == TARGET_RATE:
        return samples.astype(np.int16, copy=False)
    if samples.size == 0:
        return np.empty(0, dtype=np.int16)
    out_len = max(1, round(samples.size * TARGET_RATE / source_rate))
    old_x = np.arange(samples.size, dtype=np.float64)
    new_x = np.linspace(0, samples.size - 1, out_len)
    converted = np.interp(new_x, old_x, samples.astype(np.float64))
    return np.clip(converted, -32768, 32767).astype(np.int16)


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

    @staticmethod
    def _select_device(sd):
        requested = os.getenv("JARVIS_MIC_DEVICE", "").strip()
        devices = sd.query_devices()
        if requested:
            if requested.isdigit():
                index = int(requested)
                device = sd.query_devices(index)
                if int(device.get("max_input_channels", 0)) < 1:
                    raise RuntimeError(f"Le périphérique {index} n'a aucune entrée audio.")
                return index, device
            matches = [
                (i, d) for i, d in enumerate(devices)
                if requested.casefold() in str(d.get("name", "")).casefold()
                and int(d.get("max_input_channels", 0)) > 0
            ]
            if not matches:
                raise RuntimeError(
                    f"Aucun microphone ne correspond à JARVIS_MIC_DEVICE={requested!r}."
                )
            return matches[0]

        default_input = sd.default.device[0]
        if default_input is not None and int(default_input) >= 0:
            device = sd.query_devices(int(default_input))
            if int(device.get("max_input_channels", 0)) > 0:
                return int(default_input), device

        for index, device in enumerate(devices):
            if int(device.get("max_input_channels", 0)) > 0:
                return index, device
        raise RuntimeError("Windows ne signale aucun périphérique d'entrée audio.")

    def run(self):
        try:
            import sounddevice as sd
            from openwakeword.model import Model

            device_index, device_info = self._select_device(sd)
            device_name = str(device_info.get("name", "Microphone inconnu"))
            self.status.emit(f"Microphone : {device_name}")

            try:
                sd.check_input_settings(
                    device=device_index, channels=1, dtype="int16",
                    samplerate=TARGET_RATE,
                )
                source_rate = TARGET_RATE
            except Exception:
                source_rate = int(round(float(device_info.get("default_samplerate", 48000))))
                sd.check_input_settings(
                    device=device_index, channels=1, dtype="int16",
                    samplerate=source_rate,
                )
                self.status.emit(
                    f"Microphone : {device_name} — conversion {source_rate} → 16000 Hz"
                )

            model = Model(
                wakeword_models=[self.model_name],
                inference_framework="onnx",
            )
            block_size = max(1, round(source_rate * BLOCK_SECONDS))
            pre_roll = deque(maxlen=5)
            self.status.emit(f"Micro prêt — « Hey JARVIS » ({device_name})")

            with sd.InputStream(
                device=device_index,
                samplerate=source_rate,
                channels=1,
                dtype="int16",
                blocksize=block_size,
                latency="low",
            ) as stream:
                while self._running and not self.isInterruptionRequested():
                    if self._paused:
                        time.sleep(0.08)
                        continue

                    raw, overflowed = stream.read(block_size)
                    if overflowed:
                        self.status.emit("Microphone : perte audio détectée, reprise du flux")
                    chunk = _resample_mono(raw, source_rate)
                    if chunk.size != BLOCK_SAMPLES:
                        chunk = _resample_mono(chunk, TARGET_RATE)
                        if chunk.size > BLOCK_SAMPLES:
                            chunk = chunk[:BLOCK_SAMPLES]
                        elif chunk.size < BLOCK_SAMPLES:
                            chunk = np.pad(chunk, (0, BLOCK_SAMPLES - chunk.size))
                    pre_roll.append(chunk.copy())

                    scores = model.predict(chunk)
                    score = max(scores.values(), default=0.0)
                    if score < self.threshold:
                        continue

                    self.activated.emit()
                    self.status.emit(f"Activation détectée ({score:.2f}) — je vous écoute")
                    captured = list(pre_roll)
                    quiet_blocks = 0
                    max_blocks = int(12 / BLOCK_SECONDS)
                    for _ in range(max_blocks):
                        if not self._running or self.isInterruptionRequested():
                            break
                        audio, overflowed = stream.read(block_size)
                        if overflowed:
                            self.status.emit("Microphone : flux audio instable")
                        pcm = _resample_mono(audio, source_rate)
                        if pcm.size > BLOCK_SAMPLES:
                            pcm = pcm[:BLOCK_SAMPLES]
                        elif pcm.size < BLOCK_SAMPLES:
                            pcm = np.pad(pcm, (0, BLOCK_SAMPLES - pcm.size))
                        captured.append(pcm)
                        rms = float(np.sqrt(np.mean(pcm.astype(np.float32) ** 2)))
                        quiet_blocks = quiet_blocks + 1 if rms < 380 else 0
                        if quiet_blocks >= 18 and len(captured) >= 18:
                            break

                    if captured and self._running:
                        self.utterance_ready.emit(
                            np.concatenate(captured).astype("<i2", copy=False).tobytes()
                        )
                        self._paused = True
                        pre_roll.clear()
                        if hasattr(model, "reset"):
                            model.reset()
        except Exception as exc:
            self.failed.emit(
                "Microphone indisponible : "
                f"{exc}. Vérifiez les autorisations Windows, le périphérique "
                "et la variable JARVIS_MIC_DEVICE."
            )
