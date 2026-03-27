import secrets
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

import psycopg


class LeaderboardRepository:
    def __init__(self, dsn: str, session_ttl_minutes: int) -> None:
        self.dsn = dsn
        self.session_ttl_minutes = session_ttl_minutes

    def create_user(self, username: str, password_hash: str, role: str = "user") -> Dict[str, object]:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM users WHERE username = %s", (username,))
                if cur.fetchone():
                    return {"created": False, "reason": "username already exists"}
                cur.execute(
                    "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s) RETURNING id",
                    (username, password_hash, role),
                )
                user_id = cur.fetchone()[0]
                cur.execute("INSERT INTO scores (user_id, score) VALUES (%s, 0) ON CONFLICT (user_id) DO NOTHING", (user_id,))
            conn.commit()
        return {"created": True, "user_id": user_id}

    def get_user_by_username(self, username: str) -> Optional[Dict[str, object]]:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, username, password_hash, role, created_at FROM users WHERE username = %s",
                    (username,),
                )
                row = cur.fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "username": row[1],
            "password_hash": row[2],
            "role": row[3],
            "created_at": row[4].isoformat(),
        }

    def create_session(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=self.session_ttl_minutes)
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO sessions (user_id, token, expires_at)
                    VALUES (%s, %s, %s)
                    """,
                    (user_id, token, expires_at),
                )
            conn.commit()
        return token

    def get_session(self, token: str) -> Optional[Dict[str, object]]:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT s.id, s.user_id, s.token, s.expires_at, u.username, u.role
                    FROM sessions s
                    JOIN users u ON u.id = s.user_id
                    WHERE s.token = %s AND s.expires_at > NOW()
                    """,
                    (token,),
                )
                row = cur.fetchone()
        if not row:
            return None
        return {
            "session_id": row[0],
            "user_id": row[1],
            "token": row[2],
            "expires_at": row[3].isoformat(),
            "username": row[4],
            "role": row[5],
        }

    def delete_session(self, token: str) -> None:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM sessions WHERE token = %s", (token,))
            conn.commit()

    def upsert_score(self, user_id: int, score: int) -> None:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO scores (user_id, score, updated_at)
                    VALUES (%s, %s, NOW())
                    ON CONFLICT (user_id)
                    DO UPDATE SET score = EXCLUDED.score, updated_at = NOW()
                    """,
                    (user_id, score),
                )
            conn.commit()

    def get_leaderboard(self, limit: int) -> List[Dict[str, object]]:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT user_id, username, score, rank FROM rankings ORDER BY rank ASC LIMIT %s",
                    (limit,),
                )
                rows = cur.fetchall()
        return [{"user_id": row[0], "username": row[1], "score": row[2], "rank": row[3]} for row in rows]

    def get_rank(self, username: str) -> Optional[Dict[str, object]]:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT user_id, username, score, rank FROM rankings WHERE username = %s",
                    (username,),
                )
                row = cur.fetchone()
        if not row:
            return None
        return {"user_id": row[0], "username": row[1], "score": row[2], "rank": row[3]}

    def search_players(self, query: str, limit: int) -> List[Dict[str, object]]:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT user_id, username, score, rank
                    FROM rankings
                    WHERE username ILIKE %s
                    ORDER BY rank ASC
                    LIMIT %s
                    """,
                    (f"%{query}%", limit),
                )
                rows = cur.fetchall()
        return [{"user_id": row[0], "username": row[1], "score": row[2], "rank": row[3]} for row in rows]

    def get_all_users(self) -> List[Dict[str, object]]:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT u.id, u.username, u.role, u.created_at, COALESCE(s.score, 0) AS score
                    FROM users u
                    LEFT JOIN scores s ON s.user_id = u.id
                    ORDER BY u.created_at ASC
                    """
                )
                rows = cur.fetchall()
        return [
            {
                "id": row[0],
                "username": row[1],
                "role": row[2],
                "created_at": row[3].isoformat(),
                "score": row[4],
            }
            for row in rows
        ]

    def reset_score(self, username: str) -> bool:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE scores
                    SET score = 0, updated_at = NOW()
                    WHERE user_id = (SELECT id FROM users WHERE username = %s)
                    """,
                    (username,),
                )
                updated = cur.rowcount > 0
            conn.commit()
        return updated

    def delete_user(self, username: str) -> bool:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM users WHERE username = %s", (username,))
                deleted = cur.rowcount > 0
            conn.commit()
        return deleted

    def abnormal_scores(self, threshold: int) -> List[Dict[str, object]]:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT u.username, s.score, s.updated_at
                    FROM scores s
                    JOIN users u ON u.id = s.user_id
                    WHERE s.score >= %s
                    ORDER BY s.score DESC
                    """,
                    (threshold,),
                )
                rows = cur.fetchall()
        return [{"username": row[0], "score": row[1], "updated_at": row[2].isoformat()} for row in rows]

    def health(self) -> Dict[str, object]:
        with psycopg.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT NOW(), (SELECT COUNT(*) FROM users), (SELECT COUNT(*) FROM sessions WHERE expires_at > NOW())")
                row = cur.fetchone()
        return {
            "db_time": row[0].isoformat(),
            "user_count": row[1],
            "active_sessions": row[2],
        }
