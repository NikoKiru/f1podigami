"""Rank podium trios that *did* happen by how unlikely they were on the day.

Each trio is judged at the race where it first happened, as the site's
prediction model (v2) saw that race at lights out: every driver's rating and car
built from the races before it only, plus the grid the race really started from.
The score is the model's probability that exactly those three filled the podium,
so a stand-in in a front-running car (Moreno in the 1990 Benetton) is judged by
that car, not by a career spent mostly in backmarkers.

    p(A,B,C) = P(the top three are exactly A, B and C | ratings + grid at lights out)

``model_v2.trio_probability`` estimates it with low noise in the tail, where
``predict_race`` would need hundreds of thousands of draws. Seeds follow the
backtest convention, so the output is a deterministic function of the inputs.

Trios first produced by an Indianapolis 500 (1950-1960) are left out: their
drivers rarely raced anywhere else in the championship, so the model has nothing
to judge them by. A trio whose race has no classification yet (``podiums.json``
can run ahead of ``race_results.json``) waits for the next update.

Inputs : data/podiums.json, data/combos.json, data/race_results.json,
         data/qualifying.json, data/constructor_names.json
Output : data/unlikeliest.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
import model_v2  # noqa: E402

from compute.shared_drives import podium_drivers, podium_trios  # noqa: E402
from datalib import load_constructor_names, save_unlikeliest  # noqa: E402

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
OUT_PATH = DATA_DIR / "unlikeliest.json"

TOP_N = 30  # how many of the most unlikely trios to keep
DRAWS = 256  # first pass, every trio: enough to find the shortlist
REFINE_DRAWS = 4096  # second pass, the lowest 2 x TOP_N: the rows the page shows
EXACT_RIVALS = 5  # rivals whose finish/retire combinations are summed exactly
INDY = "Indianapolis 500"


def _key(r: dict) -> tuple[int, int]:
    return int(r["season"]), int(r["round"])


def team_name(cid: str, names: dict[str, str]) -> str:
    """A team's display name, or its ID title-cased when the map lacks it."""
    return names.get(cid) or cid.replace("_", " ").title()


def _estimate(est: tuple, draws: int, params: dict) -> float:
    trio, lights, p_fin, temp, seed = est
    return model_v2.trio_probability(
        trio, lights, p_fin, temp, params, draws=draws, seed=seed, exact_rivals=EXACT_RIVALS
    )


def _order(e: dict) -> tuple:
    return e["probability"], " | ".join(e["names"]).lower()


def compute(
    race_results: list[dict],
    qualifying: list[dict],
    podiums: list[dict],
    combos: list[dict],
    constructor_names: dict[str, str],
    *,
    top_n: int = TOP_N,
    draws: int = DRAWS,
    refine_draws: int = REFINE_DRAWS,
) -> dict:
    """Pure core: returns the unlikeliest.json payload. No file IO.

    Two passes: every trio at ``draws``, then the lowest ``2 * top_n`` again at
    ``refine_draws``, so the rows on the page carry a quarter of the noise
    without paying for 4096 draws on every trio in history."""
    params = dict(model_v2.DEFAULT_PARAMS_V2)
    qmap = {(q["season"], q["round"]): q for q in qualifying}
    combo_by_trio = {tuple(sorted(c["driverIds"])): c for c in combos}

    # The race each trio first happened at, and every podium driver's name.
    name_by_id: dict[str, str] = {}
    first_at: dict[tuple[str, str], list[tuple[str, str, str]]] = {}
    seen: set[tuple[str, str, str]] = set()
    excluded = 0
    for r in sorted(podiums, key=_key):
        for d in podium_drivers(r):
            name_by_id[d["driverId"]] = d["name"]
        for t in podium_trios(r):
            if t in seen:
                continue
            seen.add(t)
            if r["raceName"] == INDY:
                excluded += 1
            else:
                first_at.setdefault((r["season"], r["round"]), []).append(t)

    hf = model_v2.HistoryFilter(params, grid_aware=True)
    scored: list[tuple[dict, tuple]] = []
    for race in sorted(race_results, key=_key):
        rk = (race["season"], race["round"])
        snap = hf.step(race, qmap.get(rk), snapshot_after_quali=True)
        new = first_at.get(rk)
        if not new:
            continue
        mu_var = {d: (v[0], v[1]) for d, v in snap["drivers"].items()}
        p_fin = {d: v[2] for d, v in snap["drivers"].items()}
        lights = model_v2.lights_out_means(mu_var, race, qmap.get(rk), snap["disp_ratio"], params)
        form = {d: i for i, d in enumerate(sorted(lights, key=lambda d: (-lights[d][0], d)), 1)}
        rows = {row["driverId"]: row for row in model_v2.starters(race["results"])}
        finishers = sum(1 for row in rows.values() if row["position"] is not None)
        seed = 20260704 + int(race["season"]) * 100 + int(race["round"])
        for t in new:
            if any(d not in mu_var for d in t):
                continue
            est = (t, lights, p_fin, snap["temp"], seed)
            p = _estimate(est, draws, params)
            if p <= 0.0:
                continue
            combo = combo_by_trio.get(t) or {
                "count": 1,
                "firstRace": {"season": rk[0], "round": rk[1], "raceName": race["raceName"]},
            }
            first = combo["firstRace"]
            entry = {
                "driverIds": list(t),
                "names": [name_by_id[d] for d in t],
                "probability": float(f"{p:.4g}"),
                "count": combo["count"],
                "happened": {
                    "season": first["season"],
                    "round": first["round"],
                    "raceName": first["raceName"],
                },
                "starters": len(rows),
                "finishers": finishers,
                "perDriver": [
                    {
                        "name": name_by_id[d],
                        "constructor": team_name(rows[d]["constructorId"], constructor_names),
                        "grid": rows[d]["grid"],
                        "formRank": form[d],
                    }
                    for d in t
                ],
            }
            scored.append((entry, est))

    scored.sort(key=lambda pair: _order(pair[0]))
    for entry, est in scored[: 2 * top_n]:
        p = _estimate(est, refine_draws, params)
        if p > 0.0:
            entry["probability"] = float(f"{p:.4g}")
    trios = sorted((entry for entry, _ in scored), key=_order)
    scheduled = sum(len(v) for v in first_at.values())
    last = max(podiums, key=_key)
    return {
        "params": {
            "topN": top_n,
            "draws": draws,
            "refineDraws": refine_draws,
            "exactRivals": EXACT_RIVALS,
            "excludedIndy": excluded,
            "unscored": scheduled - len(trios),
        },
        "asOf": {"season": last["season"], "round": last["round"], "raceName": last["raceName"]},
        "trios": trios[:top_n],
    }


def _read(name: str):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def main() -> int:
    qualifying = _read("qualifying.json") if (DATA_DIR / "qualifying.json").exists() else []
    payload = compute(
        _read("race_results.json"),
        qualifying,
        _read("podiums.json"),
        _read("combos.json"),
        load_constructor_names().constructors,
    )
    save_unlikeliest(payload)

    print(f"Wrote {OUT_PATH}")
    p = payload["params"]
    print(f"  left out: {p['excludedIndy']} Indy 500 trios, {p['unscored']} not scorable yet")
    print("\nTop 10 most unlikely podiums that happened:")
    for e in payload["trios"][:10]:
        h = e["happened"]
        cars = " / ".join(f"P{d['grid']} {d['constructor']}" for d in e["perDriver"])
        print(
            f"  1 in {1 / e['probability']:>11,.0f}  {h['season']} {h['raceName']}: "
            f"{' / '.join(e['names'])}  [{cars}]"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
