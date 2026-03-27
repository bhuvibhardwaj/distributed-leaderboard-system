# Testing, Refinements, and Stability Notes

Use this as the basis for the report or viva explanation.

## Functional testing completed

- User registration
- User login
- Score submission and update
- Leaderboard retrieval
- Rank lookup
- Player search
- Admin login
- Admin metrics retrieval
- Users listing
- Abnormal score detection
- Score reset

## Performance testing completed

- Concurrent client benchmark implemented in `benchmark/run.py`
- Metrics captured:
  - average latency
  - p95 latency
  - max latency
  - throughput
  - total operations
  - failure count

## Refinements made after testing

### 1. Safer malformed command handling

- Problem:
  malformed quoted commands could trigger parser exceptions
- Fix:
  `common/protocol.py` now converts parser errors into explicit malformed-command responses

### 2. Better abrupt disconnect handling

- Problem:
  client socket code assumed every request receives JSON
- Fix:
  `client/socket_client.py` now detects empty reads and raises a clear connection error

### 3. Clearer request error reporting

- Problem:
  malformed command input could surface as a generic internal server error
- Fix:
  `server/node.py` now returns direct user-facing malformed-command errors

### 4. Improved burst tolerance

- Problem:
  a small default accept backlog can increase failures during connection bursts
- Fix:
  `server/node.py` now uses `listen(128)` to improve stability under concurrency

## Edge cases handled

- invalid commands
- malformed quoted commands
- invalid login credentials
- invalid or expired sessions
- invalid score input
- invalid threshold input
- abrupt client disconnects
- TLS handshake failures
- unreachable peer node during health probes
- missing or malformed dashboard responses

## Suggested observations during evaluation

- Throughput increases as concurrent clients increase until queueing overhead becomes visible.
- Average latency usually remains lower than p95 latency, which reflects burst pressure and contention.
- Failures should remain near zero in healthy runs.
- Load balancer and node metrics together show the distributed nature of the system.
