# J.A.R.V.I.S.

**Assistant vocal Windows** — Python, PySide6 / Qt Quick, détection locale du mot d'activation et services IA en ligne.

## Version actuelle : 0.3.1

- Démarrage avec journal de diagnostic façon terminal, puis fermeture de cette fenêtre.
- Petit orb flottant toujours au premier plan : sa couleur indique l'état de JARVIS.
- Clic sur l'orb pour couper ou réactiver le microphone ; déplacement par glisser-déposer.
- Détection locale de « Hey JARVIS ».
- Transcription avec Fish Audio via OpenRouter.
- Conversations en français avec ERNIE 5.5 Flash Preview via OpenRouter.
- Réponses vocales françaises via Edge TTS.
- Premières commandes locales : heure, date, aide, présentation, ouverture du Bloc-notes et de la Calculatrice.
- Historique court de conversation.

## Installation

Voir [INSTALL.md](INSTALL.md).

```powershell
git pull origin main
pip install -r requirements.txt
python -m jarvis.main
```

La clé `OPENROUTER_API_KEY` doit être définie dans le fichier local `.env`.

## Confidentialité

La détection du mot d'activation s'effectue localement. L'audio n'est envoyé à Fish Audio qu'après activation. Le texte transcrit et l'historique récent sont envoyés à ERNIE via OpenRouter. Edge TTS transmet le texte de la réponse au service vocal. Ne partage jamais le fichier `.env`.

## Limites

JARVIS peut répondre et exécuter les quelques commandes locales explicitement autorisées ci-dessus. Il ne dispose pas d'un accès général au système ni d'une exécution libre de commandes Windows.
