# Installation Windows

## Prérequis
- Windows 10/11 64 bits
- Python 3.11 ou 3.12
- Microphone et haut-parleurs
- Connexion Internet
- Clé API OpenRouter

## Installation

Ouvre PowerShell dans le dossier du dépôt :

```powershell
git pull origin main
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Dans `.env`, renseigne `OPENROUTER_API_KEY`. Ne publie jamais ce fichier.

## Lancement

```powershell
python -m jarvis.main
```

Au démarrage, JARVIS affiche un terminal de diagnostic animé. Il se ferme ensuite et laisse un petit orb flottant. L'orb peut être déplacé avec la souris. Un clic coupe ou réactive le microphone. La touche Échap ferme JARVIS.

## Pipeline vocal

1. openWakeWord détecte localement « Hey JARVIS ».
2. JARVIS enregistre une courte commande.
3. Fish Audio `fish-audio/transcribe-2-pro:free` transcrit l'audio via OpenRouter.
4. Les commandes locales connues sont traitées immédiatement ; les autres sont envoyées à ERNIE `baidu/ernie-5.5-flash-preview:free`.
5. Edge TTS prononce la réponse avec la voix française `fr-FR-HenriNeural`.

## Premières commandes vocales

- « Hey JARVIS, quelle heure est-il ? »
- « Hey JARVIS, quelle est la date ? »
- « Hey JARVIS, aide-moi. »
- « Hey JARVIS, présente-toi. »
- « Hey JARVIS, ouvre le bloc-notes. »
- « Hey JARVIS, ouvre la calculatrice. »

Pour toute autre demande, JARVIS passe par ERNIE et répond en français.

## Notes
- Le microphone reste utilisé localement pour détecter le mot d'activation tant qu'il est activé.
- L'audio n'est envoyé au service de transcription qu'après détection.
- Les services gratuits peuvent appliquer des limites ou être momentanément indisponibles.
- La voix Edge TTS nécessite Internet.
- L'orb devient rouge en cas d'erreur, cyan à l'écoute, ambre pendant le traitement et vert pendant la réponse.
- Le clic sur l'orb coupe ou réactive le microphone ; glisse l'orb pour le déplacer.
- JARVIS ne possède pas d'accès général au système. Seules les commandes locales explicitement listées sont exécutées.
