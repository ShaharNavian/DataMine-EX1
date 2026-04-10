"""
Task 3.2 / 3.3 / 3.4 — Pokémon Battle Arena (Streamlit app)
Run: streamlit run app.py
Requires pokemon.db to exist (run load_data.py first).
"""

import os
import random
import sqlite3
import uuid
import pandas as pd
import plotly.express as px
import streamlit as st

from battle_engine import (
    DB_PATH, get_conn, load_pokemon_by_name,
    run_turn,
    cheat_upupdowndown, cheat_godmode, cheat_steal,
    cheat_legendary, cheat_nerf,
    BattlePokemon,
)

# ── page config ──────────────────────────────────────────────────────────────

st.set_page_config(page_title="Pokémon Battle Arena", page_icon="⚔️", layout="wide")
st.title("⚔️ Pokémon Battle Arena")

if not os.path.exists(DB_PATH):
    st.error("Database not found. Run `python load_data.py --csv Pokemon.csv` first.")
    st.stop()

conn = get_conn()

# ── sidebar ───────────────────────────────────────────────────────────────────

st.sidebar.title("Navigation")
section = st.sidebar.radio(
    "Section",
    ["Battle!", "Cheat Codes & Audit", "Pokémon Analysis"],
)

# ── helper: list all pokemon names ───────────────────────────────────────────

@st.cache_data
def all_names():
    rows = sqlite3.connect(DB_PATH).execute(
        "SELECT name FROM pokemon ORDER BY name"
    ).fetchall()
    return [r[0] for r in rows]


names_list = all_names()

# ════════════════════════════════════════════════════════════════════════════
# BATTLE SECTION
# ════════════════════════════════════════════════════════════════════════════

if section == "Battle!":
    st.header("⚔️ Team Selection")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Player 1 Team (1–3 Pokémon)")
        p1_picks = st.multiselect(
            "Pick your Pokémon (Player 1)",
            options=names_list,
            max_selections=3,
            default=names_list[:1] if names_list else [],
            key="p1_team",
        )

    with col2:
        st.subheader("Player 2 / AI Team (1–3 Pokémon)")
        ai_mode = st.checkbox("AI picks randomly", value=True)
        if ai_mode:
            p2_picks = random.sample(names_list, min(3, len(names_list)))
            st.info(f"AI chose: {', '.join(p2_picks)}")
        else:
            p2_picks = st.multiselect(
                "Pick your Pokémon (Player 2)",
                options=names_list,
                max_selections=3,
                default=names_list[3:4] if len(names_list) > 3 else [],
                key="p2_team",
            )

    if not p1_picks or not p2_picks:
        st.warning("Each side needs at least one Pokémon.")
        st.stop()

    start_btn = st.button("Start Battle!", type="primary")

    if start_btn or st.session_state.get("battle_active"):
        # Init battle state
        if start_btn or "team1" not in st.session_state:
            st.session_state.battle_id = str(uuid.uuid4())[:8]
            st.session_state.team1 = [
                load_pokemon_by_name(conn, n, "Player 1") for n in p1_picks if load_pokemon_by_name(conn, n)
            ]
            st.session_state.team2 = [
                load_pokemon_by_name(conn, n, "Player 2 / AI") for n in p2_picks if load_pokemon_by_name(conn, n)
            ]
            st.session_state.battle_log = []
            st.session_state.turn_num = 0
            st.session_state.battle_active = True
            st.session_state.battle_over = False

        team1: list[BattlePokemon] = st.session_state.team1
        team2: list[BattlePokemon] = st.session_state.team2
        battle_id: str = st.session_state.battle_id
        log: list[str] = st.session_state.battle_log

        # Active Pokémon = first non-fainted
        def active(team):
            return next((p for p in team if not p.is_fainted), None)

        a1 = active(team1)
        a2 = active(team2)

        # ── HP display ────────────────────────────────────────────────────
        st.divider()
        hp1, hp2 = st.columns(2)
        with hp1:
            st.subheader("Player 1 Team")
            for p in team1:
                pct = max(0, p.current_hp / p.max_hp)
                color = "normal" if pct > 0.5 else ("off" if pct > 0.2 else "off")
                st.progress(pct, text=f"{p.name}: {p.current_hp}/{p.max_hp} HP")
        with hp2:
            st.subheader("Player 2 / AI Team")
            for p in team2:
                pct = max(0, p.current_hp / p.max_hp)
                st.progress(pct, text=f"{p.name}: {p.current_hp}/{p.max_hp} HP")

        if not st.session_state.battle_over:
            # ── next turn button ──────────────────────────────────────────
            if st.button("Next Turn"):
                a1 = active(team1)
                a2 = active(team2)
                if a1 and a2:
                    st.session_state.turn_num += 1
                    t = st.session_state.turn_num
                    # Speed determines turn order
                    if a1.speed >= a2.speed:
                        first, second = a1, a2
                    else:
                        first, second = a2, a1

                    log.append(run_turn(first, second, conn, battle_id, t))
                    if not second.is_fainted:
                        log.append(run_turn(second, first, conn, battle_id, t))

                    # AI: 20% chance to use random move (placeholder — AI is random)
                    if active(team1) is None or active(team2) is None:
                        winner = "Player 1" if active(team1) else "Player 2 / AI"
                        log.append(f"## {winner} wins the battle!")
                        conn.execute(
                            "INSERT INTO battle_log (battle_id, event_type, details) VALUES (?,?,?)",
                            (battle_id, "win", winner),
                        )
                        conn.commit()
                        st.session_state.battle_over = True

        # ── battle log display ────────────────────────────────────────────
        st.divider()
        st.subheader("Battle Log")
        for line in reversed(log[-20:]):
            st.markdown(line)

        if st.session_state.battle_over:
            st.balloons()
            st.success("Battle over! See log above for results.")

# ════════════════════════════════════════════════════════════════════════════
# CHEAT CODES & AUDIT
# ════════════════════════════════════════════════════════════════════════════

elif section == "Cheat Codes & Audit":
    st.header("🎮 Cheat Codes")
    st.markdown("""
| Code | Effect | SQL Operation |
|------|--------|---------------|
| `UPUPDOWNDOWN` | Double your Pokémon's HP | `UPDATE` |
| `GODMODE` | Set Defense & Sp.Def to 999 | `UPDATE` |
| `STEAL` | Copy opponent's strongest Pokémon | `INSERT` |
| `LEGENDARY` | Insert a custom 999-stat Pokémon | `INSERT` |
| `NERF` | Halve all opponent stats | `UPDATE` |
    """)

    battle_id = st.session_state.get("battle_id", "test_cheat")

    if not (st.session_state.get("team1") and st.session_state.get("team2")):
        st.info("Start a battle first to have teams. Below you can still test cheats by name.")

    st.subheader("Activate Cheat")
    cheat_choice = st.selectbox(
        "Choose cheat",
        ["UPUPDOWNDOWN", "GODMODE", "STEAL", "LEGENDARY", "NERF"],
    )
    target_name = st.selectbox("Target Pokémon (for UPUPDOWNDOWN / GODMODE)", names_list)

    if st.button("Activate Cheat!", type="primary"):
        team1 = st.session_state.get("team1", [])
        team2 = st.session_state.get("team2", [])

        if cheat_choice == "UPUPDOWNDOWN":
            msg = cheat_upupdowndown(conn, target_name, battle_id)
            # refresh HP in memory if in team
            for p in team1 + team2:
                if p.name.lower() == target_name.lower():
                    row = conn.execute("SELECT hp FROM pokemon WHERE LOWER(name)=LOWER(?)", (target_name,)).fetchone()
                    if row:
                        p.max_hp = row[0]
                        p.current_hp = row[0]
        elif cheat_choice == "GODMODE":
            names_to_buff = [p.name for p in team1] if team1 else [target_name]
            msg = cheat_godmode(conn, names_to_buff, battle_id)
            for p in team1:
                p.defense = 999
                p.sp_def = 999
        elif cheat_choice == "STEAL":
            if team2:
                msg = cheat_steal(conn, team2, team1, battle_id)
            else:
                msg = "No opponent team in session. Start a battle first."
        elif cheat_choice == "LEGENDARY":
            msg = cheat_legendary(conn, team1, battle_id)
        elif cheat_choice == "NERF":
            if team2:
                msg = cheat_nerf(conn, team2, battle_id)
            else:
                msg = "No opponent team in session. Start a battle first."
        else:
            msg = "Unknown cheat."

        st.success(msg)
        # clear cache so name list refreshes
        st.cache_data.clear()

    # ── Cheat Audit ───────────────────────────────────────────────────────
    st.divider()
    st.subheader("Cheat Audit")
    st.markdown(
        "Detects Pokémon whose stats exceed the natural dataset maximum — "
        "a sign that cheats were used."
    )
    audit_df = pd.read_sql_query(
        """SELECT name, hp, attack, defense, sp_atk, sp_def, speed,
                  hp_cheated, atk_cheated, def_cheated, spatk_cheated, spdef_cheated, spd_cheated
           FROM cheat_audit
           WHERE hp_cheated OR atk_cheated OR def_cheated OR spatk_cheated OR spdef_cheated OR spd_cheated""",
        sqlite3.connect(DB_PATH),
    )
    if audit_df.empty:
        st.info("No cheated Pokémon detected yet.")
    else:
        st.dataframe(audit_df, width="stretch")

    # Battle log cheats
    st.divider()
    st.subheader("Battle Log — Cheat Events")
    log_df = pd.read_sql_query(
        "SELECT battle_id, ts, cheat_used, attacker, details FROM battle_log WHERE event_type='cheat' ORDER BY ts DESC LIMIT 50",
        sqlite3.connect(DB_PATH),
    )
    if log_df.empty:
        st.info("No cheat events recorded yet.")
    else:
        st.dataframe(log_df, width="stretch")

# ════════════════════════════════════════════════════════════════════════════
# POKÉMON ANALYSIS
# ════════════════════════════════════════════════════════════════════════════

elif section == "Pokémon Analysis":
    st.header("📊 Pokémon Analysis (Task 3.4)")

    tab1, tab2 = st.tabs(["Most Overpowered Type Combo", "Power Creep Across Generations"])

    with tab1:
        st.subheader("Which Type Combination Is Most Overpowered?")
        df = pd.read_sql_query(
            """
            SELECT COALESCE(type1,'?') || ' / ' || COALESCE(type2,'-') AS type_combo,
                   COUNT(*) AS count,
                   ROUND(AVG(hp+attack+defense+sp_atk+sp_def+speed),1) AS avg_total
            FROM pokemon
            WHERE name NOT LIKE '%_Stolen' AND name != 'ULTRA_CHEAT_MON'
            GROUP BY type_combo
            HAVING count >= 3
            ORDER BY avg_total DESC
            LIMIT 20
            """,
            sqlite3.connect(DB_PATH),
        )
        if df.empty:
            st.warning("Load the Pokémon dataset first.")
        else:
            fig = px.bar(
                df.sort_values("avg_total"),
                x="avg_total", y="type_combo", orientation="h",
                color="avg_total", color_continuous_scale="RdYlGn",
                labels={"avg_total": "Avg Total Stats", "type_combo": "Type Combo"},
                title="Top 20 Type Combos by Average Total Stats",
                text="avg_total",
            )
            fig.update_layout(height=600)
            st.plotly_chart(fig, width="stretch")
            st.dataframe(df, width="stretch", hide_index=True)
            st.markdown("**Finding:** *** I MUST FILL THIS IN MYSELF ***")
            st.markdown("**Interpretation:** *** I MUST FILL THIS IN MYSELF ***")

    with tab2:
        st.subheader("Power Creep Across Generations")
        df2 = pd.read_sql_query(
            """
            SELECT generation,
                   COUNT(*) AS num_pokemon,
                   ROUND(AVG(hp+attack+defense+sp_atk+sp_def+speed),1) AS avg_total,
                   ROUND(AVG(attack),1) AS avg_attack,
                   ROUND(AVG(speed),1) AS avg_speed
            FROM pokemon
            WHERE name NOT LIKE '%_Stolen' AND name != 'ULTRA_CHEAT_MON'
            GROUP BY generation
            ORDER BY generation
            """,
            sqlite3.connect(DB_PATH),
        )
        if df2.empty:
            st.warning("Load the Pokémon dataset first.")
        else:
            fig2 = px.line(
                df2, x="generation", y="avg_total", markers=True,
                labels={"generation": "Generation", "avg_total": "Avg Total Stats"},
                title="Average Total Stats per Generation (Power Creep?)",
            )
            st.plotly_chart(fig2, width="stretch")
            st.dataframe(df2, width="stretch", hide_index=True)
            st.markdown("**Finding:** *** I MUST FILL THIS IN MYSELF ***")
            st.markdown("**Interpretation:** *** I MUST FILL THIS IN MYSELF ***")

    # ── Battle formula doc ────────────────────────────────────────────────
    st.divider()
    st.subheader("Battle Formula (documented)")
    st.code("""
# Damage formula (from battle_engine.py):
base_damage = max(1, attacker.attack - defender.defense // 2)
type_mult   = effectiveness(attacker.type1 → defender.type1)
              × effectiveness(attacker.type1 → defender.type2)   # if has type2
random_mod  = random.uniform(0.85, 1.0)
damage      = max(1, int(base_damage × type_mult × random_mod))

# Turn order: higher Speed goes first.
# Win condition: all Pokémon on one side have current_hp <= 0.
    """, language="python")
