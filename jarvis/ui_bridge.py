"""Local TCP bridge between the Python backend and native Win32 overlay."""
import hmac
import socket
import threading

from PySide6.QtCore import QObject, Signal

HOST, PORT = "127.0.0.1", 47831


class UiBridge(QObject):
    toggle_requested = Signal()
    shell_requested = Signal(str)

    def __init__(self, controller, token: str, parent=None):
        super().__init__(parent)
        self.controller = controller
        self._token = token
        self.server = None
        self.thread = None
        self.stop_event = threading.Event()
        self._lock = threading.Lock()
        self._boot_messages = []
        self.toggle_requested.connect(controller.toggleMicrophone)
        self.shell_requested.connect(controller.runShellCommand)
        controller.bootLog.connect(self._set_boot_message)

    def _set_boot_message(self, message: str):
        safe = " ".join(str(message).replace("|", " ").split())
        with self._lock:
            self._boot_messages.append(safe[:150])
            self._boot_messages = self._boot_messages[-60:]

    @staticmethod
    def _safe_field(value, limit=1200):
        return " ".join(str(value).replace("|", " ").replace("\r", " ").replace("\n", " ").split())[:limit]

    def start(self):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind((HOST, PORT))
        self.server.listen(4)
        self.server.settimeout(0.5)
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self):
        while not self.stop_event.is_set():
            try:
                conn, _ = self.server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                conn.settimeout(1.0)
                buf = b""
                authenticated = False
                try:
                    while not self.stop_event.is_set():
                        data = conn.recv(4096)
                        if not data:
                            break
                        buf += data
                        if len(buf) > 8192:
                            buf = b""
                            break
                        while b"\n" in buf:
                            line, buf = buf.split(b"\n", 1)
                            cmd = line.decode("utf-8", errors="replace").strip()
                            if cmd.startswith("AUTH|"):
                                candidate = cmd[5:]
                                if not hmac.compare_digest(candidate, self._token):
                                    break
                                authenticated = True
                                conn.sendall(b"AUTH_OK\\n")
                            elif not authenticated:
                                break
                            elif cmd == "GET":
                                state = self.controller.state
                                mic = "1" if self.controller.microphoneEnabled else "0"
                                with self._lock:
                                    message = self._boot_messages.pop(0) if self._boot_messages else ""
                                metrics = self._safe_field(self.controller.metricsText, 160)
                                shell = self._safe_field(self.controller.shellOutput, 1200)
                                payload = (
                                    f"{state}|{mic}|{self._safe_field(message, 150)}|"
                                    f"{metrics}|{shell}\n"
                                )
                                conn.sendall(payload.encode("utf-8"))
                            elif cmd == "TOGGLE":
                                self.toggle_requested.emit()
                            elif cmd.startswith("RUN|"):
                                command = cmd[4:].strip()
                                if command and len(command) <= 1200:
                                    self.shell_requested.emit(command)
                except (OSError, ConnectionError):
                    pass

    def stop(self):
        self.stop_event.set()
        if self.server:
            self.server.close()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.0)
