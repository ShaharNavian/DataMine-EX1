# Data Mining EX1

Four interactive data exploration and game apps built with Python, SQLite, and Streamlit.

## Setup

```bash
pip install -r requirements.txt
```

---

## Task 1 — Baby Names Explorer

**Dataset:** NationalNames.csv (and optionally StateNames.csv) from the US Baby Names dataset on Kaggle.

```bash
cd task1_baby_names
python load_data.py --national NationalNames.csv [--state StateNames.csv]
streamlit run app.py
```

**Features:**
- Name popularity over time (raw count or % of births)
- Custom SQL query panel with example queries and auto-chart
- Extra visualizations: diversity over time, gender-neutral finder, peak decade, decade bar chart

---

## Task 2 — Oscar Actor Explorer

**Dataset:** `the_oscar_award.csv` from Kaggle.
**ORM:** Peewee

```bash
cd task2_oscar_explorer
python load_data.py --csv the_oscar_award.csv
streamlit run app.py
```

**Features:**
- Actor/director profile card: nominations, wins, win rate, Wikipedia bio, birth date
- "Did You Know?" percentile feature (bonus)
- Interesting finds: zero-win nominees, longest wait for first win, multi-category nominees

---

## Task 3 — Pokemon Battle Arena

**Dataset:** Pokemon.csv (e.g. from Kaggle).

```bash
cd task3_pokemon_battle
python load_data.py --csv Pokemon.csv
streamlit run app.py
```

**Features:**
- Team selection (1-3 Pokemon per side), Player vs AI
- Turn-based battle with type effectiveness and speed-based turn order
- Cheat codes (UPUPDOWNDOWN / GODMODE / STEAL / LEGENDARY / NERF) via real DB writes
- Cheat audit VIEW detects cheated stats
- Analysis: most overpowered type combo, power creep across generations

---

## Task 4 — SQL Quest: SQL Learning Game

No dataset download needed — the database is seeded automatically.

```bash
cd task4_sql_game
streamlit run app.py
```

**Features:**
- 6 progressive levels: SELECT *, WHERE, ORDER BY/LIMIT, GROUP BY/aggregations, JOIN, HAVING
- Story-driven medieval kingdom theme
- Detailed feedback on wrong answers
- Hint system (one hint revealed at a time)
- XP / progress tracking per player name
- Schema explorer + free sandbox

---

## Project Structure

```
task1_baby_names/
  load_data.py      # CSV -> SQLite loader
  app.py            # Streamlit app
  report.md         # Written report (fill in personal sections)

task2_oscar_explorer/
  models.py         # Peewee ORM models
  load_data.py      # CSV -> ORM loader
  app.py            # Streamlit app
  report.md

task3_pokemon_battle/
  load_data.py      # CSV -> SQLite loader (schema + type table)
  battle_engine.py  # Battle logic + cheat code functions
  app.py            # Streamlit app
  report.md

task4_sql_game/
  setup_db.py       # Create & seed the kingdom database
  levels.py         # Level definitions and checker functions
  app.py            # Streamlit app
  report.md

requirements.txt
README.md
```
