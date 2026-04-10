"""
Task 4 — Set up the SQLite database for the SQL Learning Game.
Run once before launching the app.
"""

import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "sql_game.db")


SCHEMA_AND_SEED = """
-- ─────────────────────────────────────────────────────────────
-- GAME DATASET: A medieval kingdom's records
--   Tables: kingdoms, heroes, quests, items, hero_items
-- ─────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS kingdoms (
    id      INTEGER PRIMARY KEY,
    name    TEXT    NOT NULL,
    region  TEXT    NOT NULL,
    pop     INTEGER NOT NULL,
    founded INTEGER NOT NULL   -- year
);

CREATE TABLE IF NOT EXISTS heroes (
    id          INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL,
    class       TEXT    NOT NULL,
    level       INTEGER NOT NULL,
    gold        INTEGER NOT NULL,
    kingdom_id  INTEGER REFERENCES kingdoms(id)
);

CREATE TABLE IF NOT EXISTS quests (
    id          INTEGER PRIMARY KEY,
    title       TEXT    NOT NULL,
    difficulty  TEXT    NOT NULL,  -- Easy / Medium / Hard
    reward_gold INTEGER NOT NULL,
    hero_id     INTEGER REFERENCES heroes(id),
    completed   INTEGER NOT NULL DEFAULT 0   -- 0/1
);

CREATE TABLE IF NOT EXISTS items (
    id      INTEGER PRIMARY KEY,
    name    TEXT    NOT NULL,
    type    TEXT    NOT NULL,   -- Weapon / Armor / Potion
    value   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS hero_items (
    hero_id INTEGER REFERENCES heroes(id),
    item_id INTEGER REFERENCES items(id),
    PRIMARY KEY (hero_id, item_id)
);

-- ── Seed data ──────────────────────────────────────────────────────────────

DELETE FROM hero_items;
DELETE FROM quests;
DELETE FROM heroes;
DELETE FROM items;
DELETE FROM kingdoms;

INSERT INTO kingdoms VALUES
  (1, 'Ironhold',    'North',  120000, 834),
  (2, 'Sunvale',     'South',   85000, 1102),
  (3, 'Mistwood',    'East',    47000, 950),
  (4, 'Stormcliff',  'West',    63000, 1211),
  (5, 'Ashfen',      'North',   32000, 1380);

INSERT INTO heroes VALUES
  (1,  'Aldric',    'Warrior',  15, 2400, 1),
  (2,  'Lyria',     'Mage',     22, 5800, 2),
  (3,  'Brom',      'Rogue',    10, 1100, 1),
  (4,  'Seraphine', 'Paladin',  18, 3200, 3),
  (5,  'Draven',    'Warrior',   7,  600, 4),
  (6,  'Nyx',       'Mage',     30, 9100, 2),
  (7,  'Torsten',   'Rogue',    14, 1900, 5),
  (8,  'Elara',     'Paladin',  25, 4700, 3),
  (9,  'Cain',      'Warrior',   5,  300, NULL),
  (10, 'Mirelle',   'Mage',     19, 4100, 1);

INSERT INTO quests VALUES
  (1,  'Slay the Cave Troll',      'Easy',   200, 1, 1),
  (2,  'Retrieve the Lost Tome',   'Medium', 500, 2, 1),
  (3,  'Infiltrate the Fort',      'Hard',  1000, 3, 0),
  (4,  'Escort the Merchant',      'Easy',   150, 4, 1),
  (5,  'Banish the Shadow',        'Hard',  1200, 6, 1),
  (6,  'Find the Missing Prince',  'Medium', 450, 7, 0),
  (7,  'Cleanse the Dark Forest',  'Hard',   900, 8, 1),
  (8,  'Deliver the Sealed Letter','Easy',   100, 5, 0),
  (9,  'Defeat the Dragon',        'Hard',  2000, 2, 0),
  (10, 'Guard the Festival',       'Easy',   120, 1, 1);

INSERT INTO items VALUES
  (1, 'Iron Sword',     'Weapon',  300),
  (2, 'Steel Shield',   'Armor',   450),
  (3, 'Fire Staff',     'Weapon',  800),
  (4, 'Health Potion',  'Potion',   50),
  (5, 'Shadow Cloak',   'Armor',   600),
  (6, 'Holy Mace',      'Weapon',  550),
  (7, 'Mana Potion',    'Potion',   75),
  (8, 'Plate Armor',    'Armor',   900),
  (9, 'Dragon Dagger',  'Weapon', 1200),
  (10,'Elixir of Life', 'Potion',  200);

INSERT INTO hero_items VALUES
  (1, 1), (1, 2),
  (2, 3), (2, 7),
  (3, 5), (3, 4),
  (4, 6), (4, 2),
  (5, 1),
  (6, 3), (6, 9),
  (7, 4), (7, 5),
  (8, 8), (8, 6),
  (10, 3), (10, 7);

-- ── Progress tracking ─────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS player_progress (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    player_name TEXT NOT NULL DEFAULT 'Player',
    level_id    INTEGER NOT NULL,
    completed   INTEGER NOT NULL DEFAULT 0,
    attempts    INTEGER NOT NULL DEFAULT 0,
    ts          TEXT DEFAULT (datetime('now')),
    UNIQUE(player_name, level_id)
);
"""


def setup():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_AND_SEED)
    conn.commit()
    conn.close()
    print("Database ready:", DB_PATH)


if __name__ == "__main__":
    setup()
