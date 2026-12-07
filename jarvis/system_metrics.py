"""Lightweight Windows system metrics for the JARVIS side panel."""
import shutil
import subprocess
import time

import psutil
from PySide6.QtCore import QThread, Signal


class SystemMetrics:
    def __init__(self):
        self._last_net = psutil.net_io_counters()
        self._last_time = time.monotonic()
        self._gpu_cache = "N/D"
        self._last_gpu_update = 0.0

    @staticmethod
    def _gpu_usage():
        # NVIDIA: use the vendor utility when installed.
        executable = shutil.which("nvidia-smi")
        if executable:
            try:
                result = subprocess.run(
                    [executable, "--query-gpu=utilization.gpu",
                     "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=1.2,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                if result.returncode == 0 and result.stdout.strip():
                    values = [float(v.strip()) for v in result.stdout.splitlines()
                              if v.strip().replace(".", "", 1).isdigit()]
                    if values:
                        return f"{max(values):.0f}%", 0.0
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
        # Windows exposes GPU Engine counters on supported WDDM drivers.
        if psutil.WINDOWS:
            try:
                command = (
                    "$v=Get-CimInstance "
                    "Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine "
                    "-ErrorAction Stop | Where-Object {$_.Name -match 'engtype_3D'} "
                    "| Measure-Object UtilizationPercentage -Sum; "
                    "if($v.Count -gt 0){[math]::Min(100,[math]::Round($v.Sum))}"
                )
                result = subprocess.run(
                    ["powershell.exe", "-NoProfile", "-NonInteractive",
                     "-Command", command],
                    capture_output=True, text=True, timeout=1.5,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                value = result.stdout.strip()
                if result.returncode == 0 and value.isdigit():
                    return f"{min(100, int(value))}%", 0.0
            except (OSError, subprocess.SubprocessError):
                pass
        return "N/D", 0.0

    def snapshot(self):
        cpu = psutil.cpu_percent(interval=None)
        memory = psutil.virtual_memory()
        root = psutil.disk_usage("C:\\")
        now = time.monotonic()
        counters = psutil.net_io_counters()
        elapsed = max(0.001, now - self._last_time)
        down = max(0, counters.bytes_recv - self._last_net.bytes_recv) / elapsed
        up = max(0, counters.bytes_sent - self._last_net.bytes_sent) / elapsed
        self._last_net, self._last_time = counters, now
        if now - self._last_gpu_update >= 5.0:
            self._gpu_cache = self._gpu_usage()[0]
            self._last_gpu_update = now
        gpu = self._gpu_cache
        return {
            "cpu": f"{cpu:.0f}%",
            "gpu": gpu,
            "ram": f"{memory.percent:.0f}%",
            "disk": f"{root.percent:.0f}%",
            "down": self._rate(down),
            "up": self._rate(up),
        }

    @staticmethod
    def _rate(value):
        if value >= 1024 * 1024:
            return f"{value / (1024 * 1024):.1f} Mo/s"
        if value >= 1024:
            return f"{value / 1024:.0f} Ko/s"
        return f"{value:.0f} o/s"


class SystemMetricsWorker(QThread):
    updated = Signal(str)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = True
        self._collector = SystemMetrics()

    def stop(self):
        self._running = False
        self.requestInterruption()

    def run(self):
        while self._running and not self.isInterruptionRequested():
            try:
                values = self._collector.snapshot()
                encoded = ";".join(values[key] for key in ("cpu", "gpu", "ram", "disk", "down", "up"))
                self.updated.emit(encoded)
            except Exception as exc:
                self.failed.emit(str(exc))
            for _ in range(15):
                if not self._running or self.isInterruptionRequested():
                    break
                time.sleep(0.1)
