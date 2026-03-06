"""
Build the Sparta dashboard HTML for the local app.

It embeds the latest CSV data into a single HTML file so the page can work both
as a plain file and when served through the local app server.

Run:
    python build_dashboard.py
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd


TEAM_CONFIGS = {
    "a": {
        "label": "Sparta Prague A",
        "prefix": "sparta_a",
        "season_max_minutes": 2790,
    },
    "b": {
        "label": "Sparta Prague B",
        "prefix": "sparta_b",
        "season_max_minutes": 2790,
    },
    "u19": {
        "label": "Sparta Prague U19",
        "prefix": "sparta_u19",
        "season_max_minutes": 2790,
    },
}


def simplify_position(p: str) -> str:
    p_l = (p or "").lower()
    if "keeper" in p_l:
        return "GK"
    if "forward" in p_l or "striker" in p_l:
        return "ST"
    if "left midfield" in p_l or "left-midfield" in p_l:
        return "WB"
    if "wing" in p_l:
        return "W"
    if "back" in p_l:
        if "centre" in p_l or "center" in p_l:
            return "CB"
        return "WB"
    if "midfield" in p_l:
        return "CM"
    return "Other"


def load_period(csv_path: Path, max_minutes: int) -> Optional[List[dict]]:
    if not csv_path.exists():
        return None
    df = pd.read_csv(csv_path)
    if "Minutes" in df.columns and "Total Minutes" not in df.columns:
        df = df.rename(columns={"Minutes": "Total Minutes"})
    if "Position" not in df.columns and "PositionRaw" in df.columns:
        df["Position"] = df["PositionRaw"].apply(simplify_position)
    df["Age"] = pd.to_numeric(df.get("Age"), errors="coerce")
    df["Total Minutes"] = pd.to_numeric(df.get("Total Minutes"), errors="coerce").fillna(0)
    df["Pct"] = (df["Total Minutes"] / max_minutes * 100).round(2)
    df = df[df["Player"].notna()]

    rows: List[dict] = []
    for _, row in df.iterrows():
        rows.append(
            {
                "player": str(row.get("Player", "")).strip(),
                "age": float(row.get("Age")) if pd.notna(row.get("Age")) else None,
                "position": str(row.get("Position", "Other")),
                "position_raw": str(row.get("PositionRaw", "")),
                "minutes": int(row.get("Total Minutes", 0)),
                "pct": float(row.get("Pct", 0.0)),
            }
        )
    return rows


def build_data(root: Path) -> dict:
    teams: Dict[str, dict] = {}
    for key, info in TEAM_CONFIGS.items():
        prefix = info["prefix"]
        season_max = int(info["season_max_minutes"])
        periods: Dict[str, dict] = {}

        season_csv = root / f"transfermarkt_{prefix}_minutes.csv"
        season_rows = load_period(season_csv, season_max)
        if season_rows:
            periods["season"] = {
                "label": "Full season",
                "max_minutes": season_max,
                "rows": season_rows,
            }

        for n in (4, 6):
            max_minutes = n * 90
            last_csv = root / f"transfermarkt_{prefix}_last{n}_active.csv"
            last_rows = load_period(last_csv, max_minutes)
            if last_rows:
                periods[f"last{n}"] = {
                    "label": f"Last {n}",
                    "max_minutes": max_minutes,
                    "rows": last_rows,
                }

        if periods:
            teams[key] = {
                "label": info["label"],
                "prefix": prefix,
                "season_max_minutes": season_max,
                "periods": periods,
            }

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "teams": teams,
    }


def build_html(data: dict) -> str:
    data_json = json.dumps(data, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>AC Sparta Teams Playing Minutes</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Work+Sans:wght@400;500;600&display=swap" rel="stylesheet">
    <style>
      :root {{
        --bg: #110000;
        --panel: rgba(30, 0, 0, 0.92);
        --border: rgba(255, 210, 120, 0.15);
        --gold: #f0c96a;
        --muted: #b58f3b;
        --accent: #f85f5f;
        --accent2: #f5c94f;
        --accent3: #6ff2a6;
        --text: #f6e7c6;
        --shadow: 0 18px 40px rgba(0, 0, 0, 0.45);
      }}
      * {{
        box-sizing: border-box;
      }}
      body {{
        margin: 0;
        font-family: "Work Sans", "Segoe UI", sans-serif;
        background:
          radial-gradient(circle at 10% 10%, rgba(248, 95, 95, 0.18), transparent 40%),
          radial-gradient(circle at 90% 20%, rgba(111, 242, 166, 0.12), transparent 45%),
          radial-gradient(circle at 30% 80%, rgba(245, 201, 79, 0.12), transparent 40%),
          linear-gradient(160deg, #160000 0%, #090000 60%, #0c0000 100%);
        color: var(--text);
        min-height: 100vh;
      }}
      header {{
        padding: 32px 24px 10px;
        position: sticky;
        top: 0;
        z-index: 10;
        backdrop-filter: blur(10px);
        background: linear-gradient(180deg, rgba(12, 0, 0, 0.92) 0%, rgba(12, 0, 0, 0.6) 100%);
        border-bottom: 1px solid rgba(255, 255, 255, 0.05);
      }}
      .hero {{
        display: grid;
        grid-template-columns: 1.3fr 1fr;
        gap: 16px;
        align-items: center;
      }}
      h1 {{
        margin: 0 0 8px 0;
        font-family: "Space Grotesk", sans-serif;
        font-size: 30px;
        letter-spacing: 0.6px;
        text-transform: uppercase;
      }}
      .subtitle {{
        color: var(--muted);
        font-size: 13px;
        line-height: 1.6;
        max-width: 520px;
      }}
      .chips {{
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        justify-content: flex-end;
      }}
      .chip {{
        padding: 6px 10px;
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: 0.6px;
        border-radius: 999px;
        border: 1px solid var(--border);
        background: rgba(26, 0, 0, 0.7);
      }}
      .controls {{
        display: flex;
        flex-wrap: wrap;
        gap: 12px;
        padding: 18px 24px 6px;
      }}
      .control {{
        background: var(--panel);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 10px 12px;
        min-width: 200px;
        box-shadow: var(--shadow);
      }}
      label {{
        display: block;
        font-size: 12px;
        color: var(--muted);
        margin-bottom: 4px;
        letter-spacing: 0.4px;
      }}
      select {{
        width: 100%;
        padding: 8px;
        border-radius: 6px;
        border: 1px solid rgba(255, 255, 255, 0.08);
        background: #130000;
        color: var(--text);
      }}
      input[type="text"] {{
        width: 100%;
        padding: 8px;
        border-radius: 6px;
        border: 1px solid rgba(255, 255, 255, 0.08);
        background: #130000;
        color: var(--text);
      }}
      .toggle {{
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 12px;
        color: var(--muted);
      }}
      .toggle input {{
        accent-color: var(--accent2);
      }}
      main {{
        padding: 8px 24px 40px;
      }}
      .grid {{
        display: grid;
        grid-template-columns: minmax(0, 1.35fr) minmax(0, 0.75fr);
        gap: 18px;
        align-items: start;
      }}
      .chart-card {{
        background: rgba(26, 0, 0, 0.85);
        border: 1px solid var(--border);
        border-radius: 18px;
        padding: 16px;
        box-shadow: var(--shadow);
        position: relative;
        overflow: hidden;
      }}
      .chart-card::after {{
        content: "";
        position: absolute;
        inset: 0;
        background: linear-gradient(120deg, rgba(255, 255, 255, 0.05), transparent 50%);
        pointer-events: none;
      }}
      .chart-card img {{
        width: 100%;
        height: auto;
        border-radius: 10px;
        border: 1px solid rgba(255, 255, 255, 0.06);
        display: block;
      }}
      .table-wrap {{
        margin-top: 18px;
        border: 1px solid var(--border);
        border-radius: 14px;
        overflow: hidden;
        background: rgba(24, 0, 0, 0.9);
        box-shadow: var(--shadow);
      }}
      table {{
        width: 100%;
        border-collapse: collapse;
        font-size: 13px;
      }}
      thead {{
        background: rgba(33, 0, 0, 0.95);
        position: sticky;
        top: 0;
      }}
      th, td {{
        padding: 8px 10px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.05);
        text-align: left;
      }}
      th {{
        color: #f5d676;
        font-weight: 600;
        font-size: 12px;
        letter-spacing: 0.4px;
        text-transform: uppercase;
      }}
      tbody tr:nth-child(even) {{
        background: rgba(20, 0, 0, 0.7);
      }}
      tbody tr:hover {{
        background: rgba(50, 0, 0, 0.8);
      }}
      .note {{
        margin-top: 8px;
        font-size: 12px;
        color: var(--muted);
      }}
      .stats {{
        display: grid;
        gap: 12px;
      }}
      .stat-card {{
        padding: 14px;
        border-radius: 14px;
        border: 1px solid var(--border);
        background: rgba(20, 0, 0, 0.85);
        box-shadow: var(--shadow);
      }}
      .stat-title {{
        font-size: 11px;
        color: var(--muted);
        text-transform: uppercase;
        letter-spacing: 0.6px;
      }}
      .stat-value {{
        font-family: "Space Grotesk", sans-serif;
        font-size: 20px;
        margin-top: 6px;
      }}
      .stat-list {{
        margin: 6px 0 0 0;
        padding: 0;
        list-style: none;
        font-size: 12px;
        color: var(--muted);
      }}
      .actions {{
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        margin-top: 8px;
      }}
      .btn {{
        padding: 8px 10px;
        border-radius: 8px;
        border: 1px solid var(--border);
        background: rgba(30, 0, 0, 0.8);
        color: var(--text);
        font-size: 12px;
        text-decoration: none;
        cursor: pointer;
      }}
      .btn:hover {{
        border-color: rgba(255, 255, 255, 0.2);
      }}
      .legend {{
        font-size: 12px;
        color: var(--muted);
        line-height: 1.5;
      }}
      .swatch {{
        display: inline-block;
        width: 10px;
        height: 10px;
        border-radius: 999px;
        margin-right: 6px;
        border: 1px solid rgba(255, 255, 255, 0.3);
      }}
      .swatch-red {{
        background: #d14b4b;
      }}
      .swatch-yellow {{
        background: #f1c85b;
      }}
      .swatch-green {{
        background: #4fd08a;
      }}
      @media (max-width: 980px) {{
        .hero {{
          grid-template-columns: 1fr;
        }}
        .chips {{
          justify-content: flex-start;
        }}
        .grid {{
          grid-template-columns: 1fr;
        }}
      }}
    </style>
  </head>
  <body>
    <header>
      <div class="hero">
        <div>
          <h1>AC Sparta Teams Playing Minutes</h1>
          <div class="subtitle">
            Track usage trends across Sparta A, B, and U19. Compare the last period against full-season baselines and surface shifts at a glance.
          </div>
        </div>
        <div class="chips">
          <div class="chip">Updated <span id="updated-at"></span></div>
          <div class="chip" id="team-chip">Team: -</div>
          <div class="chip" id="period-chip">Period: -</div>
        </div>
      </div>
    </header>
    <div class="controls">
      <div class="control">
        <label for="team-select">Team</label>
        <select id="team-select"></select>
      </div>
      <div class="control">
        <label for="period-select">Period</label>
        <select id="period-select"></select>
      </div>
      <div class="control">
        <label for="compare-toggle">Chart Mode</label>
        <div class="toggle">
          <input type="checkbox" id="compare-toggle" checked />
          <span>Comparison vs season</span>
        </div>
      </div>
      <div class="control">
        <label for="search-input">Search player</label>
        <input id="search-input" type="text" placeholder="Type a player name" />
      </div>
      <div class="control">
        <label for="sort-select">Sort</label>
        <select id="sort-select">
          <option value="minutes-desc">Minutes (desc)</option>
          <option value="minutes-asc">Minutes (asc)</option>
          <option value="delta-desc">Delta pct (desc)</option>
          <option value="delta-asc">Delta pct (asc)</option>
          <option value="age-asc">Age (asc)</option>
          <option value="age-desc">Age (desc)</option>
        </select>
      </div>
      <div class="control">
        <label>Filters</label>
        <div class="toggle">
          <input type="checkbox" id="active-only" />
          <span>Active only</span>
        </div>
      </div>
    </div>
    <main>
      <div class="grid">
        <section class="chart-card">
          <img id="chart-image" alt="Minutes visualization" />
          <div class="note" id="chart-note"></div>
        </section>
        <aside class="stats">
          <div class="stat-card">
            <div class="stat-title">Active players</div>
            <div class="stat-value" id="stat-active">-</div>
            <ul class="stat-list">
              <li>Total period minutes: <span id="stat-minutes">-</span></li>
              <li>Average age: <span id="stat-age">-</span></li>
              <li>Average period pct: <span id="stat-pct">-</span></li>
            </ul>
          </div>
          <div class="stat-card">
            <div class="stat-title">Top movement vs season</div>
            <ul class="stat-list">
              <li>Most up: <span id="stat-up">-</span></li>
              <li>Most down: <span id="stat-down">-</span></li>
            </ul>
            <div class="legend" id="legend-note"></div>
          </div>
          <div class="stat-card">
            <div class="stat-title">Legend</div>
            <div class="legend">
              <div><span class="swatch swatch-red"></span>Lower vs season</div>
              <div><span class="swatch swatch-yellow"></span>Similar vs season</div>
              <div><span class="swatch swatch-green"></span>Higher vs season</div>
              <div>Markers: ● &lt;60% | ▲ ≥60%</div>
              <div>Season baseline: hollow ●</div>
              <div>Size = minutes % bands</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-title">Actions</div>
            <div class="actions">
              <button class="btn" id="download-csv">Download table CSV</button>
              <button class="btn" id="refresh-data">Refresh weekly data</button>
            </div>
            <div class="note" id="refresh-note">App refresh endpoint not detected.</div>
          </div>
        </aside>
      </div>
      <section class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Player</th>
              <th>Pos</th>
              <th>Age</th>
              <th>Period Min</th>
              <th>Period %</th>
              <th>Season Min</th>
              <th>Season %</th>
              <th>Delta %</th>
            </tr>
          </thead>
          <tbody id="minutes-table"></tbody>
        </table>
      </section>
    </main>

    <script id="data" type="application/json">{data_json}</script>
    <script>
      const data = JSON.parse(document.getElementById("data").textContent);
      const teamSelect = document.getElementById("team-select");
      const periodSelect = document.getElementById("period-select");
      const tableBody = document.getElementById("minutes-table");
      const chartImage = document.getElementById("chart-image");
      const chartNote = document.getElementById("chart-note");
      const updatedAt = document.getElementById("updated-at");
      const teamChip = document.getElementById("team-chip");
      const periodChip = document.getElementById("period-chip");
      const compareToggle = document.getElementById("compare-toggle");
      const searchInput = document.getElementById("search-input");
      const sortSelect = document.getElementById("sort-select");
      const activeOnlyToggle = document.getElementById("active-only");
      const statActive = document.getElementById("stat-active");
      const statMinutes = document.getElementById("stat-minutes");
      const statAge = document.getElementById("stat-age");
      const statPct = document.getElementById("stat-pct");
      const statUp = document.getElementById("stat-up");
      const statDown = document.getElementById("stat-down");
      const legendNote = document.getElementById("legend-note");
      const downloadCsv = document.getElementById("download-csv");
      const refreshButton = document.getElementById("refresh-data");
      const refreshNote = document.getElementById("refresh-note");

      updatedAt.textContent = data.generated_at.replace("T", " ");

      function imageFor(prefix, periodKey, comparison) {{
        if (periodKey === "season") {{
          return `${{prefix}}_minutes_age_full_season.png`;
        }}
        return comparison
          ? `${{prefix}}_minutes_age_${{periodKey}}_vs_season_rdylgn.png`
          : `${{prefix}}_minutes_age_${{periodKey}}_active.png`;
      }}

      function formatPct(val) {{
        if (val === null || val === undefined || Number.isNaN(val)) return "-";
        return `${{val.toFixed(1)}}%`;
      }}

      function formatDelta(val) {{
        if (val === null || val === undefined || Number.isNaN(val)) return "-";
        const sign = val >= 0 ? "+" : "";
        return `${{sign}}${{val.toFixed(1)}} pp`;
      }}

      function buildTeamOptions() {{
        teamSelect.innerHTML = "";
        Object.entries(data.teams).forEach(([key, team]) => {{
          const opt = document.createElement("option");
          opt.value = key;
          opt.textContent = team.label;
          teamSelect.appendChild(opt);
        }});
      }}

      function buildPeriodOptions(teamKey) {{
        periodSelect.innerHTML = "";
        const team = data.teams[teamKey];
        if (!team) return;
        Object.entries(team.periods).forEach(([key, period]) => {{
          const opt = document.createElement("option");
          opt.value = key;
          opt.textContent = period.label;
          periodSelect.appendChild(opt);
        }});
      }}

      function render() {{
        const teamKey = teamSelect.value;
        const periodKey = periodSelect.value;
        const team = data.teams[teamKey];
        if (!team) return;
        const period = team.periods[periodKey];
        const season = team.periods["season"];
        const comparisonOn = compareToggle.checked && periodKey !== "season";

        teamChip.textContent = `Team: ${{team.label}}`;
        periodChip.textContent = `Period: ${{period?.label || "season"}}`;

        chartImage.src = imageFor(team.prefix, periodKey, comparisonOn);
        chartNote.textContent = periodKey === "season"
          ? "Full season visualization."
          : comparisonOn
            ? `Period comparison (RdYlGn vs season). Period max minutes: ${{period.max_minutes}}.`
            : `Period only view. Period max minutes: ${{period.max_minutes}}.`;
        legendNote.textContent = comparisonOn
          ? "RdYlGn colors show change vs season baseline."
          : "Comparison colors hidden. Toggle comparison to see change vs season.";

        const seasonMap = new Map();
        if (season) {{
          season.rows.forEach(row => {{
            seasonMap.set(row.player, row);
          }});
        }}

        let rows = (period?.rows || []).map(row => {{
          const s = seasonMap.get(row.player) || {{ minutes: 0, pct: 0 }};
          return {{
            player: row.player,
            position: row.position,
            age: row.age,
            minutes: row.minutes,
            pct: row.pct,
            seasonMinutes: s.minutes,
            seasonPct: s.pct,
            deltaPct: row.pct - s.pct,
          }};
        }});

        const query = (searchInput.value || "").toLowerCase().trim();
        if (query) {{
          rows = rows.filter(r => r.player.toLowerCase().includes(query));
        }}
        if (activeOnlyToggle.checked) {{
          rows = rows.filter(r => r.minutes > 0);
        }}

        const sorter = sortSelect.value;
        rows.sort((a, b) => {{
          if (sorter === "minutes-asc") return a.minutes - b.minutes;
          if (sorter === "minutes-desc") return b.minutes - a.minutes;
          if (sorter === "delta-asc") return (a.deltaPct || 0) - (b.deltaPct || 0);
          if (sorter === "delta-desc") return (b.deltaPct || 0) - (a.deltaPct || 0);
          if (sorter === "age-asc") return (a.age || 0) - (b.age || 0);
          if (sorter === "age-desc") return (b.age || 0) - (a.age || 0);
          return b.minutes - a.minutes;
        }});

        const activePlayers = rows.filter(r => r.minutes > 0).length;
        const totalMinutes = rows.reduce((sum, r) => sum + r.minutes, 0);
        const avgAge =
          rows.length ? rows.reduce((sum, r) => sum + (r.age || 0), 0) / rows.length : 0;
        const avgPct =
          rows.length ? rows.reduce((sum, r) => sum + (r.pct || 0), 0) / rows.length : 0;
        const sortedByDelta = [...rows].sort((a, b) => (b.deltaPct || 0) - (a.deltaPct || 0));

        statActive.textContent = activePlayers.toString();
        statMinutes.textContent = totalMinutes.toString();
        statAge.textContent = rows.length ? avgAge.toFixed(1) : "-";
        statPct.textContent = rows.length ? `${{avgPct.toFixed(1)}}%` : "-";
        statUp.textContent = sortedByDelta.length
          ? `${{sortedByDelta[0].player}} (${{formatDelta(sortedByDelta[0].deltaPct)}})`
          : "-";
        statDown.textContent = sortedByDelta.length
          ? `${{sortedByDelta[sortedByDelta.length - 1].player}} (${{formatDelta(sortedByDelta[sortedByDelta.length - 1].deltaPct)}})`
          : "-";

        tableBody.innerHTML = "";
        rows.forEach(r => {{
          const tr = document.createElement("tr");
          tr.innerHTML = `
            <td>${{r.player}}</td>
            <td>${{r.position}}</td>
            <td>${{r.age ?? "-"}}</td>
            <td>${{r.minutes}}</td>
            <td>${{formatPct(r.pct)}}</td>
            <td>${{r.seasonMinutes}}</td>
            <td>${{formatPct(r.seasonPct)}}</td>
            <td>${{formatDelta(r.deltaPct)}}</td>
          `;
          tableBody.appendChild(tr);
        }});

        downloadCsv.onclick = () => {{
          const headers = ["Player","Position","Age","Period Minutes","Period %","Season Minutes","Season %","Delta %"];
          const csvRows = [headers.join(",")];
          rows.forEach(r => {{
            const values = [
              r.player,
              r.position,
              r.age ?? "",
              r.minutes,
              r.pct.toFixed(2),
              r.seasonMinutes,
              r.seasonPct.toFixed(2),
              (r.deltaPct || 0).toFixed(2),
            ];
            csvRows.push(values.map(v => `"${{String(v).replace(/\"/g, '\"\"')}}\"`).join(","));
          }});
          const blob = new Blob([csvRows.join("\\n")], {{ type: "text/csv;charset=utf-8;" }});
          const link = document.createElement("a");
          link.href = URL.createObjectURL(blob);
          link.download = `${{team.prefix}}_${{periodKey}}_table.csv`;
          link.click();
        }};
      }}

      async function loadAppStatus() {{
        if (!window.location.protocol.startsWith("http")) {{
          refreshButton.disabled = true;
          refreshNote.textContent = "Open this page through the local app to use weekly refresh.";
          return;
        }}
        try {{
          const response = await fetch("/api/status");
          if (!response.ok) throw new Error(`HTTP ${{response.status}}`);
          const payload = await response.json();
          const refreshedAt = payload.last_refresh_at
            ? payload.last_refresh_at.replace("T", " ")
            : data.generated_at.replace("T", " ");
          refreshNote.textContent =
            payload.last_refresh_status === "success"
              ? `App connected. Last successful refresh: ${{refreshedAt}}`
              : payload.last_refresh_status === "current-assets"
                ? `App connected. Current generated assets loaded from ${{refreshedAt}}`
                : `App connected. Last refresh status: ${{payload.last_refresh_status || "unknown"}}`;
          refreshButton.disabled = false;
        }} catch (error) {{
          refreshButton.disabled = true;
          refreshNote.textContent = "Open this page through the local app to use weekly refresh.";
        }}
      }}

      refreshButton.addEventListener("click", async () => {{
        refreshButton.disabled = true;
        const previousLabel = refreshButton.textContent;
        refreshButton.textContent = "Refreshing...";
        refreshNote.textContent = "Running full weekly rebuild for A, B, and U19.";
        try {{
          const response = await fetch("/api/refresh", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
          }});
          const payload = await response.json();
          if (!response.ok) {{
            throw new Error(payload.error || `HTTP ${{response.status}}`);
          }}
          refreshNote.textContent = `Refresh complete at ${{payload.last_refresh_at.replace("T", " ")}}. Reloading page.`;
          window.setTimeout(() => window.location.reload(), 900);
        }} catch (error) {{
          refreshNote.textContent = `Refresh failed: ${{error.message}}`;
          refreshButton.disabled = false;
          refreshButton.textContent = previousLabel;
        }}
      }});

      buildTeamOptions();
      const firstTeamKey = teamSelect.value || Object.keys(data.teams)[0];
      teamSelect.value = firstTeamKey;
      buildPeriodOptions(firstTeamKey);
      periodSelect.value = periodSelect.value || "season";
      render();
      loadAppStatus();

      teamSelect.addEventListener("change", () => {{
        buildPeriodOptions(teamSelect.value);
        periodSelect.value = periodSelect.value || "season";
        render();
      }});

      periodSelect.addEventListener("change", render);
      compareToggle.addEventListener("change", render);
      searchInput.addEventListener("input", render);
      sortSelect.addEventListener("change", render);
      activeOnlyToggle.addEventListener("change", render);
    </script>
  </body>
</html>
"""


def main() -> None:
    root = Path(__file__).resolve().parent
    data = build_data(root)
    if not data["teams"]:
        raise RuntimeError("No team data found. Run the scraping/visual pipeline first.")
    html = build_html(data)
    out_path = root / "dashboard.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
