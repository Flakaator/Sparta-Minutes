"""
Streamlined scraper for Sparta Prague minutes from Transfermarkt.

This script only does one thing: fetch the latest minutes table and save a CSV
that works directly with `plot_minutes_from_csv.py`.

Run:
    python sparta_minutes_scrape.py
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path
from typing import List, Sequence

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.transfermarkt.com"
DEFAULT_TEAM_SLUG = "ac-sparta-prague"
DEFAULT_TEAM_ID = 197
DEFAULT_SEASON = 2025


def build_performance_url(team_slug: str, team_id: int, season: int) -> str:
    return (
        f"{BASE_URL}/{team_slug}/leistungsdaten/verein/{team_id}"
        f"/reldata/%26{season}/plus/1/sort/einsatzzeit.desc"
    )


def fetch_html(url: str, timeout: int = 20) -> str:
    resp = requests.get(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; scraping script)",
            "Accept-Language": "en",
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.text


def clean_player_name(name: str) -> str:
    """
    Transfermarkt sometimes appends a short form, e.g.:
    "Martin Suchomel M. Suchomel" -> "Martin Suchomel".
    """
    parts = name.split()
    for i, token in enumerate(parts):
        if "." in token:
            return " ".join(parts[:i]) if i > 0 else name
    return name


def parse_table(html: str) -> List[dict]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.select_one("table.items")
    if table is None:
        raise RuntimeError("Performance table not found.")

    rows: List[dict] = []
    for tr in table.select("tbody tr"):
        tds = tr.find_all("td")
        if len(tds) < 18:
            continue  # skip spacers

        name = clean_player_name(" ".join(tds[3].get_text(" ", strip=True).split()))
        position_raw = tds[4].get_text(" ", strip=True)
        age_txt = tds[5].get_text(" ", strip=True)
        minutes_txt = tds[-1].get_text(" ", strip=True)

        minutes_clean = re.sub(r"[.'’]", "", minutes_txt)
        try:
            minutes = int(minutes_clean)
        except ValueError:
            continue

        try:
            age = float(age_txt) if age_txt else None
        except ValueError:
            age = None

        if not name or not position_raw or age is None:
            continue

        rows.append(
            {
                "Player": name,
                "PositionRaw": position_raw,
                "Age": age,
                "Minutes": minutes,
            }
        )
    return rows


def save_csv(rows: Sequence[dict], path: Path) -> None:
    if not rows:
        raise RuntimeError("No player rows to write.")
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["Player", "PositionRaw", "Age", "Minutes"])
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape Sparta Prague minutes from Transfermarkt.")
    parser.add_argument("--team-slug", default=DEFAULT_TEAM_SLUG, help="Team slug on Transfermarkt")
    parser.add_argument("--team-id", type=int, default=DEFAULT_TEAM_ID, help="Team ID on Transfermarkt")
    parser.add_argument("--season", type=int, default=DEFAULT_SEASON, help="Season id on Transfermarkt")
    parser.add_argument("--url", default="", help="Optional explicit leistungsdaten URL")
    parser.add_argument(
        "--output",
        default=str(Path(__file__).with_name("transfermarkt_sparta_minutes.csv")),
        help="Output CSV path",
    )
    parser.add_argument("--timeout", type=int, default=20, help="HTTP timeout in seconds")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    url = args.url or build_performance_url(args.team_slug, args.team_id, args.season)
    html = fetch_html(url=url, timeout=args.timeout)
    rows = parse_table(html)
    out_path = Path(args.output).expanduser().resolve()
    save_csv(rows, out_path)
    print(f"Wrote {len(rows)} rows to {out_path}")


if __name__ == "__main__":
    main()
