# Task 4: SQL Quest — SQL Learning Game Report

## 1. What I Built and How It Works

I built a game called **SQL Quest** using Streamlit. The theme is that you're a young Scribe in a medieval kingdom who learns SQL spells to query the kingdom's records. It's fully story-driven — every level has a little narrative that gives the challenge context.

The app has 4 tabs:

- **Quests** — the main learning area. You pick a level, read the story, write your SQL, and click "Cast Spell". The app checks your answer and gives you specific feedback.
- **Schema Explorer** — shows the database tables, their columns, and sample rows so you know what you can query.
- **Free Sandbox** — write any SELECT query you want, no grading. Good for experimenting.
- **Leaderboard** — shows all players ranked by XP with a bar chart.

The sidebar shows your progress: how much XP you have, which quests are done, locked, or available. Progress is saved to the database so it persists between sessions.

The code is in 4 files:
- `setup_db.py` — creates the database, seeds the kingdom data, creates the progress table
- `levels.py` — all 6 level definitions (title, story, task, solution, hints, checker)
- `query_animator.py` — the SQL animation engine
- `app.py` — the Streamlit UI that ties everything together

---

## 2. Design Choices

### Theme

I chose a medieval kingdom because it's easy to build relatable tables around it (heroes, quests, kingdoms, items). Everyone understands what a "hero" or a "quest" is, so the learner can focus on the SQL instead of trying to understand a confusing dataset. The dark fantasy visual style (dark background, glowing colors) makes it feel like a real game.

### SQL Concepts — 6 Progressive Levels

| Level | Concept | Quest |
|-------|---------|-------|
| 1 | SELECT * | Fetch all heroes |
| 2 | WHERE | Filter by class |
| 3 | ORDER BY / LIMIT | Top 5 richest heroes |
| 4 | GROUP BY / COUNT / AVG | Class report with counts and averages |
| 5 | JOIN | Hero name + kingdom name from two tables |
| 6 (bonus) | JOIN + GROUP BY + HAVING | Heroes with more than 1 completed quest |

The order is deliberate. You can't meaningfully filter (WHERE) until you know how to SELECT. You can't aggregate (GROUP BY) without understanding filtering. JOINs come last because they're the hardest concept — they require understanding two tables at once.

### Feedback System

Just saying "wrong" doesn't help anyone learn. So I wrote a proper feedback function that checks three things in order:

1. **Column names** — are the column names right? If not, it tells you exactly which ones are missing or unexpected.
2. **Row count** — do you have the right number of rows? If too many, it suggests adding a WHERE or LIMIT. If too few, it suggests you're filtering too strictly.
3. **Values** — if columns and row count match but values are wrong, it says the data differs and tells you to check your filters or expressions.

Hints are revealed one at a time with a "Show Hint" button. The last hint always gives the full answer. After 3+ failed attempts the expected result is shown as a spoiler.

### Gamification

- XP per level (100 → 500 XP, harder levels give more)
- Levels are locked — you can only unlock the next level by finishing the current one
- Sidebar Quest Log with lock/unlock/done icons
- Leaderboard so multiple people can compete on the same machine
- Balloons animation and a success banner when you complete a level

### SQL Animation

After running any query (right or wrong), the app generates a step-by-step animation that shows what each SQL clause does. The animation parses the query, re-executes it at each stage (FROM → JOIN → WHERE → GROUP BY → SELECT → etc.), and shows you what the data looks like at each step. Each keyword has its own cinematic animation rendered in an iframe with CSS and JavaScript (fading rows, bezier lines for JOINs, color-coded groups for GROUP BY, scan bars for WHERE).

---

## 3. Technologies Used

| Technology | What for |
|-----------|----------|
| **sqlite3** | All data: kingdom tables + player progress |
| **Streamlit** | UI, tabs, session state, progress bars |
| **Pandas** | Reading SQL results, comparison logic in the checker |
| **Plotly Express** | Leaderboard bar chart |
| **streamlit.components.v1** | Rendering the animation iframes |
| **re (regex)** | Parsing SQL queries in the animation engine |
| **dataclasses** | `AnimStep` struct for animation steps |

---

## 4. Challenges

**1. SQL animation without a real SQL engine explaining itself.**
I couldn't just ask SQLite "show me what WHERE does". I had to build my own parser in `query_animator.py` that splits the query into its clauses and re-runs partial versions of it at each step. For example, to show the WHERE step I rebuild the query up to and including WHERE but without ORDER BY or LIMIT, run it, and show the result. It works for all common clauses.

**2. Feedback that's actually useful.**
The hardest part was making the error messages point the learner in the right direction without giving away the answer. I ended up checking columns first, then row count with a directional hint ("too many rows? maybe missing a WHERE"), then values last.

**3. Level locking with Streamlit session state.**
Streamlit rerenders everything on every click. I had to make sure the unlock logic (level N unlocks when N-1 is completed) reads from the database every render, not from memory, so it's always accurate. Progress is saved with an `INSERT … ON CONFLICT … DO UPDATE` so it's safe to call multiple times.

**4. Per-level SQL inputs and hints surviving page rerenders.**
Every level has its own text box and hint counter. I stored these in `st.session_state` keyed by level ID so switching between levels doesn't wipe your half-written query.

---

## 5. Screenshots / Demo

![img_1.png](img_1.png)
![img_2.png](img_2.png)
![img_3.png](img_3.png)
![img_4.png](img_4.png)
![img_5.png](img_5.png)
![img_6.png](img_6.png)
![img_7.png](img_7.png)
![img_8.png](img_8.png)

---

## 6. README

### SQL Quest — SQL Learning Game

A story-driven SQL learning game built with Streamlit and SQLite. You are a Scribe in a medieval kingdom learning SQL spells.

#### Setup
```bash
pip install streamlit pandas plotly
python setup_db.py
streamlit run app.py
```

#### SQL Concepts Covered
SELECT * | WHERE | ORDER BY / LIMIT | GROUP BY + aggregations | JOIN | HAVING

#### Features
6 progressive levels · XP system · hint system · step-by-step SQL animation · schema explorer · free query sandbox · leaderboard
