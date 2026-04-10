"""
Task 1.2 — Baby Names Explorer (Streamlit app)
Run: streamlit run app.py
Requires baby_names.db to exist (run load_data.py first).
"""

import os
import sqlite3
import textwrap
import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = os.path.join(os.path.dirname(__file__), "baby_names.db")

# ── helpers ─────────────────────────────────────────────────────────────────

@st.cache_resource
def get_conn():
    if not os.path.exists(DB_PATH):
        return None
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def run_query(conn, sql: str, params=()) -> pd.DataFrame:
    try:
        return pd.read_sql_query(sql, conn, params=params)
    except Exception as e:
        return pd.DataFrame({"error": [str(e)]})


def year_totals(conn) -> pd.DataFrame:
    return run_query(conn, "SELECT year, SUM(count) AS total FROM national_names GROUP BY year")


# ── page config ──────────────────────────────────────────────────────────────

st.set_page_config(page_title="Baby Names Explorer", page_icon="👶", layout="wide")
st.title("👶 Baby Names Explorer")

# Make all selectboxes click-only (no typing / search)
st.markdown("""
<style>
div[data-baseweb="select"] input {
    pointer-events: none !important;
    caret-color: transparent !important;
}
</style>
""", unsafe_allow_html=True)

conn = get_conn()
if conn is None:
    st.error(
        "Database not found. Please run `python load_data.py --national NationalNames.csv` first."
    )
    st.stop()

# ── sidebar ──────────────────────────────────────────────────────────────────

st.sidebar.title("Navigation")
section = st.sidebar.radio(
    "Go to",
    ["A · Name Popularity", "B · SQL Query Panel", "C · Extra Visualizations"],
)

# ════════════════════════════════════════════════════════════════════════════
# A — Name Popularity Over Time
# ════════════════════════════════════════════════════════════════════════════

if section == "A · Name Popularity":
    st.header("A · Name Popularity Over Time")

    col1, col2 = st.columns([3, 1])
    with col1:
        raw_input = st.text_input(
            "Enter one or more names (comma-separated)",
            value="Emma, Liam, Mary",
        )
    with col2:
        mode = st.radio("Display mode", ["Raw count", "% of all births"])
        gender_filter = st.selectbox("Gender", ["Both", "F", "M"])

    names = [n.strip().title() for n in raw_input.split(",") if n.strip()]

    if not names:
        st.info("Type at least one name above.")
        st.stop()

    placeholders = ",".join("?" * len(names))
    gender_clause = "" if gender_filter == "Both" else f"AND gender = '{gender_filter}'"

    df = run_query(
        conn,
        f"""
        SELECT name, year, gender, SUM(count) AS count
        FROM national_names
        WHERE name IN ({placeholders}) {gender_clause}
        GROUP BY name, year, gender
        ORDER BY year
        """,
        params=names,
    )

    if df.empty or "error" in df.columns:
        st.warning("No data found for the entered names.")
    else:
        if mode == "% of all births":
            totals = year_totals(conn).rename(columns={"total": "year_total"})
            df = df.merge(totals, on="year")
            df["value"] = df["count"] / df["year_total"] * 100
            y_label = "% of all births"
        else:
            df["value"] = df["count"]
            y_label = "Count"

        label_col = "name" if gender_filter != "Both" else df.apply(
            lambda r: f"{r['name']} ({r['gender']})", axis=1
        ).rename("label")
        if gender_filter == "Both":
            df["label"] = df.apply(lambda r: f"{r['name']} ({r['gender']})", axis=1)
            color_col = "label"
        else:
            color_col = "name"

        fig = px.line(
            df,
            x="year",
            y="value",
            color=color_col,
            markers=True,
            labels={"year": "Year", "value": y_label},
            title=f"Popularity of {', '.join(names)} — {mode}",
        )
        fig.update_layout(hovermode="x unified")
        st.plotly_chart(fig, width="stretch")

        with st.expander("Show raw data"):
            st.dataframe(df)

# ════════════════════════════════════════════════════════════════════════════
# B — Custom SQL Query Panel
# ════════════════════════════════════════════════════════════════════════════

elif section == "B · SQL Query Panel":
    st.header("B · Custom SQL Query Panel")
    st.caption(
        "Only SELECT statements are allowed. Results are shown as a table and (if applicable) as a chart."
    )

    EXAMPLES = {
        "Top 10 names in 2010": textwrap.dedent("""\
            SELECT name, gender, SUM(count) AS total
            FROM national_names
            WHERE year = 2010
            GROUP BY name, gender
            ORDER BY total DESC
            LIMIT 10"""),
        "Gender-neutral names (used for both M and F, min 1000 each)": textwrap.dedent("""\
            SELECT name,
                   SUM(CASE WHEN gender='M' THEN count ELSE 0 END) AS male_count,
                   SUM(CASE WHEN gender='F' THEN count ELSE 0 END) AS female_count
            FROM national_names
            GROUP BY name
            HAVING male_count >= 1000 AND female_count >= 1000
            ORDER BY (male_count + female_count) DESC
            LIMIT 20"""),
        "Names that disappeared after 1950": textwrap.dedent("""\
            SELECT name, MAX(year) AS last_year, SUM(count) AS total_uses
            FROM national_names
            GROUP BY name
            HAVING last_year <= 1950 AND total_uses >= 500
            ORDER BY total_uses DESC
            LIMIT 20"""),
        "Unique names per year (name diversity)": textwrap.dedent("""\
            SELECT year, COUNT(DISTINCT name) AS unique_names, SUM(count) AS total_births
            FROM national_names
            GROUP BY year
            ORDER BY year"""),
        "Most popular names by decade": textwrap.dedent("""\
            SELECT (year/10)*10 AS decade,
                   name,
                   gender,
                   SUM(count) AS total
            FROM national_names
            GROUP BY decade, name, gender
            ORDER BY decade, total DESC"""),
    }

    PLACEHOLDER = "— pick one —"
    selected_example = st.selectbox(
        "Load an example query", [PLACEHOLDER] + list(EXAMPLES.keys()),
        key="b_example_select",
    )

    # When the dropdown changes to a real example, overwrite the text area content
    prev_example = st.session_state.get("b_prev_example", PLACEHOLDER)
    if selected_example != PLACEHOLDER and selected_example != prev_example:
        st.session_state["b_sql_text"] = EXAMPLES[selected_example]
    st.session_state["b_prev_example"] = selected_example

    # Initialise text area session state if not set yet
    if "b_sql_text" not in st.session_state:
        st.session_state["b_sql_text"] = ""

    sql_input = st.text_area(
        "SQL Query",
        height=160,
        key="b_sql_text",
    )

    run_btn = st.button("Run Query", type="primary")

    if run_btn:
        stripped = sql_input.strip().lstrip(";")
        first_word = stripped.split()[0].upper() if stripped.split() else ""
        if first_word != "SELECT":
            st.error(
                "Only SELECT statements are allowed for safety. "
                "INSERT / UPDATE / DELETE / DROP etc. are not permitted."
            )
            st.session_state.pop("b_result", None)
        else:
            result = run_query(conn, sql_input)
            if "error" in result.columns:
                st.error(f"Query error: {result['error'][0]}")
                st.session_state.pop("b_result", None)
            else:
                st.session_state["b_result"] = result

    # ── Always render result + chart from session state ───────────────────
    # This survives widget interactions (chart type / axis dropdowns) that
    # trigger reruns, because the result is stored in session_state.
    result = st.session_state.get("b_result", None)
    if result is not None:
        st.success(f"Query returned {len(result):,} rows.")
        st.dataframe(result, width="stretch")

        numeric_cols = result.select_dtypes("number").columns.tolist()

        if numeric_cols:
            st.subheader("Auto-Chart")
            chart_type = st.radio("Chart type", ["Bar", "Line"], horizontal=True, key="b_chart_type")
            y_col = st.selectbox("Y axis", numeric_cols, key="b_y_col")

            preferred_x = [c for c in result.columns if c in ("year", "decade", "Year")]
            x_col_options = preferred_x + [c for c in result.columns if c not in preferred_x and c != y_col]
            x_col = st.selectbox("X axis", x_col_options, key="b_x_col")

            color_opts = ["(none)"] + [c for c in result.columns if c not in (x_col, y_col)]
            color_col_raw = st.selectbox("Color by", color_opts, key="b_color_col")
            color_col = None if color_col_raw == "(none)" else color_col_raw

            if chart_type == "Bar":
                fig = px.bar(result, x=x_col, y=y_col, color=color_col, barmode="group")
            else:
                fig = px.line(result, x=x_col, y=y_col, color=color_col, markers=True)
            st.plotly_chart(fig, width="stretch")

# ════════════════════════════════════════════════════════════════════════════
# C — Extra Visualizations
# ════════════════════════════════════════════════════════════════════════════

elif section == "C · Extra Visualizations":
    st.header("C · Extra Visualizations")

    viz_choice = st.selectbox(
        "Choose a visualization",
        [
            "Name Diversity Over Time",
            "Gender-Neutral Name Finder",
            "Your Name's Peak Decade",
            "Top Names by Decade (Bar Chart Race style)",
        ],
    )

    # ── C1: Name diversity ────────────────────────────────────────────────
    if viz_choice == "Name Diversity Over Time":
        st.subheader("Name Diversity Over Time")
        st.markdown(
            "Shows how many **unique names** were registered each year — "
            "a proxy for how diverse naming conventions have become."
        )
        df = run_query(
            conn,
            """
            SELECT year,
                   COUNT(DISTINCT name) AS unique_names,
                   SUM(count)           AS total_births
            FROM national_names
            GROUP BY year
            ORDER BY year
            """,
        )
        fig = px.line(
            df,
            x="year",
            y="unique_names",
            labels={"year": "Year", "unique_names": "Unique Names"},
            title="Number of Unique Baby Names per Year",
            markers=True,
        )
        st.plotly_chart(fig, width="stretch")

        # secondary: births
        fig2 = px.line(
            df,
            x="year",
            y="total_births",
            labels={"year": "Year", "total_births": "Total Births Recorded"},
            title="Total Births Recorded per Year",
            color_discrete_sequence=["orange"],
        )
        st.plotly_chart(fig2, width="stretch")

    # ── C2: Gender-neutral names ──────────────────────────────────────────
    elif viz_choice == "Gender-Neutral Name Finder":
        st.subheader("Gender-Neutral Name Finder")
        st.markdown(
            "Names used for **both males and females**, ranked by balance "
            "(50 / 50 is perfectly neutral)."
        )
        min_count = st.slider("Minimum total count per gender", 500, 50_000, 5_000, step=500)
        df = run_query(
            conn,
            f"""
            SELECT name,
                   SUM(CASE WHEN gender='M' THEN count ELSE 0 END) AS male_count,
                   SUM(CASE WHEN gender='F' THEN count ELSE 0 END) AS female_count
            FROM national_names
            GROUP BY name
            HAVING male_count >= {min_count} AND female_count >= {min_count}
            ORDER BY ABS(male_count - female_count) / CAST(male_count + female_count AS REAL) ASC
            LIMIT 30
            """,
        )
        if df.empty:
            st.info("No names meet the threshold — try lowering the slider.")
        else:
            df["balance_pct"] = df["male_count"] / (df["male_count"] + df["female_count"]) * 100
            df["total"] = df["male_count"] + df["female_count"]
            fig = px.bar(
                df.sort_values("balance_pct"),
                x="balance_pct",
                y="name",
                orientation="h",
                color="balance_pct",
                color_continuous_scale="RdBu",
                color_continuous_midpoint=50,
                labels={"balance_pct": "% Male", "name": "Name"},
                title="Gender-Neutral Names (blue = more female, red = more male)",
                hover_data=["male_count", "female_count", "total"],
            )
            fig.update_layout(height=700)
            st.plotly_chart(fig, width="stretch")

    # ── C3: Peak decade ───────────────────────────────────────────────────
    elif viz_choice == "Your Name's Peak Decade":
        st.subheader("Your Name's Peak Decade")
        name_input = st.text_input("Enter a name", value="James")
        gender_sel = st.selectbox("Gender", ["Both", "M", "F"])
        if name_input:
            name_clean = name_input.strip().title()
            g_clause = "" if gender_sel == "Both" else f"AND gender = '{gender_sel}'"
            df = run_query(
                conn,
                f"""
                SELECT (year/10)*10 AS decade, SUM(count) AS count
                FROM national_names
                WHERE name = ? {g_clause}
                GROUP BY decade
                ORDER BY decade
                """,
                params=[name_clean],
            )
            if df.empty:
                st.warning(f"No data found for '{name_clean}'.")
            else:
                peak_idx = df["count"].idxmax()
                peak_decade = int(df.loc[peak_idx, "decade"])
                peak_count = int(df.loc[peak_idx, "count"])
                st.metric("Peak Decade", f"{peak_decade}s", f"{peak_count:,} births that decade")
                fig = px.bar(
                    df,
                    x="decade",
                    y="count",
                    labels={"decade": "Decade", "count": "Total Count"},
                    title=f"'{name_clean}' — Popularity by Decade",
                    color="count",
                    color_continuous_scale="Blues",
                )
                st.plotly_chart(fig, width="stretch")

    # ── C4: Top names by decade ───────────────────────────────────────────
    elif viz_choice == "Top Names by Decade (Bar Chart Race style)":
        st.subheader("Top 10 Names by Decade")
        st.markdown(
            "Select a decade to see the top 10 names as a horizontal bar chart "
            "(step through decades manually for a 'bar chart race' effect)."
        )
        decades = run_query(conn, "SELECT DISTINCT (year/10)*10 AS decade FROM national_names ORDER BY decade")
        decade_list = decades["decade"].astype(int).tolist()
        chosen_decade = st.select_slider("Decade", options=decade_list, value=decade_list[-1])
        gender_sel2 = st.selectbox("Gender", ["Both", "F", "M"], key="bcr_gender")
        g_clause2 = "" if gender_sel2 == "Both" else f"AND gender = '{gender_sel2}'"

        df = run_query(
            conn,
            f"""
            SELECT name, gender, SUM(count) AS total
            FROM national_names
            WHERE (year/10)*10 = {chosen_decade} {g_clause2}
            GROUP BY name, gender
            ORDER BY total DESC
            LIMIT 10
            """,
        )
        if not df.empty:
            fig = px.bar(
                df.sort_values("total"),
                x="total",
                y="name",
                orientation="h",
                color="gender" if gender_sel2 == "Both" else None,
                labels={"total": "Total Count", "name": "Name"},
                title=f"Top 10 Names in the {chosen_decade}s",
                text="total",
            )
            fig.update_traces(texttemplate="%{text:,}", textposition="outside")
            fig.update_layout(height=450)
            st.plotly_chart(fig, width="stretch")
