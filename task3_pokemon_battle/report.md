# Task 3: Pokémon Battle Arena — Report

## 1. What I Built and How It Works

I built a Pokémon battle game using Streamlit. The app has two pages: a battle page and an analysis page.

On the battle page, Player 1 picks up to 3 Pokémon from a dropdown (loaded from the database). Player 2 can either pick manually or let the AI pick randomly. When you click "Start Battle", the app loads all the stats from the DB and the fight begins. Each time you click "Next Turn", the faster Pokémon attacks first, then the other one hits back if it's still alive. HP bars update live. When all Pokémon on one side faint the game ends.

There's also a cheat codes panel during the battle. Each cheat runs a real SQL write on the database (INSERT or UPDATE). After the battle you can see a cheat audit table that compares the final stats to the original ones.

The analysis page runs two SQL queries and shows the results as interactive Plotly charts.

The code is split into 3 files:
- `load_data.py` — sets up the DB, loads the CSV, seeds the type chart
- `battle_engine.py` — all the game logic (no Streamlit here)
- `app.py` — the Streamlit UI

---

## 2. Schema Design (Task 3.1)

I used 4 tables:

| Table | Purpose |
|-------|---------|
| `pokemon` | The working copy of all Pokémon stats. Cheats modify this table. |
| `pokemon_original` | A read-only snapshot of the original CSV data. Never touched by cheats. Used to reset the game. |
| `type_effectiveness` | The 18×18 type chart. Multiplier is stored ×10 as an integer (e.g. 20 = 2×, 5 = 0.5×) to avoid float issues in SQLite. |
| `battle_log` | One row per event (attack, faint, win, cheat). Each battle has a unique `battle_id` so multiple games don't mix. |

The reason I have both `pokemon` and `pokemon_original` is so cheats can freely modify the working table, and at the start of every new game I just restore from the snapshot with one UPDATE query. Simple and clean.

---

## 3. Battle Formula (Task 3.2)

```
base_damage = max(1, attacker.attack - defender.defense // 2)
type_mult   = effectiveness(attacker.type1 → defender.type1)
              × effectiveness(attacker.type1 → defender.type2)  [if defender has 2 types]
random_mod  = random between 0.85 and 1.0
damage      = max(1, int(base_damage × type_mult × random_mod))

Turn order:    higher Speed goes first
Win condition: all Pokémon on one side reach 0 HP
```

I kept the formula simple on purpose. Attack vs Defense is the core of real Pokémon games. The random modifier adds a bit of unpredictability. The `max(1, …)` makes sure you always deal at least 1 damage so battles don't get stuck. Type effectiveness is read from the database, not hardcoded.

---

## 4. Cheat Codes (Task 3.3)

| Code | SQL | Effect |
|------|-----|--------|
| `UPUPDOWNDOWN` | `UPDATE pokemon SET hp = hp * 2` | Doubles your chosen Pokémon's HP |
| `GODMODE` | `UPDATE pokemon SET defense=999, sp_def=999` | Sets defense stats to 999 for your whole team |
| `STEAL` | `INSERT INTO pokemon …` | Copies the opponent's strongest Pokémon to your team (named `<Name>_Stolen`) |
| `LEGENDARY` | `INSERT INTO pokemon …` | Adds a custom Pokémon called `ULTRA_CHEAT_MON` with all stats at 999 |
| `NERF` | `UPDATE pokemon SET hp=hp/2, attack=attack/2, …` | Halves every stat of all opponent Pokémon |

Every cheat logs a row to `battle_log`. After the battle, the cheat audit query joins that log with both `pokemon` and `pokemon_original` to show what changed. Cheat-inserted Pokémon like `ULTRA_CHEAT_MON` show `N/A` for original stats because they don't exist in the snapshot table, which makes them easy to spot.

---

## 5. Pokémon Analysis Findings (Task 3.4)

### Finding 1 — Most Overpowered Type Combination

**Query:**
```sql
SELECT COALESCE(type1,'?') || ' / ' || COALESCE(type2,'-') AS type_combo,
       COUNT(*) AS count,
       ROUND(AVG(hp+attack+defense+sp_atk+sp_def+speed),1) AS avg_total
FROM pokemon_original
GROUP BY type_combo HAVING count >= 3
ORDER BY avg_total DESC LIMIT 20
```

**Finding:** Dragon / Flying is the most overpowered type combo with an average total stat of **693.3**. Second place is Fire / Flying at **555.0**, and third is Electric / Flying at **529.3**. Flying shows up in 4 of the top 6 combos.

**Interpretation:** Dragon / Flying Pokémon are almost all legendaries or pseudo-legendaries that were designed to be the strongest in the game, so their stats are naturally high. The Flying secondary type keeps appearing near the top because many powerful species have it. This isn't really a surprise from a game design perspective — these types are rare for a reason.

---

### Finding 2 — Power Creep Across Generations

**Query:**
```sql
SELECT generation,
       COUNT(*) AS num_pokemon,
       ROUND(AVG(hp+attack+defense+sp_atk+sp_def+speed),1) AS avg_total
FROM pokemon_original
GROUP BY generation ORDER BY generation
```

**Results:**

| Generation | # Pokémon | Avg Total Stats |
|-----------|-----------|-----------------|
| 1 | 151 | 415.6 |
| 2 | 100 | 412.2 |
| 3 | 135 | 418.4 |
| 4 | 107 | 451.2 |
| 5 | 156 | 426.6 |
| 6 | 72  | 432.1 |

**Finding:** There's no clean upward trend. Stats stay flat from Gen 1 to Gen 3, then spike in **Gen 4 (451.2)**, drop back in Gen 5, and go up slightly in Gen 6.

**Interpretation:** Power creep doesn't really exist across these 6 generations, at least not in a simple way. Gen 4's spike is probably because of all the powerful new evolutions added (Electivire, Magmortar, Togekiss, etc.) plus a strong legendary lineup. Gen 2 is actually the weakest on average, likely because it introduced many baby forms and weaker Normal-types. The data shows that each generation was designed around different goals, not just "make everything stronger."

---

## 6. Technologies Used

- **sqlite3** — required by the assignment, built into Python
- **Streamlit** — easy to build interactive UIs fast, good session state support
- **Pandas** — used to read SQL results into dataframes for the charts
- **Plotly Express** — interactive charts with minimal code
- **dataclasses** — used for the `BattlePokemon` object to hold a Pokémon's in-game stats cleanly

---

## 7. Challenges

**Floats in SQLite** — SQLite doesn't have a proper decimal type, so I stored type multipliers as integers ×10 and divide by 10 in Python. That way 2× is exactly 20, not 1.9999…

**Cheats need to update both the DB and the in-game objects** — After a cheat runs, the Streamlit session state objects still have the old values. I fixed this by re-reading the updated row from the DB right after each cheat and syncing the values back to the object.

**Resetting between games** — Cheats can add or change rows, so at the start of each new game I delete any cheat-inserted Pokémon (those not in `pokemon_original`) and restore the original stats with one UPDATE. No need to re-import the CSV.

**Streamlit rerenders on every click** — Since Streamlit rebuilds the page on every button press, all battle state (teams, HP, log, turn number) has to live in `st.session_state` or it gets wiped on the next click.
