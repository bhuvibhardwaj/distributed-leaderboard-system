import argparse
import logging
from typing import List, Tuple

from common.config import (
    DEFAULT_ABNORMAL_SCORE_THRESHOLD,
    DEFAULT_CAFILE,
    DEFAULT_CERTFILE,
    DEFAULT_KEYFILE,
    DEFAULT_NODE_SECRET,
    DEFAULT_SESSION_TTL_MINUTES,
)
from server.node import LeaderboardNode


def parse_peers(raw: str) -> List[Tuple[str, int]]:
    peers: List[Tuple[str, int]] = []
    if not raw.strip():
        return peers
    for item in raw.split(","):
        host, port = item.strip().split(":")
        peers.append((host, int(port)))
    return peers


def main() -> None:
    parser = argparse.ArgumentParser(description="TLS leaderboard server node")
    parser.add_argument("--node-id", required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--dsn", required=True)
    parser.add_argument("--peers", default="")
    parser.add_argument("--certfile", default=DEFAULT_CERTFILE)
    parser.add_argument("--keyfile", default=DEFAULT_KEYFILE)
    parser.add_argument("--cafile", default=DEFAULT_CAFILE)
    parser.add_argument("--node-secret", default=DEFAULT_NODE_SECRET)
    parser.add_argument("--session-ttl-minutes", type=int, default=DEFAULT_SESSION_TTL_MINUTES)
    parser.add_argument("--abnormal-threshold", type=int, default=DEFAULT_ABNORMAL_SCORE_THRESHOLD)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

    node = LeaderboardNode(
        node_id=args.node_id,
        host=args.host,
        port=args.port,
        dsn=args.dsn,
        peers=parse_peers(args.peers),
        certfile=args.certfile,
        keyfile=args.keyfile,
        cafile=args.cafile,
        node_secret=args.node_secret,
        session_ttl_minutes=args.session_ttl_minutes,
        abnormal_threshold=args.abnormal_threshold,
    )
    node.serve_forever()


if __name__ == "__main__":
    main()
