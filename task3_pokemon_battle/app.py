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
    reset_db_for_new_game,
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
section = st.sidebar.radio("Section", ["Battle!", "Pokémon Analysis"])

# ── helper: list original pokemon names (excludes cheat-inserted rows) ────────

@st.cache_data
def all_names():
    rows = sqlite3.connect(DB_PATH).execute(
        "SELECT name FROM pokemon_original ORDER BY name"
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
        # ── New game: reset DB and session state ──────────────────────────
        if start_btn:
            reset_db_for_new_game(conn)   # restore original stats in DB
            st.session_state.battle_id = str(uuid.uuid4())[:8]
            st.session_state.team1 = [
                load_pokemon_by_name(conn, n, "Player 1")
                for n in p1_picks if load_pokemon_by_name(conn, n)
            ]
            st.session_state.team2 = [
                load_pokemon_by_name(conn, n, "Player 2 / AI")
                for n in p2_picks if load_pokemon_by_name(conn, n)
            ]
            st.session_state.battle_log = []
            st.session_state.turn_num = 0
            st.session_state.battle_active = True
            st.session_state.battle_over = False
            st.session_state.balloons_shown = False
            st.session_state.cheat_msg = ""

        team1: list[BattlePokemon] = st.session_state.team1
        team2: list[BattlePokemon] = st.session_state.team2
        battle_id: str = st.session_state.battle_id
        log: list[str] = st.session_state.battle_log

        def active(team):
            return next((p for p in team if not p.is_fainted), None)

        # ── HP bars ───────────────────────────────────────────────────────
        st.divider()
        hp1, hp2 = st.columns(2)
        with hp1:
            st.subheader("Player 1 Team")
            for p in team1:
                pct = max(0.0, p.current_hp / p.max_hp)
                st.progress(pct, text=f"{p.name}: {p.current_hp}/{p.max_hp} HP")
        with hp2:
            st.subheader("Player 2 / AI Team")
            for p in team2:
                pct = max(0.0, p.current_hp / p.max_hp)
                st.progress(pct, text=f"{p.name}: {p.current_hp}/{p.max_hp} HP")

        # ── Next Turn ─────────────────────────────────────────────────────
        if not st.session_state.battle_over:
            if st.button("▶ Next Turn", type="primary"):
                a1 = active(team1)
                a2 = active(team2)
                if a1 and a2:
                    st.session_state.turn_num += 1
                    t = st.session_state.turn_num
                    if a1.speed >= a2.speed:
                        first, second = a1, a2
                    else:
                        first, second = a2, a1

                    log.append(run_turn(first, second, conn, battle_id, t))
                    if not second.is_fainted:
                        log.append(run_turn(second, first, conn, battle_id, t))

                    if active(team1) is None or active(team2) is None:
                        winner = "Player 1" if active(team1) else "Player 2 / AI"
                        log.append(f"## 🏆 {winner} wins the battle!")
                        conn.execute(
                            "INSERT INTO battle_log (battle_id, event_type, details) VALUES (?,?,?)",
                            (battle_id, "win", winner),
                        )
                        conn.commit()
                        st.session_state.battle_over = True

                st.rerun()

        # ── Battle log ────────────────────────────────────────────────────
        st.divider()
        st.subheader("Battle Log")
        for line in reversed(log[-20:]):
            st.markdown(line)

        if st.session_state.battle_over:
            if not st.session_state.get("balloons_shown"):
                st.balloons()
                st.session_state.balloons_shown = True
            st.success("Battle over! Check the log above for results.")

        # ── Cheat Codes ───────────────────────────────────────────────────
        st.divider()
        st.subheader("🎮 Cheat Codes")
        st.caption("Each cheat executes a real SQL write (INSERT / UPDATE) on the database.")

        CHEAT_INFO = {
            "UPUPDOWNDOWN": ("UPDATE", "Doubles your chosen Pokémon's HP"),
            "GODMODE":      ("UPDATE", "Sets all your Pokémon's Defense & Sp.Def to 999"),
            "STEAL":        ("INSERT", "Copies the opponent's strongest Pokémon to your team"),
            "LEGENDARY":    ("INSERT", "Inserts a custom 999-stat Pokémon into the DB"),
            "NERF":         ("UPDATE", "Halves every stat of all opponent Pokémon"),
        }

        c1, c2, c3 = st.columns([2, 3, 2])
        with c1:
            cheat_choice = st.selectbox(
                "Cheat code",
                list(CHEAT_INFO.keys()),
                key="cheat_select",
            )
        with c2:
            sql_op, description = CHEAT_INFO[cheat_choice]
            st.markdown(f"**Effect:** {description}")
            st.caption(f"SQL operation: `{sql_op}`")
        with c3:
            # Target picker only relevant for UPUPDOWNDOWN
            p1_names = [p.name for p in team1]
            target_name = st.selectbox(
                "Target (UPUPDOWNDOWN only)",
                p1_names if p1_names else names_list[:10],
                key="cheat_target",
            )

        if st.button("⚡ Activate Cheat", type="primary", key="cheat_btn"):
            msg = ""
            if cheat_choice == "UPUPDOWNDOWN":
                msg = cheat_upupdowndown(conn, target_name, battle_id)
                for p in team1:
                    if p.name.lower() == target_name.lower():
                        row = conn.execute(
                            "SELECT hp FROM pokemon WHERE LOWER(name)=LOWER(?)", (target_name,)
                        ).fetchone()
                        if row:
                            p.max_hp = row[0]
                            p.current_hp = row[0]

            elif cheat_choice == "GODMODE":
                msg = cheat_godmode(conn, [p.name for p in team1], battle_id)
                for p in team1:
                    p.defense = 999
                    p.sp_def = 999

            elif cheat_choice == "STEAL":
                if team2:
                    msg = cheat_steal(conn, team2, team1, battle_id)
                else:
                    msg = "No opponent team available."

            elif cheat_choice == "LEGENDARY":
                msg = cheat_legendary(conn, team1, battle_id)

            elif cheat_choice == "NERF":
                if team2:
                    msg = cheat_nerf(conn, team2, battle_id)
                    for p in team2:
                        row = conn.execute(
                            "SELECT hp,attack,defense,sp_atk,sp_def,speed FROM pokemon WHERE LOWER(name)=LOWER(?)",
                            (p.name,)
                        ).fetchone()
                        if row:
                            p.current_hp = min(p.current_hp, row[0])
                            p.max_hp    = row[0]
                            p.attack    = row[1]
                            p.defense   = row[2]
                            p.sp_atk    = row[3]
                            p.sp_def    = row[4]
                            p.speed     = row[5]
                else:
                    msg = "No opponent team available."

            st.session_state.cheat_msg = msg
            st.rerun()

        if st.session_state.get("cheat_msg"):
            st.success(st.session_state.cheat_msg)

        # ── Cheat Audit (shown only after the battle ends) ────────────────
        if st.session_state.battle_over:
            st.divider()
            st.subheader("🔍 Cheat Audit — This Game")
            st.caption(
                "One row per cheat activation. Repeated use of the same cheat "
                "appears as multiple rows. Stats shown are the final values after "
                "all modifications; original values come from the dataset snapshot."
            )

            audit_df = pd.read_sql_query(
                """
                SELECT
                    bl.ts                       AS "Time",
                    bl.cheat_used               AS "Cheat",
                    bl.attacker                 AS "Pokémon",
                    COALESCE(o.hp,      'N/A')  AS "Orig HP",    p.hp      AS "Final HP",
                    COALESCE(o.attack,  'N/A')  AS "Orig Atk",   p.attack  AS "Final Atk",
                    COALESCE(o.defense, 'N/A')  AS "Orig Def",   p.defense AS "Final Def",
                    COALESCE(o.sp_atk,  'N/A')  AS "Orig SpAtk", p.sp_atk  AS "Final SpAtk",
                    COALESCE(o.sp_def,  'N/A')  AS "Orig SpDef", p.sp_def  AS "Final SpDef",
                    COALESCE(o.speed,   'N/A')  AS "Orig Spd",   p.speed   AS "Final Spd"
                FROM battle_log bl
                JOIN pokemon p
                    ON LOWER(p.name) = LOWER(bl.attacker)
                LEFT JOIN pokemon_original o
                    ON LOWER(o.name) = LOWER(bl.attacker)
                WHERE bl.battle_id = ? AND bl.event_type = 'cheat'
                ORDER BY bl.rowid
                """,
                sqlite3.connect(DB_PATH),
                params=(battle_id,),
            )

            if audit_df.empty:
                st.info("No cheats were used this game.")
            else:
                st.dataframe(audit_df, width="stretch", hide_index=True)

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
            FROM pokemon_original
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
            st.info("See report.md for the written finding and interpretation of this chart.")

    with tab2:
        st.subheader("Power Creep Across Generations")
        df2 = pd.read_sql_query(
            """
            SELECT generation,
                   COUNT(*) AS num_pokemon,
                   ROUND(AVG(hp+attack+defense+sp_atk+sp_def+speed),1) AS avg_total,
                   ROUND(AVG(attack),1) AS avg_attack,
                   ROUND(AVG(speed),1) AS avg_speed
            FROM pokemon_original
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
            st.info("See report.md for the written finding and interpretation of this chart.")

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
