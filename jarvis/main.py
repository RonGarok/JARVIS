"""Python voice backend with a native Win32 C overlay."""
import os
import secrets
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QTimer

from jarvis.core.controller import AssistantController
from jarvis.ui_bridge import UiBridge


def main():
    if os.name != "nt":
        raise RuntimeError("L'interface native JARVIS est actuellement prévue pour Windows.")
    app = QCoreApplication(sys.argv)
    app.setApplicationName("J.A.R.V.I.S.")
    app.setOrganizationName("RonGarok")
    controller = AssistantController()
    bridge_token = secrets.token_hex(32)
    bridge = UiBridge(controller, bridge_token)
    bridge.start()
    root = Path(__file__).resolve().parents[1]
    overlay = root / "native" / "build" / "JARVISOverlay.exe"
    if not overlay.exists():
        bridge.stop()
        controller.stop()
        print("Overlay C introuvable. Compilez-le avec native/build.ps1.")
        return 2
    child_env = os.environ.copy()
    child_env["JARVIS_BRIDGE_TOKEN"] = bridge_token
    process = subprocess.Popen([str(overlay)], cwd=str(root), env=child_env)
    monitor = QTimer()
    monitor.setInterval(500)
    monitor.timeout.connect(lambda: app.quit() if process.poll() is not None else None)
    monitor.start()
    app.aboutToQuit.connect(bridge.stop)
    app.aboutToQuit.connect(controller.stop)
    app.aboutToQuit.connect(process.terminate)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
