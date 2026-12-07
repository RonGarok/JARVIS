"""Restricted Windows command runner for JARVIS.

Only fixed, read-only commands are exposed. No shell text from the user is
passed to cmd.exe or PowerShell, preventing command injection.
"""
import subprocess
import sys

# Each action maps to a fixed executable and fixed argument list.
COMMANDS = {
    "terminal affiche la configuration reseau": (["ipconfig"], "Configuration réseau"),
    "terminal affiche ipconfig": (["ipconfig"], "Configuration réseau"),
    "terminal liste les processus": (["tasklist"], "Processus Windows"),
    "terminal affiche les processus": (["tasklist"], "Processus Windows"),
    "terminal donne le nom du pc": (["hostname"], "Nom de l'ordinateur"),
    "terminal affiche le nom du pc": (["hostname"], "Nom de l'ordinateur"),
    "terminal quel est mon utilisateur": (["whoami"], "Utilisateur Windows"),
    "terminal affiche l utilisateur": (["whoami"], "Utilisateur Windows"),
    "terminal liste les fichiers": (["cmd.exe", "/d", "/c", "dir"], "Fichiers du dossier courant"),
    "terminal affiche le dossier courant": (["cmd.exe", "/d", "/c", "cd"], "Dossier courant"),
    "terminal affiche les disques": (
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
         "Get-Volume | Select-Object DriveLetter,FileSystemLabel,FileSystem,Size,SizeRemaining | Format-Table -AutoSize"],
        "Volumes disponibles",
    ),
    "terminal affiche la memoire": (
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
         "Get-CimInstance Win32_OperatingSystem | Select-Object @{N='RAM totale (Go)';E={[math]::Round($_.TotalVisibleMemorySize/1MB,1)}},@{N='RAM libre (Go)';E={[math]::Round($_.FreePhysicalMemory/1MB,1)}} | Format-List"],
        "Mémoire système",
    ),
}

ALIASES = {
    "affiche la configuration reseau": "terminal affiche la configuration reseau",
    "affiche ipconfig": "terminal affiche ipconfig",
    "liste les processus": "terminal liste les processus",
    "affiche les processus": "terminal affiche les processus",
    "donne le nom du pc": "terminal donne le nom du pc",
    "affiche le nom du pc": "terminal affiche le nom du pc",
    "quel est mon utilisateur": "terminal quel est mon utilisateur",
    "affiche l utilisateur": "terminal affiche l utilisateur",
    "liste les fichiers": "terminal liste les fichiers",
    "affiche le dossier courant": "terminal affiche le dossier courant",
    "affiche les disques": "terminal affiche les disques",
    "affiche la memoire": "terminal affiche la memoire",
}


def run_safe_terminal_command(intent: str) -> str | None:
    """Run a pre-approved diagnostic command, never arbitrary shell input."""
    if sys.platform != "win32":
        return None
    key = ALIASES.get(intent, intent)
    spec = COMMANDS.get(key)
    if spec is None:
        return None

    argv, label = spec
    try:
        completed = subprocess.run(
            argv,
            shell=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        output = (completed.stdout or completed.stderr).strip()
        if not output:
            return f"{label} : aucune sortie (code {completed.returncode})."
        # Voice responses must stay short; the full command output is retained
        # only in the local process, not sent to any remote service.
        lines = output.splitlines()
        preview = "\n".join(lines[:9])
        if len(lines) > 9:
            preview += f"\n… {len(lines) - 9} lignes supplémentaires."
        if len(preview) > 1100:
            preview = preview[:1100] + "…"
        return f"{label} :\n{preview}"
    except subprocess.TimeoutExpired:
        return f"{label} : la commande a dépassé le délai autorisé."
    except OSError as exc:
        return f"{label} : impossible d'exécuter la commande ({exc})."
