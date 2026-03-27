import logging
import socket
import ssl
import threading
import time
from typing import Dict, Iterable, List, Optional, Tuple

from common.auth import hash_password, verify_password
from common.config import DEFAULT_ABNORMAL_SCORE_THRESHOLD
from common.metrics import RollingMetrics
from common.protocol import json_response, parse_command
from common.tls import build_client_context, build_server_context
from server.repository import LeaderboardRepository


LOGGER = logging.getLogger(__name__)


class LeaderboardNode:
    def __init__(
        self,
        node_id: str,
        host: str,
        port: int,
        dsn: str,
        peers: Iterable[Tuple[str, int]],
        certfile: str,
        keyfile: str,
        cafile: str,
        node_secret: str,
        session_ttl_minutes: int,
        abnormal_threshold: int = DEFAULT_ABNORMAL_SCORE_THRESHOLD,
    ) -> None:
        self.node_id = node_id
        self.host = host
        self.port = port
        self.peers = list(peers)
        self.node_secret = node_secret
        self.abnormal_threshold = abnormal_threshold
        self.repository = LeaderboardRepository(dsn=dsn, session_ttl_minutes=session_ttl_minutes)
        self.metrics = RollingMetrics()
        self._server_context = build_server_context(certfile=certfile, keyfile=keyfile)
        self._client_context = build_client_context(cafile=cafile)
        self._peer_lock = threading.Lock()
        self._peer_status: Dict[str, Dict[str, object]] = {
            f"{host}:{port}": {"reachable": False, "checked_at": None} for host, port in self.peers
        }

    def serve_forever(self) -> None:
        threading.Thread(target=self._peer_probe_loop, daemon=True).start()

        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((self.host, self.port))
        listener.listen(128)
        LOGGER.info("node=%s listening on %s:%s", self.node_id, self.host, self.port)

        while True:
            conn, address = listener.accept()
            thread = threading.Thread(target=self._handle_connection, args=(conn, address), daemon=True)
            thread.start()

    def _handle_connection(self, conn: socket.socket, address: Tuple[str, int]) -> None:
        self.metrics.connection_opened()
        try:
            with self._server_context.wrap_socket(conn, server_side=True) as tls_conn:
                reader = tls_conn.makefile("r", encoding="utf-8", newline="\n")
                writer = tls_conn.makefile("w", encoding="utf-8", newline="\n")
                try:
                    for line in reader:
                        raw = line.rstrip("\n")
                        if not raw:
                            continue
                        started = time.perf_counter()
                        failed = False
                        command_name = raw.split(" ", 1)[0].upper()
                        try:
                            response = self._dispatch(raw)
                        except ValueError as exc:
                            failed = True
                            response = json_response("error", str(exc))
                        except Exception as exc:
                            failed = True
                            LOGGER.exception("request failed on node=%s from %s:%s", self.node_id, address[0], address[1])
                            response = json_response("error", f"internal error: {exc}")
                        writer.write(response + "\n")
                        writer.flush()
                        self.metrics.record_request(
                            command=command_name,
                            latency_ms=(time.perf_counter() - started) * 1000,
                            bytes_in=len(raw.encode("utf-8")),
                            bytes_out=len(response.encode("utf-8")),
                            failed=failed,
                        )
                finally:
                    writer.close()
                    reader.close()
        except ssl.SSLError as exc:
            LOGGER.warning("TLS handshake/stream error from %s:%s: %s", address[0], address[1], exc)
        except Exception as exc:
            LOGGER.warning("connection error from %s:%s: %s", address[0], address[1], exc)
        finally:
            self.metrics.connection_closed()
            try:
                conn.close()
            except OSError:
                pass

    def _dispatch(self, raw: str) -> str:
        parts = parse_command(raw)
        if not parts:
            return json_response("error", "empty command")

        command = parts[0].upper()
        if command == "PING":
            return json_response("ok", data={"node_id": self.node_id})
        if command == "REGISTER":
            return self._register(parts)
        if command == "LOGIN":
            return self._login(parts)
        if command == "LOGOUT":
            return self._logout(parts)
        if command == "SUBMIT_SCORE":
            return self._submit_score(parts)
        if command == "GET_LEADERBOARD":
            return self._get_leaderboard(parts)
        if command == "GET_RANK":
            return self._get_rank(parts)
        if command == "SEARCH_PLAYER":
            return self._search_player(parts)
        if command == "ADMIN_METRICS":
            return self._admin_metrics(parts)
        if command == "ADMIN_USERS":
            return self._admin_users(parts)
        if command == "ADMIN_RESET_SCORE":
            return self._admin_reset_score(parts)
        if command == "ADMIN_DELETE_USER":
            return self._admin_delete_user(parts)
        if command == "ADMIN_ABNORMAL":
            return self._admin_abnormal(parts)
        if command == "ADMIN_HEALTH":
            return self._admin_health(parts)
        if command == "NODE_HEALTH":
            return self._node_health(parts)
        return json_response("error", f"unsupported command: {command}")

    def _register(self, parts: List[str]) -> str:
        if len(parts) != 3:
            return json_response("error", "usage: REGISTER <username> <password>")
        username, password = parts[1], parts[2]
        if not self._valid_username(username):
            return json_response("error", "username must be 3-32 characters and alphanumeric/underscore")
        if len(password) < 6:
            return json_response("error", "password must be at least 6 characters")
        result = self.repository.create_user(username=username, password_hash=hash_password(password))
        if not result["created"]:
            return json_response("error", result["reason"])
        return json_response("ok", "registration successful", {"username": username})

    def _login(self, parts: List[str]) -> str:
        if len(parts) != 3:
            return json_response("error", "usage: LOGIN <username> <password>")
        user = self.repository.get_user_by_username(parts[1])
        if not user or not verify_password(parts[2], str(user["password_hash"])):
            return json_response("error", "invalid credentials")
        token = self.repository.create_session(user_id=int(user["id"]))
        return json_response(
            "ok",
            "login successful",
            {"token": token, "username": user["username"], "role": user["role"]},
        )

    def _logout(self, parts: List[str]) -> str:
        if len(parts) != 2:
            return json_response("error", "usage: LOGOUT <token>")
        self.repository.delete_session(parts[1])
        return json_response("ok", "logout successful")

    def _submit_score(self, parts: List[str]) -> str:
        if len(parts) != 3:
            return json_response("error", "usage: SUBMIT_SCORE <token> <score>")
        session = self._require_session(parts[1], role="user_or_admin")
        if not session:
            return json_response("error", "invalid or expired session")
        try:
            score = int(parts[2])
        except ValueError:
            return json_response("error", "score must be an integer")
        self.repository.upsert_score(user_id=int(session["user_id"]), score=score)
        rank = self.repository.get_rank(str(session["username"]))
        return json_response("ok", "score updated", {"score": score, "rank": rank["rank"] if rank else None})

    def _get_leaderboard(self, parts: List[str]) -> str:
        limit = 10
        if len(parts) == 2:
            try:
                limit = max(1, min(100, int(parts[1])))
            except ValueError:
                return json_response("error", "limit must be an integer")
        elif len(parts) > 2:
            return json_response("error", "usage: GET_LEADERBOARD [limit]")
        return json_response("ok", data=self.repository.get_leaderboard(limit))

    def _get_rank(self, parts: List[str]) -> str:
        if len(parts) != 2:
            return json_response("error", "usage: GET_RANK <username>")
        row = self.repository.get_rank(parts[1])
        if not row:
            return json_response("error", "player not found")
        return json_response("ok", data=row)

    def _search_player(self, parts: List[str]) -> str:
        if len(parts) not in {2, 3}:
            return json_response("error", "usage: SEARCH_PLAYER <query> [limit]")
        limit = 10
        if len(parts) == 3:
            try:
                limit = max(1, min(50, int(parts[2])))
            except ValueError:
                return json_response("error", "limit must be an integer")
        return json_response("ok", data=self.repository.search_players(parts[1], limit))

    def _admin_metrics(self, parts: List[str]) -> str:
        session = self._require_admin(parts, "usage: ADMIN_METRICS <token>")
        if not session:
            return json_response("error", "admin authentication required")
        data = self.metrics.snapshot()
        data["node_id"] = self.node_id
        data["peer_status"] = self._peer_snapshot()
        return json_response("ok", data=data)

    def _admin_users(self, parts: List[str]) -> str:
        session = self._require_admin(parts, "usage: ADMIN_USERS <token>")
        if not session:
            return json_response("error", "admin authentication required")
        return json_response("ok", data=self.repository.get_all_users())

    def _admin_reset_score(self, parts: List[str]) -> str:
        session = self._require_admin(parts, "usage: ADMIN_RESET_SCORE <token> <username>")
        if not session:
            return json_response("error", "admin authentication required")
        if len(parts) != 3:
            return json_response("error", "usage: ADMIN_RESET_SCORE <token> <username>")
        updated = self.repository.reset_score(parts[2])
        if not updated:
            return json_response("error", "user not found")
        return json_response("ok", "score reset")

    def _admin_delete_user(self, parts: List[str]) -> str:
        session = self._require_admin(parts, "usage: ADMIN_DELETE_USER <token> <username>")
        if not session:
            return json_response("error", "admin authentication required")
        if len(parts) != 3:
            return json_response("error", "usage: ADMIN_DELETE_USER <token> <username>")
        username = parts[2]
        if username == session["username"]:
            return json_response("error", "cannot delete the currently logged in admin")
        deleted = self.repository.delete_user(username)
        if not deleted:
            return json_response("error", "user not found")
        return json_response("ok", "user deleted")

    def _admin_abnormal(self, parts: List[str]) -> str:
        session = self._require_admin(parts, "usage: ADMIN_ABNORMAL <token> [threshold]")
        if not session:
            return json_response("error", "admin authentication required")
        threshold = self.abnormal_threshold
        if len(parts) == 3:
            try:
                threshold = int(parts[2])
            except ValueError:
                return json_response("error", "threshold must be an integer")
        return json_response("ok", data=self.repository.abnormal_scores(threshold))

    def _admin_health(self, parts: List[str]) -> str:
        session = self._require_admin(parts, "usage: ADMIN_HEALTH <token>")
        if not session:
            return json_response("error", "admin authentication required")
        data = {
            "node_id": self.node_id,
            "listen_address": f"{self.host}:{self.port}",
            "database": self.repository.health(),
            "metrics": self.metrics.snapshot(),
            "peers": self._peer_snapshot(),
        }
        return json_response("ok", data=data)

    def _node_health(self, parts: List[str]) -> str:
        if len(parts) != 2:
            return json_response("error", "usage: NODE_HEALTH <node_shared_secret>")
        if parts[1] != self.node_secret:
            return json_response("error", "invalid node secret")
        data = {
            "node_id": self.node_id,
            "listen_address": f"{self.host}:{self.port}",
            "metrics": self.metrics.snapshot(),
            "database": self.repository.health(),
        }
        return json_response("ok", data=data)

    def _require_session(self, token: str, role: Optional[str] = None) -> Optional[Dict[str, object]]:
        session = self.repository.get_session(token)
        if not session:
            return None
        if role == "admin" and session["role"] != "admin":
            return None
        return session

    def _require_admin(self, parts: List[str], usage: str) -> Optional[Dict[str, object]]:
        if len(parts) not in {2, 3}:
            return None
        return self._require_session(parts[1], role="admin")

    def _peer_probe_loop(self) -> None:
        while True:
            for host, port in self.peers:
                key = f"{host}:{port}"
                try:
                    response = self._call_peer(host, port)
                    with self._peer_lock:
                        self._peer_status[key] = {
                            "reachable": response.get("status") == "ok",
                            "checked_at": time.time(),
                            "node_id": response.get("data", {}).get("node_id"),
                        }
                except Exception as exc:
                    with self._peer_lock:
                        self._peer_status[key] = {
                            "reachable": False,
                            "checked_at": time.time(),
                            "error": str(exc),
                        }
            time.sleep(5)

    def _call_peer(self, host: str, port: int) -> Dict[str, object]:
        with socket.create_connection((host, port), timeout=3) as sock:
            with self._client_context.wrap_socket(sock, server_hostname=host) as tls_sock:
                writer = tls_sock.makefile("w", encoding="utf-8", newline="\n")
                reader = tls_sock.makefile("r", encoding="utf-8", newline="\n")
                try:
                    writer.write(f"NODE_HEALTH {self.node_secret}\n")
                    writer.flush()
                    import json

                    return json.loads(reader.readline())
                finally:
                    writer.close()
                    reader.close()

    def _peer_snapshot(self) -> Dict[str, Dict[str, object]]:
        with self._peer_lock:
            return dict(self._peer_status)

    @staticmethod
    def _valid_username(username: str) -> bool:
        if not (3 <= len(username) <= 32):
            return False
        return username.replace("_", "").isalnum()
