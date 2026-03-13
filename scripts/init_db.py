import argparse
from pathlib import Path

import psycopg


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize PostgreSQL schema")
    parser.add_argument("--dsn", required=True)
    parser.add_argument("--schema", default="db/schema.sql")
    args = parser.parse_args()

    schema = Path(args.schema).read_text(encoding="utf-8")
    with psycopg.connect(args.dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(schema)
        conn.commit()
    print("database initialized")


if __name__ == "__main__":
    main()
