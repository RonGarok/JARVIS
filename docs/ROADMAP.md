# J.A.R.V.I.S. — Roadmap

## v0.1 — Desktop shell
- [x] Windows desktop application shell (PySide6 / Qt Quick)
- [x] Holographic visual identity and startup animation
- [x] Explicit application states
- [x] Background-capable architecture foundation

## v0.2 — Voice foundation
- [x] Local wake-word detection using openWakeWord
- [x] Capture a short utterance after activation
- [x] French cloud speech-to-text using Whisper API
- [x] French speech output using Edge TTS
- [x] Visible microphone / listening / processing states
- [x] Graceful handling of missing keys, devices and network errors

## v0.3 — AI engine (planned)
- OpenRouter provider abstraction
- Natural multi-turn conversations
- Context management and configurable system prompt

## v0.4 — Windows actions (planned)
- Allowlisted application launching and read-only system information
- Confirmation before consequential actions
- Auditable action log

## Privacy and safety principles
- Wake-word inference stays on-device.
- No continuous audio upload.
- Only post-activation utterances are sent for transcription.
- API keys stay in the local .env file.
- No unrestricted shell execution by the model.
