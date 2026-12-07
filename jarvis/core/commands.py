"""Small, explicit allowlist of local French voice commands."""
import subprocess
import sys
import unicodedata
from datetime import datetime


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
    subprocess.Popen([executable], shell=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return True


def handle_local_command(transcript: str) -> str | None:
    """Return a French response for a known command; None delegates to ERNIE."""
    command = _normalize(transcript)
    now = datetime.now()

    if any(phrase in command for phrase in ("quelle heure", "donne moi l heure", "il est quelle heure")):
        return f"Il est {now:%H} heures {now:%M}."

    if any(phrase in command for phrase in ("quelle date", "on est quel jour", "quel jour sommes nous", "quelle est la date")):
        return f"Nous sommes {DAYS[now.weekday()]} {now.day} {MONTHS[now.month - 1]} {now.year}."

    if command in ("bonjour", "salut", "bonsoir", "coucou"):
        return "Bonjour. Je suis opérationnel et prêt à vous aider."

    if any(phrase in command for phrase in ("qui es tu", "qui etes vous", "presente toi")):
        return "Je suis JARVIS, votre assistant vocal personnel. Je peux répondre à vos questions et effectuer quelques commandes simples."

    if any(phrase in command for phrase in ("aide", "quelles commandes", "que peux tu faire", "commandes disponibles")):
        return "Pour commencer, demandez-moi l'heure ou la date, demandez-moi de me présenter, ou dites-moi d'ouvrir le bloc-notes ou la calculatrice."

    if any(phrase in command for phrase in ("ouvre le bloc notes", "ouvre bloc notes", "lance le bloc notes", "ouvre le bloc-note", "ouvre le bloc-notes")):
        try:
            if _launch_windows_app("notepad.exe"):
                return "J'ouvre le bloc-notes."
            return "Cette commande est disponible uniquement sur Windows."
        except OSError:
            return "Je n'ai pas réussi à ouvrir le bloc-notes."

    if any(phrase in command for phrase in ("ouvre la calculatrice", "ouvre calculatrice", "lance la calculatrice", "lance calculatrice")):
        try:
            if _launch_windows_app("calc.exe"):
                return "J'ouvre la calculatrice."
            return "Cette commande est disponible uniquement sur Windows."
        except OSError:
            return "Je n'ai pas réussi à ouvrir la calculatrice."

    return None
