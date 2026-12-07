"""Conversational AI worker using the configured OpenRouter model."""
import requests
from PySide6.QtCore import QThread, Signal

from jarvis.config import CHAT_MODEL, OPENROUTER_API_KEY, OPENROUTER_BASE_URL


SYSTEM_PROMPT = """Tu es JARVIS, un assistant vocal personnel fonctionnant sur Windows.
Tu réponds en français par défaut, de façon naturelle, précise et adaptée à la voix.
Tu peux aider sur les connaissances générales, les sciences, l'informatique, la programmation,
la rédaction, l'organisation et le dépannage. Tu n'es pas omniscient : signale clairement
les incertitudes et n'invente jamais une recherche, une information récente ou une action.
Tu n'as pas un accès libre au système. Les seules actions locales disponibles sont celles
explicitement prises en charge par le programme. Ne prétends jamais avoir exécuté une action
si le programme ne l'a pas réellement effectuée. Ne révèle jamais de clés API, secrets ou
données de configuration. Demande une précision si la demande est réellement ambiguë.
"""


class ChatWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)
    connected = Signal(str)

    def __init__(self, conversation: list[dict], parent=None):
        super().__init__(parent)
        self.conversation = conversation

    def run(self):
        if not OPENROUTER_API_KEY:
            self.failed.emit("Clé OPENROUTER_API_KEY manquante. Configurez-la dans le fichier .env.")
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
                    "temperature": 0.55,
                    "max_tokens": 850,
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
                content = "".join(item.get("text", "") for item in content if isinstance(item, dict))
            answer = str(content).strip()
            if not answer:
                self.failed.emit("La réponse du modèle est vide.")
                return
            self.connected.emit(f"OpenRouter OK — {CHAT_MODEL} — HTTP {response.status_code}")
            self.completed.emit(answer)
        except requests.HTTPError as exc:
            detail = exc.response.text[:700] if exc.response is not None else ""
            self.failed.emit(f"Erreur OpenRouter ({exc}). {detail}")
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            self.failed.emit(f"Erreur du moteur conversationnel : {exc}")
