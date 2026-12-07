"""Qt controller joining the native UI, voice pipeline and local services."""
from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from jarvis.ai.chat import ChatWorker
from jarvis.audio.transcription import TranscriptionWorker
from jarvis.audio.tts import SpeechSynthesisWorker
from jarvis.audio.wakeword import WakeWordWorker
from jarvis.config import TTS_VOICE, WAKEWORD_MODEL, WAKEWORD_THRESHOLD
from jarvis.core.commands import handle_local_command
from jarvis.core.terminal import PowerShellWorker
from jarvis.system_metrics import SystemMetrics


class AssistantController(QObject):
    statusChanged = Signal()
    stateChanged = Signal()
    transcriptChanged = Signal()
    responseChanged = Signal()
    listeningChanged = Signal()
    microphoneEnabledChanged = Signal()
    metricsChanged = Signal()
    shellOutputChanged = Signal()
    bootLog = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._status = "Initialisation des systèmes…"
        self._state = "starting"
        self._transcript = ""
        self._response = ""
        self._listening = False
        self._microphone_enabled = False
        self._conversation = []
        self._wake_worker = None
        self._transcription_worker = None
        self._chat_worker = None
        self._startup_worker = None
        self._tts_worker = None
        self._shell_worker = None
        self._startup_greeting_started = False
        self._metrics = SystemMetrics()
        self._metrics_text = "N/D;N/D;N/D;N/D;N/D;N/D"
        self._shell_output = "Console PowerShell prête. Commandes exécutées sans élévation."

        self._audio_output = QAudioOutput(self)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio_output)
        self._player.playbackStateChanged.connect(self._on_playback_state)

        self._metrics_timer = QTimer(self)
        self._metrics_timer.setInterval(1500)
        self._metrics_timer.timeout.connect(self._update_metrics)
        self._metrics_timer.start()
        QTimer.singleShot(300, self._update_metrics)
        QTimer.singleShot(900, self.start_voice_engine)
        QTimer.singleShot(1700, self.startup_greeting)
        # Decorative interface messages are deliberately labelled as visual-only.
        QTimer.singleShot(500, lambda: self.bootLog.emit("[VISUEL] Synchronisation des éléments graphiques"))
        QTimer.singleShot(800, lambda: self.bootLog.emit("[VISUEL] Préparation de l'interface flottante"))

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

    @Property(str, notify=metricsChanged)
    def metricsText(self):
        return self._metrics_text

    @Property(str, notify=shellOutputChanged)
    def shellOutput(self):
        return self._shell_output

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

    def _update_metrics(self):
        try:
            values = self._metrics.snapshot()
            encoded = ";".join(values[key] for key in ("cpu", "gpu", "ram", "disk", "down", "up"))
            if encoded != self._metrics_text:
                self._metrics_text = encoded
                self.metricsChanged.emit()
        except Exception as exc:
            self.bootLog.emit(f"Monitoring indisponible : {exc}")

    @Slot(str)
    def runShellCommand(self, command: str):
        command = command.strip()
        if not command:
            return
        if self._shell_worker and self._shell_worker.isRunning():
            self._set_shell_output("Une commande est déjà en cours. Attendez sa fin.")
            return
        self.bootLog.emit("[SHELL] " + command[:110])
        self._set_shell_output("Exécution PowerShell…")
        self._shell_worker = PowerShellWorker(command, self)
        self._shell_worker.completed.connect(self._on_shell_completed)
        self._shell_worker.start()

    def _set_shell_output(self, value: str):
        if self._shell_output != value:
            self._shell_output = value
            self.shellOutputChanged.emit()

    @Slot(str)
    def _on_shell_completed(self, output: str):
        self._set_shell_output(output)
        first_line = " ".join(output.split())[:125]
        self.bootLog.emit("[SHELL] " + first_line)

    @Slot()
    def start_voice_engine(self):
        if self._wake_worker and self._wake_worker.isRunning():
            return
        self._set_state("standby")
        self._set_status("Démarrage du système vocal…")
        self._set_microphone_enabled(True)
        self._wake_worker = WakeWordWorker(WAKEWORD_MODEL, WAKEWORD_THRESHOLD, self)
        self._wake_worker.status.connect(self._on_wake_status)
        self._wake_worker.activated.connect(self._on_activation)
        self._wake_worker.utterance_ready.connect(self._on_utterance)
        self._wake_worker.failed.connect(self._on_wakeword_error)
        self._wake_worker.start()

    @Slot(str)
    def _on_wake_status(self, message: str):
        self._set_status(message)
        self.bootLog.emit("Micro : " + message)

    @Slot()
    def startup_greeting(self):
        if self._startup_greeting_started:
            return
        self._startup_greeting_started = True
        self._set_state("thinking")
        self._set_status("Génération du message de bienvenue via OpenRouter…")
        self.bootLog.emit("OpenRouter : génération du message de bienvenue")
        self._startup_worker = ChatWorker([{
            "role": "user",
            "content": (
                "Tu viens de démarrer sur le PC de ton utilisateur. "
                "Rédige un message de bienvenue oral en français, naturel et bref "
                "(deux phrases maximum). Présente-toi comme JARVIS, confirme que "
                "le système vocal est lancé et propose ton aide. Ne prétends pas "
                "que des tests matériels non réalisés ont réussi."
            ),
        }], self)
        self._startup_worker.connected.connect(self._on_openrouter_connected)
        self._startup_worker.completed.connect(self._on_startup_greeting)
        self._startup_worker.failed.connect(self._on_startup_greeting_failed)
        self._startup_worker.start()

    @Slot(str)
    def _on_openrouter_connected(self, message: str):
        self.bootLog.emit(message)

    @Slot(str)
    def _on_startup_greeting(self, answer: str):
        self.bootLog.emit("Bienvenue : " + " ".join(answer.split())[:180])
        self._deliver_response(answer)

    @Slot(str)
    def _on_startup_greeting_failed(self, error: str):
        self.bootLog.emit("OpenRouter ERREUR : " + " ".join(error.split())[:105])
        self._deliver_response(
            "Bonjour. JARVIS est démarré. Le service OpenRouter n'est pas disponible "
            "pour le moment, mais je peux tout de même répondre aux commandes locales."
        )
        self._set_status("Message de secours : " + error[:180])

    @Slot()
    def toggleMicrophone(self):
        if self._microphone_enabled:
            if self._wake_worker and self._wake_worker.isRunning():
                self._wake_worker.stop()
                self._wake_worker.wait(2500)
            self._set_microphone_enabled(False)
            self._set_listening(False)
            self._set_state("standby")
            self._set_status("Microphone désactivé.")
            self.bootLog.emit("Micro : désactivé par l'utilisateur")
        else:
            self.bootLog.emit("Micro : réactivation demandée")
            self.start_voice_engine()

    @Slot()
    def _on_activation(self):
        self._set_state("listening")
        self._set_listening(True)
        self._set_status("Je vous écoute…")
        self.bootLog.emit("Audio : mot d'activation reconnu")

    @Slot(bytes)
    def _on_utterance(self, audio: bytes):
        self._set_state("processing")
        self._set_listening(False)
        self._set_status("Transcription avec Fish Audio via OpenRouter…")
        self.bootLog.emit(f"Audio : capture terminée ({len(audio) // 32000:.1f} s)")
        self._transcription_worker = TranscriptionWorker(audio, self)
        self._transcription_worker.completed.connect(self._on_transcription)
        self._transcription_worker.failed.connect(self._on_audio_error)
        self._transcription_worker.start()

    @Slot(str)
    def _on_transcription(self, text: str):
        self._transcript = text
        self.transcriptChanged.emit()
        self.bootLog.emit("Transcription : " + " ".join(text.split())[:150])
        self._conversation.append({"role": "user", "content": text})
        self._conversation = self._conversation[-20:]
        local_response = handle_local_command(text)
        if local_response is not None:
            self._conversation.append({"role": "assistant", "content": local_response})
            self._conversation = self._conversation[-20:]
            self._deliver_response(local_response)
            return
        self._set_state("thinking")
        self._set_status("JARVIS réfléchit avec OpenRouter…")
        self._chat_worker = ChatWorker(self._conversation.copy(), self)
        self._chat_worker.connected.connect(self._on_openrouter_connected)
        self._chat_worker.completed.connect(self._on_chat_response)
        self._chat_worker.failed.connect(self._on_chat_error)
        self._chat_worker.start()

    @Slot(str)
    def _on_chat_response(self, answer: str):
        self.bootLog.emit("OpenRouter : réponse reçue")
        self._conversation.append({"role": "assistant", "content": answer})
        self._conversation = self._conversation[-20:]
        self._deliver_response(answer)

    def _deliver_response(self, answer: str):
        self._response = answer
        self.responseChanged.emit()
        if self._wake_worker and self._wake_worker.isRunning():
            self._wake_worker.pause()
        self._set_state("speaking")
        self._set_status("JARVIS vous répond…")
        self._speak(answer)

    def _speak(self, text: str):
        self._tts_worker = SpeechSynthesisWorker(text, TTS_VOICE, self)
        self._tts_worker.audio_ready.connect(self._play_audio)
        self._tts_worker.failed.connect(self._on_tts_error)
        self._tts_worker.start()

    @Slot(str)
    def _play_audio(self, path: str):
        self.bootLog.emit("Edge TTS : synthèse terminée")
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.play()

    def _resume_microphone(self):
        if self._wake_worker and self._microphone_enabled:
            self._wake_worker.resume()

    def _on_playback_state(self, state):
        if state == QMediaPlayer.PlaybackState.StoppedState:
            self._resume_microphone()
            self._set_state("standby")
            if self._microphone_enabled:
                self._set_status('En veille — dites « Hey JARVIS »')

    @Slot(str)
    def _on_wakeword_error(self, message: str):
        self._set_microphone_enabled(False)
        self._set_listening(False)
        self._set_state("error")
        self._set_status(message)
        self.bootLog.emit("ERREUR MICRO : " + message[:130])

    @Slot(str)
    def _on_audio_error(self, message: str):
        self._resume_microphone()
        self._set_listening(False)
        self._set_state("error")
        self._set_status(message)
        self.bootLog.emit("ERREUR AUDIO : " + message[:130])

    @Slot(str)
    def _on_chat_error(self, message: str):
        if self._conversation and self._conversation[-1]["role"] == "user":
            self._conversation.pop()
        self._resume_microphone()
        self._set_state("error")
        self._set_status(message)
        self.bootLog.emit("ERREUR IA : " + message[:130])

    @Slot(str)
    def _on_tts_error(self, message: str):
        self._resume_microphone()
        self._set_state("standby")
        self._set_status(message)
        self.bootLog.emit("ERREUR TTS : " + message[:130])

    @Slot()
    def stop(self):
        self._metrics_timer.stop()
        if self._wake_worker and self._wake_worker.isRunning():
            self._wake_worker.stop()
            self._wake_worker.wait(2500)
        if self._shell_worker and self._shell_worker.isRunning():
            self._shell_worker.wait(1000)
        self._set_microphone_enabled(False)
        self._player.stop()
