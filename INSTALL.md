# Installation Windows

## Prérequis

- Windows 10/11 64 bits
- Python 3.11 ou 3.12
- Visual Studio Build Tools avec **Développement Desktop en C++** et MSVC x64
- Microphone, haut-parleurs et connexion Internet
- Clé API OpenRouter

## 1. Récupérer le projet et installer Python

Dans PowerShell, à la racine du dépôt :

```powershell
git pull origin main
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Ajoute ta clé dans `.env` sous `OPENROUTER_API_KEY=`. Si ton fichier `.env` existe déjà, ne le remplace pas : conserve ta clé.

## 2. Compiler l'interface C

Ouvre **x64 Native Tools Command Prompt for VS** depuis le menu Démarrer de Windows. C'est important : cette console configure automatiquement le compilateur MSVC et l'environnement x64.

Place-toi dans le dossier du dépôt, puis lance :

```powershell
powershell -ExecutionPolicy Bypass -File native\build.ps1
```

Le programme natif sera généré ici :

```text
native\build\JARVISOverlay.exe
```

Le script appelle `cl.exe`, le compilateur C de Microsoft. Il lie les bibliothèques Windows User32, GDI et Winsock.

## 3. Démarrer JARVIS

Dans un terminal où l'environnement Python est activé :

```powershell
python -m jarvis.main
```

Le backend Python gère le microphone, la détection « Hey JARVIS », la transcription, l'IA et la voix. Le programme C dessine uniquement l'interface native et échange l'état avec Python sur localhost.

## Fonctionnement de l'overlay

- Les lignes de démarrage sont dessinées par Win32.
- Après le démarrage, seule une petite sphère reste affichée.
- La couleur indique l'état : cyan à l'écoute, ambre pendant le traitement, vert pendant la réponse, rouge en cas d'erreur.
- Un clic sur la sphère coupe ou réactive le microphone.
- Un glisser-déposer déplace la sphère sans déclencher le clic.
- Fermer l'overlay arrête le backend Python.

## Commandes vocales initiales

- « Hey JARVIS, quelle heure est-il ? »
- « Hey JARVIS, quelle est la date ? »
- « Hey JARVIS, aide-moi. »
- « Hey JARVIS, présente-toi. »
- « Hey JARVIS, ouvre le bloc-notes. »
- « Hey JARVIS, ouvre la calculatrice. »

## Notes

La détection du mot d'activation est locale. L'audio capturé après activation est transmis à Fish Audio via OpenRouter ; le texte et l'historique récent sont transmis à ERNIE ; Edge TTS nécessite Internet. Les modèles gratuits peuvent être limités ou indisponibles.
