# J.A.R.V.I.S. — Roadmap

## v0.1 — Desktop shell
- [x] Windows desktop application shell (PySide6 / Qt Quick)
- [x] Holographic visual identity and startup animation
- [x] Explicit application states
- [x] Background-capable architecture foundation

## v0.2 — Voice foundation
- [x] Local wake-word detection using openWakeWord
- [x] Capture a short utterance after activation
- [x] French speech output using Edge TTS
- [x] Visible microphone / listening / processing states
- [x] Graceful handling of missing keys, devices and network errors

## v0.3 — Conversational AI
- [x] OpenRouter provider integration
- [x] Fish Audio transcription endpoint
- [x] ERNIE 5.5 Flash Preview chat completion
- [x] Short multi-turn conversation history
- [x] Configurable model IDs and French system prompt
- [ ] Runtime tests on Windows and real microphone
- [ ] Verify French transcription quality and free-tier availability

## v0.4 — Windows actions
- [ ] Allowlisted application launching and read-only system information
- [ ] Confirmation before consequential actions
- [ ] Auditable action log
- [ ] No unrestricted shell execution by the model

## Privacy and safety principles
- Wake-word inference stays on-device.
- No continuous audio upload.
- Only post-activation utterances are sent for transcription.
- Transcripts and recent conversation context are sent to OpenRouter for model inference.
- API keys stay in the local `.env` file.
- The model cannot execute arbitrary Windows commands.
