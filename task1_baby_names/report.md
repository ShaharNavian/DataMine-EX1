# Task 1: Baby Names Explorer — Report

## 1. What I Built and How It Works

*** I MUST FILL THIS IN MYSELF ***

## 2. Technologies / Libraries Chosen and Why

*** I MUST FILL THIS IN MYSELF ***

## 3. Index Justification (Task 1.1)

Two required indexes are created in `load_data.py`:

| Index | Table | Columns | Queries it speeds up |
|-------|-------|---------|----------------------|
| `idx_national_name_gender` | `national_names` | `(name, gender)` | Look up any name (± gender) over all years — e.g. the popularity chart. Without this index, every look-up scans all ~1.8 M rows; the index reduces it to a tiny seek. |
| `idx_national_year` | `national_names` | `(year)` | Year-range filters and `GROUP BY year` aggregations, e.g. computing the total births per year for the relative-popularity (%) calculation, and the decade charts. |

A third bonus index `idx_state_name` on `state_names(state, name)` speeds up state-level name look-ups.

*** I MUST FILL THIS IN MYSELF — add your own words explaining the index choices ***

## 4. Challenges Encountered and How I Solved Them

*** I MUST FILL THIS IN MYSELF ***

## 5. Pattern Discovery (Task 1.3)

> **Instructions:** Use the running app to explore the data, then fill in each finding below.

### Pattern 1

**Finding:**
*** I MUST FILL THIS IN MYSELF — describe the pattern you discovered ***

**Query / visualization used:**
*** I MUST FILL THIS IN MYSELF ***

**Interpretation:**
*** I MUST FILL THIS IN MYSELF — one paragraph explaining what might cause this pattern ***

---

### Pattern 2

**Finding:**
*** I MUST FILL THIS IN MYSELF ***

**Query / visualization used:**
*** I MUST FILL THIS IN MYSELF ***

**Interpretation:**
*** I MUST FILL THIS IN MYSELF ***

---

### Pattern 3

**Finding:**
*** I MUST FILL THIS IN MYSELF ***

**Query / visualization used:**
*** I MUST FILL THIS IN MYSELF ***

**Interpretation:**
*** I MUST FILL THIS IN MYSELF ***

---

## 6. Screenshots

*(Add screenshots of the running app here)*
