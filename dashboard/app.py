import argparse
import json
import os
import mimetypes
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Tuple

from client.socket_client import SocketProtocolClient
from common.config import DEFAULT_CAFILE, DEFAULT_NODE_SECRET


ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"


def parse_nodes(raw: str) -> List[Tuple[str, int]]:
    result: List[Tuple[str, int]] = []
    for item in raw.split(","):
        host, port = item.strip().split(":")
        result.append((host, int(port)))
    return result


class DashboardService:
    def __init__(
        self,
        leaderboard_host: str,
        leaderboard_port: int,
        cafile: str,
        nodes: List[Tuple[str, int]],
        balancer_metrics_url: str,
        node_secret: str,
        benchmark_file: str,
    ) -> None:
        self.cluster_client = SocketProtocolClient(leaderboard_host, leaderboard_port, cafile=cafile)
        self.cafile = cafile
        self.nodes = nodes
        self.balancer_metrics_url = balancer_metrics_url
        self.node_secret = node_secret
        self.benchmark_file = benchmark_file

    def overview(self) -> Dict[str, object]:
        leaderboard = self.cluster_client.request("GET_LEADERBOARD 10")
        return {
            "status": "ok",
            "leaderboard": leaderboard.get("data", []),
            "balancer": self._fetch_json(self.balancer_metrics_url),
            "nodes": self.node_statuses(),
            "benchmark": self._load_benchmark(),
        }

    def node_statuses(self) -> List[Dict[str, object]]:
        items = []
        for host, port in self.nodes:
            client = SocketProtocolClient(host, port, cafile=self.cafile)
            try:
                response = client.request(f"NODE_HEALTH {self.node_secret}")
                payload = response.get("data", {})
                payload["address"] = f"{host}:{port}"
                items.append(payload)
            except Exception as exc:
                items.append({"address": f"{host}:{port}", "error": str(exc)})
        return items

    def register(self, username: str, password: str) -> Dict[str, object]:
        return self.cluster_client.request(f"REGISTER {self._q(username)} {self._q(password)}")

    def login(self, username: str, password: str) -> Dict[str, object]:
        return self.cluster_client.request(f"LOGIN {self._q(username)} {self._q(password)}")

    def logout(self, token: str) -> Dict[str, object]:
        return self.cluster_client.request(f"LOGOUT {self._q(token)}")

    def submit_score(self, token: str, score: int) -> Dict[str, object]:
        return self.cluster_client.request(f"SUBMIT_SCORE {self._q(token)} {score}")

    def search(self, query: str) -> Dict[str, object]:
        return self.cluster_client.request(f"SEARCH_PLAYER {self._q(query)} 10")

    def rank(self, username: str) -> Dict[str, object]:
        return self.cluster_client.request(f"GET_RANK {self._q(username)}")

    def admin_metrics(self, token: str) -> Dict[str, object]:
        cluster = self.cluster_client.request(f"ADMIN_METRICS {self._q(token)}")
        return {
            "status": cluster.get("status", "error"),
            "cluster_node": cluster.get("data", {}),
            "balancer": self._fetch_json(self.balancer_metrics_url),
            "nodes": self.node_statuses(),
            "benchmark": self._load_benchmark(),
        }

    def admin_users(self, token: str) -> Dict[str, object]:
        return self.cluster_client.request(f"ADMIN_USERS {self._q(token)}")

    def admin_abnormal(self, token: str, threshold: int) -> Dict[str, object]:
        return self.cluster_client.request(f"ADMIN_ABNORMAL {self._q(token)} {threshold}")

    def admin_health(self, token: str) -> Dict[str, object]:
        return self.cluster_client.request(f"ADMIN_HEALTH {self._q(token)}")

    def admin_reset_score(self, token: str, username: str) -> Dict[str, object]:
        return self.cluster_client.request(f"ADMIN_RESET_SCORE {self._q(token)} {self._q(username)}")

    def admin_delete_user(self, token: str, username: str) -> Dict[str, object]:
        return self.cluster_client.request(f"ADMIN_DELETE_USER {self._q(token)} {self._q(username)}")

    @staticmethod
    def _fetch_json(url: str) -> Dict[str, object]:
        with urllib.request.urlopen(url, timeout=3) as response:
            return json.loads(response.read().decode("utf-8"))

    def _load_benchmark(self) -> Dict[str, object]:
        if not os.path.exists(self.benchmark_file):
            return {"status": "missing", "message": "Run the benchmark to populate metrics."}
        with open(self.benchmark_file, "r", encoding="utf-8") as handle:
            return json.load(handle)

    @staticmethod
    def _q(value: str) -> str:
        return json.dumps(value)


class DashboardHandler(BaseHTTPRequestHandler):
    service: DashboardService

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/":
            return self._serve_file(STATIC / "index.html", "text/html; charset=utf-8")
        if parsed.path == "/index.html":
            return self._serve_file(STATIC / "index.html", "text/html; charset=utf-8")
        if parsed.path == "/user":
            return self._serve_file(STATIC / "user.html", "text/html; charset=utf-8")
        if parsed.path == "/user.html":
            return self._serve_file(STATIC / "user.html", "text/html; charset=utf-8")
        if parsed.path == "/admin":
            return self._serve_file(STATIC / "admin.html", "text/html; charset=utf-8")
        if parsed.path == "/admin.html":
            return self._serve_file(STATIC / "admin.html", "text/html; charset=utf-8")
        if parsed.path.startswith("/static/"):
            return self._serve_static(parsed.path)
        if parsed.path == "/api/overview":
            return self._send_safe(lambda: self.service.overview())
        if parsed.path == "/api/rank":
            params = urllib.parse.parse_qs(parsed.query)
            return self._send_safe(lambda: self.service.rank(params.get("username", [""])[0]))
        if parsed.path == "/api/search":
            params = urllib.parse.parse_qs(parsed.query)
            return self._send_safe(lambda: self.service.search(params.get("q", [""])[0]))
        if parsed.path == "/api/admin/metrics":
            params = urllib.parse.parse_qs(parsed.query)
            return self._send_safe(lambda: self.service.admin_metrics(params.get("token", [""])[0]))
        if parsed.path == "/api/admin/users":
            params = urllib.parse.parse_qs(parsed.query)
            return self._send_safe(lambda: self.service.admin_users(params.get("token", [""])[0]))
        if parsed.path == "/api/admin/abnormal":
            params = urllib.parse.parse_qs(parsed.query)
            return self._send_safe(
                lambda: self.service.admin_abnormal(
                    params.get("token", [""])[0],
                    int(params.get("threshold", ["100000"])[0]),
                )
            )
        if parsed.path == "/api/admin/health":
            params = urllib.parse.parse_qs(parsed.query)
            return self._send_safe(lambda: self.service.admin_health(params.get("token", [""])[0]))
        self.send_error(404)

    def do_POST(self) -> None:
        payload = self._read_json()
        if self.path == "/api/auth/register":
            return self._send_safe(lambda: self.service.register(str(payload.get("username", "")), str(payload.get("password", ""))))
        if self.path == "/api/auth/login":
            return self._send_safe(lambda: self.service.login(str(payload.get("username", "")), str(payload.get("password", ""))))
        if self.path == "/api/auth/logout":
            return self._send_safe(lambda: self.service.logout(str(payload.get("token", ""))))
        if self.path == "/api/score":
            return self._send_safe(lambda: self.service.submit_score(str(payload.get("token", "")), int(payload.get("score", 0))))
        if self.path == "/api/admin/reset-score":
            return self._send_safe(lambda: self.service.admin_reset_score(str(payload.get("token", "")), str(payload.get("username", ""))))
        if self.path == "/api/admin/delete-user":
            return self._send_safe(lambda: self.service.admin_delete_user(str(payload.get("token", "")), str(payload.get("username", ""))))
        self.send_error(404)

    def log_message(self, format: str, *args) -> None:
        return

    def _read_json(self) -> Dict[str, object]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _serve_file(self, path: Path, content_type: str) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(404)
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _serve_static(self, request_path: str) -> None:
        relative = request_path.removeprefix("/static/")
        path = (STATIC / relative).resolve()
        static_root = STATIC.resolve()
        if static_root not in path.parents and path != static_root:
            self.send_error(403)
            return
        content_type, _ = mimetypes.guess_type(str(path))
        if content_type is None:
            content_type = "application/octet-stream"
        if content_type.startswith("text/"):
            content_type = f"{content_type}; charset=utf-8"
        self._serve_file(path, content_type)

    def _send_safe(self, fn) -> None:
        try:
            payload = fn()
            self._send_json(200, payload)
        except Exception as exc:
            self._send_json(500, {"status": "error", "message": str(exc)})

    def _send_json(self, status: int, payload: Dict[str, object]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    parser = argparse.ArgumentParser(description="HTTP dashboard for the leaderboard cluster")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--leaderboard-host", default="127.0.0.1")
    parser.add_argument("--leaderboard-port", type=int, default=9000)
    parser.add_argument("--nodes", required=True)
    parser.add_argument("--balancer-metrics-url", default="http://127.0.0.1:9001/metrics")
    parser.add_argument("--cafile", default=DEFAULT_CAFILE)
    parser.add_argument("--node-secret", default=DEFAULT_NODE_SECRET)
    parser.add_argument("--benchmark-file", default="metrics/benchmark_latest.json")
    args = parser.parse_args()

    DashboardHandler.service = DashboardService(
        leaderboard_host=args.leaderboard_host,
        leaderboard_port=args.leaderboard_port,
        cafile=args.cafile,
        nodes=parse_nodes(args.nodes),
        balancer_metrics_url=args.balancer_metrics_url,
        node_secret=args.node_secret,
        benchmark_file=args.benchmark_file,
    )

    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    print(f"Dashboard listening on http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
