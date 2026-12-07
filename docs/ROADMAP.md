# J.A.R.V.I.S. — Roadmap

## v0.1 — Socle Windows
- [x] Application PySide6 / Qt Quick
- [x] Identité visuelle holographique

## v0.2 — Voix
- [x] Détection locale « Hey JARVIS »
- [x] Capture audio courte
- [x] Synthèse vocale française Edge TTS

## v0.3 — Intelligence conversationnelle
- [x] Transcription Fish Audio via OpenRouter
- [x] Raisonnement ERNIE via OpenRouter
- [x] Historique court multi-tours
- [x] Réponses en français

## v0.3.1 — Expérience utilisateur et commandes initiales
- [x] Terminal de démarrage animé qui se ferme
- [x] Orb compact flottant et toujours au premier plan
- [x] Couleur de l'orb liée à l'état de l'assistant
- [x] Clic pour couper / réactiver le microphone
- [x] Déplacement de l'orb
- [x] Commandes locales françaises : heure, date, aide, présentation, Bloc-notes, Calculatrice
- [ ] Tests sur Windows avec un vrai microphone et les services en ligne

## v0.4 — Actions Windows encadrées
- [ ] Ajouter des applications à une liste d'autorisation configurable
- [ ] Confirmation avant les actions sensibles
- [ ] Journal des actions
- [ ] Aucune exécution libre de commandes par le modèle

## Confidentialité
- Détection du mot d'activation sur l'appareil.
- Aucun envoi audio continu.
- Audio envoyé uniquement après activation.
- Transcription et contexte récent envoyés à OpenRouter.
- Clés API conservées dans le fichier local `.env`.
