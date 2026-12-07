"""Explicit, safe local voice commands for JARVIS."""
import subprocess
import sys
import unicodedata
from datetime import datetime

from jarvis.core.terminal import run_safe_terminal_command

DAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    for prefix in ("hey jarvis", "ok jarvis", "jarvis"):
        value = value.replace(prefix, " ")
    return " ".join(value.split()).strip(" .,!?;:")


def _launch_windows_app(executable: str) -> bool:
    if sys.platform != "win32":
        return False
    subprocess.Popen([executable], shell=False,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return True


def handle_local_command(transcript: str) -> str | None:
    """Handle exact local intents; unknown requests go to OpenRouter."""
    command = _normalize(transcript)
    now = datetime.now()

    if any(p in command for p in ("quelle heure", "donne moi l heure", "il est quelle heure")):
        return f"Il est {now:%H} heures {now:%M}."
    if any(p in command for p in ("quelle date", "on est quel jour", "quel jour sommes nous", "quelle est la date")):
        return f"Nous sommes {DAYS[now.weekday()]} {now.day} {MONTHS[now.month - 1]} {now.year}."
    if command in ("bonjour", "salut", "bonsoir", "coucou"):
        return "Bonjour. Je suis opérationnel et prêt à vous aider."
    if any(p in command for p in ("qui es tu", "qui etes vous", "presente toi")):
        return "Je suis JARVIS, votre assistant vocal personnel. Je peux répondre à vos questions et effectuer des actions locales autorisées."
    if any(p in command for p in ("aide", "quelles commandes", "que peux tu faire", "commandes disponibles")):
        return ("Je peux répondre à vos questions, ouvrir des applications et consulter des informations Windows. "
                "Pour le terminal, demandez par exemple : « terminal, affiche la configuration réseau ».")

    terminal_result = run_safe_terminal_command(command)
    if terminal_result is not None:
        return terminal_result

    app_commands = {
        "ouvre le bloc notes": ("notepad.exe", "J'ouvre le Bloc-notes."),
        "ouvre bloc notes": ("notepad.exe", "J'ouvre le Bloc-notes."),
        "lance le bloc notes": ("notepad.exe", "J'ouvre le Bloc-notes."),
        "ouvre la calculatrice": ("calc.exe", "J'ouvre la calculatrice."),
        "ouvre calculatrice": ("calc.exe", "J'ouvre la calculatrice."),
        "lance la calculatrice": ("calc.exe", "J'ouvre la calculatrice."),
        "ouvre l explorateur": ("explorer.exe", "J'ouvre l'Explorateur de fichiers."),
        "ouvre explorateur": ("explorer.exe", "J'ouvre l'Explorateur de fichiers."),
    }
    if command in app_commands:
        executable, response = app_commands[command]
        try:
            return response if _launch_windows_app(executable) else "Cette commande est disponible uniquement sur Windows."
        except OSError:
            return "Je n'ai pas réussi à ouvrir cette application."
    return None
