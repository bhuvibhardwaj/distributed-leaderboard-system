import json
import socket
from typing import Dict, Optional

from common.config import DEFAULT_CAFILE
from common.tls import build_client_context


class SocketProtocolClient:
    def __init__(self, host: str, port: int, cafile: str = DEFAULT_CAFILE, timeout: int = 5) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self.context = build_client_context(cafile=cafile)

    def request(self, command: str) -> Dict[str, object]:
        with socket.create_connection((self.host, self.port), timeout=self.timeout) as sock:
            with self.context.wrap_socket(sock, server_hostname=self.host) as tls_sock:
                writer = tls_sock.makefile("w", encoding="utf-8", newline="\n")
                reader = tls_sock.makefile("r", encoding="utf-8", newline="\n")
                try:
                    writer.write(command.strip() + "\n")
                    writer.flush()
                    raw = reader.readline()
                    if not raw:
                        raise ConnectionError("server closed the connection before sending a response")
                    return json.loads(raw)
                finally:
                    writer.close()
                    reader.close()


class InteractiveSocketClient:
    def __init__(self, host: str, port: int, cafile: str = DEFAULT_CAFILE, timeout: int = 5) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self.context = build_client_context(cafile=cafile)
        self.sock: Optional[socket.socket] = None
        self.tls_sock = None
        self.reader = None
        self.writer = None

    def connect(self) -> None:
        base_sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self.sock = base_sock
        self.tls_sock = self.context.wrap_socket(base_sock, server_hostname=self.host)
        self.reader = self.tls_sock.makefile("r", encoding="utf-8", newline="\n")
        self.writer = self.tls_sock.makefile("w", encoding="utf-8", newline="\n")

    def request(self, command: str) -> Dict[str, object]:
        if not self.writer or not self.reader:
            raise RuntimeError("client not connected")
        self.writer.write(command.strip() + "\n")
        self.writer.flush()
        raw = self.reader.readline()
        if not raw:
            raise ConnectionError("server closed the connection before sending a response")
        return json.loads(raw)

    def close(self) -> None:
        for handle in (self.writer, self.reader):
            if handle:
                handle.close()
        if self.tls_sock:
            self.tls_sock.close()
        if self.sock:
            self.sock.close()
