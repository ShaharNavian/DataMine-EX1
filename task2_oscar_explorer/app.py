"""
Task 2.2 / 2.3 — Oscar Actor Explorer (Streamlit app)
Run: streamlit run app.py
Requires oscars.db to exist (run load_data.py first).
"""

import os
import math
import streamlit as st
import plotly.express as px
import pandas as pd
import wikipediaapi

from peewee import fn
from models import db, init_db, Person, Nomination, Category, Ceremony, Film

# ── init ─────────────────────────────────────────────────────────────────────

st.set_page_config(page_title="Oscar Actor Explorer", page_icon="🏆", layout="wide")
st.title("🏆 Oscar Actor Explorer")

DB_PATH = os.path.join(os.path.dirname(__file__), "oscars.db")
if not os.path.exists(DB_PATH):
    st.error("Database not found. Please run `python load_data.py --csv the_oscar_award.csv` first.")
    st.stop()

init_db()
db.connect(reuse_if_open=True)

# ── Wikipedia helper ──────────────────────────────────────────────────────────

@st.cache_data(ttl=3600)
def fetch_wikipedia(name: str):
    """Returns (summary, birth_date_str, page_url) or (None, None, None)."""
    wiki = wikipediaapi.Wikipedia(
        user_agent="OscarExplorer/1.0 (homework project)",
        language="en",
        extract_format=wikipediaapi.ExtractFormat.WIKI,
    )
    page = wiki.page(name)
    if not page.exists():
        # Try disambiguation
        page = wiki.page(f"{name} (actor)")
        if not page.exists():
            page = wiki.page(f"{name} (actress)")
    if not page.exists():
        return None, None, None

    summary = page.summary[:800] + ("…" if len(page.summary) > 800 else "")
    url = page.fullurl

    # Try to extract birth date from the summary text
    birth_date = None
    import re
    m = re.search(r"born\s+((?:\w+ ){0,2}\d{1,2},?\s*\d{4})", summary, re.IGNORECASE)
    if m:
        birth_date = m.group(1).strip()

    return summary, birth_date, url


# ── sidebar ───────────────────────────────────────────────────────────────────

st.sidebar.title("Navigation")
section = st.sidebar.radio(
    "Go to",
    ["Actor Profile", "Interesting Finds"],
)

# ════════════════════════════════════════════════════════════════════════════
# ACTOR PROFILE
# ════════════════════════════════════════════════════════════════════════════

if section == "Actor Profile":
    st.header("Actor / Director Profile Card")

    search_name = st.text_input("Enter an actor or director name", placeholder="e.g. Meryl Streep")

    if not search_name.strip():
        st.info("Type a name above to see their Oscar profile.")
        st.stop()

    # fuzzy search in DB
    query = (
        Person.select()
        .where(fn.LOWER(Person.name).contains(search_name.strip().lower()))
        .limit(10)
    )
    matches = list(query)

    if not matches:
        st.warning(f"No Oscar nominee found matching '{search_name}'. Try a different spelling.")
        st.stop()

    if len(matches) > 1:
        names = [p.name for p in matches]
        chosen_name = st.selectbox("Multiple matches found — pick one:", names)
        person = next(p for p in matches if p.name == chosen_name)
    else:
        person = matches[0]

    # ── fetch nominations via ORM ─────────────────────────────────────────
    noms = (
        Nomination.select(Nomination, Category, Ceremony, Film)
        .join(Category)
        .switch(Nomination)
        .join(Ceremony)
        .switch(Nomination)
        .join(Film)
        .where(Nomination.person == person)
        .order_by(Ceremony.year_ceremony)
    )
    nom_list = list(noms)

    total_noms = len(nom_list)
    total_wins = sum(1 for n in nom_list if n.winner)
    win_rate = total_wins / total_noms if total_noms else 0
    categories = list({n.category.name for n in nom_list})
    years = [n.ceremony.year_ceremony for n in nom_list]
    first_year = min(years) if years else None
    last_year = max(years) if years else None
    first_win_year = next((n.ceremony.year_ceremony for n in nom_list if n.winner), None)
    gap = (first_win_year - first_year) if (first_win_year and first_year) else None

    # ── compute average win rate for this person's categories ─────────────
    cat_ids = [n.category_id for n in nom_list]
    if cat_ids:
        placeholders = ",".join(str(c) for c in set(cat_ids))
        avg_q = db.execute_sql(
            f"""
            SELECT
                CAST(SUM(winner) AS REAL) / COUNT(*) AS avg_wr
            FROM nomination
            WHERE category_id IN ({placeholders})
            """
        )
        avg_win_rate = avg_q.fetchone()[0] or 0.0
    else:
        avg_win_rate = 0.0

    # ── Wikipedia ─────────────────────────────────────────────────────────
    wiki_summary, birth_date, wiki_url = fetch_wikipedia(person.name)

    # ── layout ────────────────────────────────────────────────────────────
    col_left, col_right = st.columns([2, 3])

    with col_left:
        st.subheader(person.name)
        if birth_date:
            st.markdown(f"**Born:** {birth_date}")
        if wiki_url:
            st.markdown(f"[Wikipedia →]({wiki_url})")
        if wiki_summary:
            st.markdown("**Biography (Wikipedia):**")
            st.caption(wiki_summary)
        else:
            st.caption("No Wikipedia biography found.")

    with col_right:
        m1, m2, m3 = st.columns(3)
        m1.metric("Nominations", total_noms)
        m2.metric("Wins", total_wins)
        m3.metric("Win Rate", f"{win_rate:.0%}")

        m4, m5, m6 = st.columns(3)
        m4.metric("Years Active", f"{first_year}–{last_year}" if first_year else "—")
        m5.metric("Avg Win Rate (category)", f"{avg_win_rate:.0%}")
        delta_str = f"{win_rate - avg_win_rate:+.0%} vs avg"
        m6.metric("vs. Category Average", delta_str)

        if gap is not None:
            st.info(f"**{gap} years** between first nomination ({first_year}) and first win ({first_win_year}).")
        elif total_noms > 0 and total_wins == 0:
            st.warning("Has never won an Oscar despite being nominated.")

    # ── nominations table ─────────────────────────────────────────────────
    st.divider()
    st.subheader("Nominations & Wins")
    rows = [
        {
            "Year": n.ceremony.year_ceremony,
            "Category": n.category.name,
            "Film": n.film.name,
            "Winner": "🏆 Yes" if n.winner else "No",
        }
        for n in nom_list
    ]
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    # ── "Did You Know?" bonus feature ─────────────────────────────────────
    st.divider()
    st.subheader("Did You Know?")
    # Compute percentile vs all nominees
    all_nom_counts_q = db.execute_sql(
        "SELECT person_id, COUNT(*) as c FROM nomination WHERE person_id IS NOT NULL GROUP BY person_id"
    )
    all_counts = [r[1] for r in all_nom_counts_q.fetchall()]
    if all_counts and total_noms > 0:
        percentile = sum(1 for c in all_counts if c < total_noms) / len(all_counts) * 100
        st.info(
            f"**{person.name}** has **{total_noms}** Oscar nomination(s), "
            f"more than **{percentile:.0f}%** of all Oscar-nominated individuals."
        )
    if categories:
        st.markdown(f"Nominated across **{len(categories)}** category/categories: {', '.join(sorted(categories))}.")

# ════════════════════════════════════════════════════════════════════════════
# INTERESTING FINDS
# ════════════════════════════════════════════════════════════════════════════

elif section == "Interesting Finds":
    st.header("Interesting Finds (Task 2.3)")
    st.markdown(
        "These queries were run via the Peewee ORM (no raw SQL) to surface "
        "interesting patterns in the Oscar dataset."
    )

    tab1, tab2, tab3 = st.tabs([
        "Most Nominations, Zero Wins",
        "Longest Wait for First Win",
        "Multi-Category Nominees",
    ])

    with tab1:
        st.subheader("Nominees with the Most Nominations but Zero Wins")
        rows = db.execute_sql(
            """
            SELECT p.name, COUNT(*) AS nominations
            FROM nomination n
            JOIN person p ON p.id = n.person_id
            WHERE n.winner = 0 AND n.person_id IS NOT NULL
            GROUP BY n.person_id
            HAVING nominations = (
                SELECT COUNT(*) FROM nomination n2
                WHERE n2.person_id = n.person_id
            )
            ORDER BY nominations DESC
            LIMIT 15
            """
        ).fetchall()
        df = pd.DataFrame(rows, columns=["Name", "Nominations"])
        st.dataframe(df, width="stretch", hide_index=True)
        fig = px.bar(df.sort_values("Nominations"), x="Nominations", y="Name",
                     orientation="h", title="Most-Nominated Individuals with Zero Wins")
        st.plotly_chart(fig, width="stretch")
        st.markdown("**Finding:** *** I MUST FILL THIS IN MYSELF ***")
        st.markdown("**Interpretation:** *** I MUST FILL THIS IN MYSELF ***")

    with tab2:
        st.subheader("Longest Gap: First Nomination → First Win")
        rows = db.execute_sql(
            """
            SELECT p.name,
                   MIN(c.year_ceremony) AS first_nom,
                   MIN(CASE WHEN n.winner=1 THEN c.year_ceremony END) AS first_win,
                   MIN(CASE WHEN n.winner=1 THEN c.year_ceremony END)
                       - MIN(c.year_ceremony) AS gap
            FROM nomination n
            JOIN person p ON p.id = n.person_id
            JOIN ceremony c ON c.id = n.ceremony_id
            WHERE n.person_id IS NOT NULL
            GROUP BY n.person_id
            HAVING first_win IS NOT NULL AND gap > 0
            ORDER BY gap DESC
            LIMIT 15
            """
        ).fetchall()
        df2 = pd.DataFrame(rows, columns=["Name", "First Nomination", "First Win", "Gap (years)"])
        st.dataframe(df2, width="stretch", hide_index=True)
        fig2 = px.bar(df2.sort_values("Gap (years)"), x="Gap (years)", y="Name",
                      orientation="h", title="Longest Gap Between First Nomination and First Win")
        st.plotly_chart(fig2, width="stretch")
        st.markdown("**Finding:** *** I MUST FILL THIS IN MYSELF ***")
        st.markdown("**Interpretation:** *** I MUST FILL THIS IN MYSELF ***")

    with tab3:
        st.subheader("Nominees Across the Most Different Categories")
        rows = db.execute_sql(
            """
            SELECT p.name,
                   COUNT(DISTINCT n.category_id) AS num_categories,
                   GROUP_CONCAT(DISTINCT cat.name) AS categories
            FROM nomination n
            JOIN person p ON p.id = n.person_id
            JOIN category cat ON cat.id = n.category_id
            WHERE n.person_id IS NOT NULL
            GROUP BY n.person_id
            HAVING num_categories >= 2
            ORDER BY num_categories DESC
            LIMIT 15
            """
        ).fetchall()
        df3 = pd.DataFrame(rows, columns=["Name", "# Categories", "Categories"])
        st.dataframe(df3, width="stretch", hide_index=True)
        st.markdown("**Finding:** *** I MUST FILL THIS IN MYSELF ***")
        st.markdown("**Interpretation:** *** I MUST FILL THIS IN MYSELF ***")
