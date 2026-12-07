"""Conversational AI worker using ERNIE through OpenRouter."""
import requests
from PySide6.QtCore import QThread, Signal

from jarvis.config import CHAT_MODEL, OPENROUTER_API_KEY, OPENROUTER_BASE_URL


SYSTEM_PROMPT = """Tu es JARVIS, un assistant vocal personnel sur Windows.
Tu t'exprimes toujours en français, sauf demande explicite contraire.
Réponds naturellement, clairement et de façon concise pour une réponse vocale.
Tiens compte de l'historique fourni. Si une demande est ambiguë, pose une seule
question de clarification. N'affirme jamais avoir effectué une action sur Windows
si aucun outil autorisé ne l'a réellement exécutée. Tu ne disposes pas encore
d'outils de contrôle du système : explique-le simplement si on te le demande.
Ne révèle pas de secrets, de clés API ni de données de configuration.
"""


class ChatWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, conversation: list[dict], parent=None):
        super().__init__(parent)
        self.conversation = conversation

    def run(self):
        if not OPENROUTER_API_KEY:
            self.failed.emit(
                "Clé OPENROUTER_API_KEY manquante. Configurez-la dans le fichier .env."
            )
            return

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(self.conversation[-20:])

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
                    "messages": messages,
                    "temperature": 0.6,
                    "max_tokens": 700,
                },
                timeout=120,
            )
            response.raise_for_status()
            payload = response.json()
            choices = payload.get("choices") or []
            if not choices:
                self.failed.emit("Le modèle n'a renvoyé aucune réponse.")
                return

            content = choices[0].get("message", {}).get("content", "")
            if isinstance(content, list):
                content = "".join(
                    item.get("text", "")
                    for item in content
                    if isinstance(item, dict)
                )
            answer = str(content).strip()
            if not answer:
                self.failed.emit("La réponse du modèle est vide.")
                return
            self.completed.emit(answer)
        except requests.HTTPError as exc:
            detail = ""
            if exc.response is not None:
                detail = exc.response.text[:700]
            self.failed.emit(f"Erreur OpenRouter ({exc}). {detail}")
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            self.failed.emit(f"Erreur du moteur conversationnel : {exc}")
