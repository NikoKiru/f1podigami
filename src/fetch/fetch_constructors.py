"""Fetch every team's display name (constructorId -> name).

``race_results.json`` stores only constructor IDs (``larrousse``, ``matra-ford``),
and the Unlikeliest page names each driver's car. Jolpica's constructor list is
small (three pages of 100), and a team ID never changes meaning, so the map only
needs fetching when ``race_results.json`` names a team it lacks, or under
``--full``. An ordinary run makes no request at all.

A failed fetch (network error, or a response in an unexpected shape) leaves
the existing map in place and exits 0: a missing name falls back to a
title-cased ID downstream, which is far better than stalling a data update
over a label.

Writes data/constructor_names.json:
  {"constructors": {"<constructorId>": "<name>", ...}}  (keys sorted)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from datalib import load_constructor_names, save_constructor_names  # noqa: E402

API_ROOT = "https://api.jolpi.ca/ergast/f1"
SLEEP_BETWEEN = 1.0
PAGE = 100
MAX_BACKOFF_RETRIES = 8
USER_AGENT = "f1podigami/0.2 (https://github.com/local/f1podigami)"

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
NAMES_FILE = "constructor_names.json"


def get(url: str, params: dict | None = None) -> dict:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    for attempt in range(MAX_BACKOFF_RETRIES):
        resp = requests.get(url, params=params or {}, headers=headers, timeout=30)
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code in (429, 500, 502, 503, 504):
            wait = 2.0**attempt
            print(
                f"  [{resp.status_code}] backoff {wait:.1f}s ({attempt + 1}/{MAX_BACKOFF_RETRIES})",
                file=sys.stderr,
            )
            time.sleep(wait)
            continue
        resp.raise_for_status()
    raise RuntimeError(f"giving up on {url}")


def parse_page(data: dict) -> dict[str, str]:
    rows = data["MRData"]["ConstructorTable"]["Constructors"]
    return {r["constructorId"]: r["name"] for r in rows}


def fetch_all(get_json, *, sleep=time.sleep) -> dict[str, str]:
    """Every constructor Jolpica knows, paging by ``offset`` until ``MRData.total``."""
    names: dict[str, str] = {}
    offset = 0
    while True:
        data = get_json(f"{API_ROOT}/constructors.json", {"limit": PAGE, "offset": offset})
        names.update(parse_page(data))
        offset += PAGE
        if offset >= int(data["MRData"]["total"]):
            return names
        sleep(SLEEP_BETWEEN)


def missing_ids(names: dict[str, str], race_results: list[dict]) -> set[str]:
    seen = {row["constructorId"] for race in race_results for row in race["results"]}
    return seen - set(names)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="refetch every name")
    args = parser.parse_args(argv)

    names = dict(load_constructor_names().constructors) if (DATA_DIR / NAMES_FILE).exists() else {}
    race_results = json.loads((DATA_DIR / "race_results.json").read_text(encoding="utf-8"))
    missing = missing_ids(names, race_results)
    if not args.full and not missing:
        print(f"All {len(names)} team names known; no request made.")
        return 0

    print(f"Fetching team names ({'full' if args.full else f'{len(missing)} missing'})...")
    try:
        fetched = fetch_all(get)
    except (requests.RequestException, RuntimeError, KeyError, TypeError, ValueError) as exc:
        print(f"  WARNING: team names not refreshed: {exc}", file=sys.stderr)
        return 0
    names.update(fetched)
    save_constructor_names({"constructors": dict(sorted(names.items()))})
    still = missing_ids(names, race_results)
    print(f"Wrote {DATA_DIR / NAMES_FILE}: {len(names)} teams, {len(still)} still unnamed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
