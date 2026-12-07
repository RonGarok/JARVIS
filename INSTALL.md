# Installation Windows

## Requirements
- Windows 10/11, 64-bit
- Python 3.11 or 3.12
- A working microphone and speakers
- Internet connection
- An OpenAI API key for cloud transcription (Whisper API)

## Install
Open PowerShell in the repository directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set `OPENAI_API_KEY`. Never commit this file or share the key.

## Run
```powershell
python -m jarvis.main
```

JARVIS starts with its holographic window and attempts to initialize the local wake-word detector. The default bundled openWakeWord model is `hey_jarvis`, so say **"Hey JARVIS"**. After activation, speak a short French command. Audio for transcription is sent to the OpenAI Whisper API only after wake-word activation.

## Notes
- Wake-word detection runs locally. The microphone stream is not continuously uploaded.
- Speech transcription requires an OpenAI API key and an Internet connection.
- French speech output uses Edge TTS and also requires an Internet connection. The response text is sent to the speech provider for synthesis.
- If the wake-word model cannot initialize, the UI displays the error instead of silently pretending to listen.
- Use the **COUPER MICRO / ACTIVER MICRO** control to stop or restart microphone access from inside the application.
- Press Escape to close the application.
- v0.2 is an audio prototype. Full conversational reasoning and computer-control modules are planned for later versions.
