# Deliverable 1 Demo Flow

This is the clean live-demo sequence for the first review.

## Setup before the demo

1. Start PostgreSQL.
2. Initialize the schema.
3. Bootstrap the admin account.
4. Start three leaderboard nodes.
5. Start the load balancer.
6. Start the dashboard.

## Live demonstration sequence

### 1. Show the architecture

- Open the landing page and briefly explain:
  - clients connect through the load balancer
  - requests go to multiple TLS socket servers
  - PostgreSQL stores users, sessions, and scores
  - the dashboard shows system metrics and status

### 2. Register a user

- Open `/user`
- Register `demo_user`
- Expected result:
  - success message

### 3. Login

- Login as `demo_user`
- Expected result:
  - username appears
  - score submission and player tools are visible

### 4. Submit and update score

- Submit `120`
- Refresh the leaderboard
- Submit `250`
- Expected result:
  - leaderboard changes
  - player score updates

### 5. Rank and search

- Use rank lookup for `demo_user`
- Use search for `demo`
- Expected result:
  - player rank appears
  - search results appear without errors

### 6. Admin flow

- Open `/admin`
- Login with the admin account
- Load cluster metrics
- View users
- Detect abnormal scores
- Reset the `demo_user` score
- Return to `/user` and refresh
- Expected result:
  - score reset is visible

### 7. Distributed evidence

- Show:
  - node health
  - request counts
  - active connections
  - requests per second

### 8. Performance evidence

Run:

```bash
python3 -m benchmark.run --host 127.0.0.1 --port 9000 --clients 100 --requests-per-client 5
```

Then explain:

- average latency
- p95 latency
- throughput
- total operations
- failure count
