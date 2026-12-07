"""Qt controller joining the UI, wake-word, transcription and speech output."""
from datetime import datetime

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from jarvis.audio.transcription import TranscriptionWorker
from jarvis.audio.tts import SpeechSynthesisWorker
from jarvis.audio.wakeword import WakeWordWorker
from jarvis.config import (
    OPENAI_API_KEY,
    TTS_VOICE,
    WAKEWORD_MODEL,
    WAKEWORD_THRESHOLD,
)


class AssistantController(QObject):
    statusChanged = Signal()
    stateChanged = Signal()
    transcriptChanged = Signal()
    responseChanged = Signal()
    listeningChanged = Signal()
    microphoneEnabledChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._status = "Initialisation des systèmes…"
        self._state = "starting"
        self._transcript = ""
        self._response = ""
        self._listening = False
        self._microphone_enabled = False
        self._wake_worker = None
        self._transcription_worker = None
        self._tts_worker = None

        self._audio_output = QAudioOutput(self)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio_output)
        self._player.playbackStateChanged.connect(self._on_playback_state)

        QTimer.singleShot(1400, self.start_voice_engine)

    @Property(str, notify=statusChanged)
    def status(self):
        return self._status

    @Property(str, notify=stateChanged)
    def state(self):
        return self._state

    @Property(str, notify=transcriptChanged)
    def transcript(self):
        return self._transcript

    @Property(str, notify=responseChanged)
    def response(self):
        return self._response

    @Property(bool, notify=listeningChanged)
    def listening(self):
        return self._listening

    @Property(bool, notify=microphoneEnabledChanged)
    def microphoneEnabled(self):
        return self._microphone_enabled

    def _set_status(self, value: str):
        if self._status != value:
            self._status = value
            self.statusChanged.emit()

    def _set_state(self, value: str):
        if self._state != value:
            self._state = value
            self.stateChanged.emit()

    def _set_listening(self, value: bool):
        if self._listening != value:
            self._listening = value
            self.listeningChanged.emit()

    def _set_microphone_enabled(self, value: bool):
        if self._microphone_enabled != value:
            self._microphone_enabled = value
            self.microphoneEnabledChanged.emit()

    @Slot()
    def start_voice_engine(self):
        if self._wake_worker and self._wake_worker.isRunning():
            return
        self._set_state("standby")
        self._set_status("Démarrage du système vocal…")
        self._set_microphone_enabled(True)
        self._wake_worker = WakeWordWorker(
            WAKEWORD_MODEL,
            WAKEWORD_THRESHOLD,
            self,
        )
        self._wake_worker.status.connect(self._set_status)
        self._wake_worker.activated.connect(self._on_activation)
        self._wake_worker.utterance_ready.connect(self._on_utterance)
        self._wake_worker.failed.connect(self._on_wakeword_error)
        self._wake_worker.start()

    @Slot()
    def toggleMicrophone(self):
        if self._microphone_enabled:
            if self._wake_worker and self._wake_worker.isRunning():
                self._wake_worker.stop()
                self._wake_worker.wait(2000)
            self._set_microphone_enabled(False)
            self._set_listening(False)
            self._set_state("standby")
            self._set_status("Microphone désactivé.")
        else:
            self.start_voice_engine()

    @Slot()
    def _on_activation(self):
        self._set_state("listening")
        self._set_listening(True)
        self._set_status("Je vous écoute…")

    @Slot(bytes)
    def _on_utterance(self, audio: bytes):
        self._set_state("processing")
        self._set_listening(False)
        self._set_status("Transcription de votre commande…")
        self._transcription_worker = TranscriptionWorker(
            audio, OPENAI_API_KEY, self
        )
        self._transcription_worker.completed.connect(self._on_transcription)
        self._transcription_worker.failed.connect(self._on_audio_error)
        self._transcription_worker.start()

    @Slot(str)
    def _on_transcription(self, text: str):
        self._transcript = text
        self.transcriptChanged.emit()
        self._response = self._make_v02_response(text)
        self.responseChanged.emit()
        self._set_state("speaking")
        self._set_status("Préparation de la réponse vocale…")
        self._speak(self._response)

    def _make_v02_response(self, text: str) -> str:
        normalized = text.lower().strip()
        if any(word in normalized for word in ("bonjour", "salut", "bonsoir")):
            return "Bonjour. JARVIS est opérationnel. Je vous écoute."
        if "heure" in normalized:
            return f"Il est {datetime.now().strftime('%H heures %M')}."
        if "qui es-tu" in normalized or "qui êtes-vous" in normalized:
            return (
                "Je suis JARVIS, votre assistant personnel. "
                "Mon moteur conversationnel complet arrive dans la prochaine version."
            )
        return (
            f"J'ai bien reçu votre demande : {text}. "
            "La reconnaissance vocale fonctionne. "
            "Mon intelligence conversationnelle complète sera intégrée en version 0.3."
        )

    def _speak(self, text: str):
        self._tts_worker = SpeechSynthesisWorker(text, TTS_VOICE, self)
        self._tts_worker.audio_ready.connect(self._play_audio)
        self._tts_worker.failed.connect(self._on_tts_error)
        self._tts_worker.start()

    @Slot(str)
    def _play_audio(self, path: str):
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.play()

    @Slot()
    def _on_playback_state(self, state):
        if state == QMediaPlayer.PlaybackState.StoppedState:
            if self._wake_worker and self._microphone_enabled:
                self._wake_worker.resume()
            self._set_state("standby")
            if self._microphone_enabled:
                self._set_status('En veille — dites « Hey JARVIS »')

    @Slot(str)
    def _on_wakeword_error(self, message: str):
        self._set_microphone_enabled(False)
        self._set_listening(False)
        self._set_state("error")
        self._set_status(message)

    @Slot(str)
    def _on_audio_error(self, message: str):
        if self._wake_worker and self._microphone_enabled:
            self._wake_worker.resume()
        self._set_listening(False)
        self._set_state("error")
        self._set_status(message)

    @Slot(str)
    def _on_tts_error(self, message: str):
        if self._wake_worker and self._microphone_enabled:
            self._wake_worker.resume()
        self._set_state("standby")
        self._set_status(message)

    @Slot()
    def stop(self):
        if self._wake_worker and self._wake_worker.isRunning():
            self._wake_worker.stop()
            self._wake_worker.wait(2000)
        self._set_microphone_enabled(False)
        self._player.stop()
