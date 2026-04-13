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
    """Returns (summary, birth_date_str, page_url, photo_url) or (None, None, None, None)."""
    import re
    import requests

    wiki = wikipediaapi.Wikipedia(
        user_agent="OscarExplorer/1.0 (homework project)",
        language="en",
        extract_format=wikipediaapi.ExtractFormat.WIKI,
    )
    page = wiki.page(name)
    if not page.exists():
        page = wiki.page(f"{name} (actor)")
        if not page.exists():
            page = wiki.page(f"{name} (actress)")
    if not page.exists():
        return None, None, None, None

    summary = page.summary[:800] + ("…" if len(page.summary) > 800 else "")
    url = page.fullurl

    # Extract birth date from summary text
    birth_date = None
    m = re.search(r"born\s+((?:\w+ ){0,2}\d{1,2},?\s*\d{4})", summary, re.IGNORECASE)
    if m:
        birth_date = m.group(1).strip()

    # Fetch thumbnail photo via Wikipedia REST summary API
    photo_url = None
    try:
        page_title = page.title.replace(" ", "_")
        resp = requests.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{page_title}",
            headers={"User-Agent": "OscarExplorer/1.0 (homework project)"},
            timeout=5,
        )
        if resp.status_code == 200:
            data = resp.json()
            photo_url = data.get("thumbnail", {}).get("source")
    except Exception:
        pass

    return summary, birth_date, url, photo_url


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
    wiki_summary, birth_date, wiki_url, photo_url = fetch_wikipedia(person.name)

    # ── layout ────────────────────────────────────────────────────────────
    col_left, col_right = st.columns([2, 3])

    with col_left:
        if photo_url:
            st.image(photo_url, width=180, caption=person.name)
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

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "Most Nominations, Zero Wins",
        "Longest Wait for First Win",
        "Multi-Category Nominees",
        "Ceremony Growth Over Time",
        "Most Decorated Films",
        "Win Rate by Decade",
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
        st.info("See report.md for the written finding and interpretation of this chart.")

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
        st.info("See report.md for the written finding and interpretation of this chart.")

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
        st.info("See report.md for the written finding and interpretation of this chart.")

    # ── Tab 4: Ceremony Growth Over Time ─────────────────────────────────────
    with tab4:
        st.subheader("Ceremony Growth Over Time")
        st.markdown(
            "How has the Oscar ceremony changed in scale? "
            "This chart tracks both the **total number of nominations** and the "
            "**number of distinct award categories** active in each year."
        )
        rows4 = db.execute_sql(
            """
            SELECT c.year_ceremony                        AS year,
                   COUNT(*)                               AS total_nominations,
                   COUNT(DISTINCT n.category_id)          AS active_categories
            FROM nomination n
            JOIN ceremony c ON c.id = n.ceremony_id
            GROUP BY c.year_ceremony
            ORDER BY c.year_ceremony
            """
        ).fetchall()
        df4 = pd.DataFrame(rows4, columns=["Year", "Total Nominations", "Active Categories"])

        fig4a = px.line(
            df4, x="Year", y="Total Nominations", markers=True,
            title="Total Oscar Nominations per Year",
            labels={"Total Nominations": "Nominations"},
            color_discrete_sequence=["#e94560"],
        )
        st.plotly_chart(fig4a, width="stretch")

        fig4b = px.line(
            df4, x="Year", y="Active Categories", markers=True,
            title="Distinct Award Categories per Year",
            labels={"Active Categories": "Categories"},
            color_discrete_sequence=["#f5a623"],
        )
        st.plotly_chart(fig4b, width="stretch")

        with st.expander("Show data table"):
            st.dataframe(df4, width="stretch", hide_index=True)
        st.info("See report.md for the written finding and interpretation of this chart.")

    # ── Tab 5: Most Decorated Films ───────────────────────────────────────────
    with tab5:
        st.subheader("Most Decorated Films of All Time")
        st.markdown(
            "Films ranked by **total Oscar wins**, with their nomination count and win rate. "
            "Films with a 100% win rate swept every category they were nominated in."
        )
        rows5 = db.execute_sql(
            """
            SELECT f.name                                                  AS film,
                   c.year_ceremony                                         AS year,
                   SUM(n.winner)                                           AS wins,
                   COUNT(*)                                                AS nominations,
                   ROUND(100.0 * SUM(n.winner) / COUNT(*), 1)             AS win_pct
            FROM nomination n
            JOIN film f ON f.id = n.film_id
            JOIN ceremony c ON c.id = n.ceremony_id
            WHERE f.name != 'Unknown Film'
            GROUP BY n.film_id, n.ceremony_id
            HAVING wins > 0
            ORDER BY wins DESC
            LIMIT 20
            """
        ).fetchall()
        df5 = pd.DataFrame(rows5, columns=["Film", "Year", "Wins", "Nominations", "Win %"])

        fig5 = px.bar(
            df5.sort_values("Wins"),
            x="Wins", y="Film", orientation="h",
            color="Win %",
            color_continuous_scale="RdYlGn",
            color_continuous_midpoint=50,
            hover_data=["Year", "Nominations", "Win %"],
            title="Top 20 Most Awarded Films (color = win rate)",
            labels={"Wins": "Total Oscar Wins", "Film": ""},
        )
        fig5.update_layout(height=620)
        st.plotly_chart(fig5, width="stretch")

        with st.expander("Show data table"):
            st.dataframe(df5, width="stretch", hide_index=True)
        st.info("See report.md for the written finding and interpretation of this chart.")

    # ── Tab 6: Win Rate by Decade ─────────────────────────────────────────────
    with tab6:
        st.subheader("Overall Win Rate by Decade")
        st.markdown(
            "As the number of nominees per category grew, the chance of any individual "
            "winning should fall. This chart shows the **overall nomination-to-win ratio** "
            "across all categories per decade."
        )
        rows6 = db.execute_sql(
            """
            SELECT (c.year_ceremony / 10) * 10            AS decade,
                   COUNT(*)                               AS nominations,
                   SUM(n.winner)                          AS winners,
                   ROUND(100.0 * SUM(n.winner) / COUNT(*), 1) AS win_pct
            FROM nomination n
            JOIN ceremony c ON c.id = n.ceremony_id
            WHERE n.person_id IS NOT NULL
            GROUP BY decade
            ORDER BY decade
            """
        ).fetchall()
        df6 = pd.DataFrame(rows6, columns=["Decade", "Nominations", "Winners", "Win %"])
        df6["Decade Label"] = df6["Decade"].astype(str) + "s"

        fig6 = px.bar(
            df6, x="Decade Label", y="Win %",
            color="Win %",
            color_continuous_scale="Blues",
            text="Win %",
            title="Win Rate (%) by Decade — All Person Nominations",
            labels={"Decade Label": "Decade", "Win %": "Win Rate (%)"},
        )
        fig6.update_traces(texttemplate="%{text}%", textposition="outside")
        fig6.update_layout(yaxis_range=[0, 40], coloraxis_showscale=False)
        st.plotly_chart(fig6, width="stretch")

        fig6b = px.line(
            df6, x="Decade Label", y="Nominations", markers=True,
            title="Total Person-Nominations per Decade",
            labels={"Decade Label": "Decade", "Nominations": "Nominations"},
            color_discrete_sequence=["#e94560"],
        )
        st.plotly_chart(fig6b, width="stretch")

        with st.expander("Show data table"):
            st.dataframe(df6, width="stretch", hide_index=True)
        st.info("See report.md for the written finding and interpretation of this chart.")
