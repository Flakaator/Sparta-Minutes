"""
Scrape Sparta Prague minutes from the last N completed matches (all competitions).

The output CSV keeps the same shape as the existing full-season scraper:
    Player,PositionRaw,Age,Minutes

Run:
    python sparta_last4_scrape.py --matches 4
"""
from __future__ import annotations

import argparse
import csv
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional, Sequence
from urllib.parse import urljoin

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


def build_schedule_url(team_slug: str, team_id: int, season: int) -> str:
    return f"{BASE_URL}/{team_slug}/spielplandatum/verein/{team_id}/saison_id/{season}"


@dataclass
class SquadPlayer:
    player_id: str
    player: str
    key: str
    position_raw: str
    age: float


@dataclass
class MatchRef:
    url: str
    match_date: Optional[date]
    row_idx: int


def fetch_html(url: str, timeout: int) -> str:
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
    parts = name.split()
    for i, token in enumerate(parts):
        if "." in token:
            return " ".join(parts[:i]) if i > 0 else name
    return name


def extract_player_id(href: str) -> Optional[str]:
    match = re.search(r"/spieler/(\d+)", href or "")
    return match.group(1) if match else None


def normalize_name(name: str) -> str:
    folded = unicodedata.normalize("NFKD", name)
    plain = "".join(ch for ch in folded if not unicodedata.combining(ch))
    plain = re.sub(r"[^a-zA-Z0-9 ]+", " ", plain.lower())
    return " ".join(plain.split())


def parse_squad(html: str) -> List[SquadPlayer]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.select_one("table.items")
    if table is None:
        raise RuntimeError("Performance table not found.")

    rows: List[SquadPlayer] = []
    seen_ids = set()
    for tr in table.select("tbody tr"):
        tds = tr.find_all("td")
        if len(tds) < 18:
            continue

        player_link = tds[3].select_one('a[href*="/profil/spieler/"]')
        player_id = extract_player_id(player_link.get("href", "") if player_link else "")
        if not player_id:
            continue
        player = clean_player_name(" ".join(tds[3].get_text(" ", strip=True).split()))
        position_raw = tds[4].get_text(" ", strip=True)
        age_txt = tds[5].get_text(" ", strip=True)
        if not player or not position_raw or not age_txt:
            continue

        try:
            age = float(age_txt)
        except ValueError:
            continue

        if player_id in seen_ids:
            continue
        seen_ids.add(player_id)
        rows.append(
            SquadPlayer(
                player_id=player_id,
                player=player,
                key=normalize_name(player),
                position_raw=position_raw,
                age=age,
            )
        )

    if not rows:
        raise RuntimeError("No squad players parsed from performance table.")
    return rows


def parse_date_from_text(text: str) -> Optional[date]:
    candidates = []
    candidates.extend(re.findall(r"\b\d{1,2}\.\d{1,2}\.\d{2,4}\b", text))
    candidates.extend(re.findall(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b", text))
    candidates.extend(re.findall(r"\b[A-Za-z]{3}\s+\d{1,2},\s+\d{4}\b", text))

    weekday_month = re.findall(r"\b[A-Za-z]{3},\s+[A-Za-z]{3}\s+\d{1,2},\s+\d{4}\b", text)
    candidates.extend([c.split(", ", 1)[1] for c in weekday_month])

    formats = ("%d.%m.%Y", "%d.%m.%y", "%d/%m/%Y", "%d/%m/%y", "%b %d, %Y")
    for cand in candidates:
        for fmt in formats:
            try:
                return datetime.strptime(cand, fmt).date()
            except ValueError:
                continue
    return None


def extract_recent_match_refs(schedule_html: str, limit: int) -> List[MatchRef]:
    soup = BeautifulSoup(schedule_html, "lxml")
    today = date.today()
    candidates: List[MatchRef] = []
    for idx, report_link in enumerate(soup.select('a[href*="/spielbericht/index/spielbericht/"]')):
        href = report_link.get("href", "").strip()
        if not href:
            continue
        tr = report_link.find_parent("tr")
        row_text = tr.get_text(" ", strip=True) if tr is not None else ""
        url = urljoin(BASE_URL, href.split("?")[0])
        match_date = parse_date_from_text(row_text)
        if match_date is not None and match_date > today:
            continue  # skip future fixtures
        candidates.append(MatchRef(url=url, match_date=match_date, row_idx=idx))

    if not candidates:
        raise RuntimeError("No match report links found on schedule page.")

    if any(c.match_date is not None for c in candidates):
        candidates.sort(
            key=lambda c: (c.match_date or date.min, c.row_idx),
            reverse=True,
        )
    else:
        candidates.sort(key=lambda c: c.row_idx, reverse=True)

    unique_recent: List[MatchRef] = []
    seen_urls = set()
    for c in candidates:
        if c.url in seen_urls:
            continue
        seen_urls.add(c.url)
        unique_recent.append(c)
        if len(unique_recent) == limit:
            break

    if len(unique_recent) < limit:
        raise RuntimeError(
            f"Only found {len(unique_recent)} completed match reports, expected {limit}."
        )
    return unique_recent


def get_team_side(soup: BeautifulSoup, team_id: int) -> Optional[str]:
    if soup.select_one(f'div.sb-team.sb-heim a[href*="/verein/{team_id}/"]'):
        return "heim"
    if soup.select_one(f'div.sb-team.sb-gast a[href*="/verein/{team_id}/"]'):
        return "gast"
    return None


def parse_lineup_ids(
    soup: BeautifulSoup, squad_player_ids: set[str], team_id: int
) -> tuple[List[str], List[str]]:
    starters: List[str] = []
    bench: List[str] = []

    for box in soup.select("div.aufstellung-vereinsseite"):
        team_link = box.find_previous("a", href=re.compile(r"/startseite/verein/\d+"))
        if not team_link or f"/verein/{team_id}/" not in (team_link.get("href") or ""):
            continue

        ids: List[str] = []
        for a in box.select('a[href*="/profil/spieler/"]'):
            pid = extract_player_id(a.get("href", ""))
            if pid and pid in squad_player_ids and pid not in ids:
                ids.append(pid)

        if not ids:
            continue
        if box.select("div.formation-player-container"):
            starters.extend(ids)
        else:
            bench.extend(ids)

    # Deduplicate while preserving order.
    starters = list(dict.fromkeys(starters))
    bench = [pid for pid in dict.fromkeys(bench) if pid not in starters]
    return starters, bench


def minute_from_left_style(style: str) -> Optional[int]:
    m = re.search(r"left:\s*([0-9.]+)%", style or "")
    if not m:
        return None
    pct = float(m.group(1))
    minute = round(pct * 90 / 100)
    return max(0, min(120, minute))


def short_name_to_surname(short_name: str) -> str:
    normalized = normalize_name(short_name.replace(".", " "))
    parts = normalized.split()
    return parts[-1] if parts else ""


def short_name_initial(short_name: str) -> Optional[str]:
    m = re.search(r"([A-Za-z])\s*[.\-]", short_name)
    if m:
        return m.group(1).lower()
    normalized = normalize_name(short_name)
    return normalized[:1] if normalized else None


def resolve_short_name_to_player_id(
    short_name: str,
    candidate_ids: set[str],
    surname_to_ids: Dict[str, List[str]],
    squad_name_by_id: Dict[str, str],
) -> Optional[str]:
    surname = short_name_to_surname(short_name)
    if not surname:
        return None

    candidates = [pid for pid in surname_to_ids.get(surname, []) if pid in candidate_ids]
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]

    initial = short_name_initial(short_name)
    if initial:
        initial_matches = [
            pid
            for pid in candidates
            if normalize_name(squad_name_by_id.get(pid, ""))[:1] == initial
        ]
        if len(initial_matches) == 1:
            return initial_matches[0]
    return None


def parse_substitution_players(tooltip_html: str) -> tuple[Optional[str], Optional[str]]:
    soup = BeautifulSoup(tooltip_html, "lxml")
    out_img = soup.select_one(".sb-tt-spieler-raus img")
    in_img = soup.select_one(".sb-tt-spieler-rein img")
    out_name = (out_img.get("title") or "").strip() if out_img else ""
    in_name = (in_img.get("title") or "").strip() if in_img else ""
    return (out_name or None), (in_name or None)


def parse_match_minutes(
    match_html: str,
    squad_name_by_id: Dict[str, str],
    team_id: int,
    timeout: int,
) -> Dict[str, int]:
    soup = BeautifulSoup(match_html, "lxml")
    squad_player_ids = set(squad_name_by_id.keys())
    starters, bench = parse_lineup_ids(soup, squad_player_ids, team_id=team_id)
    if not starters:
        return {}

    candidate_ids = set(starters + bench)
    surname_to_ids: Dict[str, List[str]] = {}
    for pid in candidate_ids:
        surname = short_name_to_surname(squad_name_by_id.get(pid, ""))
        if surname:
            surname_to_ids.setdefault(surname, []).append(pid)

    minutes_by_player = {pid: 90 for pid in starters}
    for pid in bench:
        minutes_by_player.setdefault(pid, 0)

    side = get_team_side(soup, team_id=team_id)
    if not side:
        return minutes_by_player

    for event in soup.select(f"div.sb-leiste-{side} div.sb-leiste-ereignis"):
        if not event.select_one("span.sb-wechsel"):
            continue
        minute = minute_from_left_style(event.get("style", ""))
        if minute is None:
            continue
        content = event.get("data-content", "")
        if not content:
            continue

        tooltip_url = urljoin(BASE_URL, content)
        tooltip_html = fetch_html(tooltip_url, timeout=timeout)
        out_short, in_short = parse_substitution_players(tooltip_html)

        if out_short:
            out_id = resolve_short_name_to_player_id(
                out_short, candidate_ids, surname_to_ids, squad_name_by_id
            )
            if out_id:
                minutes_by_player[out_id] = min(minutes_by_player.get(out_id, 90), minute)
        if in_short:
            in_id = resolve_short_name_to_player_id(
                in_short, candidate_ids, surname_to_ids, squad_name_by_id
            )
            if in_id:
                minutes_by_player[in_id] = max(minutes_by_player.get(in_id, 0), 90 - minute)

    return minutes_by_player


def save_csv(rows: Sequence[dict], path: Path) -> None:
    if not rows:
        raise RuntimeError("No player rows to write.")
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["Player", "PositionRaw", "Age", "Minutes"])
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scrape Sparta Prague minutes for the last N completed matches."
    )
    parser.add_argument("--team-slug", default=DEFAULT_TEAM_SLUG, help="Team slug on Transfermarkt")
    parser.add_argument("--team-id", type=int, default=DEFAULT_TEAM_ID, help="Team ID on Transfermarkt")
    parser.add_argument("--season", type=int, default=DEFAULT_SEASON, help="Season id on Transfermarkt")
    parser.add_argument("--matches", type=int, default=4, help="Number of recent matches")
    parser.add_argument(
        "--performance-url",
        default="",
        help="Optional explicit leistungsdaten URL",
    )
    parser.add_argument(
        "--schedule-url",
        default="",
        help="Optional explicit spielplandatum URL",
    )
    parser.add_argument(
        "--output",
        default=str(Path(__file__).with_name("transfermarkt_sparta_last4.csv")),
        help="Output CSV path",
    )
    parser.add_argument("--timeout", type=int, default=25, help="HTTP timeout in seconds")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.matches <= 0:
        raise ValueError("--matches must be a positive integer.")

    performance_url = args.performance_url or build_performance_url(
        args.team_slug, args.team_id, args.season
    )
    schedule_url = args.schedule_url or build_schedule_url(args.team_slug, args.team_id, args.season)

    squad_html = fetch_html(performance_url, timeout=args.timeout)
    squad = parse_squad(squad_html)
    squad_name_by_id = {p.player_id: p.player for p in squad}

    schedule_html = fetch_html(schedule_url, timeout=args.timeout)
    match_refs = extract_recent_match_refs(schedule_html, limit=args.matches)

    totals = {p.player_id: 0 for p in squad}
    for i, match in enumerate(match_refs, start=1):
        match_html = fetch_html(match.url, timeout=args.timeout)
        match_minutes = parse_match_minutes(
            match_html, squad_name_by_id, team_id=args.team_id, timeout=args.timeout
        )
        for player_id, mins in match_minutes.items():
            totals[player_id] += mins
        date_label = match.match_date.isoformat() if match.match_date else "unknown-date"
        print(f"[{i}/{len(match_refs)}] {date_label} -> {match.url} ({len(match_minutes)} players)")

    rows = [
        {
            "Player": p.player,
            "PositionRaw": p.position_raw,
            "Age": p.age,
            "Minutes": totals.get(p.player_id, 0),
        }
        for p in squad
    ]
    out_path = Path(args.output).expanduser().resolve()
    save_csv(rows, out_path)
    print(f"Wrote {len(rows)} rows to {out_path}")


if __name__ == "__main__":
    main()
