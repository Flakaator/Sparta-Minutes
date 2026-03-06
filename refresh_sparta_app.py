"""
Refresh all Sparta team visuals and rebuild the dashboard for the local app.

This runs:
- full season
- last 4 matches
- last 6 matches
for A, B, and U19, then rebuilds dashboard.html and writes app state metadata.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path


DEFAULT_PYTHON_CANDIDATES = [
    "/Library/Developer/CommandLineTools/usr/bin/python3",
    sys.executable,
    "/usr/bin/python3",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Refresh Sparta app data and charts.")
    parser.add_argument(
        "--python",
        dest="python_executable",
        default=None,
        help="Python executable to use for the pipeline. Defaults to a working local Python.",
    )
    parser.add_argument("--teams", default="a,b,u19", help="Comma-separated team aliases.")
    parser.add_argument(
        "--matches",
        default="4,6",
        help="Comma-separated last-N windows to regenerate, e.g. 4,6",
    )
    parser.add_argument("--season", type=int, default=2025, help="Transfermarkt season id.")
    parser.add_argument("--delta-range", type=float, default=20.0, help="Delta color scale range.")
    return parser.parse_args()


def choose_python(explicit: str | None) -> str:
    if explicit:
        path = Path(explicit)
        if not path.exists():
            raise FileNotFoundError(f"Requested Python executable does not exist: {explicit}")
        return str(path)

    seen: set[str] = set()
    for candidate in DEFAULT_PYTHON_CANDIDATES:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        if Path(candidate).exists():
            return candidate
    raise RuntimeError("No usable Python executable found for the Sparta refresh pipeline.")


def run_step(cmd: list[str], root: Path) -> None:
    print("> " + " ".join(cmd))
    subprocess.run(cmd, cwd=root, check=True)


def write_state(root: Path, payload: dict) -> None:
    state_path = root / "sparta_app_state.json"
    state_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def main() -> None:
    args = parse_args()
    root = Path(__file__).resolve().parent
    python_executable = choose_python(args.python_executable)
    windows = [part.strip() for part in args.matches.split(",") if part.strip()]
    if not windows:
        raise ValueError("At least one match window is required.")

    started_at = datetime.now().isoformat(timespec="seconds")
    state = {
        "last_refresh_at": started_at,
        "last_refresh_status": "running",
        "python_executable": python_executable,
        "teams": args.teams,
        "match_windows": windows,
    }
    write_state(root, state)

    try:
        for window in windows:
            run_step(
                [
                    python_executable,
                    "build_sparta_visuals.py",
                    "--teams",
                    args.teams,
                    "--matches",
                    window,
                    "--season",
                    str(args.season),
                    "--delta-range",
                    str(args.delta_range),
                ],
                root,
            )

        run_step([python_executable, "build_dashboard.py"], root)

        finished_at = datetime.now().isoformat(timespec="seconds")
        state.update(
            {
                "last_refresh_at": finished_at,
                "last_refresh_status": "success",
                "dashboard": "dashboard.html",
            }
        )
        write_state(root, state)
        print(f"Refresh complete at {finished_at}")
    except subprocess.CalledProcessError as exc:
        failed_at = datetime.now().isoformat(timespec="seconds")
        state.update(
            {
                "last_refresh_at": failed_at,
                "last_refresh_status": "failed",
                "error": f"Command failed with exit code {exc.returncode}: {' '.join(exc.cmd)}",
            }
        )
        write_state(root, state)
        raise


if __name__ == "__main__":
    main()
