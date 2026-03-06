"""
Plot Sparta minutes from an existing CSV using the dark-red + gold style.
No scraping. Reads the CSV already produced (transfermarkt_sparta_minutes.csv).

Run (headless):
    MPLBACKEND=Agg python plot_minutes_from_csv.py

Outputs:
    sparta_minutes_age.png (same folder)
"""
from __future__ import annotations

import argparse
import math
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib as mpl
from matplotlib import colors as mcolors
from pathlib import Path
from typing import Optional

# ---- File & constants ----
CSV_PATH = Path(__file__).with_name("transfermarkt_sparta_minutes.csv")
MAX_MINUTES = 2790  # default full-season style

# ---- Manual potential signings ----
manual_signings = [
    {"Player": "Matyaš Vojta", "Age": 21, "Position": "ST"},
]

# ---- Potential leavers (must match Player names) ----
potential_leavers = [
    "Tomas Wiesner",
    "Mathias Ross",
    "Qazim Laci",
    "Krystof Danek",
    "Dominik Holly",
    "Elias Cobbaut"
]

# ---- Manual removals (drop from plot) ----
remove_players = {
    "Tomas Schanelec",
    "Victor Olatunji",
    "Ermal Krasniqi",
    "Roman Mokrovics",
    "Lukas Moudry",
    "Petr Zika Petr Zika",
    "Ferdinand Riha",
    "Ivan Mensah",
    "Ondrej Penxa"
}

# ---- Dark-Red “Neon” + Gold Text Style ----
plt.style.use("dark_background")
mpl.rcParams.update(
    {
        "figure.facecolor": "#1a0000",
        "axes.facecolor": "#220000",
        "axes.edgecolor": "#440000",
        "text.color": "darkgoldenrod",
        "axes.labelcolor": "darkgoldenrod",
        "xtick.color": "darkgoldenrod",
        "ytick.color": "darkgoldenrod",
        "grid.color": "#550000",
        "grid.linestyle": "--",
        "grid.alpha": 0.5,
    }
)

# ---- Position ordering & peak-age bands ----
peak_ages = {
    "GK": (27, 29),
    "CB": (25, 29),
    "WB": (23, 27),
    "CM": (24, 29),
    "W": (25, 27),
    "ST": (25, 29),
}
position_order = list(peak_ages.keys())
bins = [0, 15, 40, 60, 80, 100]
sizes = [50, 150, 300, 450, 600]
labels = ["<15%", "15–40%", "40–60%", "60–80%", "80%+"]

# ---- Colours ----
col_peak = "#FFD700"
col_current = "#bb0000"
col_potential = "#ff7700"
col_leaving = "#550000"
col_loaned = "#aa0055"
col_summer = "#ff4444"
col_winter = "#ff2222"


def clean_player(name: str) -> str:
    """
    Strip trailing short-name fragments like 'Martin Suchomel M. Suchomel' -> 'Martin Suchomel'.
    Keep everything before the first token containing a dot.
    """
    parts = name.split()
    for i, p in enumerate(parts):
        if "." in p:
            return " ".join(parts[:i]) if i > 0 else name
    return name


def simplify_position(p: str) -> str:
    p_l = p.lower()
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


def load_data(csv_path: Path, use_manual_overrides: bool = True) -> pd.DataFrame:
    df = pd.read_csv(csv_path)  # comma-separated from scraper
    # Normalize expected columns
    if "Minutes" in df.columns and "Total Minutes" not in df.columns:
        df = df.rename(columns={"Minutes": "Total Minutes"})
    if "Position" not in df.columns and "PositionRaw" in df.columns:
        df["Position"] = df["PositionRaw"].apply(simplify_position)
    # clean player names (remove doubled short forms)
    df["Player"] = df["Player"].astype(str).apply(clean_player)

    # ensure numeric
    df["Total Minutes"] = pd.to_numeric(df["Total Minutes"], errors="coerce")
    df["Age"] = pd.to_numeric(df["Age"], errors="coerce")
    # normalize flags if missing
    for col in ["Loaned", "Summer Transfer", "Winter Transfer"]:
        if col not in df.columns:
            df[col] = "No"
        df[col] = df[col].replace("-", "No")
    # drop incomplete and removals
    df = df[df["Position"].notna() & df["Total Minutes"].notna()]
    if use_manual_overrides:
        df = df[~df["Player"].isin(remove_players)]
    # tag existing squad & leavers
    df["Potential"] = "No"
    if use_manual_overrides:
        df["Leaving"] = df["Player"].isin(potential_leavers).map({True: "Yes", False: "No"})
    else:
        df["Leaving"] = "No"
    return df


def merge_manual(df: pd.DataFrame, use_manual_overrides: bool = True) -> pd.DataFrame:
    if not use_manual_overrides:
        return df
    manual_df = pd.DataFrame(manual_signings)
    if manual_df.empty:
        return df
    manual_df["Potential"] = "Yes"
    manual_df["Leaving"] = "No"
    manual_df["Total Minutes"] = 0
    for col in ["Loaned", "Summer Transfer", "Winter Transfer"]:
        manual_df[col] = "No"
    return pd.concat([df, manual_df], ignore_index=True)


def compute_sizes(df: pd.DataFrame, max_minutes: int) -> pd.DataFrame:
    df["Pct"] = df["Total Minutes"] / max_minutes * 100
    df["Size"] = (
        pd.cut(df["Pct"], bins=bins, labels=sizes, right=False)
        .fillna(sizes[0])
        .astype(int)
    )
    df["Position"] = df["Position"].fillna("Other")
    df["Position"] = pd.Categorical(df["Position"], categories=position_order + ["Other"], ordered=True)
    return df.sort_values("Position").reset_index(drop=True)


def position_block_index(position: str) -> int:
    return position_order.index(position) if position in position_order else len(position_order)


def get_status_color(row):
    if row["Leaving"] == "Yes":
        return col_leaving
    if row["Potential"] == "Yes":
        return col_potential
    if row["Loaned"] == "Yes":
        return col_loaned
    if row["Summer Transfer"] == "Yes":
        return col_summer
    if row["Winter Transfer"] == "Yes":
        return col_winter
    return col_current


def attach_season_delta(current_df: pd.DataFrame, season_df: Optional[pd.DataFrame]) -> pd.DataFrame:
    current_df = current_df.copy()
    current_df["SeasonPct"] = pd.NA
    current_df["DeltaPct"] = pd.NA
    if season_df is None:
        return current_df

    season_pct = season_df.drop_duplicates("Player").set_index("Player")["Pct"]
    current_df["SeasonPct"] = current_df["Player"].map(season_pct)
    current_df["DeltaPct"] = current_df["Pct"] - current_df["SeasonPct"]
    return current_df


def age_limits(df: pd.DataFrame, season_df: Optional[pd.DataFrame], age_padding: float) -> tuple[float, float]:
    ages = df["Age"].dropna().tolist()
    if season_df is not None:
        ages.extend(season_df["Age"].dropna().tolist())
    if not ages:
        return 18.0, 35.0
    low = math.floor(min(ages) - age_padding)
    high = math.ceil(max(ages) + age_padding)
    if low == high:
        high += 1
    return float(low), float(high)


def plot(
    df: pd.DataFrame,
    output_path: Path,
    max_minutes: int,
    season_df: Optional[pd.DataFrame] = None,
    season_alpha: float = 0.2,
    age_padding: float = 0.8,
    color_mode: str = "delta",
    delta_range: float = 20.0,
    title: str = "ACS | Peak-Age | Ranges & Minutes",
) -> None:
    fig, ax = plt.subplots(figsize=(14, 10))
    sep, pad = 1.5, 0.6
    xmin, xmax = age_limits(df, season_df, age_padding)
    pos_label_x = xmin + 0.5
    player_to_y = {
        row["Player"]: idx + sep * position_block_index(row["Position"])
        for idx, row in df.iterrows()
    }

    # Peak-age bands & average lines
    y0 = 0
    for pos, (amin, amax) in peak_ages.items():
        block = df[df["Position"] == pos]
        n = len(block)
        y1 = y0 + n
        ax.fill_betweenx([y0 - pad, y1 + pad], amin, amax, color=col_peak, alpha=0.2, zorder=0)
        if n:
            avg = block.loc[(block["Potential"] == "No") & (block["Leaving"] == "No"), "Age"].mean()
            ax.plot([avg, avg], [y0 - pad, y1 + pad], linestyle="--", lw=2, color="#aa8800", zorder=1)
        ax.text(
            pos_label_x,
            (y0 + y1) / 2,
            pos,
            ha="right",
            va="center",
            fontsize=12,
            weight="bold",
            color=col_peak,
            alpha=0.8,
        )
        y0 = y1 + sep

    # Overlay: season baseline points for direct visual comparison
    if season_df is not None:
        season_rows = season_df[season_df["Player"].isin(player_to_y.keys())]
        for _, row in season_rows.iterrows():
            ax.scatter(
                row["Age"],
                player_to_y[row["Player"]],
                s=row["Size"],
                facecolors="none",
                edgecolors="#dddddd",
                marker="o",
                linewidth=1.2,
                alpha=season_alpha,
                zorder=3,
            )

    use_delta_colors = color_mode == "delta" and season_df is not None
    delta_norm = None
    delta_cmap = None
    if use_delta_colors:
        max_abs = max(1.0, float(delta_range))
        delta_norm = mcolors.TwoSlopeNorm(vmin=-max_abs, vcenter=0.0, vmax=max_abs)
        delta_cmap = mpl.colormaps.get_cmap("RdYlGn")

    # Scatter points
    for idx, row in df.iterrows():
        y = player_to_y[row["Player"]]
        mkr = "^" if row["Pct"] >= 60 else "o"
        alpha = 0.2 if row["Leaving"] == "Yes" else 1.0
        if use_delta_colors and pd.notna(row["DeltaPct"]):
            point_color = delta_cmap(delta_norm(float(row["DeltaPct"])))
        elif use_delta_colors:
            point_color = "#777777"
        else:
            point_color = get_status_color(row)
        ax.scatter(
            row["Age"],
            y,
            s=row["Size"],
            c=[point_color],
            marker=mkr,
            edgecolor=col_peak,
            linewidth=1.5,
            alpha=alpha,
            zorder=5,
        )
        # Annotation for minutes %
        if row["Potential"] != "Yes":  # skip annotations for potential signings
            pct_text = f"{row['Pct']:.0f}%"
            ax.text(
                row["Age"] + 0.2,
                y,
                pct_text,
                fontsize=8,
                color="gold",
                ha="left",
                va="center",
                bbox=dict(facecolor="#220000", alpha=0.6, edgecolor="none", boxstyle="round,pad=0.2"),
                zorder=6,
            )

    # Y-axis labels
    yticks = [i + sep * position_block_index(p) for i, p in enumerate(df["Position"])]
    ax.set_yticks(yticks)
    ax.set_yticklabels(df["Player"])

    # Axes, grid, title
    ax.set_xlabel("Age", fontsize=14)
    ax.set_ylabel("Players", fontsize=14)
    ax.set_xlim(xmin, xmax)
    ax.grid(True)
    ax.set_title(title, fontsize=16, weight="bold")
    if use_delta_colors:
        sm = mpl.cm.ScalarMappable(norm=delta_norm, cmap=delta_cmap)
        sm.set_array([])
        cbar = fig.colorbar(sm, ax=ax, fraction=0.03, pad=0.015)
        cbar.set_label(f"Last-period vs season usage (pp), clipped at +/-{max_abs:.0f}")

    plt.tight_layout()
    fig.savefig(output_path, dpi=200)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot Sparta minutes from a CSV.")
    parser.add_argument("--csv", default=str(CSV_PATH), help="Path to transfermarkt CSV")
    parser.add_argument("--out", default="sparta_minutes_age.png", help="Output PNG path")
    parser.add_argument(
        "--max-minutes",
        type=int,
        default=MAX_MINUTES,
        help="Minutes denominator for percentage sizing (e.g. 360 for last 4 matches)",
    )
    parser.add_argument(
        "--season-csv",
        default="",
        help="Optional full-season CSV to overlay as faded baseline points",
    )
    parser.add_argument(
        "--season-max-minutes",
        type=int,
        default=2790,
        help="Minutes denominator for the season baseline overlay",
    )
    parser.add_argument(
        "--season-alpha",
        type=float,
        default=0.2,
        help="Alpha for season baseline points",
    )
    parser.add_argument(
        "--age-padding",
        type=float,
        default=0.8,
        help="Padding added to youngest/oldest age for x-axis range",
    )
    parser.add_argument(
        "--color-mode",
        choices=["status", "delta"],
        default="delta",
        help="Use status colors or RdYlGn delta colors (delta requires --season-csv)",
    )
    parser.add_argument(
        "--delta-range",
        type=float,
        default=20.0,
        help="RdYlGn full range in percentage points (e.g. 20 => -20..+20)",
    )
    parser.add_argument(
        "--only-active",
        action="store_true",
        help="Only keep players with Total Minutes > 0 in the plotted period",
    )
    parser.add_argument(
        "--manual-overrides",
        choices=["on", "off"],
        default="on",
        help="Apply Sparta-A specific manual overrides (signings, leavers, removals)",
    )
    parser.add_argument(
        "--title",
        default="ACS | Peak-Age | Ranges & Minutes",
        help="Chart title",
    )
    args = parser.parse_args()
    use_manual_overrides = args.manual_overrides == "on"

    csv_path = Path(args.csv).expanduser().resolve()
    out_path = Path(args.out).expanduser().resolve()

    df = load_data(csv_path, use_manual_overrides=use_manual_overrides)
    df = merge_manual(df, use_manual_overrides=use_manual_overrides)
    df = compute_sizes(df, args.max_minutes)
    if args.only_active:
        df = df[df["Total Minutes"] > 0].reset_index(drop=True)
    season_df: Optional[pd.DataFrame] = None
    if args.season_csv:
        season_path = Path(args.season_csv).expanduser().resolve()
        if season_path.exists() and season_path != csv_path:
            season_df = load_data(season_path, use_manual_overrides=use_manual_overrides)
            season_df = compute_sizes(season_df, args.season_max_minutes)
    df = attach_season_delta(df, season_df)

    plot(
        df,
        out_path,
        args.max_minutes,
        season_df=season_df,
        season_alpha=args.season_alpha,
        age_padding=args.age_padding,
        color_mode=args.color_mode,
        delta_range=args.delta_range,
        title=args.title,
    )
    print(f"Saved plot to {out_path}")


if __name__ == "__main__":
    main()
