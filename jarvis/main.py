"""Application entry point."""
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from jarvis.core.controller import AssistantController


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("J.A.R.V.I.S.")
    app.setOrganizationName("RonGarok")

    controller = AssistantController()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("controller", controller)

    qml_path = Path(__file__).resolve().parent / "interface" / "main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_path)))
    if not engine.rootObjects():
        controller.stop()
        return 1

    app.aboutToQuit.connect(controller.stop)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
