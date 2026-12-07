"""Conversational AI worker with a small, allowlisted set of Windows tools."""
import json

import requests
from PySide6.QtCore import QThread, Signal

from jarvis.config import CHAT_MODEL, OPENROUTER_API_KEY, OPENROUTER_BASE_URL
from jarvis.core.terminal import describe_assistant_action, execute_assistant_action


SYSTEM_PROMPT = """Tu es JARVIS, un assistant vocal personnel fonctionnant sur Windows.
Tu réponds en français par défaut, de façon naturelle, précise et adaptée à la voix.
Tu peux aider sur les connaissances générales, les sciences, l'informatique, la programmation,
la rédaction, l'organisation et le dépannage.

Tu peux effectuer certaines actions Windows avec l'outil windows_action lorsqu'elles sont
utiles à la demande : consulter les informations système, réseau, disques, processus,
batterie, lister un dossier du profil utilisateur, ouvrir quelques applications autorisées
ou ouvrir une adresse HTTP/HTTPS. Utilise l'outil au lieu de prétendre avoir agi.
Tu ne peux pas exécuter de commande PowerShell arbitraire, supprimer/modifier des fichiers,
installer des logiciels, changer les paramètres de sécurité, contourner les permissions,
ni élever tes privilèges. N'essaie jamais de contourner ces limites.
Demande une précision si la cible ou l'action est ambiguë. N'appelle pas un outil sans
raison pertinente. Ne révèle jamais de clés API, secrets ou données de configuration.
Signale clairement les incertitudes et n'invente jamais une action accomplie.
"""

TOOLS = [{
    "type": "function",
    "function": {
        "name": "windows_action",
        "description": (
            "Effectue une action Windows autorisée via le moteur PowerShell de JARVIS. "
            "Ne l'utilise que si l'utilisateur demande réellement cette action."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "system_info", "network_info", "process_list", "disk_info",
                        "battery_info", "top_memory_processes", "open_app", "open_url",
                        "list_files"
                    ]
                },
                "app": {
                    "type": "string",
                    "enum": ["calculator", "notepad", "explorer", "task_manager", "settings"]
                },
                "url": {"type": "string"},
                "path": {"type": "string"}
            },
            "required": ["action"],
            "additionalProperties": False
        }
    }
}]


class ChatWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)
    connected = Signal(str)
    activity = Signal(str)

    def __init__(self, conversation: list[dict], parent=None):
        super().__init__(parent)
        self.conversation = conversation

    def _post(self, messages: list[dict], with_tools: bool):
        body = {
            "model": CHAT_MODEL,
            "messages": messages,
            "temperature": 0.45,
            "max_tokens": 850,
        }
        if with_tools:
            body["tools"] = TOOLS
            body["tool_choice"] = "auto"
        return requests.post(
            f"{OPENROUTER_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "X-OpenRouter-Title": "JARVIS",
            },
            json=body,
            timeout=120,
        )

    @staticmethod
    def _message_text(message: dict) -> str:
        content = message.get("content", "")
        if isinstance(content, list):
            content = "".join(
                item.get("text", "") for item in content if isinstance(item, dict)
            )
        return str(content).strip()

    def run(self):
        if not OPENROUTER_API_KEY:
            self.failed.emit("Clé OPENROUTER_API_KEY manquante. Configurez-la dans le fichier .env.")
            return

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(self.conversation[-20:])
        try:
            response = self._post(messages, with_tools=True)
            if response.status_code in (400, 404, 422):
                # Some model/provider routes do not expose tool calling.
                self.activity.emit("Outils Windows indisponibles sur cette route IA ; réponse simple.")
                response = self._post(messages, with_tools=False)
            response.raise_for_status()
            payload = response.json()
            choices = payload.get("choices") or []
            if not choices:
                self.failed.emit("Le modèle n'a renvoyé aucune réponse.")
                return

            message = choices[0].get("message") or {}
            tool_calls = message.get("tool_calls") or []
            if tool_calls:
                tool_calls = tool_calls[:3]
                assistant_message = dict(message)
                assistant_message["role"] = "assistant"
                assistant_message["tool_calls"] = tool_calls
                messages.append(assistant_message)
                for call in tool_calls:
                    function = call.get("function") or {}
                    name = function.get("name", "")
                    call_id = call.get("id", "")
                    try:
                        args = function.get("arguments", "{}")
                        if isinstance(args, str):
                            args = json.loads(args)
                        if name != "windows_action" or not isinstance(args, dict):
                            result = "Action refusée : outil ou paramètres non autorisés."
                        else:
                            action = str(args.get("action", ""))
                            self.activity.emit(describe_assistant_action(action, args))
                            result = execute_assistant_action(action, args)
                            self.activity.emit("Résultat : " + " ".join(result.split())[:130])
                    except (ValueError, TypeError) as exc:
                        result = f"Paramètres d'action invalides : {exc}"
                    messages.append({
                        "role": "tool",
                        "tool_call_id": call_id,
                        "content": str(result)[:3500],
                    })

                response = self._post(messages, with_tools=False)
                response.raise_for_status()
                payload = response.json()
                choices = payload.get("choices") or []
                if not choices:
                    self.failed.emit("L'action a été exécutée, mais le modèle n'a pas rédigé de réponse.")
                    return
                message = choices[0].get("message") or {}

            answer = self._message_text(message)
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
