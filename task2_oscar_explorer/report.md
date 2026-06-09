# Task 2: Oscar Actor Explorer — Report

## 1. What I Built and How It Works

The Oscar Actor Explorer is a Streamlit app with two sections, backed by a SQLite database built through the Peewee ORM. The data is loaded once using `load_data.py`, which reads `the_oscar_award.csv` and inserts everything into five normalised tables using ORM model instances.

**Actor Profile:** the user types any actor or director name. The app does a case-insensitive `LIKE` search on the `Person` table, and if multiple matches come back it asks the user to pick one from a dropdown. Once a person is selected, the app joins across `Nomination`, `Category`, `Ceremony`, and `Film` through the ORM and computes: total nominations, total wins, win rate, years active, and the gap between first nomination and first win. It also fetches a Wikipedia biography, birth date, and profile photo live using the `wikipedia-api` package and the Wikipedia REST summary API. At the bottom there is a "Did You Know?" box that shows what percentile of all nominees this person ranks in by nomination count.

**Interesting Finds:** six pre-built analysis tabs that surface patterns across the full dataset. Each tab shows a table and a Plotly chart. The queries mostly use `db.execute_sql()` for the more complex aggregations where the ORM would get too verbose.

## 2. ORM Choice & Schema Design

### Schema

| Table | Key columns | Notes |
|-------|-------------|-------|
| `ceremony` | `year_ceremony`, `year_film` | One row per Oscar ceremony |
| `category` | `name` | Unique award category name |
| `person` | `name` | Unique nominee (actor, director, etc.) |
| `film` | `name` | Film title |
| `nomination` | FK to all above + `winner` flag | Many-to-many join table |

### Why Peewee over SQLAlchemy / PonyORM?

I chose Peewee because it is the simplest of the three options to set up and use. SQLAlchemy is very powerful but it brings a lot of complexity — sessions, units of work, engine objects — that felt like overkill for a single-file app querying one small SQLite database. PonyORM has an interesting query syntax based on Python generator expressions but it is non-standard and I found it harder to debug when something went wrong. Peewee gives you plain Python model classes and a chainable query API that reads almost like English, with no extra dependencies for SQLite. For ~9,000 rows it is more than enough.

## 3. Technologies / Libraries Chosen and Why

**Peewee ORM** — for the database schema and queries, as explained above.

**Streamlit** — same reasoning as Task 1. Fast to prototype, the reactive re-run model means I don't have to wire up callbacks manually, and it handles tables and charts well.

**Plotly Express** — interactive charts with hover and zoom that work nicely in Streamlit.

**wikipedia-api** — a Python wrapper around the Wikipedia API that handles page existence checks and some disambiguation. Much easier than calling the raw MediaWiki API directly.

**requests** — used alongside `wikipedia-api` to call the Wikipedia REST summary endpoint, which returns a thumbnail photo URL that the main wrapper doesn't expose.

**Pandas** — used to turn ORM query results into DataFrames for display and charting.

## 4. Challenges Encountered and How I Solved Them

**Challenge 1: duplicate inserts during data loading.**
The CSV has the same actor names, film titles, and categories repeating across thousands of rows. Inserting naively would create thousands of duplicate records. I solved it by keeping in-memory dictionaries (`person_cache`, `film_cache`, `category_cache`) during the load loop — check the cache first, only call `get_or_create` on a miss. This made the load fast and kept the tables clean.

**Challenge 2: group nominations.**
Some rows in the CSV list multiple people in one cell, separated by `" / "`, for example `"John Ford / Jane Smith"`. A single insert would create a person literally named `"John Ford / Jane Smith"`. I fixed this by splitting on `" / "` and inserting a separate `Nomination` row for each individual.

**Challenge 3: Wikipedia disambiguation.**
Some actor names pull up the wrong Wikipedia article or a disambiguation page. I added a fallback: first try the plain name, then try `"<name> (actor)"`, then `"<name> (actress)"`. This covers most edge cases without needing a full disambiguation resolver.

## 5. Interesting Finds (Task 2.3)

### Find 1 — Most Nominations, Zero Wins

**Finding:**
The top result is Greg P. Russell with 16 nominations and zero wins — all in the Best Sound Mixing category. The list is actually dominated by technical crew members (sound mixers, cinematographers) rather than actors.

**How I found it:**
See `app.py` — "Most Nominations, Zero Wins" tab. The query groups all nominations by person, filters to people whose total nomination count equals their zero-win count, and sorts descending.

**Why it's interesting:**
It shows that the technical crafts, especially sound, have a very competitive field where the same professionals get nominated year after year but rarely win. Greg P. Russell holds what is likely the all-time record for Oscar nominations without a single win.

---

### Find 2 — Longest Gap: First Nomination → First Win

**Finding:**
The top result is Angela Lansbury with a 69-year gap — first nominated for acting in 1945 and receiving an Honorary Oscar in 2014. Countries like Brazil (62 years) and Mexico (58 years) also appear near the top for the same reason as Find 2 — Foreign Language Film submissions use the country name as the nominee.

**How I found it:**
See `app.py` — "Longest Wait for First Win" tab. The query computes `MIN(year_ceremony)` as first nomination and `MIN(year_ceremony WHERE winner=1)` as first win, then takes the difference and orders by it descending.

**Why it's interesting:**
Angela Lansbury's 69-year span is one of the longest careers in Oscar history. The Honorary Oscar also highlights a pattern in the data: many long-gap "wins" are honorary awards given to artists the Academy felt were overlooked competitively during their careers.

---

### Find 3 — Multi-Category Nominees

**Finding:**
The top of the list is dominated by film studios — MGM, Warner Bros., Paramount — nominated across many technical categories in the early decades of the Oscars. The first interesting human case is Walt Disney, who appears across 9 genuinely different categories including Short Subjects, Documentary, and Best Picture. John Williams also appears with 10 "categories", but most of those are the same music score award renamed over the decades.

**How I found it:**
See `app.py` — "Multi-Category Nominees" tab. The query counts `DISTINCT category_id` per person and filters to those with 2 or more, then lists all their categories using `GROUP_CONCAT`.

**Why it's interesting:**
It reveals a data quality quirk: in the early Oscars, studios were listed as nominees rather than individual crew members for technical categories. It also shows how much the category structure changed over the decades — categories were split, renamed, and consolidated, which inflates the count for long-career composers like Williams.

---

### Find 4 — Ceremony Growth Over Time

**Finding:**
The first ceremony in 1928 had 42 nominations across 13 categories. By 2023–2024 that grew to over 240 nominations across 26–27 categories — roughly double the categories and six times the nominations.

**How I found it:**
See `app.py` — "Ceremony Growth Over Time" tab. The query groups nominations by `year_ceremony` and counts total nominations and distinct `category_id`s per year.

**Why it's interesting:**
The growth reflects both the expansion of the film industry and the Academy's decision to recognise more crafts over time. New categories like Animated Feature, Documentary Feature, and expanded technical categories account for most of the growth in nominations per year.

---

### Find 5 — Most Decorated Films

**Finding:**
LOTR: The Return of the King (2004) sits at the top with the highest win count and a 100% win rate. The numbers in the table are inflated though — they count individual person-nominations, not categories. Since multi-person wins (e.g. three people sharing Best Visual Effects) each get their own row in the database, a film that won 11 categories can show 27+ rows. The actual category wins are 11 for LOTR, Titanic, and Ben-Hur.

**How I found it:**
See `app.py` — "Most Decorated Films" tab. The query groups nominations by film and ceremony, sums wins, and computes win rate. The chart colours bars by win percentage so sweeps stand out immediately.

**Why it's interesting:**
Even with this caveat, LOTR:ROTK sweeping every single category it was nominated in remains an extraordinary achievement. It is the only major film in the dataset with a true 100% win rate across a large number of nominations, meaning the Academy voted unanimously in its favour across every craft category.

---

### Find 6 — Win Rate by Decade

**Finding:**
The win rate is fairly stable across all decades, hovering between 20–25%. The 1920s are slightly higher at 29.5%, which makes sense as some early categories had only 3 nominees instead of the standard 5.

**How I found it:**
See `app.py` — "Win Rate by Decade" tab. The query groups all person-nominations by decade and computes the win percentage per decade.

**Why it's interesting:**
The stability shows that once the Academy standardised at 5 nominees per category, the mathematical win probability locked in at roughly 20%. The data confirms there is no meaningful era where the ceremony was harder or easier to win — the odds have been essentially the same for 80+ years.

---

## 6. Bonus — "Did You Know?" Feature

The "Did You Know?" box is computed every time you open a profile. A raw SQL query pulls the nomination count for every nominee in the database, grouped by person. I then count how many of those people have fewer nominations than the current person and divide by the total to get a percentile. So for someone like Meryl Streep with 21 nominations, the box shows something like *"Meryl Streep has 21 Oscar nominations, more than 99% of all Oscar-nominated individuals."* It also lists every category the person was ever nominated in, which comes directly from the ORM join already computed for the profile card above.

## 7. Screenshots

![img.png](img.png) 
![img_1.png](img_1.png)
![img_2.png](img_2.png)
![img_3.png](img_3.png)