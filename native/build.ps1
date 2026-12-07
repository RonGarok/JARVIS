$ErrorActionPreference = "Stop"
# Run in an x64 Native Tools Command Prompt for Visual Studio, from repository root.
New-Item -ItemType Directory -Force -Path "native\build" | Out-Null
cl.exe /nologo /O2 /W4 /DUNICODE /D_UNICODE "native\overlay.c" /link /SUBSYSTEM:WINDOWS user32.lib gdi32.lib ws2_32.lib /OUT:"native\build\JARVISOverlay.exe"
if ($LASTEXITCODE -ne 0) { throw "Compilation de l'overlay C échouée." }
Write-Host "Overlay compilé : native\build\JARVISOverlay.exe" -ForegroundColor Green
