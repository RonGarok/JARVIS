# J.A.R.V.I.S.

**Assistant vocal Windows** — interface native Win32 en C, moteur vocal et IA en Python.

## Architecture

- **Interface C native** : overlay Windows sans barre de titre, toujours au premier plan.
- **Démarrage immersif** : assombrissement temporaire du bureau, journal lisible, événements réels du backend, puis réduction vers l'orb flottant.
- **Audio** : détection locale « Hey JARVIS », transcription Fish Audio via OpenRouter et synthèse française Edge TTS.
- **IA conversationnelle** : réponses via le modèle OpenRouter configuré dans `.env`, avec historique récent.
- **Panneau latéral natif** : suivi CPU, GPU (si exposé par le pilote), RAM, disque et débit réseau ; console PowerShell intégrée.
- **Pont local** : socket TCP limitée à `127.0.0.1:47831`, réservée à l'état, au microphone, aux métriques, au journal et aux commandes de la console.

## Message vocal de bienvenue

Au lancement, JARVIS demande au modèle OpenRouter de générer un court message de bienvenue en français. Le texte est affiché dans le journal de démarrage puis prononcé avec Edge TTS. Si OpenRouter est indisponible, un message local de secours est utilisé. Le détecteur vocal est mis en pause pendant la lecture pour éviter que JARVIS ne se réécoute lui-même.

## Console PowerShell intégrée

Le panneau natif à droite affiche les ressources du PC et propose une console PowerShell. Les commandes sont lancées dans le contexte du compte Windows courant, sans élévation automatique. Les commandes détectées comme potentiellement destructrices déclenchent une confirmation visuelle ; cette confirmation est une précaution ergonomique, pas une sandbox de sécurité. N'exécute que des commandes dont tu comprends l'effet.

La console accepte les commandes PowerShell habituelles, avec une durée maximale de 25 secondes et une sortie plafonnée à 5 000 caractères. Chaque commande est lancée dans un nouveau processus PowerShell : les variables et le dossier courant ne sont donc pas conservés entre deux commandes. Elle peut aussi lancer des programmes installés et des outils en ligne de commande.

Les commandes vocales de diagnostic restent volontairement en lecture seule. Elles peuvent, par exemple :

- afficher la configuration réseau (`ipconfig`) ;
- lister les processus (`tasklist`) ;
- donner le nom du PC et l'utilisateur courant ;
- lister le contenu du dossier courant ;
- afficher les volumes et un résumé de la mémoire ;
- ouvrir le Bloc-notes, la calculatrice ou l'Explorateur.

Exemples de demandes :

- « Hey JARVIS, terminal, affiche la configuration réseau. »
- « Hey JARVIS, terminal, liste les processus. »
- « Hey JARVIS, terminal, affiche les disques. »
- « Hey JARVIS, ouvre la calculatrice. »

**Important :** la console graphique est un vrai PowerShell local. Elle n'est pas exécutée en administrateur et ne contourne pas les autorisations Windows. La détection des commandes destructrices repose sur des motifs simples et ne remplace pas le jugement de l'utilisateur.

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

JARVIS peut répondre aux questions générales prises en charge par le modèle, expliquer, aider à programmer et dépanner. Cela ne signifie pas qu'il sait littéralement tout : ses réponses dépendent du modèle, de sa connexion et de la fraîcheur de ses connaissances. Les recherches web en direct et le contrôle arbitraire de Windows ne sont pas encore intégrés.

## Confidentialité

- Le mot d'activation est détecté localement ; le microphone peut être choisi avec `JARVIS_MIC_DEVICE` dans `.env` (index ou nom partiel).
- Les mesures CPU/RAM/disque/réseau proviennent de psutil ; le GPU dépend des compteurs Windows ou de `nvidia-smi`. Si le pilote ne fournit pas de compteur exploitable, JARVIS affiche `N/D` plutôt qu'une valeur inventée.
- L'audio est envoyé à Fish Audio via OpenRouter après activation.
- Le texte transcrit et l'historique récent sont envoyés au modèle conversationnel via OpenRouter.
- Le texte de bienvenue et les réponses sont transmis à Edge TTS pour la synthèse vocale.
- Le pont local écoute uniquement sur `127.0.0.1` et exige un jeton aléatoire propre à chaque lancement avant d'accepter les commandes de la console.
- Les commandes vocales de diagnostic sont fixes et en lecture seule ; la console PowerShell intégrée est une interface locale distincte.
