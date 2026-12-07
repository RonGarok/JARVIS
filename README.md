# J.A.R.V.I.S.

**Assistant vocal Windows** — interface native Win32 en C, moteur vocal et IA en Python.

## Architecture

- **Interface C native** : overlay Windows sans barre de titre, toujours au premier plan.
- **Démarrage immersif** : assombrissement temporaire du bureau, journal lisible, événements réels du backend, puis réduction vers l'orb flottant.
- **Audio** : détection locale « Hey JARVIS », transcription Fish Audio via OpenRouter et synthèse française Edge TTS.
- **IA conversationnelle** : réponses via le modèle OpenRouter configuré dans `.env`, avec historique récent.
- **Overlay natif compact** : suivi CPU, GPU (si exposé par le pilote), RAM, disque et réseau ; journal des actions vocales exécutées par JARVIS.
- **Pont local** : socket TCP limitée à `127.0.0.1:47831`, réservée à l'état, au microphone, aux métriques et au journal.

## Message vocal de bienvenue

Au lancement, JARVIS demande au modèle OpenRouter de générer un court message de bienvenue en français. Le texte est affiché dans le journal de démarrage puis prononcé avec Edge TTS. Si OpenRouter est indisponible, un message local de secours est utilisé. Le détecteur vocal est mis en pause pendant la lecture pour éviter que JARVIS ne se réécoute lui-même.

## Actions Windows pilotées par JARVIS

Il n'y a **aucun champ de saisie de commandes** dans l'overlay. L'utilisateur parle à JARVIS ; le modèle peut demander une action Windows au moteur local, qui l'exécute puis transmet le résultat au modèle pour formuler la réponse. Le panneau affiche les actions et leurs résultats de façon compacte.

Le moteur utilise PowerShell pour les diagnostics Windows et une liste d'actions explicitement autorisées :
- consulter les informations Windows, réseau, disques, batterie et processus ;
- consulter les processus qui utilisent le plus de mémoire ;
- lister le contenu d'un dossier situé dans le profil utilisateur ;
- ouvrir la calculatrice, le Bloc-notes, l'Explorateur, le Gestionnaire des tâches ou les Paramètres ;
- ouvrir une adresse HTTP ou HTTPS valide.

Le modèle ne peut pas envoyer du texte PowerShell arbitraire au système. Les suppressions, modifications de fichiers, installations, changements de sécurité et commandes administrateur ne sont pas exposés comme outils. Pour ajouter une capacité, il faut ajouter et vérifier une action explicite dans `jarvis/core/terminal.py`.

## Microphone Windows

JARVIS n'annonce le microphone comme actif qu'après l'ouverture effective du flux audio. Le backend essaie le périphérique d'entrée Windows par défaut, puis teste plusieurs fréquences et configurations mono/stéréo. Les périphériques WASAPI peuvent utiliser la conversion automatique du pilote.

Si le microphone ne démarre pas :
1. Ouvre **Paramètres Windows > Confidentialité et sécurité > Microphone**.
2. Active **Accès au microphone** et **Autoriser les applications de bureau à accéder au microphone**.
3. Vérifie que le bon microphone est sélectionné comme entrée Windows et qu'aucune autre application ne le monopolise en mode exclusif.
4. Si nécessaire, définis `JARVIS_MIC_DEVICE` dans `.env` avec une partie du nom du périphérique ou son index PortAudio. Le journal de JARVIS affiche les périphériques d'entrée détectés en cas d'échec.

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

Renseigne `OPENROUTER_API_KEY` dans le fichier local `.env`. Ne partage jamais ce fichier.\n\nPour tester réellement la connexion et recevoir une réponse du modèle :\n\n```powershell\npython -m jarvis.openrouter_test\n```\n\nLe test affiche le code HTTP et le modèle ayant répondu, sans afficher la clé API.

## Lancement

Après compilation de l'overlay :

```powershell
python -m jarvis.main
```

Fermer l'overlay ferme aussi le backend.

## Capacités et limites

JARVIS peut répondre aux questions générales prises en charge par le modèle, expliquer, aider à programmer et dépanner. Cela ne signifie pas qu'il sait littéralement tout : ses réponses dépendent du modèle, de sa connexion et de la fraîcheur de ses connaissances. Les recherches web en direct et l'exécution de commandes PowerShell arbitraires ne sont pas intégrées ; seules les actions autorisées dans le moteur local sont disponibles.

## Confidentialité

- Le mot d'activation est détecté localement ; le microphone peut être choisi avec `JARVIS_MIC_DEVICE` dans `.env` (index ou nom partiel).
- Les mesures CPU/RAM/disque/réseau proviennent de psutil ; le GPU dépend des compteurs Windows ou de `nvidia-smi`. Si le pilote ne fournit pas de compteur exploitable, JARVIS affiche `N/D` plutôt qu'une valeur inventée.
- L'audio est envoyé à Fish Audio via OpenRouter après activation.
- Le texte transcrit et l'historique récent sont envoyés au modèle conversationnel via OpenRouter.
- Le texte de bienvenue et les réponses sont transmis à Edge TTS pour la synthèse vocale.
- Le pont local écoute uniquement sur `127.0.0.1` et exige un jeton aléatoire propre à chaque lancement avant d'accepter les échanges avec l'overlay.
- Les actions Windows sont limitées à une liste d'outils contrôlés ; aucune commande PowerShell arbitraire n'est injectée depuis le modèle.
