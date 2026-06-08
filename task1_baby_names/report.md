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

**C: Extra Visualisations.** Four additional views are available from a dropdown:

**Name Diversity Over Time:** counts of distinct names per year, plus a total-births chart.

**Gender-Neutral Name Finder:** names that reached a configurable minimum count for both sexes,
  ranked by how close their male/female ratio is to 50/50.

**Your Name's Peak Decade:** bar chart of a single name's popularity by decade, with a metric
  card highlighting the peak.

**Top Names by Decade (Bar Chart Race style):** a slider lets the user step through decades and
  see a horizontal bar chart of the top 10 names, mimicking a bar chart race.

## 2. Technologies / Libraries Chosen and Why

SQLite — the assignment required it. The dataset is a single CSV that never changes after load, so there is no need for a server-based database.

Streamlit — I chose Streamlit over Dash or Gradio because it was easeir to learn and faster to build with, and it has good support for data tables and charts.
The app is simple enough that I didn't need the extra flexibility of Dash, and Streamlit's built-in components were sufficient for the UI.

Pandas — pd.read_sql_query turns any SQLite result directly into a DataFrame. 

Plotly Express — I used Plotly instead of Matplotlib or Altair because Plotly charts are interactive out of the box:
the user can hover over data points, zoom, pan, and toggle series on/off without any extra code.


## 3. Index Justification (Task 1.1)

Two required indexes are created in `load_data.py`:

| Index | Table | Columns | Queries it speeds up |
|-------|-------|---------|----------------------|
| `idx_national_name_gender` | `national_names` | `(name, gender)` | Look up any name (± gender) over all years — e.g. the popularity chart. Without this index, every look-up scans all ~1.8 M rows; the index reduces it to a tiny seek. |
| `idx_national_year` | `national_names` | `(year)` | Year-range filters and `GROUP BY year` aggregations, e.g. computing the total births per year for the relative-popularity (%) calculation, and the decade charts. |

A third bonus index `idx_state_name` on `state_names(state, name)` speeds up state-level name look-ups.

The two indexes were chosen based on which columns appear most often in WHERE and GROUP BY clauses:

- idx_national_name_gender (name, gender) — every query in Section A filters WHERE name IN (...), sometimes with an additional AND gender = ?.
Without the index, SQLite has to scan all 1.8 million rows for each lookup. 
With a composite index on (name, gender) it jumps directly to the matching rows in a fraction of the time.

- idx_national_year (year) — the percentage-of-births calculation, the decade charts,
and the diversity chart all do GROUP BY year or WHERE year = ? across the full table.
Indexing year lets the query engine group rows by year without a full table scan.

## 4. Challenges Encountered and How I Solved Them

Challenge 1: Session state resets when the user interacts with chart controls.
After the user runs a query in Section B and then touches the chart-type or axis dropdowns,
Streamlit re-runs the script and the query result disappeared because it was only stored in a local variable. I solved this by storing
the result in st.session_state["b_result"] after the query runs,
and reading from session state on every re-run.

Challenge 2: The example query dropdown kept re-filling the text area on every re-run.
The on_change callback fires once when the user picks an example. But on the next re-run the dropdown still showed the selected label.
I fixed this by resetting the dropdown key back to the placeholder string inside the callback (st.session_state["b_example_select"] = PLACEHOLDER),
so after the fill-in the dropdown always shows "— pick one —" again.

## 5. Pattern Discovery (Task 1.3)

> **Instructions:** Use the running app to explore the data, then fill in each finding below.

Pattern 1: Name diversity has exploded since the 1970s

Finding: The number of unique baby names registered per year in the US grew slowly from the early 1900s through the 1960s,
then increased sharply and has continued rising through the 2010s.
The early dataset shows roughly 4,000–6,000 distinct names per year, by 2010s it exceed 30,000.

Query / visualization used:
SELECT year, COUNT(DISTINCT name) AS unique_names
FROM national_names
GROUP BY year
ORDER BY year;

Interpretation: This pattern suggests a cultural shift that the names was more like a "bible names" but with the media and the internet,
parents are exposed to a much wider variety of names and are more willing to choose unique or unconventional names for their children.
and also the old traditional parents generation changed to the new generation, that may be more open to new and unique names.
---

### Pattern 2

**Finding:**
The name "Khaleesi" does not appear in the dataset at all before 2011. Starting in 2012 — the year after HBO's Game of Thrones premiered — it appears for the first time as a registered female baby name and grows steadily
  through the mid-2010s. This is remarkable because "Khaleesi" is not even a personal name in the show; it is a fictional title meaning "queen" in the Dothraki language.

**Query / visualization used:**
SELECT year, SUM(count) AS total
  FROM national_names
  WHERE name = 'Khaleesi' AND gender = 'F'
  GROUP BY year
  ORDER BY year;
**Interpretation:**
This is a pure pop-culture effect with a clean start date. Before April 2011 the name simply did not exist in US birth records. The show made the character Daenerys Targaryen so iconic that parents started using her title as a
   name for their daughters. It also shows how modern media works differently from older pop culture — a cable TV show can reach a massive, highly engaged audience almost overnight and influence naming decisions within a single
  birth cycle.
---

### Pattern 3

**Finding:**
The name "Nevaeh" (heaven spelled backwards) is completely absent from the dataset before 2001. It then appears suddenly and grows rapidly, reaching tens of thousands of births per year by the late 2000s and entering the
  top-25 female names nationwide — an extraordinary rise for a name that did not exist one decade earlier.
**Query / visualization used:**
  SELECT year, SUM(count) AS total
  FROM national_names
  WHERE name = 'Nevaeh' AND gender = 'F'
  GROUP BY year
  ORDER BY year;
**Interpretation:**
The rise of Nevaeh is traced to a single 2000 MTV appearance where rock musician Sonny Sandoval (of P.O.D.) mentioned naming his daughter Nevaeh. The internet and social media then amplified the name rapidly across the
  country. What makes this pattern especially interesting is that the name has no historical, religious, or linguistic roots — it is entirely invented — yet it spread faster than almost any name in the dataset's history. It
  reflects how in the internet era, a single viral moment can reshape naming culture at a national scale within just a few years.
---

## 6. Screenshots

![img_1.png](img_1.png)![img_2.png](img_2.png)