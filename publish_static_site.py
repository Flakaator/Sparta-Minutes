"""
Build a deployable static site bundle from the generated Sparta dashboard files.

The output folder is `site/` and is suitable for GitHub Pages, Netlify, or Vercel.
"""
from __future__ import annotations

import shutil
from pathlib import Path


PNG_GLOBS = [
    "sparta_a_minutes_age_*.png",
    "sparta_b_minutes_age_*.png",
    "sparta_u19_minutes_age_*.png",
]


def main() -> None:
    root = Path(__file__).resolve().parent
    dashboard_path = root / "dashboard.html"
    if not dashboard_path.exists():
        raise FileNotFoundError("dashboard.html not found. Run build_dashboard.py first.")

    site_dir = root / "site"
    if site_dir.exists():
        shutil.rmtree(site_dir)
    site_dir.mkdir()

    shutil.copy2(dashboard_path, site_dir / "index.html")

    for pattern in PNG_GLOBS:
        for png_path in root.glob(pattern):
            shutil.copy2(png_path, site_dir / png_path.name)

    state_path = root / "sparta_app_state.json"
    if state_path.exists():
        shutil.copy2(state_path, site_dir / state_path.name)

    # GitHub Pages serves static files directly; keeping the same document as 404
    # avoids a blank page if a direct route is requested.
    shutil.copy2(site_dir / "index.html", site_dir / "404.html")
    print(f"Published static site to {site_dir}")


if __name__ == "__main__":
    main()
