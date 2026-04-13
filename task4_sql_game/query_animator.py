"""
query_animator.py — Step-by-step SQL animation engine for Task 4 SQL Quest.

Produces AnimStep objects that represent each stage of SQL query execution.
Renders HTML for a highlighted query box and a styled data table.
"""

import re
import sqlite3
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional

# ── Color scheme ──────────────────────────────────────────────────────────────

KW_COLORS: dict[str, str] = {
    "SELECT":   "#64B5F6",
    "FROM":     "#81C784",
    "WHERE":    "#FFB74D",
    "JOIN":     "#CE93D8",
    "ON":       "#CE93D8",
    "GROUP BY": "#F48FB1",
    "HAVING":   "#90A4AE",
    "ORDER BY": "#4DD0E1",
    "LIMIT":    "#DCE775",
    "DISTINCT": "#FF8A65",
    "COUNT":    "#EF9A9A",
    "SUM":      "#EF9A9A",
    "AVG":      "#EF9A9A",
    "MAX":      "#EF9A9A",
    "MIN":      "#EF9A9A",
}

# Background colors for GROUP BY groups
GROUP_BG_COLORS = [
    "#0d3321", "#2d1b2e", "#1a2a0d", "#2e1e0a",
    "#0a1f2e", "#2e0a1a", "#1e2e0a", "#0a2a2e",
]
GROUP_FG_COLORS = [
    "#a8ffcc", "#e8b4ff", "#ccff88", "#ffcc88",
    "#88ccff", "#ffaac8", "#ccff88", "#88eeff",
]

# ── Data structures ───────────────────────────────────────────────────────────

@dataclass
class AnimStep:
    """One step in the SQL animation."""
    keyword: str            # SQL keyword this step represents
    title: str              # Short display title
    description: str        # Markdown explanation for the learner
    df: pd.DataFrame        # Data table to display
    row_states: list = field(default_factory=list)   # "active"|"dimmed"|"removed" per row
    col_highlights: list = field(default_factory=list)  # column names to blue-highlight
    group_map: dict = field(default_factory=dict)    # {row_pos: group_index} for coloring
    df2: Optional[pd.DataFrame] = None  # second table for JOIN preview
    df2_title: str = ""


# ── SQL helpers ───────────────────────────────────────────────────────────────

def _run(db_path: str, sql: str) -> pd.DataFrame:
    try:
        with sqlite3.connect(db_path) as conn:
            return pd.read_sql_query(sql, conn).reset_index(drop=True)
    except Exception:
        return pd.DataFrame()


def _load(db_path: str, table: str) -> pd.DataFrame:
    return _run(db_path, f"SELECT * FROM {table}")


def _parse(sql: str) -> dict:
    """Extract SQL clauses via regex. Returns a dict of parsed components."""
    s = sql.strip()

    def ex(pat: str, default=None, group: int = 1) -> Optional[str]:
        m = re.search(pat, s, re.IGNORECASE | re.DOTALL)
        return m.group(group).strip() if m else default

    # FROM expression (table name + optional alias)
    from_expr = ex(
        r"\bFROM\s+((?:\w+)(?:\s+(?:AS\s+)?\w+)?)\s*"
        r"(?=\b(?:LEFT|INNER|RIGHT|JOIN|WHERE|GROUP|HAVING|ORDER|LIMIT)\b|$)"
    ) or ex(r"\bFROM\s+(\w+)")

    from_table = (from_expr or "").split()[0]

    # JOIN clause (everything from JOIN up to WHERE/GROUP/etc)
    join_clause = ex(
        r"(\b(?:LEFT\s+|INNER\s+|RIGHT\s+)?JOIN\b.*?)"
        r"(?=\bWHERE\b|\bGROUP\s+BY\b|\bHAVING\b|\bORDER\s+BY\b|\bLIMIT\b|$)"
    )
    join_table = ""
    if join_clause:
        jt_m = re.search(r"\bJOIN\s+(\w+)", join_clause, re.IGNORECASE)
        join_table = jt_m.group(1) if jt_m else ""

    select_raw = ex(r"SELECT\s+(?:DISTINCT\s+)?(.*?)\s+FROM\b") or "*"
    distinct = bool(re.search(r"\bSELECT\s+DISTINCT\b", s, re.IGNORECASE))

    where_clause  = ex(r"\bWHERE\s+(.*?)(?=\bGROUP\s+BY\b|\bHAVING\b|\bORDER\s+BY\b|\bLIMIT\b|$)")
    group_by      = ex(r"\bGROUP\s+BY\s+(.*?)(?=\bHAVING\b|\bORDER\s+BY\b|\bLIMIT\b|$)")
    having        = ex(r"\bHAVING\s+(.*?)(?=\bORDER\s+BY\b|\bLIMIT\b|$)")
    order_by      = ex(r"\bORDER\s+BY\s+(.*?)(?=\bLIMIT\b|$)")
    lim_m         = re.search(r"\bLIMIT\s+(\d+)", s, re.IGNORECASE)
    limit         = int(lim_m.group(1)) if lim_m else None

    aggregates = list({a.upper() for a in re.findall(
        r"\b(COUNT|SUM|AVG|MAX|MIN)\s*\(", select_raw, re.IGNORECASE
    )})

    return {
        "select_raw":   select_raw,
        "distinct":     distinct,
        "from_expr":    from_expr or from_table,
        "from_table":   from_table,
        "join_clause":  join_clause,
        "join_table":   join_table,
        "where":        where_clause,
        "group_by":     group_by,
        "having":       having,
        "order_by":     order_by,
        "limit":        limit,
        "aggregates":   aggregates,
    }


def _q(p: dict,
        select: str = "*",
        distinct: bool = False,
        join: bool = True,
        where: bool = True,
        group: bool = True,
        having: bool = True,
        order: bool = True,
        limit: bool = True) -> str:
    """Build a SQL query from parsed components, toggling which clauses to include."""
    parts = [f"SELECT {'DISTINCT ' if distinct and p['distinct'] else ''}{select} FROM {p['from_expr']}"]
    if join   and p["join_clause"]: parts.append(p["join_clause"])
    if where  and p["where"]:       parts.append(f"WHERE {p['where']}")
    if group  and p["group_by"]:    parts.append(f"GROUP BY {p['group_by']}")
    if having and p["having"]:      parts.append(f"HAVING {p['having']}")
    if order  and p["order_by"]:    parts.append(f"ORDER BY {p['order_by']}")
    if limit  and p["limit"] is not None: parts.append(f"LIMIT {p['limit']}")
    return " ".join(parts)


# ── Animation builder ─────────────────────────────────────────────────────────

def build_steps(sql: str, db_path: str) -> list[AnimStep]:
    """Parse SQL and produce a list of AnimSteps, one per SQL operation."""
    p = _parse(sql)
    if not p["from_table"]:
        return []

    steps: list[AnimStep] = []

    # ── Step: FROM ────────────────────────────────────────────────────────────
    df = _load(db_path, p["from_table"])
    steps.append(AnimStep(
        keyword="FROM",
        title=f"FROM {p['from_table']}",
        description=(
            f"We start by loading **all {len(df)} rows** from the `{p['from_table']}` table. "
            f"This is the full dataset before any filtering or transformation."
        ),
        df=df,
        row_states=["active"] * len(df),
    ))
    working_df = df.copy()

    # ── Step: JOIN ────────────────────────────────────────────────────────────
    if p["join_clause"] and p["join_table"]:
        jt = p["join_table"]
        df2 = _load(db_path, jt)
        steps.append(AnimStep(
            keyword="JOIN",
            title=f"JOIN {jt}",
            description=(
                f"**JOIN** combines rows from `{p['from_table']}` ({len(working_df)} rows) "
                f"and `{jt}` ({len(df2)} rows) wherever the **ON** condition is satisfied. "
                f"Rows with no match will be dropped."
            ),
            df=working_df.copy(),
            df2=df2,
            df2_title=jt,
            row_states=["active"] * len(working_df),
        ))

        # ON — merged result
        merged_df = _run(db_path, f"SELECT * FROM {p['from_expr']} {p['join_clause']}")
        if not merged_df.empty:
            working_df = merged_df
            steps.append(AnimStep(
                keyword="ON",
                title="ON — Rows Matched",
                description=(
                    f"After applying the **ON** condition, **{len(working_df)} rows** matched. "
                    f"Non-matching rows from either table were discarded."
                ),
                df=working_df.copy(),
                row_states=["active"] * len(working_df),
            ))

    # ── Step: WHERE ───────────────────────────────────────────────────────────
    if p["where"]:
        where_df = _run(db_path, _q(p, join=True, where=True, group=False, having=False, order=False, limit=False))
        before = len(working_df)
        removed = before - len(where_df)
        steps.append(AnimStep(
            keyword="WHERE",
            title="WHERE — Filter Rows",
            description=(
                f"**WHERE** `{p['where']}` tests each row. "
                f"**{len(where_df)} rows pass** the condition; "
                f"{removed} rows are filtered out."
            ),
            df=where_df,
            row_states=["active"] * len(where_df),
        ))
        working_df = where_df

    # ── Step: GROUP BY (coloring) ─────────────────────────────────────────────
    if p["group_by"]:
        gb_raw = p["group_by"].split(",")[0].strip()
        gb_col = gb_raw.split(".")[-1].strip()

        group_map: dict[int, int] = {}
        if gb_col in working_df.columns:
            col_series = working_df[gb_col]
            # Handle duplicate column names (e.g. after a JOIN with same-named cols)
            if isinstance(col_series, pd.DataFrame):
                col_series = col_series.iloc[:, 0]
            unique_vals = list(col_series.unique())
            for pos, val in enumerate(col_series):
                group_map[pos] = unique_vals.index(val)

            steps.append(AnimStep(
                keyword="GROUP BY",
                title=f"GROUP BY {gb_col}",
                description=(
                    f"**GROUP BY** organizes rows into **{len(unique_vals)} groups** by `{gb_col}`. "
                    f"Each color represents a different group. "
                    f"All rows in a group will be collapsed into one aggregate row."
                ),
                df=working_df.copy(),
                row_states=["active"] * len(working_df),
                group_map=group_map,
            ))

    # ── Step: Aggregates ──────────────────────────────────────────────────────
    if p["aggregates"]:
        agg_df = _run(db_path, _q(p, select=p["select_raw"], join=True, where=True,
                                   group=True, having=False, order=False, limit=False))
        if not agg_df.empty:
            agg_names = ", ".join(p["aggregates"])
            steps.append(AnimStep(
                keyword=p["aggregates"][0],
                title=f"Aggregate: {agg_names}",
                description=(
                    f"**{agg_names}** computes a summary value for each group. "
                    f"{len(working_df)} rows collapsed into **{len(agg_df)} aggregate rows** — "
                    f"one per group."
                ),
                df=agg_df,
                row_states=["active"] * len(agg_df),
            ))
            working_df = agg_df

    # ── Step: HAVING ──────────────────────────────────────────────────────────
    if p["having"]:
        having_df = _run(db_path, _q(p, select=p["select_raw"], join=True, where=True,
                                      group=True, having=True, order=False, limit=False))
        if not having_df.empty:
            before = len(working_df)
            steps.append(AnimStep(
                keyword="HAVING",
                title="HAVING — Filter Groups",
                description=(
                    f"**HAVING** `{p['having']}` filters groups *after* aggregation "
                    f"(unlike WHERE which filters raw rows). "
                    f"Keeps **{len(having_df)}** of {before} groups."
                ),
                df=having_df,
                row_states=["active"] * len(having_df),
            ))
            working_df = having_df

    # ── Step: SELECT columns ──────────────────────────────────────────────────
    sr = p["select_raw"] or "*"
    if sr.strip() != "*":
        sel_df = _run(db_path, _q(p, select=sr, join=True, where=True,
                                   group=True, having=True, order=False, limit=False))
        if not sel_df.empty:
            col_list = list(sel_df.columns)
            steps.append(AnimStep(
                keyword="SELECT",
                title="SELECT — Choose Columns",
                description=(
                    f"**SELECT** picks which columns appear in the final output: "
                    f"**{', '.join(col_list)}**. "
                    f"Any columns not listed are dropped."
                ),
                df=sel_df,
                row_states=["active"] * len(sel_df),
                col_highlights=col_list,
            ))
            working_df = sel_df

    # ── Step: DISTINCT ────────────────────────────────────────────────────────
    if p["distinct"]:
        dist_df = _run(db_path, _q(p, select=sr, distinct=True, join=True, where=True,
                                    group=True, having=True, order=False, limit=False))
        if not dist_df.empty:
            before = len(working_df)
            removed_d = before - len(dist_df)
            steps.append(AnimStep(
                keyword="DISTINCT",
                title="DISTINCT — Remove Duplicates",
                description=(
                    f"**DISTINCT** scans for identical rows and keeps only one copy. "
                    f"Removed **{removed_d} duplicate row(s)** — "
                    f"**{len(dist_df)} unique rows** remain."
                ),
                df=dist_df,
                row_states=["active"] * len(dist_df),
            ))
            working_df = dist_df

    # ── Step: ORDER BY ────────────────────────────────────────────────────────
    if p["order_by"]:
        ord_df = _run(db_path, _q(p, select=sr, distinct=bool(p["distinct"]), join=True,
                                   where=True, group=True, having=True, order=True, limit=False))
        if not ord_df.empty:
            short_ord = p["order_by"][:60] + ("…" if len(p["order_by"]) > 60 else "")
            steps.append(AnimStep(
                keyword="ORDER BY",
                title="ORDER BY — Sort Rows",
                description=(
                    f"**ORDER BY** `{short_ord}` arranges all rows in the specified order. "
                    f"The top row is now position 1."
                ),
                df=ord_df,
                row_states=["active"] * len(ord_df),
            ))
            working_df = ord_df

    # ── Step: LIMIT ───────────────────────────────────────────────────────────
    if p["limit"] is not None:
        lim = p["limit"]
        lim_df = _run(db_path, sql)  # full original query
        if not lim_df.empty:
            steps.append(AnimStep(
                keyword="LIMIT",
                title=f"LIMIT {lim} — Take Top Rows",
                description=(
                    f"**LIMIT {lim}** keeps only the first **{lim} row(s)**. "
                    f"Everything below position {lim} is discarded."
                ),
                df=lim_df,
                row_states=["active"] * len(lim_df),
            ))

    return steps


# ── HTML: keyword-highlighted query box ──────────────────────────────────────

# All keywords to colorize, sorted longest-first to avoid partial matches
_KW_ORDER = sorted(KW_COLORS.keys(), key=lambda k: -len(k))


def _hex_rgb(color: str) -> str:
    """'#RRGGBB' → 'R,G,B'"""
    h = color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"{r},{g},{b}"


def render_query_html(sql: str, active_keyword: str) -> str:
    """
    Render SQL as HTML with:
    - Every SQL keyword colored by its theme color
    - The active_keyword glowing with a pulsing animation
    """
    # HTML-escape
    html = (sql.replace("&", "&amp;")
               .replace("<", "&lt;")
               .replace(">", "&gt;"))

    # We'll replace keywords by inserting placeholder tokens first,
    # then swapping them in — this avoids double-substitution.
    placeholders: list[tuple[str, str]] = []

    active_upper = active_keyword.upper()

    for kw in _KW_ORDER:
        color = KW_COLORS[kw]
        is_active = kw.upper() == active_upper

        if is_active:
            rgb = _hex_rgb(color)
            span = (
                f'<span style="color:{color};font-weight:bold;'
                f'background:rgba({rgb},0.22);border-radius:3px;padding:0 4px;'
                f'box-shadow:0 0 8px {color};'
                f'animation:kw-glow 1.4s ease-in-out infinite alternate;">'
                f'{kw}</span>'
            )
        else:
            span = f'<span style="color:{color};font-weight:bold;">{kw}</span>'

        token = f"__KW_{len(placeholders)}__"
        placeholders.append((token, span))

        kw_pat = kw.replace(" ", r"\s+")
        html = re.sub(rf"\b({kw_pat})\b", token, html, flags=re.IGNORECASE)

    for token, span in placeholders:
        html = html.replace(token, span)

    glow_css = """
<style>
@keyframes kw-glow {
  from { box-shadow: 0 0 4px currentColor; }
  to   { box-shadow: 0 0 14px currentColor, 0 0 24px currentColor; }
}
.sql-anim-box {
  background: #0d1117;
  border: 1px solid #30363d;
  border-radius: 8px;
  padding: 0.9rem 1.2rem;
  font-family: 'Fira Code', 'Cascadia Code', 'Courier New', monospace;
  font-size: 0.92rem;
  line-height: 1.9;
  white-space: pre-wrap;
  overflow-x: auto;
  color: #c9d1d9;
}
</style>"""

    return f'{glow_css}<div class="sql-anim-box">{html}</div>'


# ── HTML: data table ─────────────────────────────────────────────────────────

def render_table_html(step: AnimStep, title: str = "", max_rows: int = 40) -> str:
    """
    Render step.df as a styled HTML table with:
    - Row backgrounds from row_states ("active" | "dimmed" | "removed")
    - Group color backgrounds from group_map {pos: group_index}
    - Column header + cell highlights for col_highlights
    """
    df = step.df
    if df is None or df.empty:
        return "<p style='color:#666;font-style:italic;'>No data at this step.</p>"

    display = df.head(max_rows).reset_index(drop=True)
    states   = (step.row_states[:max_rows] if step.row_states else []) + ["active"] * max_rows
    col_hi   = set(step.col_highlights)
    gmap     = step.group_map  # {pos: group_index}

    COL_HI_BG     = "rgba(100,181,246,0.12)"
    COL_HI_BORDER = "#64B5F6"

    # Header
    th_parts = []
    for col in display.columns:
        if col in col_hi:
            th_parts.append(
                f'<th style="padding:8px 14px;color:{COL_HI_BORDER};'
                f'background:{COL_HI_BG};border-bottom:2px solid {COL_HI_BORDER};">{col}</th>'
            )
        else:
            th_parts.append(
                f'<th style="padding:8px 14px;color:#8b949e;background:#161b22;">{col}</th>'
            )

    # Rows
    tr_parts = []
    for pos in range(len(display)):
        state = states[pos]
        g_idx = gmap.get(pos)

        if g_idx is not None:
            row_bg = GROUP_BG_COLORS[g_idx % len(GROUP_BG_COLORS)]
            row_fg = GROUP_FG_COLORS[g_idx % len(GROUP_FG_COLORS)]
        elif state == "active":
            row_bg, row_fg = "#0d1117", "#c9d1d9"
        elif state == "dimmed":
            row_bg, row_fg = "#0d1117", "#444"
        else:  # removed
            row_bg, row_fg = "#1f0505", "#ff6b6b"

        extra = ""
        if state == "removed":
            extra = "text-decoration:line-through;opacity:0.55;"
        elif state == "dimmed":
            extra = "opacity:0.35;"

        cells = []
        for col in display.columns:
            val  = display.at[pos, col]
            # Duplicate column names (e.g. after a JOIN) cause .at[] to return a Series
            if isinstance(val, pd.Series):
                val = val.iloc[0]
            vstr = "NULL" if pd.isna(val) else str(val)
            cb   = COL_HI_BG if col in col_hi else "transparent"
            cells.append(
                f'<td style="padding:6px 14px;background:{cb};{extra}">{vstr}</td>'
            )

        tr_parts.append(
            f'<tr style="background:{row_bg};color:{row_fg};'
            f'border-bottom:1px solid #21262d;">{"".join(cells)}</tr>'
        )

    overflow = ""
    if len(df) > max_rows:
        overflow = (
            f'<p style="color:#666;font-size:0.8rem;margin:4px 0 0 0;">'
            f'Showing {max_rows} of {len(df)} rows</p>'
        )

    title_html = (
        f'<p style="color:#8b949e;font-size:0.8rem;margin:0 0 4px 0;">{title}</p>'
        if title else ""
    )

    return f"""
{title_html}
<div style="overflow-x:auto;border-radius:8px;border:1px solid #21262d;margin-top:4px;">
<table style="border-collapse:collapse;width:100%;font-size:0.86rem;">
<thead><tr>{"".join(th_parts)}</tr></thead>
<tbody>{"".join(tr_parts)}</tbody>
</table>
</div>
{overflow}
"""


# ══════════════════════════════════════════════════════════════════════════════
# CINEMATIC ANIMATION ENGINE
# Each function returns a self-contained HTML document rendered in an iframe.
# ══════════════════════════════════════════════════════════════════════════════

import json as _json


def _esc(v) -> str:
    return (str(v).replace("&","&amp;").replace("<","&lt;")
            .replace(">","&gt;").replace('"',"&quot;").replace("'","&#39;"))


def _scalar(v):
    """Return a plain scalar from v — handles the case where a JOIN creates
    duplicate column names and row[col] returns a Series instead of a value."""
    if isinstance(v, pd.Series):
        v = v.iloc[0]
    return v


def _cell_val(row, col, maxlen: int = 18) -> str:
    """HTML-safe, length-limited cell value string, None → 'NULL'."""
    v = _scalar(row[col])
    return _esc(str(v)[:maxlen] if pd.notna(v) else "NULL")


_CINEMA_BASE_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{background:#0f0f23;color:#c9d1d9;
     font-family:'Segoe UI',system-ui,sans-serif;overflow:hidden}
.stage{width:100%;height:100%;padding:12px 16px;
       display:flex;flex-direction:column;gap:7px;position:relative}
.kw-lbl{font-size:.66rem;text-transform:uppercase;letter-spacing:.13em;opacity:.7}
.mt{border-collapse:collapse;width:100%;font-size:.75rem}
.mt th{background:#21262d;color:#8b949e;padding:5px 9px;text-align:left;font-size:.7rem}
.mt td{padding:4px 9px;border-bottom:1px solid #1c2128;
       white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:150px}
.mt-wrap{overflow-x:auto;border-radius:7px;border:1px solid #21262d}
.row{transition:background .45s,opacity .45s,transform .45s,height .45s}
.rpybtn{position:absolute;bottom:8px;right:12px;background:rgba(255,255,255,.06);
        border:1px solid #333;color:#666;font-size:.64rem;padding:2px 10px;
        border-radius:20px;cursor:pointer}
.rpybtn:hover{color:#aaa;background:rgba(255,255,255,.1)}

@keyframes fadeIn {from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:none}}
@keyframes fadeOut{from{opacity:1}to{opacity:0;transform:translateY(-6px)}}
@keyframes inL   {from{opacity:0;transform:translateX(-50px)}to{opacity:1;transform:none}}
@keyframes inR   {from{opacity:0;transform:translateX( 50px)}to{opacity:1;transform:none}}
@keyframes rowIn {from{opacity:0;transform:translateX(-14px)}to{opacity:1;transform:none}}
@keyframes mergeIn{from{opacity:0;transform:scaleY(.35);transform-origin:top}
                   to  {opacity:1;transform:scaleY(1)}}
@keyframes glowPulse{0%,100%{box-shadow:0 0 6px currentColor}
                     50%{box-shadow:0 0 24px currentColor,0 0 48px currentColor}}
@keyframes countAnim{0%{transform:scale(1.7);opacity:.5}100%{transform:scale(1);opacity:1}}
@keyframes scanBar{from{width:0}to{width:100%}}
@keyframes cardPop{0%{transform:scale(1)}40%{transform:scale(1.12)}100%{transform:scale(1)}}
"""


def _cinema_base(body: str, height: int, extra_css: str = "") -> str:
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        f'<style>{_CINEMA_BASE_CSS}{extra_css}</style>'
        f'</head><body style="height:{height}px">'
        f'<div class="stage" style="height:{height}px">'
        f'{body}'
        '<button class="rpybtn" onclick="location.reload()">↺ replay</button>'
        '</div></body></html>'
    )


def _tbl(df: pd.DataFrame, max_r: int, max_c: int, hc: str,
         pfx: str = "r", anim: bool = True) -> str:
    """Build a <table class=mt> string. anim=True adds staggered rowIn animation."""
    cols = list(df.columns)[:max_c]
    th   = "".join(f'<th style="color:{hc}">{_esc(c)}</th>' for c in cols)
    trs  = ""
    for i, (_, row) in enumerate(df.head(max_r).iterrows()):
        cells = "".join(f'<td>{_cell_val(row, c)}</td>' for c in cols)
        style = (f'animation:rowIn .28s ease {i*.07:.2f}s forwards;opacity:0'
                 if anim else '')
        trs += f'<tr class="row" id="{pfx}{i}" style="{style}">{cells}</tr>'
    if len(df) > max_r:
        trs += (f'<tr><td colspan="{len(cols)}" '
                f'style="color:#444;text-align:center;font-size:.68rem;padding:3px">'
                f'+{len(df)-max_r} more rows</td></tr>')
    return f'<table class="mt"><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>'


# ── FROM ──────────────────────────────────────────────────────────────────────
def _cin_from(step: AnimStep, sql: str, all_tables: dict, color: str) -> str:
    m   = re.search(r'\bFROM\s+(\w+)', sql, re.IGNORECASE)
    tgt = m.group(1) if m else (list(all_tables.keys()) or ["table"])[0]

    cards = ""
    for i, (tn, td) in enumerate(all_tables.items()):
        is_t = tn.lower() == tgt.lower()
        bc   = color if is_t else "#21262d"
        tc   = color if is_t else "#555"
        cards += (
            f'<div class="tcard" id="tc{i}" data-t="{str(is_t).lower()}" '
            f'style="border:1.5px solid {bc};animation-delay:{i*.1}s">'
            f'<div style="font-size:1rem;color:{tc}">⊞</div>'
            f'<div style="font-size:.7rem;font-weight:bold;color:{tc}">{tn}</div>'
            f'<div style="font-size:.6rem;color:#444">{len(td)} rows</div>'
            f'</div>'
        )

    data_t    = _tbl(step.df, 7, 5, color)
    hi_delay  = len(all_tables) * 110 + 250
    sw_delay  = hi_delay + 1000

    body = f"""
<div class="kw-lbl" style="color:{color}">FROM — scanning the database</div>
<div id="ph1">
  <div style="display:flex;align-items:center;gap:8px;margin-bottom:10px;
              animation:fadeIn .5s ease">
    <span style="font-size:1.5rem">🗄️</span>
    <span style="color:#81C784;font-size:.82rem;font-weight:bold">Kingdom Database</span>
    <span style="color:#444;font-size:.68rem">{len(all_tables)} tables</span>
  </div>
  <div style="display:flex;flex-wrap:wrap;gap:7px">{cards}</div>
</div>
<div id="ph2" style="display:none">
  <div style="color:{color};font-size:.76rem;margin-bottom:5px;animation:fadeIn .4s ease">
    📋 <b>{tgt}</b> — {len(step.df)} rows loaded
  </div>
  <div class="mt-wrap">{data_t}</div>
</div>
<script>
(function(){{
  const C='{color}';
  setTimeout(()=>{{
    document.querySelectorAll('.tcard').forEach(c=>{{
      c.style.transition='all .45s ease';
      if(c.dataset.t==='true'){{
        c.style.boxShadow='0 0 20px '+C;
        c.style.transform='scale(1.1)';
        c.style.animation='cardPop .6s ease';
      }}else{{c.style.opacity='.15';c.style.transform='scale(.92)';}}
    }});
  }},{hi_delay});
  setTimeout(()=>{{
    const p1=document.getElementById('ph1');
    p1.style.transition='all .35s ease';
    p1.style.opacity='0';p1.style.transform='scale(.92)';
    setTimeout(()=>{{
      p1.style.display='none';
      const p2=document.getElementById('ph2');
      p2.style.display='block';p2.style.animation='fadeIn .5s ease';
    }},370);
  }},{sw_delay});
}})();
</script>"""
    return _cinema_base(body, 360, """
.tcard{background:#161b22;border-radius:8px;padding:8px 13px;text-align:center;
       min-width:76px;animation:fadeIn .38s ease forwards;opacity:0;transition:all .45s ease}
""")


# ── JOIN ──────────────────────────────────────────────────────────────────────
def _cin_join(step: AnimStep, sql: str, all_tables: dict, color: str) -> str:
    mf = re.search(r'\bFROM\s+(\w+)', sql, re.IGNORECASE)
    mj = re.search(r'\bJOIN\s+(\w+)', sql, re.IGNORECASE)
    mo = re.search(r'\bON\s+(.*?)(?:\bWHERE\b|\bGROUP\b|\bORDER\b|\bLIMIT\b|$)',
                   sql, re.IGNORECASE | re.DOTALL)
    ln   = mf.group(1) if mf else "left"
    rn   = mj.group(1) if mj else "right"
    on_s = (mo.group(1).strip()[:44] + ("…" if mo and len(mo.group(1).strip()) > 44 else "")) if mo else ""

    ldf = all_tables.get(ln, pd.DataFrame()).head(6)
    rdf = all_tables.get(rn, pd.DataFrame()).head(6)
    lt  = _tbl(ldf, 6, 3, "#81C784", "lr", anim=False)
    rt  = _tbl(rdf, 6, 3, "#CE93D8", "rr", anim=False)
    mg  = _tbl(step.df, 6, 4, color)

    n_pairs = min(5, len(ldf), len(rdf))

    body = f"""
<div class="kw-lbl" style="color:{color}">JOIN — merging two tables</div>
<div id="ph1">
  <div style="display:grid;grid-template-columns:1fr 56px 1fr;gap:8px;align-items:start">
    <div id="lb" style="animation:inL .5s ease">
      <div style="color:#81C784;font-size:.7rem;font-weight:bold;margin-bottom:4px">⊞ {ln}</div>
      <div class="mt-wrap">{lt}</div>
    </div>
    <div id="ob" style="opacity:0;display:flex;flex-direction:column;
         align-items:center;justify-content:flex-start;padding-top:20px;gap:4px">
      <div style="color:{color};font-size:1.2rem">⟺</div>
      <div style="color:#444;font-size:.6rem;text-align:center">ON<br>{_esc(on_s)}</div>
    </div>
    <div id="rb" style="animation:inR .5s ease .15s backwards">
      <div style="color:#CE93D8;font-size:.7rem;font-weight:bold;margin-bottom:4px">⊞ {rn}</div>
      <div class="mt-wrap">{rt}</div>
    </div>
  </div>
  <svg id="svg" style="position:absolute;top:0;left:0;width:100%;height:100%;
       pointer-events:none;overflow:visible"></svg>
</div>
<div id="ph2" style="display:none">
  <div style="color:{color};font-size:.76rem;margin-bottom:5px;animation:fadeIn .4s ease">
    ⊕ <b>{ln}</b> ⟺ <b>{rn}</b> — {len(step.df)} matched rows
  </div>
  <div class="mt-wrap">{mg}</div>
</div>
<script>
(function(){{
  const C='{color}', NP={n_pairs};
  const PAIR_COLORS=['#81C784','#CE93D8','#FFB74D','#4DD0E1','#EF9A9A'];

  // t=650: show ON arrow + highlight matching rows
  setTimeout(()=>{{
    const ob=document.getElementById('ob');
    ob.style.transition='all .5s ease';ob.style.opacity='1';
    const lr=document.querySelectorAll('#lb .row');
    const rr=document.querySelectorAll('#rb .row');
    for(let i=0;i<Math.min(NP,lr.length,rr.length);i++){{
      const c=PAIR_COLORS[i%PAIR_COLORS.length];
      [lr[i],rr[i]].forEach(r=>{{
        r.style.transition='background .4s ease';
        r.style.background='rgba('+hexToRgb(c)+',.18)';
      }});
    }}
  }},650);

  // t=1100: draw SVG bezier lines between matched rows
  setTimeout(()=>{{
    const svg=document.getElementById('svg');
    const sg=document.querySelector('.stage').getBoundingClientRect();
    const lr=document.querySelectorAll('#lb .row');
    const rr=document.querySelectorAll('#rb .row');
    for(let i=0;i<Math.min(NP,lr.length,rr.length);i++){{
      const a=lr[i].getBoundingClientRect(), b=rr[i].getBoundingClientRect();
      const x1=a.right-sg.left, y1=(a.top+a.bottom)/2-sg.top;
      const x2=b.left-sg.left,  y2=(b.top+b.bottom)/2-sg.top;
      const mx=(x1+x2)/2;
      const p=document.createElementNS('http://www.w3.org/2000/svg','path');
      p.setAttribute('d',`M${{x1}},${{y1}} C${{mx}},${{y1}} ${{mx}},${{y2}} ${{x2}},${{y2}}`);
      p.setAttribute('stroke',PAIR_COLORS[i%PAIR_COLORS.length]);
      p.setAttribute('stroke-width','1.6');p.setAttribute('fill','none');
      p.setAttribute('opacity','.7');
      const len=p.getTotalLength?p.getTotalLength():200;
      p.style.strokeDasharray=len;p.style.strokeDashoffset=len;
      p.style.transition=`stroke-dashoffset .55s ease ${{i*.14}}s`;
      svg.appendChild(p);
      requestAnimationFrame(()=>requestAnimationFrame(()=>{{p.style.strokeDashoffset='0';}}));
    }}
  }},1100);

  // t=2500: collapse both tables, reveal merged result
  setTimeout(()=>{{
    ['lb','rb','ob'].forEach(id=>{{
      const el=document.getElementById(id);
      el.style.transition='all .4s ease';
      el.style.opacity='0';el.style.transform='scale(.9)';
    }});
    document.getElementById('svg').style.transition='opacity .4s ease';
    document.getElementById('svg').style.opacity='0';
    setTimeout(()=>{{
      document.getElementById('ph1').style.display='none';
      const p2=document.getElementById('ph2');
      p2.style.display='block';p2.style.animation='mergeIn .65s ease';
    }},420);
  }},2500);

  function hexToRgb(hex){{
    const r=parseInt(hex.slice(1,3),16),g=parseInt(hex.slice(3,5),16),b=parseInt(hex.slice(5,7),16);
    return r+','+g+','+b;
  }}
}})();
</script>"""
    return _cinema_base(body, 390)


# ── ON ────────────────────────────────────────────────────────────────────────
def _cin_on(step: AnimStep, sql: str, color: str) -> str:
    mo  = re.search(r'\bON\s+(.*?)(?:\bWHERE\b|\bGROUP\b|\bORDER\b|\bLIMIT\b|$)',
                    sql, re.IGNORECASE | re.DOTALL)
    on_s = mo.group(1).strip()[:55] if mo else ""
    dt   = _tbl(step.df, 7, 5, color)
    body = f"""
<div class="kw-lbl" style="color:{color}">ON — rows that matched the join condition</div>
<div style="color:{color};font-size:.76rem;margin-bottom:5px;animation:fadeIn .4s ease">
  ✓ <b>{len(step.df)} rows</b> satisfied
  <code style="background:#1a1430;border-radius:3px;padding:0 5px;color:{color}">{_esc(on_s)}</code>
</div>
<div class="mt-wrap" style="animation:mergeIn .6s ease .1s backwards">{dt}</div>"""
    return _cinema_base(body, 310)


# ── WHERE ─────────────────────────────────────────────────────────────────────
def _cin_where(step: AnimStep, sql: str, all_tables: dict, color: str) -> str:
    mw  = re.search(r'\bWHERE\s+(.*?)(?:\bGROUP\b|\bHAVING\b|\bORDER\b|\bLIMIT\b|$)',
                    sql, re.IGNORECASE | re.DOTALL)
    mf  = re.search(r'\bFROM\s+(\w+)', sql, re.IGNORECASE)
    cond = mw.group(1).strip()[:60] if mw else ""
    tgt  = mf.group(1) if mf else ""

    raw_df = all_tables.get(tgt, step.df).head(9)
    cols   = list(raw_df.columns)[:5]

    # Determine which raw rows appear in filtered result
    kept = set()
    if not step.df.empty:
        sc = [c for c in cols if c in step.df.columns]
        if sc:
            for _, r in step.df.iterrows():
                kept.add(tuple(str(r[c]) for c in sc[:2]))

    th   = "".join(f'<th style="color:{color}">{_esc(c)}</th>' for c in cols)
    trs  = ""
    pass_flags = []
    for i, (_, row) in enumerate(raw_df.iterrows()):
        cells = "".join(f'<td>{_cell_val(row, c, 16)}</td>' for c in cols)
        key = tuple(_cell_val(row, c, 999) for c in cols[:2] if c in row.index)
        ok  = key in kept if kept else True
        pass_flags.append(ok)
        trs += f'<tr class="row" id="wr{i}">{cells}</tr>'

    pf_json = _json.dumps(pass_flags)

    body = f"""
<div class="kw-lbl" style="color:{color}">WHERE — filtering rows</div>
<div style="color:{color};font-size:.76rem;margin-bottom:5px;animation:fadeIn .45s ease">
  Condition: <code style="background:#1a1f0a;border-radius:3px;padding:0 6px;
  color:#ccff88">{_esc(cond)}</code>
</div>
<div class="mt-wrap">
  <div id="scan" style="height:2px;width:0;background:{color};
       border-radius:2px;margin-bottom:-2px;position:relative;z-index:2"></div>
  <table class="mt"><thead><tr>{th}</tr></thead>
  <tbody id="wb">{trs}</tbody></table>
</div>
<div id="summary" style="color:#aaa;font-size:.7rem;margin-top:5px;opacity:0">
  ✓ <b style="color:{color}">{len(step.df)}</b> rows pass &nbsp;·&nbsp;
  <b style="color:#e94560">{len(raw_df)-len(step.df)}</b> filtered out
</div>
<script>
(function(){{
  const pf={pf_json}, C='{color}';
  setTimeout(()=>{{document.getElementById('scan').style.transition='width .7s ease';
                   document.getElementById('scan').style.width='100%';}},300);
  pf.forEach((ok,i)=>{{
    setTimeout(()=>{{
      const r=document.getElementById('wr'+i); if(!r) return;
      if(ok){{
        r.style.background='rgba(129,199,132,.22)';
        setTimeout(()=>{{r.style.background='';}},480);
      }}else{{
        r.style.background='rgba(233,69,96,.22)';
        setTimeout(()=>{{
          r.style.transition='all .55s ease';
          r.style.opacity='0';r.style.transform='translateX(55px)';
        }},280);
      }}
    }},950+i*155);
  }});
  setTimeout(()=>{{
    const s=document.getElementById('summary');
    s.style.transition='opacity .4s ease';s.style.opacity='1';
  }},950+pf.length*155+400);
}})();
</script>"""
    return _cinema_base(body, 370)


# ── GROUP BY ──────────────────────────────────────────────────────────────────
def _cin_groupby(step: AnimStep, sql: str, color: str) -> str:
    mg  = re.search(r'\bGROUP\s+BY\s+(.*?)(?:\bHAVING\b|\bORDER\b|\bLIMIT\b|$)',
                    sql, re.IGNORECASE | re.DOTALL)
    gb  = mg.group(1).strip()[:45] if mg else ""
    gc  = gb.split(",")[0].strip().split(".")[-1].strip()

    disp = step.df.head(9)
    cols = list(disp.columns)[:5]

    groups = []
    if gc in disp.columns:
        col_series = disp[gc]
        if isinstance(col_series, pd.DataFrame):
            col_series = col_series.iloc[:, 0]
        uvals = list(col_series.unique())
        for _, row in disp.iterrows():
            v = row[gc]
            if isinstance(v, pd.Series):
                v = v.iloc[0]
            groups.append(uvals.index(v) % len(GROUP_FG_COLORS))
    else:
        groups = list(range(len(disp)))

    n_groups = len(set(groups))
    th  = "".join(f'<th style="color:{color}">{_esc(c)}</th>' for c in cols)
    trs = ""
    for i, (_, row) in enumerate(disp.iterrows()):
        cells = "".join(f'<td>{_cell_val(row, c, 16)}</td>' for c in cols)
        trs += f'<tr class="row" id="gg{i}">{cells}</tr>'

    g_json  = _json.dumps(groups)
    bg_json = _json.dumps(GROUP_BG_COLORS)
    fg_json = _json.dumps(GROUP_FG_COLORS)

    body = f"""
<div class="kw-lbl" style="color:{color}">GROUP BY — sorting rows into groups</div>
<div style="color:{color};font-size:.76rem;margin-bottom:5px;animation:fadeIn .45s ease">
  Grouping by <code style="background:#1f0a30;border-radius:3px;padding:0 6px;
  color:{color}">{_esc(gb)}</code> → <b>{n_groups} groups</b>
</div>
<div class="mt-wrap">
  <table class="mt"><thead><tr>{th}</tr></thead>
  <tbody>{trs}</tbody></table>
</div>
<div id="gleg" style="display:flex;gap:7px;flex-wrap:wrap;margin-top:6px;opacity:0"></div>
<script>
(function(){{
  const gs={g_json},bgs={bg_json},fgs={fg_json};
  setTimeout(()=>{{
    gs.forEach((g,i)=>{{
      setTimeout(()=>{{
        const r=document.getElementById('gg'+i); if(!r) return;
        r.style.background=bgs[g%bgs.length];
        r.style.color=fgs[g%fgs.length];
      }},i*110);
    }});
  }},600);
  setTimeout(()=>{{
    const leg=document.getElementById('gleg');
    const seen=new Set();
    gs.forEach(g=>{{
      if(seen.has(g)) return; seen.add(g);
      const d=document.createElement('div');
      d.style.cssText=`padding:2px 10px;border-radius:10px;font-size:.66rem;
                       background:${{bgs[g%bgs.length]}};color:${{fgs[g%fgs.length]}}`;
      d.textContent='Group '+(g+1);
      leg.appendChild(d);
    }});
    leg.style.transition='opacity .4s ease';leg.style.opacity='1';
  }},600+gs.length*110+350);
}})();
</script>"""
    return _cinema_base(body, 355)


# ── AGGREGATE (COUNT / SUM / AVG / MAX / MIN) ─────────────────────────────────
def _cin_aggregate(step: AnimStep, sql: str, color: str, kw: str) -> str:
    icons = {"COUNT":"🔢","SUM":"∑","AVG":"≈","MAX":"▲","MIN":"▼"}
    descs = {
        "COUNT": "Counted rows per group",
        "SUM":   "Summed values per group",
        "AVG":   "Averaged values per group",
        "MAX":   "Found max value per group",
        "MIN":   "Found min value per group",
    }
    icon = icons.get(kw, "⊕")
    desc = descs.get(kw, "Aggregated per group")
    dt   = _tbl(step.df, 7, 5, color)
    body = f"""
<div class="kw-lbl" style="color:{color}">{kw} — aggregating groups into single rows</div>
<div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;animation:fadeIn .5s ease">
  <div style="font-size:2.2rem;color:{color};animation:countAnim .9s ease .2s both">{icon}</div>
  <div>
    <div style="color:{color};font-size:.85rem;font-weight:bold">{kw}()</div>
    <div style="color:#aaa;font-size:.7rem">{desc} · {len(step.df)} result row(s)</div>
  </div>
</div>
<div class="mt-wrap" style="animation:mergeIn .7s ease .3s backwards">{dt}</div>"""
    return _cinema_base(body, 320)


# ── HAVING ────────────────────────────────────────────────────────────────────
def _cin_having(step: AnimStep, sql: str, color: str) -> str:
    mh  = re.search(r'\bHAVING\s+(.*?)(?:\bORDER\b|\bLIMIT\b|$)', sql, re.IGNORECASE | re.DOTALL)
    cond = mh.group(1).strip()[:60] if mh else ""
    dt   = _tbl(step.df, 7, 5, color)
    body = f"""
<div class="kw-lbl" style="color:{color}">HAVING — filtering aggregated groups</div>
<div style="color:{color};font-size:.76rem;margin-bottom:5px;animation:fadeIn .45s ease">
  Condition: <code style="background:#1a1f28;border-radius:3px;padding:0 6px;
  color:{color}">{_esc(cond)}</code>
  → <b>{len(step.df)}</b> group(s) pass
</div>
<div class="mt-wrap" style="animation:mergeIn .65s ease .25s backwards">{dt}</div>"""
    return _cinema_base(body, 300)


# ── SELECT columns ────────────────────────────────────────────────────────────
def _cin_select(step: AnimStep, sql: str, color: str) -> str:
    cols = list(step.df.columns)[:6]
    th   = "".join(
        f'<th id="sh{i}" style="transition:all .4s ease;color:{color}">{_esc(c)}</th>'
        for i, c in enumerate(cols)
    )
    trs  = ""
    for i, (_, row) in enumerate(step.df.head(6).iterrows()):
        cells = "".join(f'<td>{_cell_val(row, c, 16)}</td>' for c in cols)
        trs += (f'<tr class="row" style="animation:rowIn .28s ease {i*.07:.2f}s '
                f'forwards;opacity:0">{cells}</tr>')
    n = len(cols)
    body = f"""
<div class="kw-lbl" style="color:{color}">SELECT — choosing output columns</div>
<div style="color:{color};font-size:.76rem;margin-bottom:5px;animation:fadeIn .45s ease">
  {" · ".join(f'<b>{_esc(c)}</b>' for c in cols)}
</div>
<div class="mt-wrap">
  <div id="spotlight" style="height:2px;width:0;background:{color};
       border-radius:2px;margin-bottom:-2px;transition:width .8s ease"></div>
  <table class="mt"><thead><tr>{th}</tr></thead>
  <tbody>{trs}</tbody></table>
</div>
<script>
(function(){{
  const C='{color}',N={n};
  setTimeout(()=>{{document.getElementById('spotlight').style.width='100%';}},400);
  for(let i=0;i<N;i++){{
    setTimeout(()=>{{
      const h=document.getElementById('sh'+i); if(!h) return;
      h.style.background='rgba(100,181,246,.22)';
      h.style.boxShadow='0 0 10px '+C;
      setTimeout(()=>{{h.style.background='';h.style.boxShadow='';}},500);
    }},700+i*200);
  }}
}})();
</script>"""
    return _cinema_base(body, 330)


# ── DISTINCT ──────────────────────────────────────────────────────────────────
def _cin_distinct(step: AnimStep, sql: str, color: str) -> str:
    dt   = _tbl(step.df, 7, 5, color)
    body = f"""
<div class="kw-lbl" style="color:{color}">DISTINCT — removing duplicate rows</div>
<div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;animation:fadeIn .5s ease">
  <div style="font-size:2rem;color:{color};animation:countAnim .8s ease .2s both">⊖</div>
  <div>
    <div style="color:{color};font-size:.84rem;font-weight:bold">DISTINCT</div>
    <div style="color:#aaa;font-size:.7rem">{len(step.df)} unique rows remain after deduplication</div>
  </div>
</div>
<div class="mt-wrap" style="animation:mergeIn .7s ease .3s backwards">{dt}</div>"""
    return _cinema_base(body, 320)


# ── ORDER BY ──────────────────────────────────────────────────────────────────
def _cin_orderby(step: AnimStep, sql: str, color: str) -> str:
    mo  = re.search(r'\bORDER\s+BY\s+(.*?)(?:\bLIMIT\b|$)', sql, re.IGNORECASE | re.DOTALL)
    ob  = mo.group(1).strip()[:50] if mo else ""
    arr = "▼ DESC" if "desc" in ob.lower() else "▲ ASC"

    disp = step.df.head(8)
    cols = list(disp.columns)[:4]
    th   = f'<th style="color:#555;font-size:.62rem">#</th>' + \
           "".join(f'<th style="color:{color}">{_esc(c)}</th>' for c in cols)
    trs  = ""
    for i, (_, row) in enumerate(disp.iterrows()):
        cells = "".join(f'<td>{_cell_val(row, c, 16)}</td>' for c in cols)
        trs += (f'<tr class="row" style="animation:rowIn .28s ease {i*.07:.2f}s '
                f'forwards;opacity:0">'
                f'<td style="color:#555;font-size:.68rem">{i+1}</td>{cells}</tr>')

    body = f"""
<div class="kw-lbl" style="color:{color}">ORDER BY — sorting the result</div>
<div style="color:{color};font-size:.76rem;margin-bottom:5px;animation:fadeIn .45s ease">
  Sorted by <code style="background:#0a1f2e;border-radius:3px;padding:0 6px;
  color:{color}">{_esc(ob)}</code>
  <span style="color:#555;font-size:.68rem;margin-left:8px">{arr}</span>
</div>
<div class="mt-wrap">
  <div id="sortbar" style="height:2px;width:0;background:{color};
       border-radius:2px;margin-bottom:-2px;transition:width .8s ease .3s"></div>
  <table class="mt"><thead><tr>{th}</tr></thead>
  <tbody>{trs}</tbody></table>
</div>
<script>
setTimeout(()=>{{document.getElementById('sortbar').style.width='100%';}},200);
setTimeout(()=>{{
  document.querySelectorAll('.row').forEach((r,i)=>{{
    r.style.transition='background .3s ease';
    r.style.background='rgba(77,208,225,.14)';
    setTimeout(()=>{{r.style.background='';}},350+i*40);
  }});
}},1050);
</script>"""
    return _cinema_base(body, 340)


# ── LIMIT ─────────────────────────────────────────────────────────────────────
def _cin_limit(step: AnimStep, sql: str, color: str) -> str:
    ml  = re.search(r'\bLIMIT\s+(\d+)', sql, re.IGNORECASE)
    lim = int(ml.group(1)) if ml else len(step.df)

    cols = list(step.df.columns)[:4]
    th   = f'<th style="color:#555;font-size:.62rem">#</th>' + \
           "".join(f'<th style="color:{color}">{_esc(c)}</th>' for c in cols)

    kept_trs = ""
    for i, (_, row) in enumerate(step.df.head(min(lim, 7)).iterrows()):
        cells = "".join(f'<td>{_cell_val(row, c, 16)}</td>' for c in cols)
        kept_trs += (
            f'<tr class="row kept" style="animation:rowIn .28s ease {i*.07:.2f}s '
            f'forwards;opacity:0">'
            f'<td style="color:#555;font-size:.68rem">{i+1}</td>{cells}</tr>'
        )

    # Simulated "cut" ghost rows
    cut_trs = ""
    for i in range(min(3, 8 - min(lim, 7))):
        cells = "".join(f'<td style="color:#2a2a2a">···</td>' for _ in cols)
        cut_trs += (
            f'<tr class="row cut" id="cut{i}" style="opacity:.35">'
            f'<td style="color:#2a2a2a;font-size:.68rem">{lim+i+1}</td>{cells}</tr>'
        )

    body = f"""
<div class="kw-lbl" style="color:{color}">LIMIT — keeping only the top rows</div>
<div style="color:{color};font-size:.76rem;margin-bottom:5px;animation:fadeIn .45s ease">
  Keep first <b>{lim}</b> row(s) · discard the rest
</div>
<div class="mt-wrap">
  <table class="mt"><thead><tr>{th}</tr></thead>
  <tbody>
    {kept_trs}
    <tr id="cutrow" style="opacity:0"><td colspan="{len(cols)+1}" style="padding:0">
      <div id="cutbar" style="height:2.5px;width:0;background:{color};
           border-radius:2px;transition:width .85s ease"></div>
    </td></tr>
    {cut_trs}
  </tbody></table>
</div>
<script>
setTimeout(()=>{{
  const cr=document.getElementById('cutrow');
  cr.style.transition='opacity .3s ease';cr.style.opacity='1';
  document.getElementById('cutbar').style.width='100%';
  setTimeout(()=>{{
    document.querySelectorAll('.cut').forEach(r=>{{
      r.style.transition='all .55s ease';
      r.style.opacity='0';r.style.transform='translateX(40px)';
    }});
  }},900);
}},750);
</script>"""
    return _cinema_base(body, 320)


# ── Fallback ──────────────────────────────────────────────────────────────────
def _cin_default(step: AnimStep, color: str) -> str:
    dt   = _tbl(step.df, 7, 5, color)
    body = f"""
<div class="kw-lbl" style="color:{color}">{step.keyword} — {_esc(step.title)}</div>
<div class="mt-wrap" style="animation:fadeIn .6s ease .15s backwards">{dt}</div>"""
    return _cinema_base(body, 300)


# ── Public dispatcher ─────────────────────────────────────────────────────────

def render_cinematic_html(step: AnimStep, sql: str, all_tables: dict) -> str:
    """
    Return a self-contained HTML document (for st.components.v1.html) that
    plays a cinematic animation for the given SQL step.
    """
    kw    = step.keyword
    color = KW_COLORS.get(kw, "#c9d1d9")

    if   kw == "FROM":    return _cin_from(step, sql, all_tables, color)
    elif kw == "JOIN":    return _cin_join(step, sql, all_tables, color)
    elif kw == "ON":      return _cin_on(step, sql, color)
    elif kw == "WHERE":   return _cin_where(step, sql, all_tables, color)
    elif kw == "GROUP BY":return _cin_groupby(step, sql, color)
    elif kw in ("COUNT","SUM","AVG","MAX","MIN"):
                          return _cin_aggregate(step, sql, color, kw)
    elif kw == "HAVING":  return _cin_having(step, sql, color)
    elif kw == "SELECT":  return _cin_select(step, sql, color)
    elif kw == "DISTINCT":return _cin_distinct(step, sql, color)
    elif kw == "ORDER BY":return _cin_orderby(step, sql, color)
    elif kw == "LIMIT":   return _cin_limit(step, sql, color)
    else:                 return _cin_default(step, color)
