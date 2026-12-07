# J.A.R.V.I.S.

**Assistant vocal Windows** — interface native Win32 en C, moteur vocal et IA en Python.

## Architecture actuelle

- **Interface C native** : overlay Windows sans barre de titre ni cadre, transparent hors du cercle, toujours au premier plan.
- **Démarrage** : journal de démarrage dessiné directement par Win32, puis réduction vers un petit orb flottant.
- **Interaction** : clic sur l'orb pour couper/réactiver le microphone ; glisser-déposer pour déplacer l'orb.
- **Backend Python** : détection locale « Hey JARVIS », capture micro, transcription Fish Audio via OpenRouter, conversation ERNIE et synthèse Edge TTS française.
- **Communication UI/backend** : socket TCP limitée à localhost (127.0.0.1), utilisée pour l'état et le clic micro.

## Compilation de l'interface C

Prérequis : Visual Studio Build Tools avec la charge de travail **Développement Desktop en C++** (compilateur MSVC x64).

Ouvre **x64 Native Tools Command Prompt for VS**, place-toi à la racine du dépôt, puis exécute :

```powershell
powershell -ExecutionPolicy Bypass -File native\build.ps1
```

Le binaire est créé dans `native\build\JARVISOverlay.exe`.

## Installation du backend Python

Windows 10/11 64 bits, Python 3.11 ou 3.12, microphone, haut-parleurs et connexion Internet :

```powershell
git pull origin main
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Renseigne `OPENROUTER_API_KEY` dans le fichier local `.env`. Ne partage jamais ce fichier.

## Lancement

Après compilation de l'overlay :

```powershell
python -m jarvis.main
```

Le backend Python démarre en arrière-plan et lance l'overlay natif C. Fermer l'overlay ferme aussi le backend.

## Commandes vocales initiales

- « Hey JARVIS, quelle heure est-il ? »
- « Hey JARVIS, quelle est la date ? »
- « Hey JARVIS, aide-moi. »
- « Hey JARVIS, présente-toi. »
- « Hey JARVIS, ouvre le bloc-notes. »
- « Hey JARVIS, ouvre la calculatrice. »

Les autres demandes passent par ERNIE et les réponses sont prononcées en français avec Edge TTS.

## Confidentialité et limites

- Le mot d'activation est détecté localement.
- L'audio est envoyé à Fish Audio uniquement après activation.
- Le texte transcrit et l'historique récent sont envoyés à ERNIE via OpenRouter.
- Edge TTS transmet le texte de la réponse au service vocal.
- Le backend n'exécute que les commandes locales explicitement autorisées.
- Le pont local écoute uniquement sur 127.0.0.1.
