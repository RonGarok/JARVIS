# J.A.R.V.I.S.

**Personal Windows voice assistant** — Python, PySide6 / Qt Quick, local wake-word detection and cloud AI services.

## Current release: 0.3.0

- **v0.1:** holographic Windows desktop shell, animated startup sequence and explicit assistant states.
- **v0.2:** local "Hey JARVIS" wake-word detection, microphone capture and French speech output.
- **v0.3:** Fish Audio transcription and ERNIE 5.5 Flash Preview conversations through OpenRouter, with short multi-turn conversation history.

## Quick start

See [INSTALL.md](INSTALL.md) for the full Windows setup. In short:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Add OPENROUTER_API_KEY to .env
python -m jarvis.main
```

## Privacy

The wake-word detector runs locally. JARVIS does not continuously upload microphone audio. After activation, a short recording is sent to Fish Audio through OpenRouter for transcription. The recognized text and recent conversation history are sent to ERNIE through OpenRouter. Speech output uses Edge TTS. The local `.env` file contains the API key and must never be committed.

## Scope

JARVIS 0.3 is a conversational voice prototype. It does not yet execute Windows commands or control applications. Windows automation with explicit permissions is planned for v0.4.
