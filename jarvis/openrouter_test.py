"""Check that JARVIS can reach OpenRouter and receive a real model response."""
import sys

import requests

from jarvis.config import (
    CHAT_MODEL,
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
)


def main() -> int:
    if not OPENROUTER_API_KEY:
        print("ERREUR: OPENROUTER_API_KEY absente.")
        print("Ajoute ta clé privée dans le fichier .env à la racine du dépôt.")
        return 2

    print(f"Test OpenRouter — modèle: {CHAT_MODEL}")
    try:
        response = requests.post(
            f"{OPENROUTER_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "X-OpenRouter-Title": "JARVIS",
            },
            json={
                "model": CHAT_MODEL,
                "messages": [
                    {"role": "user", "content": "Réponds uniquement : connexion JARVIS réussie."}
                ],
                "max_tokens": 40,
                "temperature": 0,
            },
            timeout=60,
        )
        response.raise_for_status()
        payload = response.json()
        choices = payload.get("choices") or []
        if not choices:
            print("ERREUR: OpenRouter a répondu sans choix exploitable.")
            print(str(payload)[:700])
            return 3
        answer = choices[0].get("message", {}).get("content", "")
        if isinstance(answer, list):
            answer = "".join(
                item.get("text", "") for item in answer if isinstance(item, dict)
            )
        print(f"OK — HTTP {response.status_code}")
        print(f"Modèle retourné: {payload.get('model', CHAT_MODEL)}")
        print(f"Réponse: {str(answer).strip()}")
        return 0
    except requests.HTTPError as exc:
        print(f"ERREUR HTTP: {exc}")
        if exc.response is not None:
            print(exc.response.text[:1000])
        return 4
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        print(f"ERREUR DE CONNEXION: {exc}")
        return 5


if __name__ == "__main__":
    raise SystemExit(main())
