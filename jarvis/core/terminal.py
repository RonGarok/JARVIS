"""Controlled Windows actions executed by JARVIS through PowerShell."""
import os
import subprocess
import sys
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import QThread, Signal


POWERSHELL = "powershell.exe"


def _run_powershell(script: str, timeout: int = 15) -> str:
    if sys.platform != "win32":
        return "Les actions PowerShell sont disponibles uniquement sous Windows."
    try:
        result = subprocess.run(
            [POWERSHELL, "-NoLogo", "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "RemoteSigned", "-Command", script],
            shell=False, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        output = (result.stdout or "").strip()
        error = (result.stderr or "").strip()
        if error:
            output = (output + "\n" + error).strip()
        if not output:
            output = f"Commande terminée (code {result.returncode})."
        return output[:3500] + ("\n… sortie tronquée." if len(output) > 3500 else "")
    except subprocess.TimeoutExpired:
        return "PowerShell a dépassé le délai de 15 secondes."
    except OSError as exc:
        return f"Impossible de démarrer PowerShell : {exc}"


def execute_assistant_action(action: str, arguments: dict | None = None) -> str:
    """Execute only named, reviewed actions. No model-supplied shell strings."""
    arguments = arguments or {}
    if sys.platform != "win32":
        return "Cette action est disponible uniquement sous Windows."

    scripts = {
        "system_info": (
            "Get-CimInstance Win32_OperatingSystem | "
            "Select-Object Caption,Version,OSArchitecture,LastBootUpTime | Format-List"
        ),
        "network_info": (
            "Get-NetIPConfiguration | Select-Object InterfaceAlias, "
            "@{N='IPv4';E={$_.IPv4Address.IPAddress -join ', '}}, "
            "@{N='Passerelle';E={$_.IPv4DefaultGateway.NextHop -join ', '}} | Format-Table -AutoSize"
        ),
        "process_list": (
            "Get-Process | Sort-Object CPU -Descending | Select-Object -First 12 "
            "ProcessName,Id,CPU | Format-Table -AutoSize"
        ),
        "disk_info": (
            "Get-Volume | Where-Object DriveLetter | Select-Object DriveLetter,FileSystemLabel,"
            "@{N='Taille (Go)';E={[math]::Round($_.Size/1GB,1)}},"
            "@{N='Libre (Go)';E={[math]::Round($_.SizeRemaining/1GB,1)}} | Format-Table -AutoSize"
        ),
        "battery_info": (
            "Get-CimInstance Win32_Battery | Select-Object Name,BatteryStatus,EstimatedChargeRemaining | Format-List"
        ),
        "top_memory_processes": (
            "Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 10 "
            "ProcessName,Id,@{N='RAM (Mo)';E={[math]::Round($_.WorkingSet64/1MB,1)}} | Format-Table -AutoSize"
        ),
    }
    if action in scripts:
        return _run_powershell(scripts[action])

    if action == "open_app":
        app = str(arguments.get("app", "")).lower()
        apps = {
            "calculator": "calc.exe",
            "notepad": "notepad.exe",
            "explorer": "explorer.exe",
            "task_manager": "taskmgr.exe",
            "settings": "ms-settings:",
        }
        executable = apps.get(app)
        if not executable:
            return "Application non autorisée. Applications disponibles : calculatrice, Bloc-notes, Explorateur, Gestionnaire des tâches, Paramètres."
        try:
            if executable == "ms-settings:":
                os.startfile(executable)
            else:
                subprocess.Popen([executable], shell=False)
            return f"Application ouverte : {app}."
        except OSError as exc:
            return f"Impossible d'ouvrir {app} : {exc}"

    if action == "open_url":
        url = str(arguments.get("url", "")).strip()
        parsed = urlparse(url)
        if parsed.scheme not in ("https", "http") or not parsed.netloc:
            return "Adresse refusée : seule une adresse HTTP ou HTTPS valide est autorisée."
        webbrowser.open(url, new=2)
        return "Ouverture de l'adresse dans le navigateur demandée."

    if action == "list_files":
        requested = str(arguments.get("path", "")).strip()
        home = Path.home().resolve()
        raw_path = Path(requested).expanduser() if requested else home
        target = (raw_path if raw_path.is_absolute() else home / raw_path).resolve()
        try:
            target.relative_to(home)
        except ValueError:
            return "Accès refusé : JARVIS ne peut lister que les dossiers du profil utilisateur."
        if not target.is_dir():
            return "Le dossier demandé n'existe pas ou n'est pas accessible."
        try:
            entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold()))
            lines = [("[Dossier] " if p.is_dir() else "[Fichier] ") + p.name for p in entries[:35]]
            return f"Contenu de {target}:\n" + ("\n".join(lines) if lines else "Dossier vide.")
        except OSError as exc:
            return f"Lecture du dossier impossible : {exc}"

    return f"Action inconnue ou non autorisée : {action}."


class PowerShellWorker(QThread):
    """Legacy worker kept for compatibility; the overlay no longer accepts typed commands."""
    completed = Signal(str)

    def __init__(self, command: str, parent=None):
        super().__init__(parent)
        self.command = command

    def run(self):
        self.completed.emit(
            "L'exécution de commandes arbitraires depuis l'interface est désactivée. "
            "JARVIS doit sélectionner une action autorisée."
        )


ACTION_LABELS = {
    "system_info": "Lecture des informations Windows",
    "network_info": "Lecture de la configuration réseau",
    "process_list": "Liste des processus Windows",
    "disk_info": "Lecture des volumes et disques",
    "battery_info": "Lecture de l'état de la batterie",
    "top_memory_processes": "Recherche des applications les plus gourmandes en RAM",
    "open_app": "Ouverture d'une application",
    "open_url": "Ouverture d'une adresse web",
    "list_files": "Lecture du contenu d'un dossier utilisateur",
}


def describe_assistant_action(action: str, arguments: dict | None = None) -> str:
    arguments = arguments or {}
    label = ACTION_LABELS.get(action, "Action Windows")
    if action == "open_app":
        return f"{label} : {arguments.get('app', 'application')}"
    if action == "open_url":
        return f"{label} : {str(arguments.get('url', ''))[:70]}"
    if action == "list_files":
        return f"{label} : {str(arguments.get('path') or 'Dossier personnel')[:70]}"
    return label
