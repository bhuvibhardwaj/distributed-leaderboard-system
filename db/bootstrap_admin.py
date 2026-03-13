import argparse

import psycopg

from common.auth import hash_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or update an admin user")
    parser.add_argument("--dsn", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()

    with psycopg.connect(args.dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (username, password_hash, role)
                VALUES (%s, %s, 'admin')
                ON CONFLICT (username)
                DO UPDATE SET password_hash = EXCLUDED.password_hash, role = 'admin'
                """,
                (args.username, hash_password(args.password)),
            )
        conn.commit()
    print(f"admin ready: {args.username}")


if __name__ == "__main__":
    main()
