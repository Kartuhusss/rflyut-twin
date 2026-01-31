# wildbridge_telemetry.py
import json
import socket
import threading
import time
from typing import Any, Dict, Optional


class WildBridgeTelemetryClient:
    """
    Connects to WildBridge TCP telemetry stream (default port 8081).
    Expects newline-delimited JSON objects.
    Adds:
      - [RX] telemetry rate ~ X Hz printed once per second
      - [RAW] prints first raw JSON line (by default)
    """

    def __init__(self, rc_ip: str, port: int = 8081, timeout_s: float = 3.0,
                 print_rx_hz: bool = True,
                 print_raw: bool = True,
                 raw_nchars: int = 200,
                 raw_print_once: bool = True):
        self.rc_ip = rc_ip
        self.port = port
        self.timeout_s = timeout_s

        self.print_rx_hz = print_rx_hz
        self.print_raw = print_raw
        self.raw_nchars = raw_nchars
        self.raw_print_once = raw_print_once

        self._lock = threading.Lock()
        self._latest: Optional[Dict[str, Any]] = None
        self._latest_ts: float = 0.0

        self._running = False
        self._th: Optional[threading.Thread] = None

        # ---- A) RX rate stats ----
        self._rx_cnt = 0
        self._rx_last_sec = time.time()

        # ---- B) raw line printing control ----
        self._raw_printed = False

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

                # reset per-connection stats (optional)
                self._rx_cnt = 0
                self._rx_last_sec = time.time()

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

                        # ---- B) print one raw JSON line (default) ----
                        if self.print_raw and (not self._raw_printed or not self.raw_print_once):
                            print("[RAW]", line[: self.raw_nchars])
                            if self.raw_print_once:
                                self._raw_printed = True

                        try:
                            t = json.loads(line)
                        except json.JSONDecodeError:
                            continue

                        # ---- A) count and print RX hz ----
                        if self.print_rx_hz:
                            self._rx_cnt += 1
                            now = time.time()
                            if now - self._rx_last_sec >= 1.0:
                                hz = self._rx_cnt / (now - self._rx_last_sec)
                                print(f"[RX] telemetry rate ~ {hz:.1f} Hz")
                                self._rx_cnt = 0
                                self._rx_last_sec = now

                        with self._lock:
                            self._latest = t
                            self._latest_ts = time.time()

            except Exception:
                time.sleep(backoff)
                backoff = min(5.0, backoff * 1.5)
