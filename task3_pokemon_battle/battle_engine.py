"""
Battle engine — pure logic, no Streamlit imports.
All stats come from the database; no hardcoded values.
"""

import sqlite3
import random
import uuid
from dataclasses import dataclass, field
from typing import Optional

DB_PATH = __import__("os").path.join(__import__("os").path.dirname(__file__), "pokemon.db")


@dataclass
class BattlePokemon:
    """Runtime copy of a Pokémon's stats during a battle."""
    db_id: int
    name: str
    type1: str
    type2: Optional[str]
    max_hp: int
    current_hp: int
    attack: int
    defense: int
    sp_atk: int
    sp_def: int
    speed: int
    legendary: bool = False
    owner: str = "Player"

    @property
    def is_fainted(self) -> bool:
        return self.current_hp <= 0


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def load_pokemon_by_name(conn: sqlite3.Connection, name: str, owner: str = "Player") -> Optional[BattlePokemon]:
    row = conn.execute(
        "SELECT * FROM pokemon WHERE LOWER(name) = LOWER(?)", (name,)
    ).fetchone()
    if not row:
        return None
    return BattlePokemon(
        db_id=row["id"], name=row["name"], type1=row["type1"], type2=row["type2"],
        max_hp=row["hp"], current_hp=row["hp"],
        attack=row["attack"], defense=row["defense"],
        sp_atk=row["sp_atk"], sp_def=row["sp_def"],
        speed=row["speed"], legendary=bool(row["legendary"]),
        owner=owner,
    )


def get_type_multiplier(conn: sqlite3.Connection, atk_type: str, def_type: Optional[str]) -> float:
    """Return combined type multiplier as a float (0, 0.5, 1, 2 …)."""
    def _lookup(at, dt) -> float:
        if not dt:
            return 1.0
        row = conn.execute(
            "SELECT multiplier_x10 FROM type_effectiveness WHERE attacker_type=? AND defender_type=?",
            (at, dt),
        ).fetchone()
        return (row["multiplier_x10"] / 10.0) if row else 1.0

    m1 = _lookup(atk_type, def_type)
    return m1


def calculate_damage(attacker: BattlePokemon, defender: BattlePokemon, conn: sqlite3.Connection) -> tuple[int, float]:
    """
    Damage formula (documented):
      base_damage = max(1, (attacker.attack - defender.defense // 2))
      type_mult   = effectiveness of attacker.type1 vs defender.type1 (and type2 if present)
      random_mod  = random in [0.85, 1.0]
      damage      = int(base_damage * type_mult * random_mod)

    Returns (damage, type_multiplier).
    """
    base = max(1, attacker.attack - defender.defense // 2)
    mult1 = get_type_multiplier(conn, attacker.type1, defender.type1)
    mult2 = get_type_multiplier(conn, attacker.type1, defender.type2) if defender.type2 else 1.0
    type_mult = mult1 * mult2
    random_mod = random.uniform(0.85, 1.0)
    damage = max(1, int(base * type_mult * random_mod))
    return damage, type_mult


# ── Cheat codes ───────────────────────────────────────────────────────────────

def cheat_upupdowndown(conn: sqlite3.Connection, pokemon_name: str, battle_id: str) -> str:
    """UPUPDOWNDOWN — doubles HP in the DB via UPDATE."""
    conn.execute(
        "UPDATE pokemon SET hp = hp * 2 WHERE LOWER(name) = LOWER(?)", (pokemon_name,)
    )
    conn.execute(
        "INSERT INTO battle_log (battle_id, event_type, attacker, cheat_used, details) VALUES (?,?,?,?,?)",
        (battle_id, "cheat", pokemon_name, "UPUPDOWNDOWN", f"HP doubled for {pokemon_name}"),
    )
    conn.commit()
    return f"CHEAT: {pokemon_name}'s HP was doubled in the database!"


def cheat_godmode(conn: sqlite3.Connection, pokemon_names: list[str], battle_id: str) -> str:
    """GODMODE — sets Defense and Sp.Def to 999 for all listed Pokémon."""
    for name in pokemon_names:
        conn.execute(
            "UPDATE pokemon SET defense = 999, sp_def = 999 WHERE LOWER(name) = LOWER(?)", (name,)
        )
    conn.execute(
        "INSERT INTO battle_log (battle_id, event_type, attacker, cheat_used, details) VALUES (?,?,?,?,?)",
        (battle_id, "cheat", ",".join(pokemon_names), "GODMODE",
         f"Defense/Sp.Def set to 999 for {pokemon_names}"),
    )
    conn.commit()
    return f"CHEAT: GODMODE activated! Defense & Sp.Def set to 999 for {', '.join(pokemon_names)}."


def cheat_steal(conn: sqlite3.Connection, opponent_team: list[BattlePokemon],
                player_team: list[BattlePokemon], battle_id: str) -> str:
    """STEAL — copies the opponent's strongest Pokémon (by total stats) to your team via INSERT."""
    if not opponent_team:
        return "No opponent Pokémon to steal!"
    strongest = max(opponent_team, key=lambda p: p.attack + p.defense + p.sp_atk + p.speed)
    new_name = f"{strongest.name}_Stolen"
    conn.execute(
        """INSERT OR REPLACE INTO pokemon
           (name, type1, type2, hp, attack, defense, sp_atk, sp_def, speed, generation, legendary)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (new_name, strongest.type1, strongest.type2, strongest.max_hp,
         strongest.attack, strongest.defense, strongest.sp_atk, strongest.sp_def,
         strongest.speed, 1, 0),
    )
    conn.execute(
        "INSERT INTO battle_log (battle_id, event_type, attacker, cheat_used, details) VALUES (?,?,?,?,?)",
        (battle_id, "cheat", strongest.name, "STEAL",
         f"Copied {strongest.name} as {new_name} via INSERT"),
    )
    conn.commit()
    # Add to player team in memory
    stolen = load_pokemon_by_name(conn, new_name, owner="Player")
    if stolen:
        player_team.append(stolen)
    return f"CHEAT: Stole {strongest.name} and inserted it as '{new_name}'!"


def cheat_legendary(conn: sqlite3.Connection, player_team: list[BattlePokemon], battle_id: str) -> str:
    """LEGENDARY — inserts a custom overpowered Pokémon into the DB."""
    ultra_name = "ULTRA_CHEAT_MON"
    conn.execute(
        """INSERT OR REPLACE INTO pokemon
           (name, type1, type2, hp, attack, defense, sp_atk, sp_def, speed, generation, legendary)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (ultra_name, "Psychic", "Dragon", 999, 999, 999, 999, 999, 999, 0, 1),
    )
    conn.execute(
        "INSERT INTO battle_log (battle_id, event_type, attacker, cheat_used, details) VALUES (?,?,?,?,?)",
        (battle_id, "cheat", ultra_name, "LEGENDARY",
         "Inserted custom 999-stat Pokémon via INSERT"),
    )
    conn.commit()
    ultra = load_pokemon_by_name(conn, ultra_name, owner="Player")
    if ultra:
        player_team.append(ultra)
    return f"CHEAT: {ultra_name} (all stats 999) inserted into the database and added to your team!"


def cheat_nerf(conn: sqlite3.Connection, opponent_team: list[BattlePokemon], battle_id: str) -> str:
    """NERF — reduces all opponent stats by 50% via UPDATE."""
    names = [p.name for p in opponent_team]
    for name in names:
        conn.execute(
            """UPDATE pokemon
               SET hp=MAX(1,hp/2), attack=MAX(1,attack/2), defense=MAX(1,defense/2),
                   sp_atk=MAX(1,sp_atk/2), sp_def=MAX(1,sp_def/2), speed=MAX(1,speed/2)
               WHERE LOWER(name)=LOWER(?)""",
            (name,),
        )
    conn.execute(
        "INSERT INTO battle_log (battle_id, event_type, cheat_used, details) VALUES (?,?,?,?)",
        (battle_id, "cheat", "NERF", f"All opponent stats halved: {names}"),
    )
    conn.commit()
    return f"CHEAT: NERF applied! All opponent stats halved in the database."


# ── Battle simulation ─────────────────────────────────────────────────────────

def run_turn(
    attacker: BattlePokemon, defender: BattlePokemon,
    conn: sqlite3.Connection, battle_id: str, turn_num: int,
) -> str:
    damage, mult = calculate_damage(attacker, defender, conn)
    defender.current_hp = max(0, defender.current_hp - damage)

    eff = ""
    if mult >= 2.0:
        eff = " It's **super effective**!"
    elif mult == 0.0:
        eff = " It has **no effect**."
    elif mult < 1.0:
        eff = " It's **not very effective**."

    log_line = (
        f"Turn {turn_num}: **{attacker.name}** ({attacker.owner}) attacks "
        f"**{defender.name}** ({defender.owner}) for **{damage} damage**.{eff} "
        f"[{defender.name} HP: {max(0,defender.current_hp)}/{defender.max_hp}]"
    )
    conn.execute(
        "INSERT INTO battle_log (battle_id, turn, event_type, attacker, defender, damage, details) VALUES (?,?,?,?,?,?,?)",
        (battle_id, turn_num, "attack", attacker.name, defender.name, damage,
         f"mult={mult:.1f}"),
    )
    conn.commit()

    if defender.is_fainted:
        log_line += f"\n> **{defender.name}** fainted!"
        conn.execute(
            "INSERT INTO battle_log (battle_id, turn, event_type, attacker, details) VALUES (?,?,?,?,?)",
            (battle_id, turn_num, "faint", defender.name, "fainted"),
        )
        conn.commit()

    return log_line
