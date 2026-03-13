import argparse
import json
import logging
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import cycle
from typing import Dict, List, Tuple


LOGGER = logging.getLogger(__name__)


class RoundRobinBalancer:
    def __init__(self, host: str, port: int, backends: List[Tuple[str, int]]) -> None:
        self.host = host
        self.port = port
        self.backends = backends
        self._lock = threading.Lock()
        self._backends = cycle(backends)
        self._metrics_lock = threading.Lock()
        self._started_at = time.time()
        self._active_connections = 0
        self._total_connections = 0
        self._backend_hits: Dict[str, int] = {self._backend_key(item): 0 for item in backends}
        self._bytes_upstream = 0
        self._bytes_downstream = 0

    def serve_forever(self) -> None:
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((self.host, self.port))
        listener.listen()
        LOGGER.info("load balancer listening on %s:%s", self.host, self.port)
        while True:
            client_conn, client_addr = listener.accept()
            threading.Thread(target=self._handle_client, args=(client_conn, client_addr), daemon=True).start()

    def _next_backend(self) -> Tuple[str, int]:
        with self._lock:
            return next(self._backends)

    def _handle_client(self, client_conn: socket.socket, client_addr: Tuple[str, int]) -> None:
        backend = self._next_backend()
        backend_key = self._backend_key(backend)
        try:
            server_conn = socket.create_connection(backend, timeout=5)
        except Exception as exc:
            LOGGER.warning("backend %s unavailable for client %s:%s: %s", backend_key, client_addr[0], client_addr[1], exc)
            client_conn.close()
            return

        with self._metrics_lock:
            self._active_connections += 1
            self._total_connections += 1
            self._backend_hits[backend_key] += 1

        threading.Thread(target=self._pipe, args=(client_conn, server_conn, "upstream"), daemon=True).start()
        threading.Thread(target=self._pipe, args=(server_conn, client_conn, "downstream"), daemon=True).start()

    def _pipe(self, src: socket.socket, dst: socket.socket, direction: str) -> None:
        try:
            while True:
                data = src.recv(4096)
                if not data:
                    break
                dst.sendall(data)
                with self._metrics_lock:
                    if direction == "upstream":
                        self._bytes_upstream += len(data)
                    else:
                        self._bytes_downstream += len(data)
        except Exception:
            pass
        finally:
            try:
                src.close()
            finally:
                dst.close()
            if direction == "downstream":
                with self._metrics_lock:
                    self._active_connections = max(0, self._active_connections - 1)

    def metrics(self) -> Dict[str, object]:
        with self._metrics_lock:
            uptime = time.time() - self._started_at
            return {
                "host": self.host,
                "port": self.port,
                "uptime_seconds": round(uptime, 2),
                "active_connections": self._active_connections,
                "total_connections": self._total_connections,
                "connections_per_second": round(self._total_connections / uptime, 2) if uptime > 0 else 0.0,
                "bytes_upstream": self._bytes_upstream,
                "bytes_downstream": self._bytes_downstream,
                "backend_hits": dict(self._backend_hits),
            }

    @staticmethod
    def _backend_key(backend: Tuple[str, int]) -> str:
        return f"{backend[0]}:{backend[1]}"


class MetricsHandler(BaseHTTPRequestHandler):
    balancer: RoundRobinBalancer

    def do_GET(self) -> None:
        if self.path != "/metrics":
            self.send_error(404)
            return
        body = json.dumps(self.balancer.metrics()).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        return


def start_metrics_server(balancer: RoundRobinBalancer, host: str, port: int) -> None:
    MetricsHandler.balancer = balancer
    server = ThreadingHTTPServer((host, port), MetricsHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    LOGGER.info("load balancer metrics listening on http://%s:%s/metrics", host, port)


def parse_backends(raw: str) -> List[Tuple[str, int]]:
    result: List[Tuple[str, int]] = []
    for item in raw.split(","):
        host, port = item.strip().split(":")
        result.append((host, int(port)))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="TCP round-robin load balancer")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--backends", required=True)
    parser.add_argument("--metrics-host", default="127.0.0.1")
    parser.add_argument("--metrics-port", type=int, default=9001)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    balancer = RoundRobinBalancer(args.host, args.port, parse_backends(args.backends))
    start_metrics_server(balancer, args.metrics_host, args.metrics_port)
    balancer.serve_forever()


if __name__ == "__main__":
    main()
