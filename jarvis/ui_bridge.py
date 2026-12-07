"""Local TCP bridge between the Python backend and native Win32 overlay."""
import socket
import threading
from PySide6.QtCore import QObject, Signal

HOST, PORT = "127.0.0.1", 47831


class UiBridge(QObject):
    toggle_requested = Signal()

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.server = None
        self.thread = None
        self.stop_event = threading.Event()
        self._lock = threading.Lock()
        self._boot_messages = []
        self.toggle_requested.connect(controller.toggleMicrophone)
        controller.bootLog.connect(self._set_boot_message)

    def _set_boot_message(self, message: str):
        # One-line UTF-8 payload; never allow protocol delimiters/newlines.
        safe = " ".join(str(message).replace("|", " ").split())
        with self._lock:
            if len(self._boot_messages) < 20:
                self._boot_messages.append(safe[:130])

    def start(self):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind((HOST, PORT))
        self.server.listen(2)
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
                try:
                    while not self.stop_event.is_set():
                        data = conn.recv(512)
                        if not data:
                            break
                        buf += data
                        while b"\n" in buf:
                            line, buf = buf.split(b"\n", 1)
                            cmd = line.decode("ascii", errors="ignore").strip()
                            if cmd == "GET":
                                state = self.controller.state
                                mic = "1" if self.controller.microphoneEnabled else "0"
                                with self._lock:
                                    message = self._boot_messages.pop(0) if self._boot_messages else ""
                                conn.sendall(f"{state}|{mic}|{message}\n".encode("utf-8"))
                            elif cmd == "TOGGLE":
                                self.toggle_requested.emit()

                except (OSError, ConnectionError):
                    pass

    def stop(self):
        self.stop_event.set()
        if self.server:
            self.server.close()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.0)
