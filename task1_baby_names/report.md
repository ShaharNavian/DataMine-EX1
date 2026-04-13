# Task 1: Baby Names Explorer — Report

## 1. What I Built and How It Works

the baby names explorer is an app built in sections with Streamlit,
backed with a local SQLite database.
The data is loaded only once,
with the load_data.py script,
that loads the kaggle baby names CSV files
(NationalNames.csv and StateNames.csv)
into national_names and state_names tables, using executemany.

The app has three sections, navigated from a sidebar in the right side of the screen:

**A: Name Popularity Over Time.**
The user types one or more comma-separated names. The app is making a parameterised SQL query that
aggregates the raw count column per (name, year, gender) group and draws an interactive
line chart. A button switches between raw count (total babies given that name in
each year) and percentage of all births (the count divided by the year's total, computed by a
second query that sums all births per year). A gender filter narrows results to male, female, or
both.

**B: Custom SQL Query Panel.**
A free-text area that the user can write any SQL query. Before the execution the first token is checked so
any statement that the first word isnt SELECT is rejected with an error message. Results are shown in a st.dataframe
table. If the result contains numeric columns an "Auto-Chart" section appears with options for
chart type (bar or line), X axis, Y axis, and optional colour grouping. there are five pre-built example
queries that are available in a dropdown that auto fills the text area.

**C: Extra Visualisations.**
Four additional views are available from a dropdown:
**Name Diversity Over Time:** counts of distinct names per year, plus a total-births chart.
**Gender-Neutral Name Finder:** names that reached a configurable minimum count for both sexes,
  ranked by how close their male/female ratio is to 50/50.
**Your Name's Peak Decade:** bar chart of a single name's popularity by decade, with a metric
  card highlighting the peak.
**Top Names by Decade (Bar Chart Race style):** a slider lets the user step through decades and
  see a horizontal bar chart of the top 10 names, mimicking a bar chart race.

## 2. Technologies / Libraries Chosen and Why

*** I MUST FILL THIS IN MYSELF ***

## 3. Index Justification (Task 1.1)

Two required indexes are created in `load_data.py`:

| Index | Table | Columns | Queries it speeds up |
|-------|-------|---------|----------------------|
| `idx_national_name_gender` | `national_names` | `(name, gender)` | Look up any name (± gender) over all years — e.g. the popularity chart. Without this index, every look-up scans all ~1.8 M rows; the index reduces it to a tiny seek. |
| `idx_national_year` | `national_names` | `(year)` | Year-range filters and `GROUP BY year` aggregations, e.g. computing the total births per year for the relative-popularity (%) calculation, and the decade charts. |

A third bonus index `idx_state_name` on `state_names(state, name)` speeds up state-level name look-ups.

*** I MUST FILL THIS IN MYSELF — add your own words explaining the index choices ***

## 4. Challenges Encountered and How I Solved Them

*** I MUST FILL THIS IN MYSELF ***

## 5. Pattern Discovery (Task 1.3)

> **Instructions:** Use the running app to explore the data, then fill in each finding below.

### Pattern 1

**Finding:**
*** I MUST FILL THIS IN MYSELF — describe the pattern you discovered ***

**Query / visualization used:**
*** I MUST FILL THIS IN MYSELF ***

**Interpretation:**
*** I MUST FILL THIS IN MYSELF — one paragraph explaining what might cause this pattern ***

---

### Pattern 2

**Finding:**
*** I MUST FILL THIS IN MYSELF ***

**Query / visualization used:**
*** I MUST FILL THIS IN MYSELF ***

**Interpretation:**
*** I MUST FILL THIS IN MYSELF ***

---

### Pattern 3

**Finding:**
*** I MUST FILL THIS IN MYSELF ***

**Query / visualization used:**
*** I MUST FILL THIS IN MYSELF ***

**Interpretation:**
*** I MUST FILL THIS IN MYSELF ***

---

## 6. Screenshots

*(Add screenshots of the running app here)*
