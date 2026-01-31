import json
import socket
import threading
import time
from typing import Any, Dict, Optional


class WildBridgeTelemetryClient:
    """
    Connects to WildBridge TCP telemetry stream (default port 8081).
    Expects newline-delimited JSON objects.
    """

    def __init__(self, rc_ip: str, port: int = 8081, timeout_s: float = 3.0):
        self.rc_ip = rc_ip
        self.port = port
        self.timeout_s = timeout_s

        self._lock = threading.Lock()
        self._latest: Optional[Dict[str, Any]] = None
        self._latest_ts: float = 0.0

        self._running = False
        self._th: Optional[threading.Thread] = None

    def start(self):
        if self._running:
            return
        self._running = True
        self._th = threading.Thread(target=self._run, daemon=True)
        self._th.start()

    def stop(self):
        self._running = False

    def get_latest(self) -> Optional[Dict[str, Any]]:
        with self._lock:
            return None if self._latest is None else dict(self._latest)

    def get_latest_age_s(self) -> Optional[float]:
        with self._lock:
            if self._latest is None:
                return None
            return max(0.0, time.time() - self._latest_ts)

    def _run(self):
        backoff = 1.0
        while self._running:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(self.timeout_s)
                sock.connect((self.rc_ip, self.port))
                sock.settimeout(None)  # streaming mode

                buf = ""
                backoff = 1.0

                while self._running:
                    data = sock.recv(4096)
                    if not data:
                        raise ConnectionError("Telemetry disconnected")

                    buf += data.decode("utf-8", errors="ignore")

                    while "\n" in buf:
                        line, buf = buf.split("\n", 1)
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            t = json.loads(line)
                        except json.JSONDecodeError:
                            continue

                        with self._lock:
                            self._latest = t
                            self._latest_ts = time.time()

            except Exception:
                # reconnect with backoff
                time.sleep(backoff)
                backoff = min(5.0, backoff * 1.5)
