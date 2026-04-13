"""
Task 4 — SQL Quest: An Interactive SQL Learning Game
Story: You are a young Scribe in a medieval kingdom. The Grand Archivist
teaches you SQL spells to query the Kingdom's records and complete quests.

Run: streamlit run app.py
Requires sql_game.db (run setup_db.py first).
"""

import os
import sqlite3
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from setup_db import setup, DB_PATH
from levels import LEVELS, LEVELS_BY_ID, df_equal_unordered
from query_animator import (build_steps, render_query_html, render_table_html,
                             render_cinematic_html, KW_COLORS, AnimStep)

_DB_TABLES = ["kingdoms", "heroes", "quests", "items", "hero_items"]


def _load_all_tables() -> dict:
    """Load every kingdom table into a dict for the animation engine."""
    conn = sqlite3.connect(DB_PATH)
    out  = {}
    for t in _DB_TABLES:
        try:
            out[t] = pd.read_sql_query(f"SELECT * FROM {t}", conn)
        except Exception:
            pass
    conn.close()
    return out

# ── auto-setup db if missing ──────────────────────────────────────────────────
if not os.path.exists(DB_PATH):
    setup()

# ── helpers ───────────────────────────────────────────────────────────────────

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


def xp_for(progress: dict) -> int:
    return sum(
        LEVELS_BY_ID[lid]["xp"]
        for lid, p in progress.items()
        if p["completed"] and lid in LEVELS_BY_ID
    )


def unlocked_ids(progress: dict) -> set[int]:
    """Level 1 is always unlocked. Level N unlocks only after Level N-1 is completed."""
    ids = set()
    for lv in LEVELS:
        lid = lv["id"]
        if lid == 1:
            ids.add(lid)
        elif progress.get(lid - 1, {}).get("completed", False):
            ids.add(lid)
    return ids


def give_feedback(learner_df: pd.DataFrame, correct_df: pd.DataFrame, level: dict) -> tuple[bool, str]:
    """Return (is_correct, feedback_message)."""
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
        extra   = learner_cols - correct_cols
        msg     = "Almost! Your columns don't quite match."
        if missing: msg += f" Missing: {sorted(missing)}."
        if extra:   msg += f" Unexpected: {sorted(extra)}."
        return False, msg

    if len(learner_df) != len(correct_df):
        if len(learner_df) > len(correct_df):
            return False, (
                f"You got {len(learner_df)} rows but the answer has {len(correct_df)}. "
                "You may be missing a `WHERE`, `LIMIT`, or `HAVING` clause."
            )
        return False, (
            f"You got {len(learner_df)} rows but the answer has {len(correct_df)}. "
            "You may be filtering too strictly — check your `WHERE` or `HAVING`."
        )

    if level["checker"](learner_df, correct_df):
        return True, "Correct! Spell mastered!"

    return False, (
        "Your query returns the right number of rows and columns, but the values differ. "
        "Double-check your filter conditions, column expressions, or ordering."
    )


# ── Animation player ──────────────────────────────────────────────────────────

# Heights (px) for the cinematic iframe, keyed by SQL keyword
_CINEMA_HEIGHTS = {
    "FROM": 365, "JOIN": 395, "ON": 315,
    "WHERE": 375, "GROUP BY": 360,
    "COUNT": 325, "SUM": 325, "AVG": 325, "MAX": 325, "MIN": 325,
    "HAVING": 305, "SELECT": 335, "DISTINCT": 325,
    "ORDER BY": 345, "LIMIT": 325,
}


def render_animation_player(anim_key: str) -> None:
    """
    Step-by-step SQL animation player.
    Shows: step header → navigation bar → SQL query box (highlighted keyword)
           → cinematic iframe animation → raw data table
    """
    steps_key  = f"anim_steps_{anim_key}"
    idx_key    = f"anim_idx_{anim_key}"
    sql_key    = f"anim_sql_{anim_key}"
    tables_key = f"anim_tables_{anim_key}"

    steps:      list[AnimStep] = st.session_state.get(steps_key, [])
    sql:        str            = st.session_state.get(sql_key, "")
    all_tables: dict           = st.session_state.get(tables_key, {})

    if not steps:
        return

    idx  = max(0, min(st.session_state.get(idx_key, 0), len(steps) - 1))
    n    = len(steps)
    step = steps[idx]
    kw_color = KW_COLORS.get(step.keyword, "#ffffff")

    # ── Step header card ─────────────────────────────────────────────────────
    st.markdown(
        f'<div style="background:linear-gradient(135deg,#1a1a2e 60%,#16213e);'
        f'border:1px solid {kw_color};border-radius:12px;'
        f'padding:.9rem 1.3rem;margin:.5rem 0 .3rem 0;">'
        f'<span style="font-size:.68rem;color:#666;text-transform:uppercase;'
        f'letter-spacing:.12em;">Step {idx+1} of {n}</span>'
        f'<h4 style="color:{kw_color};margin:.25rem 0 .35rem 0;font-size:1.05rem;">'
        f'{step.title}</h4>'
        f'<p style="color:#bbb;margin:0;font-size:.88rem;">{step.description}</p>'
        f'</div>',
        unsafe_allow_html=True,
    )
    st.progress((idx + 1) / n)

    # ── Navigation bar ────────────────────────────────────────────────────────
    c1, c2, c3, c4, c5 = st.columns([1, 1, 4, 1, 1])
    with c1:
        if st.button("⏮", key=f"as_{anim_key}", disabled=idx == 0):
            st.session_state[idx_key] = 0; st.rerun()
    with c2:
        if st.button("◀", key=f"ap_{anim_key}", disabled=idx == 0):
            st.session_state[idx_key] = idx - 1; st.rerun()
    with c3:
        dots = "  ".join(
            f'<span style="color:{KW_COLORS.get(s.keyword,"#555") if i==idx else "#444"};'
            f'font-size:.82rem">{"●" if i==idx else "○"}</span>'
            for i, s in enumerate(steps)
        )
        st.markdown(f'<div style="text-align:center;padding:4px 0">{dots}</div>',
                    unsafe_allow_html=True)
    with c4:
        if st.button("▶", key=f"an_{anim_key}", disabled=idx == n - 1):
            st.session_state[idx_key] = idx + 1; st.rerun()
    with c5:
        if st.button("⏭", key=f"ae_{anim_key}", disabled=idx == n - 1):
            st.session_state[idx_key] = n - 1; st.rerun()

    if st.button("🔄 Replay animation", key=f"ar_{anim_key}", use_container_width=True):
        st.session_state[idx_key] = 0; st.rerun()

    # ── SQL query box (active keyword glows) ──────────────────────────────────
    if sql:
        st.markdown(render_query_html(sql, step.keyword), unsafe_allow_html=True)

    # ── Cinematic iframe ──────────────────────────────────────────────────────
    cinema_html   = render_cinematic_html(step, sql, all_tables)
    cinema_height = _CINEMA_HEIGHTS.get(step.keyword, 320)
    components.html(cinema_html, height=cinema_height, scrolling=False)

    # ── Raw data table (always visible below the animation) ───────────────────
    with st.expander("📋 Show raw data for this step", expanded=False):
        st.markdown(render_table_html(step), unsafe_allow_html=True)


# ── Page setup ─────────────────────────────────────────────────────────────────

st.set_page_config(page_title="SQL Quest", page_icon="⚔️", layout="wide")

st.markdown("""
<style>
/* ── Global theme ── */
.stApp {
    background: linear-gradient(160deg, #0f0f23 0%, #1a1a2e 50%, #16213e 100%);
    color: #c9d1d9;
    min-height: 100vh;
}

/* ── Cards ── */
.quest-card {
    background: linear-gradient(135deg, #161b22 0%, #1f2937 100%);
    border: 1px solid #e94560;
    border-radius: 12px;
    padding: 1.2rem 1.5rem;
    margin-bottom: 1rem;
    box-shadow: 0 0 16px rgba(233,69,96,0.15);
}
.concept-badge {
    display: inline-block;
    background: rgba(233,69,96,0.15);
    border: 1px solid #e94560;
    border-radius: 20px;
    padding: 2px 12px;
    font-size: 0.78rem;
    color: #e94560;
    margin-left: 8px;
    vertical-align: middle;
}
.xp-badge {
    display: inline-block;
    background: rgba(255,215,0,0.15);
    border: 1px solid #ffd700;
    border-radius: 20px;
    padding: 2px 12px;
    font-size: 0.85rem;
    color: #ffd700;
    font-weight: bold;
}
.xp-text { color: #ffd700; font-weight: bold; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: #0d1117;
    border-right: 1px solid #21262d;
}

/* ── Buttons ── */
.stButton > button {
    border-radius: 8px;
    font-weight: 600;
    letter-spacing: 0.03em;
    transition: all 0.15s ease;
}
.stButton > button:hover { transform: translateY(-1px); }

/* ── Code / text areas ── */
.stTextArea textarea {
    background: #0d1117 !important;
    color: #c9d1d9 !important;
    border: 1px solid #30363d !important;
    border-radius: 8px !important;
    font-family: 'Fira Code', 'Cascadia Code', monospace !important;
    font-size: 0.92rem !important;
}
.stTextArea textarea:focus {
    border-color: #e94560 !important;
    box-shadow: 0 0 0 2px rgba(233,69,96,0.25) !important;
}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    background: #161b22;
    border-radius: 8px 8px 0 0;
    padding: 4px 4px 0 4px;
    gap: 4px;
}
.stTabs [data-baseweb="tab"] {
    background: transparent;
    border-radius: 6px 6px 0 0;
    color: #8b949e;
    font-weight: 500;
    padding: 6px 16px;
}
.stTabs [aria-selected="true"] {
    background: #e94560 !important;
    color: #fff !important;
}

/* ── Dataframes ── */
[data-testid="stDataFrame"] {
    border: 1px solid #21262d;
    border-radius: 8px;
    overflow: hidden;
}

/* ── Expander ── */
details {
    border: 1px solid #21262d !important;
    border-radius: 8px !important;
    background: #161b22 !important;
}

/* ── Divider ── */
hr { border-color: #21262d; }

/* ── Progress ── */
.stProgress > div > div { border-radius: 4px; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div style="display:flex;align-items:center;gap:12px;margin-bottom:4px;">
    <span style="font-size:2rem;">⚔️</span>
    <div>
        <h1 style="margin:0;font-size:1.8rem;background:linear-gradient(90deg,#e94560,#ce93d8);
                   -webkit-background-clip:text;-webkit-text-fill-color:transparent;">
            SQL Quest
        </h1>
        <p style="margin:0;color:#666;font-size:0.88rem;">
            Learn SQL by Saving the Kingdom · Complete quests · Master SQL spells
        </p>
    </div>
</div>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        '<h2 style="color:#e94560;margin-bottom:0;">📜 Scribe\'s Hall</h2>',
        unsafe_allow_html=True,
    )
    player_name = st.text_input("Your name, Scribe:", value="Apprentice")
    if not player_name.strip():
        player_name = "Apprentice"

    progress = load_progress(player_name)
    total_xp = xp_for(progress)
    unlocked = unlocked_ids(progress)

    completed_count = sum(1 for p in progress.values() if p.get("completed"))
    pct_done = completed_count / len(LEVELS) if LEVELS else 0

    st.markdown(
        f'<div style="background:#161b22;border:1px solid #21262d;border-radius:10px;'
        f'padding:0.8rem 1rem;margin:0.5rem 0;">'
        f'<div style="color:#8b949e;font-size:0.78rem;">SCRIBE</div>'
        f'<div style="color:#c9d1d9;font-weight:bold;font-size:1rem;">{player_name}</div>'
        f'<div style="margin-top:6px;">'
        f'<span class="xp-badge">⭐ {total_xp} XP</span>&nbsp;'
        f'<span style="color:#666;font-size:0.8rem;">{completed_count}/{len(LEVELS)} quests</span>'
        f'</div></div>',
        unsafe_allow_html=True,
    )
    st.progress(pct_done)

    st.divider()
    st.markdown('<h4 style="color:#ce93d8;margin-bottom:0.5rem;">Quest Log</h4>', unsafe_allow_html=True)

    # Initialize selected level if not set
    if "selected_level_id" not in st.session_state:
        st.session_state["selected_level_id"] = 1

    for lv in LEVELS:
        lv_prog = progress.get(lv["id"], {})
        done    = lv_prog.get("completed", False)
        is_here = st.session_state["selected_level_id"] == lv["id"]

        if done:
            icon, color = "✅", "#81C784"
        elif lv["id"] in unlocked:
            icon, color = "🔓", "#FFB74D"
        else:
            icon, color = "🔒", "#555"

        if lv["id"] in unlocked:
            # Clickable button — highlights the currently selected level
            btn_style = (
                f"background:rgba({('233,69,96' if is_here else '255,255,255')},0.08);"
                f"border:1px solid {'#e94560' if is_here else 'transparent'};"
                f"color:{color};border-radius:6px;padding:4px 8px;"
                f"width:100%;text-align:left;cursor:pointer;font-size:0.86rem;"
            )
            if st.button(
                f"{icon}  L{lv['id']}: {lv['title']}",
                key=f"sb_lv_{lv['id']}",
                use_container_width=True,
            ):
                st.session_state["selected_level_id"] = lv["id"]
                st.rerun()
        else:
            st.markdown(
                f'<div style="color:{color};font-size:0.86rem;margin:2px 0;'
                f'padding:4px 8px;opacity:0.55;">'
                f'{icon} <b>L{lv["id"]}:</b> {lv["title"]}</div>',
                unsafe_allow_html=True,
            )

    st.divider()
    st.markdown('<h4 style="color:#64B5F6;margin-bottom:0.4rem;">Kingdom Tables</h4>', unsafe_allow_html=True)
    st.code("heroes\nkingdoms\nquests\nitems\nhero_items", language="text")
    st.caption("Use the Schema Explorer tab to browse structures.")

# ── Main tabs ─────────────────────────────────────────────────────────────────

tab_quest, tab_schema, tab_sandbox, tab_board = st.tabs(
    ["⚔️ Quests", "🗺️ Schema Explorer", "🔮 Free Sandbox", "🏆 Leaderboard"]
)

# ════════════════════════════════════════════════════════════════════════════
# QUESTS TAB
# ════════════════════════════════════════════════════════════════════════════

with tab_quest:
    # ── Show completion banner if a level was just completed (post-rerun) ──────
    if st.session_state.get("just_completed_id"):
        jc_id  = st.session_state.pop("just_completed_id")
        jc_xp  = st.session_state.pop("just_completed_xp", 0)
        jc_next = jc_id + 1
        st.success(f"🎉 Spell mastered! Level {jc_id} complete. You earned **{jc_xp} XP**!")
        st.balloons()
        if jc_next in unlocked and jc_next in LEVELS_BY_ID:
            st.info(f"🔓 Level {jc_next}: **{LEVELS_BY_ID[jc_next]['title']}** is now unlocked!")
            # Auto-advance to the next level
            st.session_state["selected_level_id"] = jc_next

    available = [lv for lv in LEVELS if lv["id"] in unlocked]

    if not available:
        st.info("Something went wrong — no levels are unlocked. Please refresh.")
        st.stop()

    locked_count = len(LEVELS) - len(available)

    # Determine which level index to show based on selected_level_id
    sel_id = st.session_state.get("selected_level_id", available[0]["id"])
    avail_ids = [lv["id"] for lv in available]
    if sel_id not in avail_ids:
        sel_id = avail_ids[0]
    sel_idx = avail_ids.index(sel_id)

    available_labels = [
        f"Level {lv['id']}: {lv['title']}  [{lv['concept']}]"
        for lv in available
    ]

    # No key= here — we control selection via index= driven by selected_level_id.
    # This ensures sidebar button clicks and dropdown changes both work.
    chosen_label = st.selectbox("Choose a Quest:", available_labels, index=sel_idx)

    # Keep selected_level_id in sync when user picks from the dropdown
    chosen_id_from_label = available[available_labels.index(chosen_label)]["id"]
    if st.session_state.get("selected_level_id") != chosen_id_from_label:
        st.session_state["selected_level_id"] = chosen_id_from_label

    if locked_count:
        st.caption(f"🔒 {locked_count} level(s) still locked — complete the current quest to unlock the next.")

    chosen_id = chosen_id_from_label
    level     = LEVELS_BY_ID[chosen_id]
    lv_prog   = progress.get(chosen_id, {"completed": False, "attempts": 0})

    # ── Story card ────────────────────────────────────────────────────────────
    completed_badge = '&nbsp;<span style="color:#81C784;font-weight:bold;">✅ COMPLETED</span>' \
                      if lv_prog["completed"] else ""
    st.markdown(f"""
<div class="quest-card">
<div style="display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:0.6rem;">
    <span style="font-size:1rem;font-weight:bold;color:#c9d1d9;">
        Level {level['id']} — {level['title']}
    </span>
    <span class="xp-badge">⭐ {level['xp']} XP</span>
    <span class="concept-badge">✨ {level['concept']}</span>
    {completed_badge}
</div>
<div style="color:#aaa;border-top:1px solid #2d3748;padding-top:0.6rem;">
{level['story']}
</div>
</div>
""", unsafe_allow_html=True)

    col_task, col_hint_area = st.columns([3, 1])
    with col_task:
        st.markdown(f"**📌 Your Task:** {level['task']}")
        st.caption(f"📋 Schema hint: {level['schema_hint']}")

    # ── SQL input ─────────────────────────────────────────────────────────────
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

    col_run, col_hint_btn, col_reset = st.columns([2, 2, 1])
    run_clicked = col_run.button("🔮 Cast Spell (Run)", type="primary", use_container_width=True)

    hint_key = f"hint_idx_{chosen_id}"
    if hint_key not in st.session_state:
        st.session_state[hint_key] = -1

    if col_hint_btn.button("💡 Show Hint", use_container_width=True):
        st.session_state[hint_key] = min(
            st.session_state[hint_key] + 1, len(level["hints"]) - 1
        )
    if col_reset.button("↩", use_container_width=True, help="Reset query"):
        st.session_state.sql_inputs[chosen_id] = "SELECT "
        st.session_state[hint_key] = -1
        st.rerun()

    if st.session_state[hint_key] >= 0:
        with st.expander("💡 Hints revealed so far", expanded=True):
            for i in range(st.session_state[hint_key] + 1):
                st.markdown(
                    f'<div style="background:#1a2a0d;border-left:3px solid #81C784;'
                    f'padding:6px 12px;border-radius:4px;margin:4px 0;color:#ccff88;">'
                    f'<b>Hint {i+1}:</b> {level["hints"][i]}</div>',
                    unsafe_allow_html=True,
                )

    # ── Run logic ─────────────────────────────────────────────────────────────
    if run_clicked:
        attempts   = lv_prog.get("attempts", 0) + 1
        df_learner, err = run_sql(sql_input)

        if err:
            st.error(f"❌ Spell failed! {err}")
            if "Only SELECT" in err:
                st.warning("Only SELECT queries are allowed in quest mode.")
            save_progress(player_name, chosen_id, False, attempts)
        else:
            st.subheader("Your result:")
            st.dataframe(df_learner, use_container_width=True)

            df_correct = get_correct_result(level)
            is_correct, feedback = give_feedback(df_learner, df_correct, level)

            if is_correct:
                save_progress(player_name, chosen_id, True, attempts)
                # Store completion info and rerun so the sidebar and level list
                # refresh with the newly unlocked level before showing the banner.
                st.session_state["just_completed_id"]  = chosen_id
                st.session_state["just_completed_xp"]  = level["xp"]
                # Persist animation steps through the rerun
                anim_key_q = f"quest_{chosen_id}"
                with st.spinner("Building SQL animation…"):
                    _steps = build_steps(sql_input, DB_PATH)
                if _steps:
                    st.session_state[f"anim_steps_{anim_key_q}"]  = _steps
                    st.session_state[f"anim_sql_{anim_key_q}"]    = sql_input
                    st.session_state[f"anim_idx_{anim_key_q}"]    = 0
                    st.session_state[f"anim_tables_{anim_key_q}"] = _load_all_tables()
                st.rerun()
            else:
                st.warning(f"⚠️ {feedback}")
                st.caption(f"Attempts: {attempts}. Click '💡 Show Hint' if you're stuck!")
                save_progress(player_name, chosen_id, False, attempts)

                # Build animation for wrong answers too
                anim_key_q = f"quest_{chosen_id}"
                with st.spinner("Building SQL animation…"):
                    _steps = build_steps(sql_input, DB_PATH)
                if _steps:
                    st.session_state[f"anim_steps_{anim_key_q}"]  = _steps
                    st.session_state[f"anim_sql_{anim_key_q}"]    = sql_input
                    st.session_state[f"anim_idx_{anim_key_q}"]    = 0
                    st.session_state[f"anim_tables_{anim_key_q}"] = _load_all_tables()

    # ── Animation player (shown whenever steps exist for this level) ───────
    anim_key_q = f"quest_{chosen_id}"
    if st.session_state.get(f"anim_steps_{anim_key_q}"):
        st.divider()
        st.markdown(
            '<h4 style="color:#CE93D8;margin-bottom:0.2rem;">🎬 SQL Animation</h4>',
            unsafe_allow_html=True,
        )
        st.caption("Step through how your query executes, clause by clause.")
        render_animation_player(anim_key_q)

    # ── Show expected result after 3+ attempts or if completed ────────────
    if lv_prog.get("attempts", 0) >= 3 or lv_prog.get("completed"):
        with st.expander("👁️ Show expected result (spoiler)"):
            df_correct = get_correct_result(level)
            st.dataframe(df_correct, use_container_width=True)

# ════════════════════════════════════════════════════════════════════════════
# SCHEMA EXPLORER TAB
# ════════════════════════════════════════════════════════════════════════════

with tab_schema:
    st.markdown(
        '<h3 style="color:#4DD0E1;">🗺️ Kingdom Database Schema</h3>',
        unsafe_allow_html=True,
    )
    st.markdown("Browse the tables you can query. Select a table to see its structure and sample data.")

    tables = ["kingdoms", "heroes", "quests", "items", "hero_items"]
    chosen_table = st.selectbox("Choose a table:", tables)

    conn = sqlite3.connect(DB_PATH)
    schema_df = pd.read_sql_query(f"PRAGMA table_info({chosen_table})", conn)

    col_s1, col_s2 = st.columns([1, 2])
    with col_s1:
        st.markdown(f'<h4 style="color:#64B5F6;">`{chosen_table}` — columns</h4>', unsafe_allow_html=True)
        st.dataframe(
            schema_df[["name", "type", "notnull", "pk"]].rename(columns={
                "name": "Column", "type": "Type", "notnull": "NOT NULL", "pk": "PK",
            }),
            use_container_width=True, hide_index=True,
        )
    with col_s2:
        st.markdown('<h4 style="color:#64B5F6;">Sample rows (up to 10)</h4>', unsafe_allow_html=True)
        sample = pd.read_sql_query(f"SELECT * FROM {chosen_table} LIMIT 10", conn)
        st.dataframe(sample, use_container_width=True, hide_index=True)

    st.divider()
    st.markdown('<h4 style="color:#F48FB1;">Table Relationships</h4>', unsafe_allow_html=True)
    st.code("""
kingdoms
  └── heroes.kingdom_id  →  kingdoms.id

heroes
  ├── quests.hero_id     →  heroes.id
  └── hero_items.hero_id →  heroes.id

items
  └── hero_items.item_id →  items.id
    """, language="text")
    conn.close()

# ════════════════════════════════════════════════════════════════════════════
# FREE QUERY SANDBOX TAB
# ════════════════════════════════════════════════════════════════════════════

with tab_sandbox:
    st.markdown(
        '<h3 style="color:#FF8A65;">🔮 Free Query Sandbox</h3>',
        unsafe_allow_html=True,
    )
    st.markdown("Experiment freely with any SELECT query against the Kingdom database.")

    example_queries = {
        "All heroes":
            "SELECT * FROM heroes",
        "Heroes by kingdom":
            "SELECT h.name, h.class, h.level, k.name AS kingdom\n"
            "FROM heroes h\nJOIN kingdoms k ON h.kingdom_id = k.id\n"
            "ORDER BY k.name, h.level DESC",
        "Quest summary by hero":
            "SELECT h.name, COUNT(q.id) AS total_quests,\n"
            "       SUM(q.completed) AS done, SUM(q.reward_gold) AS potential_gold\n"
            "FROM heroes h\nLEFT JOIN quests q ON q.hero_id = h.id\n"
            "GROUP BY h.id\nORDER BY total_quests DESC",
        "Hero inventories":
            "SELECT h.name AS hero, GROUP_CONCAT(i.name, ', ') AS items\n"
            "FROM heroes h\n"
            "JOIN hero_items hi ON hi.hero_id = h.id\n"
            "JOIN items i ON i.id = hi.item_id\n"
            "GROUP BY h.id",
        "Most valuable items":
            "SELECT * FROM items ORDER BY value DESC",
        "Heroes with level > 5":
            "SELECT name, class, level FROM heroes WHERE level > 5 ORDER BY level DESC",
        "Top 3 heroes by level (LIMIT)":
            "SELECT name, class, level FROM heroes ORDER BY level DESC LIMIT 3",
        "Distinct hero classes":
            "SELECT DISTINCT class FROM heroes ORDER BY class",
    }

    def _on_sandbox_example():
        chosen = st.session_state["sandbox_example_sel"]
        if chosen in example_queries:
            # Set the text_area key directly — this is what Streamlit reads on next render
            st.session_state["sandbox_area"] = example_queries[chosen]

    if "sandbox_area" not in st.session_state:
        st.session_state["sandbox_area"] = "SELECT * FROM heroes LIMIT 5"

    st.selectbox(
        "Load an example query:",
        ["— write your own —"] + list(example_queries.keys()),
        key="sandbox_example_sel",
        on_change=_on_sandbox_example,
    )

    sandbox_sql = st.text_area(
        "Your query:",
        height=160,
        key="sandbox_area",   # value is fully controlled via session_state["sandbox_area"]
    )

    run_sb = st.button("▶ Run Query", type="primary", key="sandbox_run")

    if run_sb:
        df_sb, err_sb = run_sql(sandbox_sql)
        if err_sb:
            st.error(f"Error: {err_sb}")
        else:
            st.success(f"✅ {len(df_sb)} row(s) returned.")
            st.dataframe(df_sb, use_container_width=True)

            with st.spinner("Building SQL animation…"):
                sb_steps = build_steps(sandbox_sql, DB_PATH)
            if sb_steps:
                st.session_state["anim_steps_sandbox"]  = sb_steps
                st.session_state["anim_sql_sandbox"]    = sandbox_sql
                st.session_state["anim_idx_sandbox"]    = 0
                st.session_state["anim_tables_sandbox"] = _load_all_tables()

    # Animation player for sandbox
    if st.session_state.get("anim_steps_sandbox"):
        st.divider()
        st.markdown(
            '<h4 style="color:#CE93D8;margin-bottom:0.2rem;">🎬 SQL Animation</h4>',
            unsafe_allow_html=True,
        )
        render_animation_player("sandbox")

# ════════════════════════════════════════════════════════════════════════════
# LEADERBOARD TAB
# ════════════════════════════════════════════════════════════════════════════

with tab_board:
    st.markdown(
        '<h3 style="color:#ffd700;">🏆 Leaderboard</h3>',
        unsafe_allow_html=True,
    )
    st.caption("All-time ranking of Scribes by XP earned in the Kingdom.")

    conn = sqlite3.connect(DB_PATH)
    board_rows = conn.execute(
        "SELECT player_name, level_id, completed FROM player_progress"
    ).fetchall()
    conn.close()

    player_xp:     dict[str, int] = {}
    player_levels: dict[str, int] = {}
    for row in board_rows:
        pname, lid, done = row[0], row[1], bool(row[2])
        player_xp.setdefault(pname, 0)
        player_levels.setdefault(pname, 0)
        if done and lid in LEVELS_BY_ID:
            player_xp[pname]     += LEVELS_BY_ID[lid]["xp"]
            player_levels[pname] += 1

    if not player_xp:
        st.info("No Scribes have completed any quests yet. Be the first!")
    else:
        board   = sorted(player_xp.items(), key=lambda x: x[1], reverse=True)
        medals  = ["🥇", "🥈", "🥉"]
        display = []
        for rank, (pname, xp) in enumerate(board, 1):
            medal = medals[rank - 1] if rank <= 3 else f"#{rank}"
            you   = " ← you" if pname == player_name else ""
            display.append({
                "Rank":             medal,
                "Scribe":           pname + you,
                "Quests Completed": player_levels[pname],
                "Total XP ⭐":      xp,
            })

        st.dataframe(pd.DataFrame(display), use_container_width=True, hide_index=True)

        # Visual XP bar chart
        if len(display) > 1:
            import plotly.express as px
            chart_df = pd.DataFrame({
                "Scribe": [r["Scribe"] for r in display],
                "XP":     [r["Total XP ⭐"] for r in display],
            })
            fig = px.bar(
                chart_df, x="XP", y="Scribe", orientation="h",
                color="XP", color_continuous_scale="RdYlGn",
                title="Scribe XP Rankings",
            )
            fig.update_layout(
                paper_bgcolor="#0d1117", plot_bgcolor="#161b22",
                font_color="#c9d1d9", height=max(200, len(display) * 50),
                coloraxis_showscale=False,
            )
            st.plotly_chart(fig, use_container_width=True)
