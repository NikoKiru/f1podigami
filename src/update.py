"""Refresh the F1 podigami data and rebuild the site.

Fetches new podium data and the current grid, recomputes the podium-driven
datasets (combos, soulmates, podigami), then rebuilds the site into dist/.

Pass --full to re-fetch the entire podium history from 1950 (slow); otherwise
podiums are fetched incrementally for the current season.

The build step always renders all pages from the current data/*.json.
"""

import argparse
import subprocess
import sys
from pathlib import Path

import build_site

PYTHON = sys.executable
SRC = Path(__file__).resolve().parent

STEPS = [
    ("Fetching podiums", "fetch/fetch_podiums.py"),
    ("Fetching race results", "fetch/fetch_race_results.py"),
    ("Fetching qualifying", "fetch/fetch_qualifying.py"),
    # After the Jolpica fetchers, so Jolpica always wins a round it already has.
    ("Filling the newest round from OpenF1", "fetch/fetch_openf1.py"),
    ("Counting combos", "compute/count_combos.py"),
    ("Computing soulmates", "compute/compute_soulmates.py"),
    ("Fetching current grid", "fetch/fetch_current_drivers.py"),
    ("Fetching race schedule", "fetch/fetch_schedule.py"),
    ("Fetching official race links", "fetch/fetch_race_links.py"),
    ("Fetching constructor standings", "fetch/fetch_constructor_standings.py"),
    # After current drivers and the schedule are refreshed: the grid maps cars by
    # number and finds the race that sits between its qualifying and its start.
    ("Fetching the official starting grid", "fetch/fetch_starting_grid.py"),
    ("Computing podigami", "compute/compute_podigami.py"),
    ("Fetching driver races", "fetch/fetch_driver_races.py"),
    ("Computing overdue podiums", "compute/compute_overdue.py"),
    ("Fetching team names", "fetch/fetch_constructors.py"),
    ("Computing unlikeliest podiums", "compute/compute_unlikeliest.py"),
    ("Backtesting predictor accuracy", "compute/backtest.py"),
    # Last: it logs the prediction computed above and reads the backtest's base rate.
    ("Scoring published predictions", "compute/compute_scorecard.py"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full", action="store_true", help="re-fetch the entire podium history from 1950 (slow)"
    )
    args = parser.parse_args()

    total = len(STEPS) + 1  # +1 for the build step
    for i, (label, script) in enumerate(STEPS, 1):
        print(f"\n[{i}/{total}] {label}...")
        cmd = [PYTHON, str(SRC / script)]
        if args.full and script.endswith(
            (
                "fetch_podiums.py",
                "fetch_race_results.py",
                "fetch_qualifying.py",
                "fetch_constructors.py",
            )
        ):
            cmd.append("--full")
        if args.full and script.endswith("fetch_race_links.py"):
            cmd.append("--backfill")
        result = subprocess.run(cmd)
        if result.returncode != 0:
            print(f"\nFailed at step {i}: {label}", file=sys.stderr)
            sys.exit(result.returncode)

    print(f"\n[{total}/{total}] Building site...")
    build_site.build()
    print("\nDone. Open dist/index.html in your browser.")


if __name__ == "__main__":
    main()
