import json
import shlex
from typing import List


def parse_command(line: str) -> List[str]:
    return shlex.split(line.strip())


def json_response(status: str, message: str = "", data=None) -> str:
    payload = {"status": status}
    if message:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    return json.dumps(payload, separators=(",", ":"))
