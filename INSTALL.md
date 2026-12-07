# Installation Windows

## Requirements
- Windows 10/11, 64-bit
- Python 3.11 or 3.12
- A working microphone and speakers
- Internet connection
- An OpenRouter API key

## Install

Open PowerShell in the repository directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set `OPENROUTER_API_KEY`. You can create a key in the OpenRouter dashboard. Never commit the `.env` file or share the key.

## Run

```powershell
python -m jarvis.main
```

JARVIS starts with its holographic window and initializes the local wake-word detector. The default model is `hey_jarvis`, so say **"Hey JARVIS"**. After activation, speak a short French command.

## Voice pipeline

1. **Wake word:** openWakeWord detects "Hey JARVIS" locally.
2. **Transcription:** the captured WAV audio is sent to `fish-audio/transcribe-2-pro:free` through OpenRouter's `/audio/transcriptions` endpoint.
3. **Reasoning and conversation:** the transcript and recent conversation history are sent to `baidu/ernie-5.5-flash-preview:free` through `/chat/completions`.
4. **Speech:** Edge TTS speaks the response using `fr-FR-HenriNeural`.

## Notes

- Wake-word detection runs locally. Microphone audio is not continuously uploaded.
- Audio is sent to the transcription provider only after wake-word activation.
- The transcript and recent conversation are sent to the selected chat model.
- Both OpenRouter models currently have a free endpoint, but free endpoints can have rate limits, temporary unavailability or provider-side restrictions. "Free" does not guarantee uninterrupted service.
- Edge TTS requires an Internet connection. The response text is sent to the speech provider for synthesis.
- If the wake-word model cannot initialize, the UI displays the error instead of silently pretending to listen.
- Use the **COUPER MICRO / ACTIVER MICRO** control to stop or restart microphone access.
- Press Escape to close the application.
- JARVIS 0.3 can converse but cannot yet execute Windows commands or control applications.
