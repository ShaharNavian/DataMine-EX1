# Task 2: Oscar Actor Explorer — Report

## 1. What I Built and How It Works

*** I MUST FILL THIS IN MYSELF ***

## 2. ORM Choice & Schema Design (Task 2.1)

### Schema

| Table | Key columns | Notes |
|-------|-------------|-------|
| `ceremony` | `year_ceremony`, `year_film` | One row per Oscar ceremony |
| `category` | `name` | Unique award category name |
| `person` | `name` | Unique nominee (actor, director, etc.) |
| `film` | `name` | Film title |
| `nomination` | FK to all above + `winner` flag | Many-to-many join table |

### Why Peewee over SQLAlchemy / PonyORM?

*** I MUST FILL THIS IN MYSELF — in your own words explain why you picked Peewee ***

## 3. Technologies / Libraries Chosen and Why

*** I MUST FILL THIS IN MYSELF ***

## 4. Challenges Encountered and How I Solved Them

*** I MUST FILL THIS IN MYSELF ***

## 5. Interesting Finds (Task 2.3)

> **Instructions:** Run the app, explore the "Interesting Finds" tab, then fill in each section below.

### Find 1 — Most Nominations, Zero Wins

**Finding:**
*** I MUST FILL THIS IN MYSELF ***

**How I found it (ORM query used):**
See `app.py` — "Most Nominations, Zero Wins" tab query.

**Why it's interesting:**
*** I MUST FILL THIS IN MYSELF ***

---

### Find 2 — Longest Gap: First Nomination → First Win

**Finding:**
*** I MUST FILL THIS IN MYSELF ***

**How I found it:**
See `app.py` — "Longest Wait for First Win" tab.

**Why it's interesting:**
*** I MUST FILL THIS IN MYSELF ***

---

### Find 3 — Multi-Category Nominees

**Finding:**
*** I MUST FILL THIS IN MYSELF ***

**How I found it:**
See `app.py` — "Multi-Category Nominees" tab.

**Why it's interesting:**
*** I MUST FILL THIS IN MYSELF ***

---

### Find 4 — Ceremony Growth Over Time

**Finding:**
*** I MUST FILL THIS IN MYSELF ***

**How I found it:**
See `app.py` — "Ceremony Growth Over Time" tab. Query groups nominations by `year_ceremony` and counts total nominations and distinct `category_id`s per year.

**Why it's interesting:**
*** I MUST FILL THIS IN MYSELF ***

---

### Find 5 — Most Decorated Films

**Finding:**
*** I MUST FILL THIS IN MYSELF ***

**How I found it:**
See `app.py` — "Most Decorated Films" tab. Query groups nominations by film and ceremony, sums wins, and computes win rate.

**Why it's interesting:**
*** I MUST FILL THIS IN MYSELF ***

---

### Find 6 — Win Rate by Decade

**Finding:**
*** I MUST FILL THIS IN MYSELF ***

**How I found it:**
See `app.py` — "Win Rate by Decade" tab. Query groups all person-nominations by decade and computes the win percentage.

**Why it's interesting:**
*** I MUST FILL THIS IN MYSELF ***

---

## 6. Bonus — "Did You Know?" Feature

The Actor Profile page includes a "Did You Know?" box that:
- Computes what percentile of all Oscar nominees the person falls into by nomination count.
- Lists the categories they were nominated in.

*** I MUST FILL THIS IN MYSELF — describe how you implemented this ***

## 7. Screenshots

*(Add screenshots of the running app here)*
