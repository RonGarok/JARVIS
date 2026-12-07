"""Local wake-word detection with explicit Windows microphone diagnostics."""
import os
import time
from collections import deque

import numpy as np
from PySide6.QtCore import QThread, Signal

TARGET_RATE = 16000
BLOCK_SECONDS = 0.08
BLOCK_SAMPLES = int(TARGET_RATE * BLOCK_SECONDS)


def _resample_mono(samples: np.ndarray, source_rate: int) -> np.ndarray:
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


def _to_mono(raw: np.ndarray) -> np.ndarray:
    data = np.asarray(raw)
    if data.ndim == 2:
        data = np.mean(data.astype(np.float32), axis=1)
    return np.clip(data, -32768, 32767).astype(np.int16, copy=False)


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
        raise RuntimeError("PortAudio ne détecte aucun périphérique d'entrée.")

    @staticmethod
    def _stream_options(sd, device_index: int, device_info: dict):
        native_rate = int(round(float(device_info.get("default_samplerate", 48000))))
        max_channels = int(device_info.get("max_input_channels", 1))
        hostapis = sd.query_hostapis()
        host_index = int(device_info.get("hostapi", -1))
        host_name = str(hostapis[host_index].get("name", "")) if 0 <= host_index < len(hostapis) else ""
        extra = None
        if "WASAPI" in host_name.upper() and hasattr(sd, "WasapiSettings"):
            try:
                extra = sd.WasapiSettings(auto_convert=True)
            except Exception:
                extra = None

        rates = []
        for rate in (TARGET_RATE, native_rate, 44100, 48000):
            if rate > 0 and rate not in rates:
                rates.append(rate)
        channels = [1]
        if max_channels >= 2:
            channels.append(2)

        for rate in rates:
            for channel_count in channels:
                base = {
                    "device": device_index,
                    "channels": channel_count,
                    "dtype": "int16",
                    "samplerate": rate,
                }
                variants = []
                if extra is not None:
                    with_wasapi = dict(base)
                    with_wasapi["extra_settings"] = extra
                    variants.append(with_wasapi)
                variants.append(base)
                for kwargs in variants:
                    try:
                        sd.check_input_settings(**kwargs)
                        yield kwargs
                    except Exception:
                        continue

    @staticmethod
    def _available_inputs(sd) -> str:
        try:
            rows = []
            for index, device in enumerate(sd.query_devices()):
                if int(device.get("max_input_channels", 0)) > 0:
                    rows.append(
                        f"{index}: {device.get('name')} "
                        f"({device.get('max_input_channels')} entrées)"
                    )
            return "; ".join(rows[:8]) if rows else "aucun périphérique d'entrée détecté"
        except Exception as exc:
            return f"liste des microphones indisponible ({exc})"

    def run(self):
        try:
            import sounddevice as sd
        except Exception as exc:
            self.failed.emit(f"Bibliothèque audio indisponible : {exc}. Réinstallez les dépendances de JARVIS.")
            return

        try:
            from openwakeword.model import Model
            model = Model(
                wakeword_models=[self.model_name],
                inference_framework="onnx",
            )
        except Exception as exc:
            self.failed.emit(f"Initialisation du détecteur « Hey JARVIS » impossible : {exc}")
            return

        try:
            if not self._running or self.isInterruptionRequested():
                return
            device_index, device_info = self._select_device(sd)
            device_name = str(device_info.get("name", "Microphone inconnu"))
            self.status.emit(f"Microphone sélectionné : {device_name}")

            stream = None
            source_rate = None
            channels = None
            errors = []
            for options in self._stream_options(sd, device_index, device_info):
                candidate = None
                try:
                    candidate = sd.InputStream(
                        **options,
                        blocksize=max(1, round(options["samplerate"] * BLOCK_SECONDS)),
                        latency="high",
                    )
                    candidate.start()
                    if not self._running or self.isInterruptionRequested():
                        candidate.stop()
                        candidate.close()
                        return
                    stream = candidate
                    source_rate = int(options["samplerate"])
                    channels = int(options["channels"])
                    break
                except Exception as exc:
                    errors.append(str(exc))
                    try:
                        candidate.close()
                    except Exception:
                        pass

            if stream is None:
                details = errors[-1] if errors else "aucun format audio accepté par le pilote"
                raise RuntimeError(
                    f"Ouverture impossible de « {device_name} » : {details}. "
                    f"Entrées détectées : {self._available_inputs(sd)}"
                )

            block_size = max(1, round(source_rate * BLOCK_SECONDS))
            pre_roll = deque(maxlen=5)
            self.status.emit(
                f"Micro prêt — {device_name} — {source_rate} Hz, {channels} canal(aux)"
            )
            overflow_reported = False
            try:
                while self._running and not self.isInterruptionRequested():
                    if self._paused:
                        time.sleep(0.08)
                        continue

                    raw, overflowed = stream.read(block_size)
                    if overflowed and not overflow_reported:
                        self.status.emit("Microphone : le pilote signale une perte audio")
                        overflow_reported = True
                    chunk = _resample_mono(_to_mono(raw), source_rate)
                    if chunk.size != BLOCK_SAMPLES:
                        chunk = np.pad(chunk[:BLOCK_SAMPLES],
                                       (0, max(0, BLOCK_SAMPLES - chunk.size)))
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
                        if overflowed and not overflow_reported:
                            self.status.emit("Microphone : le pilote signale une perte audio")
                            overflow_reported = True
                        pcm = _resample_mono(_to_mono(audio), source_rate)
                        if pcm.size != BLOCK_SAMPLES:
                            pcm = np.pad(pcm[:BLOCK_SAMPLES],
                                         (0, max(0, BLOCK_SAMPLES - pcm.size)))
                        captured.append(pcm)
                        rms = float(np.sqrt(np.mean(pcm.astype(np.float32) ** 2)))
                        quiet_blocks = quiet_blocks + 1 if rms < 380 else 0
                        if quiet_blocks >= 18 and len(captured) >= 18:
                            break

                    if captured and self._running:
                        self._paused = True
                        self.utterance_ready.emit(
                            np.concatenate(captured).astype("<i2", copy=False).tobytes()
                        )
                        pre_roll.clear()
                        if hasattr(model, "reset"):
                            model.reset()
            finally:
                stream.stop()
                stream.close()
        except Exception as exc:
            self.failed.emit(
                "Accès microphone impossible : "
                f"{exc}. Vérifiez Paramètres Windows > Confidentialité et sécurité > "
                "Microphone : activez l'accès au microphone et l'accès des applications "
                "de bureau. Vérifiez aussi que le micro n'est pas utilisé en mode exclusif."
            )
