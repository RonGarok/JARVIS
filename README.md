# J.A.R.V.I.S.

**Personal Windows voice assistant** — Python, PySide6 / Qt Quick, local wake-word detection and French cloud speech services.

## Current release: 0.2.0

- **v0.1:** holographic Windows desktop shell, animated startup sequence and explicit assistant states.
- **v0.2:** local "Hey JARVIS" wake-word detection, short microphone capture, French Whisper transcription and French speech output.

## Quick start

See [INSTALL.md](INSTALL.md) for the full Windows setup. In short:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Add OPENAI_API_KEY to .env
python -m jarvis.main
```

## Privacy

The wake-word detector runs locally. JARVIS does not continuously upload microphone audio. A short recording is sent to the transcription API only after the wake phrase is detected. Speech output uses Edge TTS. See [docs/ROADMAP.md](docs/ROADMAP.md).

## Scope

This is an early prototype, not yet a full conversational agent. OpenRouter integration and richer conversations are planned for v0.3. Windows automation is planned for v0.4.
