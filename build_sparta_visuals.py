"""
Build a complete Sparta visualization pack:
1) Full season
2) Last N matches (active players only)
3) Last N vs season comparison (RdYlGn delta)

Run:
    python build_sparta_visuals.py --teams a,b,u19 --matches 4
    python build_sparta_visuals.py --teams a,b,u19 --matches 6
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

import pandas as pd

TEAM_CONFIGS = {
    "a": {
        "slug": "ac-sparta-prague",
        "id": 197,
        "label": "Sparta Prague A",
        "prefix": "sparta_a",
        "manual_overrides": "on",
    },
    "b": {
        "slug": "ac-sparta-prag-b",
        "id": 6483,
        "label": "Sparta Prague B",
        "prefix": "sparta_b",
        "manual_overrides": "off",
    },
    "u19": {
        "slug": "ac-sparta-prag-u19",
        "id": 12795,
        "label": "Sparta Prague U19",
        "prefix": "sparta_u19",
        "manual_overrides": "off",
    },
}


def run_cmd(cmd: list[str], cwd: Path, env: dict[str, str]) -> None:
    print("> " + " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, env=env, check=True)


def filter_active_players(input_csv: Path, output_csv: Path) -> int:
    df = pd.read_csv(input_csv)
    minutes_col = "Minutes" if "Minutes" in df.columns else "Total Minutes"
    df[minutes_col] = pd.to_numeric(df[minutes_col], errors="coerce").fillna(0)
    active = df[df[minutes_col] > 0].copy()
    active.to_csv(output_csv, index=False)
    return len(active)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build full/last-N/comparison Sparta visuals.")
    parser.add_argument(
        "--teams",
        default="a,b,u19",
        help="Comma-separated team aliases: a, b, u19",
    )
    parser.add_argument("--matches", type=int, default=4, help="Last N matches (e.g. 4 or 6)")
    parser.add_argument("--season", type=int, default=2025, help="Transfermarkt season id")
    parser.add_argument("--timeout", type=int, default=25, help="HTTP timeout in seconds")
    parser.add_argument(
        "--season-max-minutes",
        type=int,
        default=2790,
        help="Season denominator for percent scaling",
    )
    parser.add_argument(
        "--delta-range",
        type=float,
        default=20.0,
        help="RdYlGn delta range in percentage points (+/- range)",
    )
    parser.add_argument(
        "--season-alpha",
        type=float,
        default=0.22,
        help="Alpha for season baseline overlay in comparison chart",
    )
    return parser.parse_args()


def parse_team_aliases(teams_arg: str) -> List[str]:
    aliases = [t.strip().lower() for t in teams_arg.split(",") if t.strip()]
    if not aliases:
        raise ValueError("No teams selected. Use --teams with one or more of: a,b,u19")
    invalid = [t for t in aliases if t not in TEAM_CONFIGS]
    if invalid:
        raise ValueError(f"Invalid team alias(es): {invalid}. Allowed: a,b,u19")
    return aliases


def build_for_team(
    team: Dict[str, object],
    args: argparse.Namespace,
    root: Path,
) -> list[Path]:
    label = str(team["label"])
    prefix = str(team["prefix"])
    team_slug = str(team["slug"])
    team_id = int(team["id"])
    manual_overrides = str(team["manual_overrides"])

    full_csv = root / f"transfermarkt_{prefix}_minutes.csv"
    last_csv = root / f"transfermarkt_{prefix}_last{args.matches}.csv"
    last_active_csv = root / f"transfermarkt_{prefix}_last{args.matches}_active.csv"

    full_png = root / f"{prefix}_minutes_age_full_season.png"
    last_png = root / f"{prefix}_minutes_age_last{args.matches}_active.png"
    compare_png = root / f"{prefix}_minutes_age_last{args.matches}_vs_season_rdylgn.png"

    full_title = f"{label} | Peak-Age | Ranges & Minutes"
    last_title = f"{label} | Last {args.matches} | Peak-Age | Ranges & Minutes"
    cmp_title = f"{label} | Last {args.matches} vs Season | Peak-Age | Ranges & Minutes"

    print(f"\n=== Building visuals for {label} ===")
    env = os.environ.copy()
    env["MPLBACKEND"] = "Agg"
    mplconfig = root / ".mplconfig"
    mplconfig.mkdir(exist_ok=True)
    env["MPLCONFIGDIR"] = str(mplconfig)
    deps = root / ".deps"
    if deps.exists():
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{deps}{os.pathsep}{existing}" if existing else str(deps)

    # 1) Fresh full-season scrape + full-season chart
    run_cmd(
        [
            sys.executable,
            "sparta_minutes_scrape.py",
            "--team-slug",
            team_slug,
            "--team-id",
            str(team_id),
            "--season",
            str(args.season),
            "--output",
            str(full_csv),
            "--timeout",
            str(args.timeout),
        ],
        cwd=root,
        env=env,
    )
    run_cmd(
        [
            sys.executable,
            "plot_minutes_from_csv.py",
            "--csv",
            str(full_csv),
            "--out",
            str(full_png),
            "--max-minutes",
            str(args.season_max_minutes),
            "--color-mode",
            "status",
            "--manual-overrides",
            manual_overrides,
            "--title",
            full_title,
        ],
        cwd=root,
        env=env,
    )

    # 2) Last-N scrape + active-only chart
    run_cmd(
        [
            sys.executable,
            "sparta_last4_scrape.py",
            "--team-slug",
            team_slug,
            "--team-id",
            str(team_id),
            "--season",
            str(args.season),
            "--matches",
            str(args.matches),
            "--output",
            str(last_csv),
            "--timeout",
            str(args.timeout),
        ],
        cwd=root,
        env=env,
    )
    active_count = filter_active_players(last_csv, last_active_csv)
    print(f"Active players in last {args.matches} ({label}): {active_count}")
    run_cmd(
        [
            sys.executable,
            "plot_minutes_from_csv.py",
            "--csv",
            str(last_active_csv),
            "--out",
            str(last_png),
            "--max-minutes",
            str(args.matches * 90),
            "--color-mode",
            "status",
            "--only-active",
            "--manual-overrides",
            manual_overrides,
            "--title",
            last_title,
        ],
        cwd=root,
        env=env,
    )

    # 3) Comparison chart (last-N vs season with RdYlGn delta)
    run_cmd(
        [
            sys.executable,
            "plot_minutes_from_csv.py",
            "--csv",
            str(last_active_csv),
            "--out",
            str(compare_png),
            "--max-minutes",
            str(args.matches * 90),
            "--season-csv",
            str(full_csv),
            "--season-max-minutes",
            str(args.season_max_minutes),
            "--season-alpha",
            str(args.season_alpha),
            "--color-mode",
            "delta",
            "--delta-range",
            str(args.delta_range),
            "--only-active",
            "--manual-overrides",
            manual_overrides,
            "--title",
            cmp_title,
        ],
        cwd=root,
        env=env,
    )
    return [full_png, last_png, compare_png]


def main() -> None:
    args = parse_args()
    if args.matches <= 0:
        raise ValueError("--matches must be a positive integer.")

    root = Path(__file__).resolve().parent
    aliases = parse_team_aliases(args.teams)
    generated: List[Path] = []
    for alias in aliases:
        generated.extend(build_for_team(TEAM_CONFIGS[alias], args, root))

    print("\nGenerated:")
    for path in generated:
        print(f"- {path}")


if __name__ == "__main__":
    main()
