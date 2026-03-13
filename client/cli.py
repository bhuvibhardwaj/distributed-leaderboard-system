import argparse
import json

from common.config import DEFAULT_CAFILE
from client.socket_client import InteractiveSocketClient


HELP = """Commands:
  REGISTER <username> <password>
  LOGIN <username> <password>
  LOGOUT <token>
  SUBMIT_SCORE <token> <score>
  GET_LEADERBOARD [limit]
  GET_RANK <username>
  SEARCH_PLAYER <query> [limit]
  ADMIN_METRICS <admin_token>
  ADMIN_USERS <admin_token>
  ADMIN_RESET_SCORE <admin_token> <username>
  ADMIN_ABNORMAL <admin_token> [threshold]
  ADMIN_HEALTH <admin_token>
  PING
  quit
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Leaderboard CLI client")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--cafile", default=DEFAULT_CAFILE)
    args = parser.parse_args()

    client = InteractiveSocketClient(args.host, args.port, cafile=args.cafile)
    client.connect()
    print(HELP)
    try:
        while True:
            raw = input("leaderboard> ").strip()
            if not raw:
                continue
            if raw.lower() in {"quit", "exit"}:
                break
            try:
                response = client.request(raw)
                print(json.dumps(response, indent=2))
            except Exception as exc:
                print(json.dumps({"status": "error", "message": str(exc)}, indent=2))
    finally:
        client.close()


if __name__ == "__main__":
    main()
