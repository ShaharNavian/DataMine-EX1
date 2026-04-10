"""
Level definitions for the SQL Quest learning game.
Each level has:
  - title, story, concept taught
  - task description
  - solution query (used to generate the "correct" result set)
  - checker function (validates learner result vs correct result)
  - hints (list, revealed one at a time)
"""

import pandas as pd
import sqlite3
from typing import Callable


def df_equal_unordered(df1: pd.DataFrame, df2: pd.DataFrame) -> bool:
    """Check if two DataFrames have the same columns and same rows (order-insensitive)."""
    if set(df1.columns) != set(df2.columns):
        return False
    try:
        s1 = df1[sorted(df1.columns)].sort_values(sorted(df1.columns)).reset_index(drop=True)
        s2 = df2[sorted(df2.columns)].sort_values(sorted(df2.columns)).reset_index(drop=True)
        return s1.equals(s2)
    except Exception:
        return False


def df_columns_and_count(df1: pd.DataFrame, df2: pd.DataFrame) -> bool:
    """Check same columns and same row count (for aggregation levels where values may vary)."""
    return set(df1.columns) == set(df2.columns) and len(df1) == len(df2)


LEVELS = [
    # ── Level 1 ────────────────────────────────────────────────────────────
    {
        "id": 1,
        "title": "The Hall of Heroes",
        "concept": "SELECT *",
        "xp": 100,
        "story": (
            "Welcome, apprentice! You have entered the Kingdom's Hall of Records. "
            "The Grand Archivist needs you to fetch **all records** from the `heroes` table. "
            "To retrieve every column and every row, use the most basic SQL spell: `SELECT *`."
        ),
        "task": "Retrieve **all columns and all rows** from the `heroes` table.",
        "schema_hint": "Table: **heroes** (id, name, class, level, gold, kingdom_id)",
        "solution": "SELECT * FROM heroes",
        "checker": df_equal_unordered,
        "hints": [
            "The `SELECT` keyword retrieves data. `*` means 'all columns'.",
            "The `FROM` keyword specifies which table to read from.",
            "Answer: `SELECT * FROM heroes`",
        ],
    },
    # ── Level 2 ────────────────────────────────────────────────────────────
    {
        "id": 2,
        "title": "Filter the Worthy",
        "concept": "WHERE",
        "xp": 150,
        "story": (
            "The King wants to recruit only the mightiest warriors. "
            "You must filter the heroes to find only those whose **class is 'Warrior'**. "
            "The `WHERE` clause lets you set conditions — like a magic filter."
        ),
        "task": "Retrieve **all columns** from `heroes` where the class is `'Warrior'`.",
        "schema_hint": "Table: **heroes** — column `class` holds values like 'Warrior', 'Mage', 'Rogue', 'Paladin'.",
        "solution": "SELECT * FROM heroes WHERE class = 'Warrior'",
        "checker": df_equal_unordered,
        "hints": [
            "Add `WHERE class = 'Warrior'` after your FROM clause.",
            "Text values in SQL need single quotes: `'Warrior'`, not `\"Warrior\"`.",
            "Answer: `SELECT * FROM heroes WHERE class = 'Warrior'`",
        ],
    },
    # ── Level 3 ────────────────────────────────────────────────────────────
    {
        "id": 3,
        "title": "The Rich List",
        "concept": "ORDER BY / LIMIT",
        "xp": 200,
        "story": (
            "The Royal Treasurer needs the **top 5 wealthiest heroes** for a royal banquet invitation. "
            "`ORDER BY` sorts your results, and `LIMIT` caps the number of rows returned. "
            "Combine them to get the richest adventurers."
        ),
        "task": "Retrieve the **name** and **gold** of the **top 5 heroes by gold** (richest first).",
        "schema_hint": "Table: **heroes** — columns `name`, `gold`.",
        "solution": "SELECT name, gold FROM heroes ORDER BY gold DESC LIMIT 5",
        "checker": df_equal_unordered,
        "hints": [
            "Select only `name` and `gold` — not `*`.",
            "`ORDER BY gold DESC` sorts highest gold first. `DESC` = descending.",
            "`LIMIT 5` keeps only the first 5 rows.",
            "Answer: `SELECT name, gold FROM heroes ORDER BY gold DESC LIMIT 5`",
        ],
    },
    # ── Level 4 ────────────────────────────────────────────────────────────
    {
        "id": 4,
        "title": "Class Assembly",
        "concept": "GROUP BY / COUNT / AVG",
        "xp": 300,
        "story": (
            "The Guild Master wants a **class report**: how many heroes are in each class, "
            "and what is their average gold? "
            "`GROUP BY` collapses rows with the same value into one group. "
            "`COUNT()` and `AVG()` are **aggregate functions** that summarise each group."
        ),
        "task": (
            "For each hero **class**, show the **number of heroes** (call the column `num_heroes`) "
            "and the **average gold** (call it `avg_gold`, rounded to 1 decimal). "
            "Order by `num_heroes` descending."
        ),
        "schema_hint": "Table: **heroes** — columns `class`, `gold`.",
        "solution": (
            "SELECT class, COUNT(*) AS num_heroes, ROUND(AVG(gold),1) AS avg_gold "
            "FROM heroes GROUP BY class ORDER BY num_heroes DESC"
        ),
        "checker": df_equal_unordered,
        "hints": [
            "`GROUP BY class` groups all rows with the same class together.",
            "`COUNT(*)` counts rows in each group. Give it an alias: `COUNT(*) AS num_heroes`.",
            "`AVG(gold)` averages the gold column. Wrap with `ROUND(..., 1)` for 1 decimal.",
            "Answer: `SELECT class, COUNT(*) AS num_heroes, ROUND(AVG(gold),1) AS avg_gold FROM heroes GROUP BY class ORDER BY num_heroes DESC`",
        ],
    },
    # ── Level 5 ────────────────────────────────────────────────────────────
    {
        "id": 5,
        "title": "Heroes of the Realm",
        "concept": "JOIN",
        "xp": 400,
        "story": (
            "The Royal Map Maker needs a list of heroes **together with** the name of their kingdom. "
            "The hero's kingdom is stored by ID in the `heroes` table, but the kingdom name lives "
            "in the `kingdoms` table. A `JOIN` links two tables on a matching column — "
            "like fitting two puzzle pieces together."
        ),
        "task": (
            "Return the hero **name**, their **class**, and their **kingdom name** "
            "(call the column `kingdom`). "
            "Include only heroes who **have** a kingdom (inner join). "
            "Order by hero name."
        ),
        "schema_hint": (
            "Tables: **heroes** (id, name, class, kingdom_id) "
            "and **kingdoms** (id, name, region)."
        ),
        "solution": (
            "SELECT h.name, h.class, k.name AS kingdom "
            "FROM heroes h JOIN kingdoms k ON h.kingdom_id = k.id "
            "ORDER BY h.name"
        ),
        "checker": df_equal_unordered,
        "hints": [
            "Use `JOIN kingdoms k ON h.kingdom_id = k.id` after `FROM heroes h`.",
            "Give aliases to avoid ambiguity: `h.name` for the hero, `k.name AS kingdom` for the kingdom.",
            "`ORDER BY h.name` sorts alphabetically.",
            "Answer: `SELECT h.name, h.class, k.name AS kingdom FROM heroes h JOIN kingdoms k ON h.kingdom_id = k.id ORDER BY h.name`",
        ],
    },
    # ── Level 6 (bonus) ────────────────────────────────────────────────────
    {
        "id": 6,
        "title": "Quest Masters",
        "concept": "JOIN + GROUP BY + HAVING",
        "xp": 500,
        "story": (
            "The Quest Board is overwhelmed! Find heroes who have completed **more than 1 quest**. "
            "`HAVING` filters groups after `GROUP BY` — like `WHERE` but for aggregated results."
        ),
        "task": (
            "Return the hero **name** and the **number of completed quests** (column `completed_quests`) "
            "for heroes with more than 1 completed quest, ordered by completed_quests descending."
        ),
        "schema_hint": "Tables: **heroes** (id, name), **quests** (id, hero_id, completed).",
        "solution": (
            "SELECT h.name, COUNT(*) AS completed_quests "
            "FROM heroes h JOIN quests q ON q.hero_id = h.id "
            "WHERE q.completed = 1 "
            "GROUP BY h.id HAVING completed_quests > 1 "
            "ORDER BY completed_quests DESC"
        ),
        "checker": df_equal_unordered,
        "hints": [
            "JOIN heroes to quests on hero_id, then filter `WHERE q.completed = 1`.",
            "`GROUP BY h.id` groups by hero. `COUNT(*)` counts their completed quests.",
            "`HAVING completed_quests > 1` keeps only heroes with more than 1.",
            "Answer: `SELECT h.name, COUNT(*) AS completed_quests FROM heroes h JOIN quests q ON q.hero_id = h.id WHERE q.completed = 1 GROUP BY h.id HAVING completed_quests > 1 ORDER BY completed_quests DESC`",
        ],
    },
]

LEVELS_BY_ID = {lv["id"]: lv for lv in LEVELS}
