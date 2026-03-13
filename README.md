# Secure Multi-User Leaderboard System

A distributed Deliverable-1-ready leaderboard platform built with Python, low-level TCP sockets, TLS, PostgreSQL, a TCP load balancer, a browser dashboard, and benchmark tooling.

## Features

- TLS-encrypted socket protocol for all client-to-server and node-to-node communication
- Multiple concurrent clients handled with explicit socket accept/read/write loops
- PostgreSQL-backed authentication, sessions, scores, and rankings
- Separate admin and user access paths
- Round-robin TCP load balancer
- Multiple leaderboard nodes sharing PostgreSQL and exposing node health
- Browser dashboard for leaderboard, user auth, admin metrics, health, and abnormal scores
- Benchmark tool for 100+ concurrent clients

## Architecture

```text
CLI / Browser Dashboard
         |
         v
  TCP Load Balancer (round robin)
         |
    -----------------------------
    |            |             |
    v            v             v
 Leaderboard  Leaderboard  Leaderboard
   Node 1       Node 2       Node 3
    |            |             |
    -------- PostgreSQL --------
```

Peer health probing between leaderboard nodes also uses the same TLS socket protocol.

## Deliverable 1 Criteria Mapping

- Socket programming: explicit `socket()`, `bind()`, `listen()`, `accept()`, `recv()/sendall()`, TLS wrapping, connection cleanup
- Security: TLS for socket traffic, PBKDF2 password hashing, token-based sessions
- Multiple clients: thread-per-connection server and concurrent benchmark client
- Distributed design: load balancer plus multiple nodes plus shared DB plus node metrics
- Functional correctness: registration, login, score submit/update, leaderboard, rank lookup, search, admin operations
- Performance evaluation: throughput, latency, active connections, request counts, benchmark output

## Project Layout

```text
benchmark/
client/
common/
config/
dashboard/
db/
load_balancer/
scripts/
server/
docker-compose.yml
requirements.txt
```

## Socket Protocol

Requests are newline-delimited text commands. Responses are newline-delimited JSON.

Example requests:

```text
REGISTER alice s3cret123
LOGIN alice s3cret123
SUBMIT_SCORE <token> 250
GET_LEADERBOARD 10
GET_RANK alice
SEARCH_PLAYER ali 10
ADMIN_METRICS <admin_token>
ADMIN_USERS <admin_token>
ADMIN_RESET_SCORE <admin_token> alice
ADMIN_ABNORMAL <admin_token> 100000
ADMIN_HEALTH <admin_token>
NODE_HEALTH <node_shared_secret>
```

Example response:

```json
{"status":"ok","message":"login successful","data":{"token":"...","role":"user","username":"alice"}}
```

## PostgreSQL Schema

Core tables:

- `users(id, username, password_hash, role, created_at)`
- `scores(id, user_id, score, updated_at)`
- `sessions(id, user_id, token, expires_at, created_at)`

View:

- `rankings(user_id, username, score, rank)`

Schema file: [db/schema.sql](/Users/bhuvibhardwaj/Dev/CN_project/db/schema.sql)

## Quick Start

## 1. Install dependencies

```bash
cd /Users/bhuvibhardwaj/Dev/CN_project
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Start PostgreSQL

Option A: local PostgreSQL

Create a database and user, then export:

```bash
export DATABASE_URL=postgresql://leaderboard:leaderboard@127.0.0.1:5432/leaderboard
```

Option B: Docker

```bash
docker compose up -d postgres
```

## 3. Generate TLS certificates

```bash
./scripts/generate_certs.sh
```

## 4. Initialize the database

```bash
python3 scripts/init_db.py --dsn "$DATABASE_URL"
python3 db/bootstrap_admin.py --dsn "$DATABASE_URL" --username admin --password admin123
```

## 5. Start leaderboard nodes

```bash
python3 -m server.app --node-id node1 --host 127.0.0.1 --port 9101 --dsn "$DATABASE_URL" --peers 127.0.0.1:9102,127.0.0.1:9103
python3 -m server.app --node-id node2 --host 127.0.0.1 --port 9102 --dsn "$DATABASE_URL" --peers 127.0.0.1:9101,127.0.0.1:9103
python3 -m server.app --node-id node3 --host 127.0.0.1 --port 9103 --dsn "$DATABASE_URL" --peers 127.0.0.1:9101,127.0.0.1:9102
```

## 6. Start the load balancer

```bash
python3 -m load_balancer.app --host 127.0.0.1 --port 9000 --backends 127.0.0.1:9101,127.0.0.1:9102,127.0.0.1:9103 --metrics-host 127.0.0.1 --metrics-port 9001
```

## 7. Start the dashboard

```bash
python3 -m dashboard.app \
  --host 0.0.0.0 \
  --port 8080 \
  --leaderboard-host 127.0.0.1 \
  --leaderboard-port 9000 \
  --nodes 127.0.0.1:9101,127.0.0.1:9102,127.0.0.1:9103 \
  --balancer-metrics-url http://127.0.0.1:9001/metrics
```

Then open `http://127.0.0.1:8080`.

## 8. Start CLI client

```bash
python3 -m client.cli --host 127.0.0.1 --port 9000
```

## 9. Run benchmark

```bash
python3 -m benchmark.run --host 127.0.0.1 --port 9000 --clients 100 --requests-per-client 5
```

Benchmark output is written to `metrics/benchmark_latest.json`.

## Dashboard Notes

The dashboard provides:

- public leaderboard and player search
- user register/login and score submission
- admin login
- admin-only users list
- admin-only abnormal score report
- admin-only server and balancer metrics

The dashboard polls JSON endpoints every few seconds.

## Admin Bootstrap

Create or update the initial admin:

```bash
python3 db/bootstrap_admin.py --dsn "$DATABASE_URL" --username admin --password admin123
```

## Security Notes

- TLS is enforced on leaderboard sockets
- passwords use PBKDF2-HMAC-SHA256 with per-password random salts
- sessions are random tokens stored in PostgreSQL with expiry
- invalid commands return JSON errors
- connection drops and handshake failures are handled per connection

## Global Access

To make the dashboard globally accessible:

1. Deploy on a cloud VM.
2. Run dashboard on `0.0.0.0`.
3. Put NGINX or Caddy in front of the dashboard with HTTPS.
4. Keep node ports private; expose only the dashboard and any intended public socket endpoint.

## Design Notes

Why shared PostgreSQL instead of score replication:

- Deliverable 1 needs functional correctness and distributed architecture.
- Shared PostgreSQL keeps rankings consistent across nodes.
- Node-to-node TLS socket communication is still demonstrated through peer health probing and internal node health exchange.

## Testing Guidance

- Register a user from CLI or dashboard
- Login and submit scores
- Verify leaderboard updates
- Login as admin and inspect metrics
- Run benchmark and discuss latency/throughput from dashboard and JSON report

## Mermaid Diagram

```mermaid
flowchart LR
    A["Clients (CLI / Browser)"] --> B["TCP Load Balancer"]
    B --> C["Leaderboard Node 1"]
    B --> D["Leaderboard Node 2"]
    B --> E["Leaderboard Node 3"]
    C --> F["PostgreSQL"]
    D --> F
    E --> F
    G["Dashboard HTTP Server"] --> B
    G --> C
    G --> D
    G --> E
```
