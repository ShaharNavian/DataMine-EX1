# Task 3: Pokémon Battle Arena — Report

## 1. What I Built and How It Works

*** I MUST FILL THIS IN MYSELF ***

## 2. Schema Design (Task 3.1)

| Table | Key columns | Purpose |
|-------|-------------|---------|
| `pokemon` | `id, name, type1, type2, hp, attack, defense, sp_atk, sp_def, speed, generation, legendary` | All Pokémon stats from the CSV |
| `type_effectiveness` | `attacker_type, defender_type, multiplier_x10` | Type chart; multiplier stored ×10 as integer to avoid floats in SQLite |
| `battle_log` | `battle_id, turn, event_type, attacker, defender, damage, cheat_used` | Audit trail for all turns and cheat activations |
| `cheat_audit` (VIEW) | computed columns `hp_cheated`, `atk_cheated`, etc. | Detects Pokémon with stats above natural dataset maximums |

*** I MUST FILL THIS IN MYSELF — add your own words explaining schema choices ***

## 3. Battle Formula (Task 3.2)

```
base_damage = max(1, attacker.attack - defender.defense // 2)
type_mult   = type_effectiveness(attacker.type1 → defender.type1)
              × type_effectiveness(attacker.type1 → defender.type2)   [if applicable]
random_mod  = random in [0.85, 1.0]
damage      = max(1, int(base_damage × type_mult × random_mod))
Turn order  = higher Speed goes first
Win condition = all enemy Pokémon have HP ≤ 0
```

*** I MUST FILL THIS IN MYSELF — explain why you chose this formula ***

## 4. Cheat Codes (Task 3.3)

| Code | SQL Operation | Effect |
|------|--------------|--------|
| `UPUPDOWNDOWN` | `UPDATE pokemon SET hp = hp * 2` | Doubles HP |
| `GODMODE` | `UPDATE pokemon SET defense=999, sp_def=999` | Invincible defense |
| `STEAL` | `INSERT INTO pokemon …` | Copies opponent's strongest |
| `LEGENDARY` | `INSERT INTO pokemon (name=ULTRA_CHEAT_MON, all stats=999)` | Custom OP Pokémon |
| `NERF` | `UPDATE pokemon SET hp=hp/2, attack=attack/2, …` | Halves all opponent stats |

**Cheat Audit:** The `cheat_audit` VIEW flags any Pokémon whose stats exceed the natural maximum of the original dataset. The `battle_log` table records every cheat activation with timestamp.

*** I MUST FILL THIS IN MYSELF ***

## 5. Pokémon Analysis Findings (Task 3.4)

### Finding 1 — Most Overpowered Type Combo

**Finding:**
*** I MUST FILL THIS IN MYSELF — run the app and report what you see ***

**Query used:**
```sql
SELECT COALESCE(type1,'?') || ' / ' || COALESCE(type2,'-') AS type_combo,
       COUNT(*) AS count,
       ROUND(AVG(hp+attack+defense+sp_atk+sp_def+speed),1) AS avg_total
FROM pokemon
GROUP BY type_combo HAVING count >= 3
ORDER BY avg_total DESC LIMIT 20
```

**Interpretation:**
*** I MUST FILL THIS IN MYSELF ***

---

### Finding 2 — Power Creep Across Generations

**Finding:**
*** I MUST FILL THIS IN MYSELF ***

**Query used:**
```sql
SELECT generation, ROUND(AVG(hp+attack+defense+sp_atk+sp_def+speed),1) AS avg_total
FROM pokemon GROUP BY generation ORDER BY generation
```

**Interpretation:**
*** I MUST FILL THIS IN MYSELF ***

---

## 6. Technologies / Libraries Chosen and Why

*** I MUST FILL THIS IN MYSELF ***

## 7. Challenges Encountered and How I Solved Them

*** I MUST FILL THIS IN MYSELF ***

## 8. Screenshots

*(Add screenshots of the running app here)*
