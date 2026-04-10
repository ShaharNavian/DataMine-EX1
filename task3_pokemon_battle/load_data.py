"""
Task 3.1 — Load Pokemon.csv into SQLite (via sqlite3).
Also seeds the type-effectiveness table.
Usage: python load_data.py --csv Pokemon.csv
"""

import argparse
import csv
import os
import sqlite3
import sys

DB_PATH = os.path.join(os.path.dirname(__file__), "pokemon.db")

CREATE_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS pokemon (
    id          INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL UNIQUE,
    type1       TEXT    NOT NULL,
    type2       TEXT,
    hp          INTEGER NOT NULL,
    attack      INTEGER NOT NULL,
    defense     INTEGER NOT NULL,
    sp_atk      INTEGER NOT NULL,
    sp_def      INTEGER NOT NULL,
    speed       INTEGER NOT NULL,
    generation  INTEGER NOT NULL,
    legendary   INTEGER NOT NULL DEFAULT 0   -- 0/1 bool
);

-- type effectiveness: attacker_type vs defender_type → multiplier (stored *10 to stay integer)
-- e.g. multiplier=20 means 2× damage, 5 means 0.5×, 0 means immune
CREATE TABLE IF NOT EXISTS type_effectiveness (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    attacker_type   TEXT NOT NULL,
    defender_type   TEXT NOT NULL,
    multiplier_x10  INTEGER NOT NULL,   -- actual multiplier × 10
    UNIQUE(attacker_type, defender_type)
);

-- battle history for cheat audit
CREATE TABLE IF NOT EXISTS battle_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    battle_id   TEXT NOT NULL,
    turn        INTEGER,
    event_type  TEXT,   -- 'attack', 'cheat', 'faint', 'win'
    attacker    TEXT,
    defender    TEXT,
    damage      INTEGER,
    cheat_used  TEXT,
    details     TEXT,
    ts          TEXT DEFAULT (datetime('now'))
);

-- Cheat audit view: pokemon whose stats exceed natural dataset maximums
CREATE VIEW IF NOT EXISTS cheat_audit AS
SELECT p.name,
       p.hp, p.attack, p.defense, p.sp_atk, p.sp_def, p.speed,
       (SELECT MAX(hp)     FROM pokemon WHERE name != p.name) AS max_natural_hp,
       CASE WHEN p.hp     > (SELECT MAX(hp)     FROM pokemon WHERE name != p.name) THEN 1 ELSE 0 END AS hp_cheated,
       CASE WHEN p.attack > (SELECT MAX(attack) FROM pokemon WHERE name != p.name) THEN 1 ELSE 0 END AS atk_cheated,
       CASE WHEN p.defense> (SELECT MAX(defense)FROM pokemon WHERE name != p.name) THEN 1 ELSE 0 END AS def_cheated,
       CASE WHEN p.sp_atk > (SELECT MAX(sp_atk) FROM pokemon WHERE name != p.name) THEN 1 ELSE 0 END AS spatk_cheated,
       CASE WHEN p.sp_def > (SELECT MAX(sp_def) FROM pokemon WHERE name != p.name) THEN 1 ELSE 0 END AS spdef_cheated,
       CASE WHEN p.speed  > (SELECT MAX(speed)  FROM pokemon WHERE name != p.name) THEN 1 ELSE 0 END AS spd_cheated
FROM pokemon p;
"""

# Simplified type effectiveness table (Fire > Grass > Water > Fire + many others)
# multiplier_x10: 20 = 2×, 10 = 1×, 5 = 0.5×, 0 = 0×
TYPE_EFFECTIVENESS = [
    # (attacker, defender, x10)
    ("Fire",    "Grass",    20), ("Fire",   "Ice",     20), ("Fire",  "Bug",    20), ("Fire",   "Steel",   20),
    ("Fire",    "Water",     5), ("Fire",   "Rock",     5), ("Fire",  "Fire",    5), ("Fire",   "Dragon",   5),
    ("Water",   "Fire",     20), ("Water",  "Ground",  20), ("Water", "Rock",   20),
    ("Water",   "Grass",     5), ("Water",  "Water",    5), ("Water", "Dragon",  5),
    ("Grass",   "Water",    20), ("Grass",  "Ground",  20), ("Grass", "Rock",   20),
    ("Grass",   "Fire",      5), ("Grass",  "Grass",    5), ("Grass", "Poison",  5),
    ("Grass",   "Flying",    5), ("Grass",  "Bug",      5), ("Grass", "Dragon",  5), ("Grass", "Steel",  5),
    ("Electric","Water",    20), ("Electric","Flying",  20),
    ("Electric","Grass",     5), ("Electric","Electric", 5), ("Electric","Dragon", 5),
    ("Electric","Ground",    0),
    ("Normal",  "Rock",      5), ("Normal", "Steel",    5),
    ("Normal",  "Ghost",     0),
    ("Fighting","Normal",   20), ("Fighting","Rock",    20), ("Fighting","Steel", 20),
    ("Fighting","Ice",      20), ("Fighting","Dark",    20),
    ("Fighting","Poison",    5), ("Fighting","Bug",      5), ("Fighting","Psychic",5),
    ("Fighting","Flying",    5), ("Fighting","Fairy",    5),
    ("Fighting","Ghost",     0),
    ("Psychic", "Fighting", 20), ("Psychic","Poison",   20),
    ("Psychic", "Psychic",   5), ("Psychic","Steel",     5),
    ("Psychic", "Dark",      0),
    ("Ghost",   "Psychic",  20), ("Ghost",  "Ghost",    20),
    ("Ghost",   "Normal",    0), ("Ghost",  "Dark",      5),
    ("Dragon",  "Dragon",   20),
    ("Dragon",  "Steel",     5),
    ("Dragon",  "Fairy",     0),
    ("Ice",     "Dragon",   20), ("Ice",    "Flying",   20), ("Ice", "Grass", 20), ("Ice", "Ground", 20),
    ("Ice",     "Water",     5), ("Ice",    "Ice",       5), ("Ice", "Steel",  5), ("Ice", "Fire",    5),
    ("Dark",    "Psychic",  20), ("Dark",   "Ghost",    20),
    ("Dark",    "Fighting",  5), ("Dark",   "Dark",      5), ("Dark", "Fairy",  5),
    ("Rock",    "Flying",   20), ("Rock",   "Bug",      20), ("Rock","Fire",   20), ("Rock","Ice",    20),
    ("Rock",    "Fighting",  5), ("Rock",   "Ground",    5), ("Rock","Steel",   5),
    ("Ground",  "Fire",     20), ("Ground", "Electric", 20), ("Ground","Poison",20),
    ("Ground",  "Rock",     20), ("Ground", "Steel",    20),
    ("Ground",  "Grass",     5), ("Ground", "Bug",       5),
    ("Ground",  "Flying",    0),
    ("Bug",     "Grass",    20), ("Bug",    "Psychic",  20), ("Bug", "Dark",   20),
    ("Bug",     "Fire",      5), ("Bug",    "Fighting",  5), ("Bug","Flying",   5),
    ("Bug",     "Ghost",     5), ("Bug",    "Steel",     5), ("Bug","Fairy",    5),
    ("Flying",  "Grass",    20), ("Flying", "Fighting", 20), ("Flying","Bug",  20),
    ("Flying",  "Electric",  5), ("Flying", "Rock",      5), ("Flying","Steel", 5),
    ("Poison",  "Grass",    20), ("Poison", "Fairy",    20),
    ("Poison",  "Poison",    5), ("Poison", "Ground",    5), ("Poison","Rock",  5),
    ("Poison",  "Ghost",     5), ("Poison", "Steel",     0),
    ("Steel",   "Ice",      20), ("Steel",  "Rock",     20), ("Steel","Fairy",  20),
    ("Steel",   "Fire",      5), ("Steel",  "Water",     5), ("Steel","Electric",5),
    ("Steel",   "Steel",     5),
    ("Fairy",   "Fighting", 20), ("Fairy",  "Dragon",   20), ("Fairy","Dark",  20),
    ("Fairy",   "Fire",      5), ("Fairy",  "Poison",    5), ("Fairy","Steel",  5),
]

# All types default to 1× if not listed above (handled in code)
ALL_TYPES = [
    "Normal","Fire","Water","Electric","Grass","Ice","Fighting","Poison","Ground",
    "Flying","Psychic","Bug","Rock","Ghost","Dragon","Dark","Steel","Fairy",
]


def seed_type_effectiveness(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute("DELETE FROM type_effectiveness")
    # Insert explicit entries
    cur.executemany(
        "INSERT OR REPLACE INTO type_effectiveness (attacker_type, defender_type, multiplier_x10) VALUES (?,?,?)",
        TYPE_EFFECTIVENESS,
    )
    # Fill in 1× defaults for pairs not listed
    existing = {(r[0], r[1]) for r in cur.execute(
        "SELECT attacker_type, defender_type FROM type_effectiveness"
    ).fetchall()}
    defaults = []
    for atk in ALL_TYPES:
        for dfe in ALL_TYPES:
            if (atk, dfe) not in existing:
                defaults.append((atk, dfe, 10))
    cur.executemany(
        "INSERT OR IGNORE INTO type_effectiveness (attacker_type, defender_type, multiplier_x10) VALUES (?,?,?)",
        defaults,
    )
    conn.commit()


def load_pokemon(conn: sqlite3.Connection, filepath: str) -> int:
    cur = conn.cursor()
    cur.execute("DELETE FROM pokemon")
    count = 0
    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            # Handle various column name spellings
            def g(keys, default=0):
                for k in keys:
                    if k in row and row[k] not in ("", None):
                        try:
                            return row[k]
                        except Exception:
                            pass
                return default

            name  = (row.get("Name") or row.get("name") or "").strip()
            type1 = (row.get("Type 1") or row.get("Type1") or row.get("type1") or "Normal").strip()
            type2 = (row.get("Type 2") or row.get("Type2") or row.get("type2") or "").strip() or None
            try:
                pk_id = int(row.get("#") or row.get("Id") or row.get("id") or count + 1)
            except ValueError:
                pk_id = count + 1
            try:
                hp    = int(row.get("HP") or row.get("hp") or 45)
                atk   = int(row.get("Attack") or row.get("attack") or 45)
                defe  = int(row.get("Defense") or row.get("defense") or 45)
                spatk = int(row.get("Sp. Atk") or row.get("SpAtk") or row.get("sp_atk") or 45)
                spdef = int(row.get("Sp. Def") or row.get("SpDef") or row.get("sp_def") or 45)
                speed = int(row.get("Speed") or row.get("speed") or 45)
                gen   = int(row.get("Generation") or row.get("generation") or 1)
                leg_raw = str(row.get("Legendary") or row.get("legendary") or "False")
                legendary = 1 if leg_raw.lower() in ("true", "1", "yes") else 0
            except ValueError:
                continue
            if not name:
                continue
            rows.append((pk_id, name, type1, type2, hp, atk, defe, spatk, spdef, speed, gen, legendary))
            count += 1
    cur.executemany(
        "INSERT OR REPLACE INTO pokemon VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        rows,
    )
    conn.commit()
    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True, help="Path to Pokemon.csv")
    args = parser.parse_args()
    if not os.path.exists(args.csv):
        sys.exit(f"File not found: {args.csv}")

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(CREATE_SCHEMA)

    print(f"Loading {args.csv} …")
    n = load_pokemon(conn, args.csv)
    print(f"  {n} Pokémon loaded.")

    print("Seeding type effectiveness table …")
    seed_type_effectiveness(conn)
    print("  Done.")

    conn.close()
    print("Database ready:", DB_PATH)


if __name__ == "__main__":
    main()
