"""
Task 4 — SQL Quest: An Interactive SQL Learning Game
Story: You are a young Scribe in a medieval kingdom. The Grand Archivist
teaches you SQL spells to query the Kingdom's records and complete quests.

Run: streamlit run app.py
Requires sql_game.db (run setup_db.py first).
"""

import os
import sqlite3
import re
import pandas as pd
import streamlit as st

from setup_db import setup, DB_PATH
from levels import LEVELS, LEVELS_BY_ID, df_equal_unordered

# ── auto-setup db if missing ─────────────────────────────────────────────────
if not os.path.exists(DB_PATH):
    setup()

# ── helpers ─────────────────────────────────────────────────────────────────

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def run_sql(sql: str) -> tuple[pd.DataFrame | None, str | None]:
    """Run a SELECT-only query. Returns (dataframe, error_message)."""
    stripped = sql.strip().lstrip(";")
    first = stripped.split()[0].upper() if stripped.split() else ""
    if first != "SELECT":
        return None, "Only SELECT statements are allowed here!"
    try:
        conn = sqlite3.connect(DB_PATH)
        df = pd.read_sql_query(sql, conn)
        conn.close()
        return df, None
    except Exception as e:
        return None, str(e)


def get_correct_result(level: dict) -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(level["solution"], conn)
    conn.close()
    return df


def load_progress(player: str) -> dict[int, dict]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT level_id, completed, attempts FROM player_progress WHERE player_name=?",
        (player,),
    ).fetchall()
    conn.close()
    return {r["level_id"]: {"completed": bool(r["completed"]), "attempts": r["attempts"]} for r in rows}


def save_progress(player: str, level_id: int, completed: bool, attempts: int):
    conn = get_conn()
    conn.execute(
        """INSERT INTO player_progress (player_name, level_id, completed, attempts)
           VALUES (?,?,?,?)
           ON CONFLICT(player_name, level_id)
           DO UPDATE SET completed=MAX(completed, excluded.completed), attempts=excluded.attempts""",
        (player, level_id, int(completed), attempts),
    )
    conn.commit()
    conn.close()


def give_feedback(learner_df: pd.DataFrame, correct_df: pd.DataFrame, level: dict) -> tuple[bool, str]:
    """Return (is_correct, feedback_message)."""
    # Check columns match
    learner_cols = set(learner_df.columns)
    correct_cols = set(correct_df.columns)

    if not learner_cols.intersection(correct_cols):
        return False, (
            "Your query returned columns that don't match what's expected. "
            f"Expected columns: **{sorted(correct_cols)}**. "
            f"You returned: **{sorted(learner_cols)}**. "
            "Check your column names and aliases (use `AS`)."
        )

    if learner_cols != correct_cols:
        missing = correct_cols - learner_cols
        extra = learner_cols - correct_cols
        msg = "Almost! Your columns don't quite match."
        if missing:
            msg += f" Missing columns: {sorted(missing)}."
        if extra:
            msg += f" Unexpected columns: {sorted(extra)}."
        return False, msg

    if len(learner_df) != len(correct_df):
        if len(learner_df) > len(correct_df):
            return False, (
                f"You got {len(learner_df)} rows but the answer has {len(correct_df)} rows. "
                "You may be missing a `WHERE`, `LIMIT`, or `HAVING` clause to filter down the results."
            )
        else:
            return False, (
                f"You got {len(learner_df)} rows but the answer has {len(correct_df)} rows. "
                "You may be filtering too strictly — check your `WHERE` or `HAVING` conditions."
            )

    if level["checker"](learner_df, correct_df):
        return True, "Correct! Spell mastered!"

    # Rows count matches but values differ
    return False, (
        "Your query returns the right number of rows and columns, but the values differ. "
        "Double-check your filter conditions, column expressions, or ordering."
    )


# ── page setup ────────────────────────────────────────────────────────────────

st.set_page_config(page_title="SQL Quest", page_icon="⚔️", layout="wide")

# Custom CSS for a game feel
st.markdown("""
<style>
.stApp { background-color: #1a1a2e; color: #e0e0e0; }
.quest-card {
    background: #16213e;
    border: 2px solid #e94560;
    border-radius: 10px;
    padding: 1.2rem;
    margin-bottom: 1rem;
}
.level-badge {
    background: #e94560;
    color: white;
    border-radius: 50%;
    padding: 0.3rem 0.7rem;
    font-weight: bold;
    margin-right: 0.5rem;
}
.completed-badge { background: #4caf50 !important; }
.xp-text { color: #ffd700; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

st.title("⚔️ SQL Quest — Learn SQL by Saving the Kingdom!")
st.caption("A story-driven SQL learning adventure. Complete quests. Master SQL spells. Become the Grand Archivist.")

# ── player name ───────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("📜 Scribe's Hall")
    player_name = st.text_input("Your name, Scribe:", value="Apprentice")
    if not player_name.strip():
        player_name = "Apprentice"

    progress = load_progress(player_name)
    total_xp = sum(
        LEVELS_BY_ID[lid]["xp"]
        for lid, p in progress.items()
        if p["completed"] and lid in LEVELS_BY_ID
    )

    st.markdown(f"**Scribe:** {player_name}")
    st.markdown(f'<span class="xp-text">⭐ XP: {total_xp}</span>', unsafe_allow_html=True)

    st.divider()
    st.subheader("Progress")
    for lv in LEVELS:
        lv_prog = progress.get(lv["id"], {})
        done = lv_prog.get("completed", False)
        icon = "✅" if done else "🔒"
        st.markdown(f"{icon} **Level {lv['id']}**: {lv['title']}")

    st.divider()
    st.subheader("Kingdom Database Tables")
    st.code("heroes\nkingdoms\nquests\nitems\nhero_items", language="text")
    st.caption("Use the Schema Explorer tab to browse table structures.")

# ── main tabs ─────────────────────────────────────────────────────────────────

tab_quest, tab_schema, tab_sandbox = st.tabs(
    ["⚔️ Quests", "🗺️ Schema Explorer", "🔮 Free Query Sandbox"]
)

# ════════════════════════════════════════════════════════════════════════════
# QUESTS TAB
# ════════════════════════════════════════════════════════════════════════════

with tab_quest:
    # Level selector
    level_options = {f"Level {lv['id']}: {lv['title']} [concept: {lv['concept']}]": lv["id"] for lv in LEVELS}
    chosen_label = st.selectbox("Choose a Quest:", list(level_options.keys()))
    chosen_id = level_options[chosen_label]
    level = LEVELS_BY_ID[chosen_id]
    lv_prog = progress.get(chosen_id, {"completed": False, "attempts": 0})

    # ── Story card ────────────────────────────────────────────────────────
    st.markdown(f"""
<div class="quest-card">
<b>Level {level['id']} — {level['title']}</b> &nbsp;
<span class="xp-text">⭐ {level['xp']} XP</span>
{"&nbsp; ✅ <b>COMPLETED</b>" if lv_prog['completed'] else ""}
<hr style="border-color:#e94560;margin:0.5rem 0">
{level['story']}
</div>
""", unsafe_allow_html=True)

    st.markdown(f"**Your Task:** {level['task']}")
    st.caption(f"📋 Schema hint: {level['schema_hint']}")

    # ── SQL input ─────────────────────────────────────────────────────────
    if "sql_inputs" not in st.session_state:
        st.session_state.sql_inputs = {}
    default_sql = st.session_state.sql_inputs.get(chosen_id, "SELECT ")

    sql_input = st.text_area(
        "✍️ Write your SQL spell here:",
        value=default_sql,
        height=120,
        key=f"sql_area_{chosen_id}",
    )
    st.session_state.sql_inputs[chosen_id] = sql_input

    col_run, col_hint, col_reset = st.columns([2, 2, 1])
    run_clicked = col_run.button("🔮 Cast Spell (Run)", type="primary")

    # Hint system
    hint_key = f"hint_idx_{chosen_id}"
    if hint_key not in st.session_state:
        st.session_state[hint_key] = -1

    if col_hint.button("💡 Show Hint"):
        st.session_state[hint_key] = min(
            st.session_state[hint_key] + 1, len(level["hints"]) - 1
        )
    if col_reset.button("↩ Reset"):
        st.session_state.sql_inputs[chosen_id] = "SELECT "
        st.session_state[hint_key] = -1
        st.rerun()

    # Show accumulated hints
    if st.session_state[hint_key] >= 0:
        with st.expander("Hints revealed so far", expanded=True):
            for i in range(st.session_state[hint_key] + 1):
                st.markdown(f"**Hint {i+1}:** {level['hints'][i]}")

    # ── Run logic ─────────────────────────────────────────────────────────
    if run_clicked:
        attempts = lv_prog.get("attempts", 0) + 1
        df_learner, err = run_sql(sql_input)

        if err:
            st.error(f"Spell failed! ❌ Error: {err}")
            if "Only SELECT" in err:
                st.warning("Tip: Only SELECT queries are allowed in quest mode.")
            save_progress(player_name, chosen_id, False, attempts)
        else:
            st.subheader("Your result:")
            st.dataframe(df_learner, width="stretch")

            df_correct = get_correct_result(level)
            is_correct, feedback = give_feedback(df_learner, df_correct, level)

            if is_correct:
                st.success(f"🎉 {feedback} You earned **{level['xp']} XP**!")
                st.balloons()
                save_progress(player_name, chosen_id, True, attempts)
                progress = load_progress(player_name)  # refresh
            else:
                st.warning(f"⚠️ {feedback}")
                st.caption(
                    f"Attempts: {attempts}. "
                    "Click '💡 Show Hint' if you're stuck!"
                )
                save_progress(player_name, chosen_id, False, attempts)

    # ── Show expected result (after 3+ attempts or if completed) ─────────
    if lv_prog.get("attempts", 0) >= 3 or lv_prog.get("completed"):
        with st.expander("👁️ Show expected result (spoiler)"):
            df_correct = get_correct_result(level)
            st.dataframe(df_correct, width="stretch")

# ════════════════════════════════════════════════════════════════════════════
# SCHEMA EXPLORER TAB
# ════════════════════════════════════════════════════════════════════════════

with tab_schema:
    st.header("🗺️ Kingdom Database Schema")
    st.markdown("Browse the tables you can query. Click a table to see its structure and sample rows.")

    tables = ["kingdoms", "heroes", "quests", "items", "hero_items"]
    chosen_table = st.selectbox("Choose a table:", tables)

    conn = sqlite3.connect(DB_PATH)
    # Schema
    schema_df = pd.read_sql_query(
        f"PRAGMA table_info({chosen_table})", conn
    )
    st.subheader(f"`{chosen_table}` — columns")
    st.dataframe(
        schema_df[["name", "type", "notnull", "dflt_value", "pk"]].rename(columns={
            "name": "Column", "type": "Type", "notnull": "NOT NULL",
            "dflt_value": "Default", "pk": "Primary Key",
        }),
        width="stretch", hide_index=True,
    )

    # Sample rows
    sample = pd.read_sql_query(f"SELECT * FROM {chosen_table} LIMIT 10", conn)
    st.subheader(f"Sample rows (up to 10)")
    st.dataframe(sample, width="stretch", hide_index=True)

    # ER diagram as text
    st.divider()
    st.subheader("Relationships")
    st.code("""
kingdoms
  └── heroes.kingdom_id → kingdoms.id

heroes
  └── quests.hero_id → heroes.id
  └── hero_items.hero_id → heroes.id

items
  └── hero_items.item_id → items.id
    """, language="text")
    conn.close()

# ════════════════════════════════════════════════════════════════════════════
# FREE QUERY SANDBOX TAB
# ════════════════════════════════════════════════════════════════════════════

with tab_sandbox:
    st.header("🔮 Free Query Sandbox")
    st.markdown(
        "Experiment freely! Write any SELECT query against the Kingdom database. "
        "Only SELECT is allowed."
    )

    example_queries = {
        "All heroes": "SELECT * FROM heroes",
        "Heroes by kingdom": (
            "SELECT h.name, h.class, h.level, k.name AS kingdom "
            "FROM heroes h JOIN kingdoms k ON h.kingdom_id = k.id "
            "ORDER BY k.name, h.level DESC"
        ),
        "Quest summary by hero": (
            "SELECT h.name, COUNT(q.id) AS total_quests, "
            "SUM(q.completed) AS done, SUM(q.reward_gold) AS potential_gold "
            "FROM heroes h LEFT JOIN quests q ON q.hero_id = h.id "
            "GROUP BY h.id ORDER BY total_quests DESC"
        ),
        "Hero inventories": (
            "SELECT h.name AS hero, GROUP_CONCAT(i.name, ', ') AS items "
            "FROM heroes h "
            "JOIN hero_items hi ON hi.hero_id = h.id "
            "JOIN items i ON i.id = hi.item_id "
            "GROUP BY h.id"
        ),
        "Most valuable items": "SELECT * FROM items ORDER BY value DESC",
    }

    selected_ex = st.selectbox("Load an example:", ["— write your own —"] + list(example_queries.keys()))
    if selected_ex != "— write your own —":
        sandbox_default = example_queries[selected_ex]
    else:
        sandbox_default = st.session_state.get("sandbox_sql", "SELECT * FROM heroes LIMIT 5")

    sandbox_sql = st.text_area("Your query:", value=sandbox_default, height=150, key="sandbox_area")
    st.session_state["sandbox_sql"] = sandbox_sql

    if st.button("Run Sandbox Query", type="primary"):
        df_sb, err_sb = run_sql(sandbox_sql)
        if err_sb:
            st.error(f"Error: {err_sb}")
        else:
            st.success(f"{len(df_sb)} rows returned.")
            st.dataframe(df_sb, width="stretch")
