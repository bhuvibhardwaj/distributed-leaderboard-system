import argparse
import json
import os
import statistics
import threading
import time
from typing import List

from client.socket_client import SocketProtocolClient
from common.config import DEFAULT_CAFILE


def worker(host: str, port: int, cafile: str, client_index: int, requests_per_client: int, latencies: List[float], failures: List[str]) -> None:
    client = SocketProtocolClient(host, port, cafile=cafile, timeout=10)
    username = f"bench_{client_index}"
    password = "benchmark123"

    started = time.perf_counter()
    try:
        client.request(f"REGISTER {json.dumps(username)} {json.dumps(password)}")
        login = client.request(f"LOGIN {json.dumps(username)} {json.dumps(password)}")
        if login.get("status") != "ok":
            failures.append(json.dumps(login))
            return
        token = login["data"]["token"]
    except Exception as exc:
        failures.append(str(exc))
        return
    latencies.append((time.perf_counter() - started) * 1000)

    for request_index in range(requests_per_client):
        score = client_index * 1000 + request_index
        started = time.perf_counter()
        try:
            result = client.request(f"SUBMIT_SCORE {json.dumps(token)} {score}")
            if result.get("status") != "ok":
                failures.append(json.dumps(result))
            client.request("GET_LEADERBOARD 10")
        except Exception as exc:
            failures.append(str(exc))
        latencies.append((time.perf_counter() - started) * 1000)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark the distributed leaderboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--cafile", default=DEFAULT_CAFILE)
    parser.add_argument("--clients", type=int, default=100)
    parser.add_argument("--requests-per-client", type=int, default=5)
    parser.add_argument("--output", default="metrics/benchmark_latest.json")
    args = parser.parse_args()

    os.makedirs(os.path.dirname(args.output), exist_ok=True)

    latencies: List[float] = []
    failures: List[str] = []
    threads = []
    started = time.perf_counter()

    for client_index in range(args.clients):
        thread = threading.Thread(
            target=worker,
            args=(args.host, args.port, args.cafile, client_index, args.requests_per_client, latencies, failures),
            daemon=True,
        )
        thread.start()
        threads.append(thread)

    for thread in threads:
        thread.join()

    elapsed = time.perf_counter() - started
    total_operations = args.clients * (args.requests_per_client + 1)
    ordered = sorted(latencies)
    report = {
        "status": "ok",
        "clients": args.clients,
        "requests_per_client": args.requests_per_client,
        "total_operations": total_operations,
        "duration_seconds": round(elapsed, 2),
        "throughput_rps": round(total_operations / elapsed, 2) if elapsed > 0 else 0.0,
        "avg_latency_ms": round(statistics.fmean(latencies), 2) if latencies else 0.0,
        "p95_latency_ms": round(ordered[int(0.95 * (len(ordered) - 1))], 2) if ordered else 0.0,
        "max_latency_ms": round(max(ordered), 2) if ordered else 0.0,
        "failures": len(failures),
        "generated_at_epoch": round(time.time()),
    }

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
