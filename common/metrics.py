import statistics
import threading
import time
from collections import Counter, deque
from typing import Deque, Dict, List


class RollingMetrics:
    def __init__(self, latency_window: int = 500) -> None:
        self._lock = threading.Lock()
        self._started_at = time.time()
        self._active_connections = 0
        self._total_connections = 0
        self._total_requests = 0
        self._failed_requests = 0
        self._bytes_in = 0
        self._bytes_out = 0
        self._latencies_ms: Deque[float] = deque(maxlen=latency_window)
        self._commands = Counter()

    def connection_opened(self) -> None:
        with self._lock:
            self._active_connections += 1
            self._total_connections += 1

    def connection_closed(self) -> None:
        with self._lock:
            self._active_connections = max(0, self._active_connections - 1)

    def record_request(self, command: str, latency_ms: float, bytes_in: int, bytes_out: int, failed: bool) -> None:
        with self._lock:
            self._total_requests += 1
            self._bytes_in += bytes_in
            self._bytes_out += bytes_out
            self._commands[command] += 1
            self._latencies_ms.append(latency_ms)
            if failed:
                self._failed_requests += 1

    def snapshot(self) -> Dict[str, object]:
        with self._lock:
            latencies = list(self._latencies_ms)
            uptime = time.time() - self._started_at
            return {
                "uptime_seconds": round(uptime, 2),
                "active_connections": self._active_connections,
                "total_connections": self._total_connections,
                "total_requests": self._total_requests,
                "failed_requests": self._failed_requests,
                "bytes_in": self._bytes_in,
                "bytes_out": self._bytes_out,
                "requests_per_second": round(self._total_requests / uptime, 2) if uptime > 0 else 0.0,
                "avg_latency_ms": round(statistics.fmean(latencies), 2) if latencies else 0.0,
                "p95_latency_ms": round(self._percentile(latencies, 95), 2) if latencies else 0.0,
                "commands": dict(self._commands),
            }

    @staticmethod
    def _percentile(values: List[float], percentile: int) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        index = int(round((percentile / 100) * (len(ordered) - 1)))
        return ordered[index]
