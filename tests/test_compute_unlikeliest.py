"""Unit tests for the Unlikeliest ranking: each trio's lights-out model probability
at the race where it first happened (pure, no IO)."""

import pytest

from compute import compute_unlikeliest as cu

TEAMS = {"alf": "fast", "bob": "fast", "cas": "mid", "eve": "mid", "fay": "slow", "dan": "slow"}
NAMES = {"fast": "Fast Cars", "slow": "Slow Cars"}  # "mid" has no display name
USUAL = ["alf", "bob", "cas", "eve", "fay", "dan"]  # dan always last


def classification(season, rnd, order, retired=(), race_name="Grand Prix", grid=None):
    """Finishers in ``order``; ``retired`` drivers started but did not finish.
    ``grid`` defaults to the usual order (the strong cars at the front)."""
    grid = grid or USUAL
    rows = []
    for i, d in enumerate(order, 1):
        rows.append(_row(d, grid.index(d) + 1, i, "Finished"))
    for d in retired:
        rows.append(_row(d, grid.index(d) + 1, None, "Engine"))
    return {
        "season": str(season),
        "round": str(rnd),
        "raceName": race_name,
        "date": f"{season}-01-{rnd:02d}",
        "circuitId": "track",
        "results": rows,
    }


def _row(d, grid, pos, status):
    return {
        "driverId": d,
        "constructorId": TEAMS[d],
        "grid": grid,
        "position": pos,
        "laps": 50 if pos else 20,
        "status": status,
    }


def podium(season, rnd, p1, p2, p3, race_name="Grand Prix", co_p3=None):
    def mk(d):
        return {"driverId": d, "name": d.title()}

    rec = {
        "season": str(season),
        "round": str(rnd),
        "raceName": race_name,
        "p1": mk(p1),
        "p2": mk(p2),
        "p3": mk(p3),
    }
    if co_p3:
        rec["coDrivers"] = {"p3": [mk(co_p3)]}
    return rec


def combos_from(podiums):
    """Mimic count_combos over shared-drive-aware trios."""
    from compute.shared_drives import podium_trios

    out: dict[tuple, dict] = {}
    for r in sorted(podiums, key=lambda r: (int(r["season"]), int(r["round"]))):
        for t in podium_trios(r):
            c = out.setdefault(
                t,
                {
                    "driverIds": list(t),
                    "count": 0,
                    "firstRace": {
                        "season": r["season"],
                        "round": r["round"],
                        "raceName": r["raceName"],
                    },
                },
            )
            c["count"] += 1
    return list(out.values())


@pytest.fixture
def history():
    """Eleven routine races (alf/bob/cas every time), then round 12: cas
    retires and dan, last in every race so far, finishes third from 6th."""
    results = [classification(2020, r, USUAL) for r in range(1, 12)]
    podiums = [podium(2020, r, "alf", "bob", "cas") for r in range(1, 12)]
    results.append(classification(2020, 12, ["alf", "bob", "dan", "eve", "fay"], retired=["cas"]))
    podiums.append(podium(2020, 12, "alf", "bob", "dan"))
    return results, podiums


def qualifying_for(results):
    """Every race qualified in the usual order: the grid-aware pass learns pace
    from qualifying, since a race only scores its top three."""
    return [
        {
            "season": r["season"],
            "round": r["round"],
            "results": [
                {"driverId": d, "constructorId": TEAMS[d], "position": i}
                for i, d in enumerate(USUAL, 1)
            ],
        }
        for r in results
    ]


def run(results, podiums, **kw):
    kw.setdefault("draws", 64)
    kw.setdefault("refine_draws", 128)
    return cu.compute(results, qualifying_for(results), podiums, combos_from(podiums), NAMES, **kw)


def ids(entry):
    return tuple(entry["driverIds"])


def by_ids(res, trio):
    return next(e for e in res["trios"] if ids(e) == trio)


def test_the_long_shot_trio_ranks_first(history):
    res = run(*history)
    assert ids(res["trios"][0]) == ("alf", "bob", "dan")
    assert ids(res["trios"][1]) == ("alf", "bob", "cas")


def test_probability_is_rounded_and_in_range(history):
    for e in run(*history)["trios"]:
        assert 0 < e["probability"] < 1
        assert float(f"{e['probability']:.4g}") == e["probability"]


def test_happened_and_count_come_from_the_first_race(history):
    abc = by_ids(run(*history), ("alf", "bob", "cas"))
    assert abc["happened"] == {"season": "2020", "round": "1", "raceName": "Grand Prix"}
    assert abc["count"] == 11


def test_per_driver_context(history):
    e = by_ids(run(*history), ("alf", "bob", "dan"))
    assert e["names"] == ["Alf", "Bob", "Dan"]
    assert e["starters"] == 6
    assert e["finishers"] == 5
    dan = e["perDriver"][2]
    assert dan == {"name": "Dan", "constructor": "Slow Cars", "grid": 6, "formRank": 6}
    assert e["perDriver"][0]["grid"] == 1
    assert e["perDriver"][0]["formRank"] in (1, 2)


def test_team_name_falls_back_to_a_title_cased_id():
    assert cu.team_name("red_bull", {}) == "Red Bull"
    assert cu.team_name("matra-ford", {}) == "Matra-Ford"
    assert cu.team_name("fast", NAMES) == "Fast Cars"


def test_a_team_without_a_name_gets_the_fallback(history):
    abc = by_ids(run(*history), ("alf", "bob", "cas"))
    assert abc["perDriver"][2]["constructor"] == "Mid"


def test_indy_500_trios_are_dropped_and_counted(history):
    results, podiums = history
    indy = ["eve", "fay", "dan", "alf", "bob", "cas"]
    results.append(classification(2020, 13, indy, race_name="Indianapolis 500"))
    podiums.append(podium(2020, 13, "eve", "fay", "dan", race_name="Indianapolis 500"))
    res = run(results, podiums)
    assert all(ids(e) != ("dan", "eve", "fay") for e in res["trios"])
    assert res["params"]["excludedIndy"] == 1
    assert res["params"]["unscored"] == 0


def test_shared_drive_race_scores_every_trio(history):
    results, podiums = history
    order = ["alf", "bob", "eve", "fay", "cas", "dan"]
    results.append(classification(2020, 13, order))
    podiums.append(podium(2020, 13, "alf", "bob", "eve", co_p3="fay"))
    res = run(results, podiums)
    found = {ids(e) for e in res["trios"]}
    assert {("alf", "bob", "eve"), ("alf", "bob", "fay")} <= found


def test_a_podium_ahead_of_race_results_is_unscored(history):
    results, podiums = history
    podiums.append(podium(2020, 13, "alf", "cas", "eve"))  # no classification yet
    res = run(results, podiums)
    assert res["params"]["unscored"] == 1
    assert all(ids(e) != ("alf", "cas", "eve") for e in res["trios"])
    assert res["asOf"]["round"] == "13"


def test_compute_is_deterministic(history):
    assert run(*history) == run(*history)


def test_top_n_truncates_and_params_reported(history):
    res = run(*history, top_n=1)
    assert len(res["trios"]) == 1
    assert res["params"] == {
        "topN": 1,
        "draws": 64,
        "refineDraws": 128,
        "exactRivals": 5,
        "excludedIndy": 0,
        "unscored": 0,
    }


def test_the_shortlist_is_rescored_with_more_draws(history, monkeypatch):
    """The lowest 2 x top_n trios are re-estimated with ``refine_draws``, so the
    rows the page shows carry far less sampling noise than the first pass."""
    calls = []
    real = cu.model_v2.trio_probability

    def spy(trio, *args, **kwargs):
        calls.append((trio, kwargs["draws"]))
        return real(trio, *args, **kwargs)

    monkeypatch.setattr(cu.model_v2, "trio_probability", spy)
    res = run(*history, top_n=1, refine_draws=200)
    assert {t for t, d in calls if d == 200} == {("alf", "bob", "cas"), ("alf", "bob", "dan")}
    assert res["params"]["refineDraws"] == 200
