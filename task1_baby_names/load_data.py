"""
Task 1.1 — Load NationalNames.csv (and optionally StateNames.csv) into SQLite.
Run this script once before launching the Streamlit app.

Usage:
    python load_data.py --national NationalNames.csv [--state StateNames.csv]
"""

import argparse
import sqlite3
import csv
import os
import sys
import time

DB_PATH = os.path.join(os.path.dirname(__file__), "baby_names.db")


def create_schema(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS national_names (
            id      INTEGER PRIMARY KEY,
            name    TEXT    NOT NULL,
            year    INTEGER NOT NULL,
            gender  TEXT    NOT NULL CHECK(gender IN ('M','F')),
            count   INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS state_names (
            id      INTEGER PRIMARY KEY,
            state   TEXT    NOT NULL,
            gender  TEXT    NOT NULL CHECK(gender IN ('M','F')),
            year    INTEGER NOT NULL,
            name    TEXT    NOT NULL,
            count   INTEGER NOT NULL
        );

        -- Index 1: (name, gender) on national_names
        -- Speeds up queries that look up a specific name (or name+gender),
        -- e.g. "Show popularity of 'Emma' over time" — the full table scan
        -- over 1.8 M rows drops to a tiny index seek.
        CREATE INDEX IF NOT EXISTS idx_national_name_gender
            ON national_names (name, gender);

        -- Index 2: year on national_names
        -- Speeds up year-range filters and GROUP BY year aggregations used
        -- in the "percentage of all births" calculation and decade charts.
        CREATE INDEX IF NOT EXISTS idx_national_year
            ON national_names (year);

        -- Index 3 (bonus): (state, name) on state_names
        -- Speeds up state-level name look-ups in the optional state dataset.
        CREATE INDEX IF NOT EXISTS idx_state_name
            ON state_names (state, name);
    """)
    conn.commit()


def load_csv(conn: sqlite3.Connection, filepath: str, table: str) -> int:
    cur = conn.cursor()
    cur.execute(f"DELETE FROM {table}")
    count = 0
    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            if table == "national_names":
                rows.append((
                    int(row["Id"]),
                    row["Name"],
                    int(row["Year"]),
                    row["Gender"],
                    int(row["Count"]),
                ))
            else:  # state_names
                rows.append((
                    int(row["Id"]),
                    row["State"],
                    row["Gender"],
                    int(row["Year"]),
                    row["Name"],
                    int(row["Count"]),
                ))
            if len(rows) >= 50_000:
                if table == "national_names":
                    cur.executemany(
                        "INSERT INTO national_names VALUES (?,?,?,?,?)", rows
                    )
                else:
                    cur.executemany(
                        "INSERT INTO state_names VALUES (?,?,?,?,?,?)", rows
                    )
                count += len(rows)
                rows = []
                print(f"  Inserted {count:,} rows into {table}...", end="\r")
        if rows:
            if table == "national_names":
                cur.executemany(
                    "INSERT INTO national_names VALUES (?,?,?,?,?)", rows
                )
            else:
                cur.executemany(
                    "INSERT INTO state_names VALUES (?,?,?,?,?,?)", rows
                )
            count += len(rows)
    conn.commit()
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Load baby-names CSVs into SQLite")
    parser.add_argument("--national", required=True, help="Path to NationalNames.csv")
    parser.add_argument("--state", default=None, help="Path to StateNames.csv (optional)")
    args = parser.parse_args()

    if not os.path.exists(args.national):
        sys.exit(f"Error: file not found: {args.national}")

    print(f"Creating / connecting to database: {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")

    print("Creating schema …")
    create_schema(conn)

    print(f"Loading {args.national} …")
    t0 = time.time()
    n = load_csv(conn, args.national, "national_names")
    print(f"  Done — {n:,} rows in {time.time()-t0:.1f}s")

    if args.state:
        if not os.path.exists(args.state):
            print(f"Warning: state file not found ({args.state}), skipping.")
        else:
            print(f"Loading {args.state} …")
            t0 = time.time()
            n = load_csv(conn, args.state, "state_names")
            print(f"  Done — {n:,} rows in {time.time()-t0:.1f}s")

    conn.close()
    print("All done! Database ready at:", DB_PATH)


if __name__ == "__main__":
    main()
