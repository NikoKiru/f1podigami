# Unlikeliest From the Grid Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Re-rank the Unlikeliest page by the prediction model's lights-out probability of each trio at the race where it first happened, and explain each entry with car, grid slot, form ranking and finishers.

**Architecture:** `compute_unlikeliest.py` runs model v2's grid-aware history pass, adjusts each race's ratings for its grid with a helper moved out of the backtest, and scores the race's new trios with a low-noise estimator added to `model_v2`. Team display names come from a new `data/constructor_names.json`. The fetcher that writes it only touches the network when a team ID is missing. The builder reads only `unlikeliest.json`.

**Tech Stack:** Python 3.11+, stdlib `random`/`math`, Pydantic v2 (datalib), `requests`, pytest, Playwright (e2e).

**Spec:** `docs/superpowers/specs/2026-12-06-unlikeliest-from-the-grid-design.md`

## Global Constraints

- Run every tool through `.venv/Scripts/python.exe -m ...` (ruff, pytest). Set `PYTHONPATH=src` for `-m datalib.validate`.
- `data/model_eval.json` must be byte-identical before and after Task 1.
- `unlikeliest.json` must be a deterministic function of its inputs: fixed seeds, floats rounded to 4 significant figures.
- Seed per race: `20260704 + int(season) * 100 + int(round)`.
- Model params: `model_v2.DEFAULT_PARAMS_V2`, unchanged. Use `HistoryFilter(params, grid_aware=True)` with `step(..., snapshot_after_quali=True)`.
- Estimator settings: `DRAWS = 256`, `EXACT_RIVALS = 5`. Keep `TOP_N = 30`.
- Exclusion: a trio whose first race's `raceName` is `"Indianapolis 500"` is dropped.
- The build stage never reads `constructor_names.json` and never touches the network.
- HTML copy uses `esc()` for all data. Never use gendered pronouns for drivers.
- Every PR carries a `RELEASE_NOTES.md` entry under `## 2026-12-06`.

## Review Focus

1. **`podiums.json` ahead of `race_results.json`** (a known upstream lag, #239). The newest trio has no classification yet. Expected: it's counted in `params.unscored`, not a crash, and it gets scored on the next update. Test in Task 4.
2. **Team ID missing from `constructor_names.json`**, for example a new team before the fetch, or a failed fetch. Expected: the page shows a title-cased ID (`red_bull` → `Red Bull`), and compute never raises. Tests in Task 3 (fetch failure keeps the old map and exits 0) and Task 4 (fallback name).
3. **Long team names in the phone drawer** (`De Tomaso-Alfa Romeo`, `Brabham-Alfa Romeo`) at 320/390 px with `WIDER_FONT`. Expected: the Started line wraps between drivers and nothing leaves `.rank-wrap`. E2E test in Task 5.
4. **Pit-lane start (`grid == 0`).** Expected: the drawer shows "Pit lane", not "P0". Test in Task 5.
5. **Run-to-run stability.** Expected: computing twice gives equal payloads, and the saved file round-trips byte-identically. Tests in Task 4 plus the existing `test_dataset_roundtrips_byte_identical`.

---

### Task 1: Move the lights-out grid adjustment into `model_v2`

**Files:**
- Modify: `src/compute/model_v2.py` (add `lights_out_means` after `start_slots`)
- Modify: `src/compute/backtest.py:336-348` (the `if post_quali:` block in `score_window_v2`)
- Test: `tests/test_model_v2.py` (create if absent; otherwise append)

**Interfaces:**
- Produces: `model_v2.lights_out_means(mu_var: dict[str, tuple[float, float]], race: dict, quali: dict | None, disp_ratio: float, params: dict) -> dict[str, tuple[float, float]]`. It returns `mu_var` with `grid_offsets(...)` added to each mean, variances untouched. The grid is `start_slots(starters(race["results"]) restricted to mu_var, qpos) or qpos`, where `qpos` is the first qualifying position per driver, restricted to `mu_var`.

- [ ] **Step 1: Baseline the backtest.** Run `.venv/Scripts/python.exe src/compute/backtest.py`, then `cp data/model_eval.json "$SCRATCH/model_eval.before.json"`. Then `git diff --stat data/model_eval.json`. Expected: no diff (the committed file reproduces). If it does differ, use the freshly written file as the baseline, and restore with `git checkout data/model_eval.json` at the end of the task.

- [ ] **Step 2: Write failing tests**

```python
def test_lights_out_means_adds_grid_offsets_from_the_classification():
    race = {"results": [
        {"driverId": "a", "constructorId": "x", "grid": 2, "position": 1, "laps": 10, "status": "Finished"},
        {"driverId": "b", "constructorId": "y", "grid": 1, "position": 2, "laps": 10, "status": "Finished"},
    ]}
    mu = {"a": (0.0, 0.5), "b": (0.0, 0.5)}
    params = dict(model_v2.DEFAULT_PARAMS_V2)
    out = model_v2.lights_out_means(mu, race, None, 1.0, params)
    offs = model_v2.grid_offsets({"b": 1, "a": 2}, 1.0, params)
    assert out == {"a": (offs["a"], 0.5), "b": (offs["b"], 0.5)}
    assert out["b"][0] > out["a"][0]  # pole beats P2

def test_lights_out_means_ignores_drivers_outside_mu_var():
    # a classified driver absent from mu_var must not shift anyone's slot
    ...assert set(out) == set(mu)
```

- [ ] **Step 3: Run them.** `.venv/Scripts/python.exe -m pytest tests/test_model_v2.py -k lights_out -q`. Expected: FAIL (`AttributeError: lights_out_means`).

- [ ] **Step 4: Implement `lights_out_means`** by moving the body of backtest's `if post_quali:` block verbatim. Replace that block with `mu_var = model_v2.lights_out_means(mu_var, race, quali_map.get(rk), snap["disp_ratio"], params)`.

- [ ] **Step 5: Run the tests.** Same command. Expected: PASS.

- [ ] **Step 6: Prove the backtest unchanged.** Run `.venv/Scripts/python.exe src/compute/backtest.py`, then `cmp data/model_eval.json "$SCRATCH/model_eval.before.json"`. Expected: no output, exit 0.

- [ ] **Step 7: Commit.** `git add src/compute/model_v2.py src/compute/backtest.py tests/test_model_v2.py && git commit -m "Move the lights-out grid adjustment into model_v2"`

---

### Task 2: Low-noise trio probability estimator

**Files:**
- Modify: `src/compute/model_v2.py` (add `trio_probability` after `predict_race`)
- Test: `tests/test_model_v2.py`

**Interfaces:**
- Produces: `model_v2.trio_probability(trio: tuple[str, str, str], mu_var: dict[str, tuple[float, float]], p_fin: dict[str, float], temp: float, params: dict, *, draws: int, seed: int, exact_rivals: int = 5) -> float`.

- [ ] **Step 1: Write failing tests** (6-driver field `a..f`, trio `("a", "b", "c")`)

```python
def test_trio_probability_is_exact_without_noise_or_retirements():
    # var 0, p_fin 1 -> plain PL set probability, any draw count
    lam = {d: math.exp(mu[d][0] / temp) for d in mu}
    want = model.pl_set_prob(trio, lam, sum(lam.values()))
    assert model_v2.trio_probability(trio, mu0, ones, temp, P, draws=1, seed=1) == pytest.approx(want, rel=1e-12)

def test_trio_probability_sums_rival_retirements_exactly():
    # var 0, p_fin 0.7 for everyone, 3 rivals <= exact_rivals:
    # brute force over all 2**3 rival survival subsets x P(trio all finish)
    assert got == pytest.approx(brute, rel=1e-12)

def test_trio_probability_stays_unbiased_past_the_exact_rivals():
    # var 0, 9 rivals, exact_rivals=2 -> the rest are sampled; vs brute force over 2**9
    assert got == pytest.approx(brute, rel=0.05)  # draws=4000

def test_trio_probability_agrees_with_predict_race():
    # var 0.3, p_fin 0.9: same model, independent estimators
    pr = model_v2.predict_race(sorted(mu), mu, pf, 1.0, P, {trio}, n_draws=20000, seed=3, screen=0)
    assert got == pytest.approx(pr["trio_probs"][trio], rel=0.08)  # draws=4000

def test_trio_probability_is_deterministic_for_a_seed():
    assert f(seed=9) == f(seed=9)
```

- [ ] **Step 2: Run them.** `.venv/Scripts/python.exe -m pytest tests/test_model_v2.py -k trio_probability -q`. Expected: FAIL (no attribute).

- [ ] **Step 3: Implement `trio_probability`.** This algorithm isn't fixed by the tests above, so here it is:

```
rng = random.Random(seed); ids = sorted(mu_var); rivals = [d for d in ids if d not in trio]
p3 = product of p_fin over trio; acc = 0.0
repeat draws times:
    t_eff = temp * (params["t_wild"] if rng.random() < params["p_wild"] else 1.0)
    log_weight = 0
    for d in ids:                                   # skills; tilt only the trio
        sd = sqrt(var_d); theta = sd / t_eff if d in trio else 0.0
        z = rng.gauss(0, 1) + theta
        log_weight += -theta * z + theta**2 / 2
        w[d] = exp(clamp((mu_d + z * sd) / t_eff, -30, 30))
    order rivals by (-w[d] * sqrt(p_fin[d] * (1 - p_fin[d])), d)
    exact = first exact_rivals; rest_total = sum(w[d] for d in the others if rng.random() < p_fin[d])
    atoms = [(0.0, 1.0)]; for d in exact: split each atom into (r, q*(1-p)) and (r + w[d], q*p)
    w3 = w[a] + w[b] + w[c]
    acc += exp(log_weight) * sum(q * model.pl_set_prob(trio, w, w3 + rest_total + r) for r, q in atoms)
return p3 * acc / draws
```

Docstring: the same model as `predict_race`. The trio's skill draws are tilted by their noise ÷ temperature and weighted back. The strongest rivals' retirements are summed exactly and the rest sampled, so the estimate is unbiased. It's unconditional on "≥3 cars finish", a difference that is negligible here.

- [ ] **Step 4: Run the tests.** Same command. Expected: PASS.

- [ ] **Step 5: Commit.** `git add src/compute/model_v2.py tests/test_model_v2.py && git commit -m "Add a low-noise trio probability estimator to model v2"`

---

### Task 3: Team display names (`data/constructor_names.json`)

**Files:**
- Create: `src/fetch/fetch_constructors.py`
- Create: `tests/test_fetch_constructors.py`
- Create: `postman/collections/F1 Podigami upstream APIs/Jolpica/All constructors.request.yaml`
- Modify: `src/datalib/schemas.py`, `src/datalib/repository.py`, `src/datalib/__init__.py`
- Modify: `src/update.py` (the STEPS list and the `--full` tuple)
- Modify: `tests/test_datalib.py` (the smoke line in `test_loaders_return_typed_objects`)
- Create (generated): `data/constructor_names.json`

**Interfaces:**
- Produces: schema `ConstructorNames(_Base): constructors: dict[str, str]`, `load_constructor_names() -> Constructors`, `save_constructor_names(data) -> None`, and `REGISTRY["constructor_names.json"]` (indent=2, not compact). Dict keys are written sorted.
- Produces: `fetch_constructors.missing_ids(names: dict[str, str], race_results: list[dict]) -> set[str]`, `fetch_constructors.parse_page(data: dict) -> dict[str, str]` (from `MRData.ConstructorTable.Constructors[*]` `constructorId`/`name`), and `fetch_constructors.fetch_all(get) -> dict[str, str]` (pages `limit=100` by `offset` until `MRData.total`). `get(url, params) -> dict` is injected so tests don't touch the network. `main(argv: list[str] | None = None) -> int`.

- [ ] **Step 1: Write failing tests**

```python
def test_missing_ids_lists_teams_the_map_lacks():
    rr = [{"results": [{"constructorId": "benetton"}, {"constructorId": "larrousse"}]}]
    assert fc.missing_ids({"benetton": "Benetton"}, rr) == {"larrousse"}

def test_parse_page_reads_id_and_name(): ...  # {"red_bull": "Red Bull"}

def test_fetch_all_pages_until_total():
    # fake get returning total=150 -> two calls with offsets 0 and 100, merged map
    assert [c["offset"] for c in calls] == [0, 100]

def test_main_skips_the_network_when_nothing_is_missing(monkeypatch, tmp_path):
    # get patched to raise; main([]) returns 0 and leaves the file unchanged

def test_main_keeps_the_old_map_when_the_fetch_fails(monkeypatch, tmp_path):
    # a team is missing, get raises requests.RequestException -> warning, exit 0, file unchanged
```

- [ ] **Step 2: Run them.** `.venv/Scripts/python.exe -m pytest tests/test_fetch_constructors.py -q`. Expected: FAIL (module missing).

- [ ] **Step 3: Implement.** The schema, repository, exports and fetcher follow `fetch_driver_races.py`'s `get()` conventions: `API_ROOT`, `USER_AGENT`, backoff on 429/5xx, 1 s sleep between pages. `main` fetches only when `--full` is passed or `missing_ids` is non-empty. It merges the fetched map over the existing one (team IDs never change meaning), saves, and prints counts. On `requests.RequestException` or `RuntimeError` it prints a warning to stderr and returns 0. In `update.py`, add `("Fetching team names", "fetch/fetch_constructors.py")` directly before `("Computing unlikeliest podiums", ...)`, and add `"fetch_constructors.py"` to the `--full` suffix tuple. Postman request (CRLF line endings, Postman's exact layout, order `11000`):

```
$kind: http-request
description: Every constructor's display name, 100 per page. Used by `src/fetch/fetch_constructors.py`, only when `race_results.json` names a team it hasn't seen (or under `--full`).
url: "{{jolpica}}/constructor_names.json?limit=100&offset={{offset}}"
method: GET
queryParams:
  - key: limit
    value: "100"
  - key: offset
    value: "{{offset}}"
    description: Read MRData.total.
order: 11000
```

- [ ] **Step 4: Run the tests.** `.venv/Scripts/python.exe -m pytest tests/test_fetch_constructors.py tests/test_postman_collection.py tests/test_datalib.py -q`. Expected: PASS (`test_registry_covers_every_committed_dataset` may skip until Step 5).

- [ ] **Step 5: Generate the data.** Run `.venv/Scripts/python.exe src/fetch/fetch_constructors.py --full`. Expected: `data/constructor_names.json` with ≥205 entries, including `"larrousse"` and `"benetton"`. Then `PYTHONPATH=src .venv/Scripts/python.exe -m datalib.validate`. Expected: `Validated 21 datasets OK.` Then rerun `fetch_constructors.py` with no flag. Expected: a no-network message.

- [ ] **Step 6: Commit** all files above, including `data/constructor_names.json`: `git commit -m "Add team display names from Jolpica's constructor list"`

---

### Task 4: Rewrite `compute_unlikeliest` and its schema

**Files:**
- Modify: `src/compute/compute_unlikeliest.py` (full rewrite of `compute` and `main`, new docstring)
- Modify: `src/datalib/schemas.py` (`UnlikeliestPerDriver`, `UnlikeliestTrio`, `UnlikeliestParams`)
- Modify: `src/fetch/fetch_driver_races.py` (docstring only: Unlikeliest no longer reads this file; the combo-driver pool is kept so the dataset doesn't churn)
- Rewrite: `tests/test_compute_unlikeliest.py`
- Regenerate: `data/unlikeliest.json`

**Interfaces:**
- Consumes: `model_v2.lights_out_means`, `model_v2.trio_probability` (Tasks 1–2), `load_constructors` (Task 3), and `compute.shared_drives.podium_trios`.
- Produces (schema):
  - `UnlikeliestPerDriver(name: str, constructor: str, grid: int, formRank: int)`
  - `UnlikeliestTrio(driverIds: list[str], names: list[str], probability: float, count: int, happened: RaceRef, starters: int, finishers: int, perDriver: list[UnlikeliestPerDriver])`
  - `UnlikeliestParams(topN: int, draws: int, exactRivals: int, excludedIndy: int, unscored: int)`. `Unlikeliest` keeps `params`, `asOf`, `trios`.
- Produces: `compute(race_results: list[dict], qualifying: list[dict], podiums: list[dict], combos: list[dict], constructor_names: dict[str, str], *, top_n: int = TOP_N, draws: int = DRAWS) -> dict`, plus `team_name(cid: str, names: dict[str, str]) -> str`.

Rules: `driverIds` are sorted. `names` and `perDriver` follow that order, with names from the podium records. `grid` is the raw classification value. `formRank` is the 1-based place among the race's starters by snapshot mean before the grid term, ties broken by driverId. `starters` = `len(starters(results))`, `finishers` = starters with a non-null position. `probability` = `float(f"{p:.4g}")`. Sort by `(probability, " | ".join(names).lower())`. `count`/`happened` come from the combo's `count`/`firstRace`. `asOf` = the latest podium, as today. A trio is unscored when its first race has no classification or any driver is absent from the snapshot.

- [ ] **Step 1: Write failing tests** on a synthetic history: 12 races, 6 drivers. `alf`/`bob` sit in the strong team `fast` and podium every race with `cas`; `dan` sits in the weak team `slow` and finishes last. In race 12, `dan` starts P6 and finishes P3 after `cas` retires.

```python
def test_the_long_shot_trio_ranks_first(): assert ids(top) == ("alf", "bob", "dan")
def test_probability_is_rounded_and_in_range(): 0 < p < 1 and float(f"{p:.4g}") == p
def test_happened_and_count_come_from_the_first_race(): round "1" for alf/bob/cas, count == 11
def test_per_driver_context(): dan -> constructor "Slow Cars", grid 6, formRank 6; starters 6; finishers 5
def test_team_name_falls_back_to_a_title_cased_id(): team_name("red_bull", {}) == "Red Bull"; team_name("matra-ford", {}) == "Matra-Ford"
def test_indy_500_trios_are_dropped_and_counted(): raceName "Indianapolis 500" -> absent, params["excludedIndy"] == 1
def test_shared_drive_race_scores_every_trio(): coDrivers on p3 -> both trios present
def test_a_podium_ahead_of_race_results_is_unscored(): podium for round 13 with no classification -> params["unscored"] == 1, no raise
def test_compute_is_deterministic(): compute(...) == compute(...)
def test_top_n_truncates_and_params_reported(): top_n=2 -> 2 trios; params == {"topN": 2, "draws": d, "exactRivals": 5, "excludedIndy": 0, "unscored": 0}
```

Pass `draws=64` in tests to keep them fast.

- [ ] **Step 2: Run them.** `.venv/Scripts/python.exe -m pytest tests/test_compute_unlikeliest.py -q`. Expected: FAIL.

- [ ] **Step 3: Implement** the schema change and `compute`/`main`. `main` loads `podiums.json`, `combos.json`, `race_results.json`, `qualifying.json` (as `{(season, round): entry}` inside `compute`) and `load_constructor_names().constructors`, then calls `save_unlikeliest`. It prints the top 10 as `1 in N` lines.

- [ ] **Step 4: Run the tests.** Same command. Expected: PASS.

- [ ] **Step 5: Regenerate and check the data.** Run `.venv/Scripts/python.exe src/compute/compute_unlikeliest.py` and time it. Expected: under 60 s. The top 30 should include Brazil 2019, Zandvoort 1968, Nürburgring 1999, Monza 2020 and Sakhir 2020 near the top, and Japan 1990 well below #1. Then `PYTHONPATH=src .venv/Scripts/python.exe -m datalib.validate`. Expected: OK. Run compute again, then `git diff --quiet data/unlikeliest.json` after staging the first output. Expected: identical.

- [ ] **Step 6: Commit** `src/compute/compute_unlikeliest.py src/datalib/schemas.py src/fetch/fetch_driver_races.py tests/test_compute_unlikeliest.py data/unlikeliest.json`: `"Rank unlikeliest podiums by lights-out model probability"`

---

### Task 5: The page

**Files:**
- Modify: `src/build/build_unlikeliest.py`
- Modify: `assets/podigami.css` (one rule next to `.rr-stat-wide .rr-stat-val`)
- Rewrite: `tests/test_build_unlikeliest.py`
- Modify: `tests/test_build_output.py::test_unlikeliest_has_ranked_table`
- Modify: `tests/test_e2e.py` (new test)

**Interfaces:**
- Consumes: the Task 4 schema.
- Produces: `format_odds(probability: float) -> str` (`"1 in N"`, N = `_round_sig2(1 / probability)`), `ordinal(n: int) -> str` (`1st 2nd 3rd 4th 11th 12th 13th 21st 22nd`), and `started_cell(e) -> str`. `ever_prob` and `_rates_cells` are deleted.

Drawer, in order:
1. `render_stat("Started", started, extra_class="rr-stat-wide")`. Each driver is `<span class="rr-each">P{grid} {esc(constructor)}</span>`, or `Pit lane {constructor}` when grid is 0, joined by ` &middot; `.
2. `render_stat("Form ranking", "8th &middot; 5th &middot; 22nd of 25")`
3. `render_stat("Finished", f"{finishers} of {starters} starters")`
4. `render_stat("Times it happened", str(count))`
5. the race stat (unchanged)
6. `render_link(combos_link(names), "See this trio")`

CSS: `.rr-each { white-space: nowrap; }`

Copy (exact):
- **Meta description:** `The most improbable podiums in F1 history, judged from the grid: trios who reached the rostrum together against the odds, given their cars, their form and where they started.`
- **Tagline:** `The podiums that <em>almost shouldn't have happened</em> &mdash; judged from the grid each race started from, with every driver's car and form taken into account.`
- **Section intro:** `Every trio ranked by how improbable their podium was on the day &mdash; the odds of exactly these three finishing in the top three, judged from the starting grid and each driver's form in the car they drove.`
- **As-of note:** `The odds are the chance of exactly this trio filling the podium at the race where it first happened, as the site's prediction model saw it at lights out: each driver's form and car up to that race, plus the grid it started from. Indianapolis 500 podiums (1950&ndash;1960) are left out: their drivers rarely raced anywhere else in the championship, so the model has nothing to judge them by. Up to date through the {season} {raceName} (round {round}).`

- [ ] **Step 1: Write failing tests**

```python
def test_format_odds_from_probability(): format_odds(1 / 154.3) == "1 in 150"; format_odds(1 / 6) == "1 in 6"
def test_ordinal(): [ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22)] == ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd"]
def test_drawer_shows_started_form_and_finishers():
    # Moreno/Piquet/Suzuki fixture
    assert "P8 Benetton" in html and "P9 Larrousse" in html
    assert "8th &middot; 5th &middot; 22nd of 25" in html
    assert "10 of 25 starters" in html
    assert "Podium rates" not in html and "Raced together" not in html
def test_pit_lane_start_is_named(): grid 0 -> "Pit lane Larrousse" and no "P0"
def test_started_names_are_escaped(): constructor "A & B" -> "A &amp; B"
```

Keep the existing hero, race-link, official-URL, repeat-count, table and empty-placeholder tests, rebuilt on the new fixture. In `test_build_output.py::test_unlikeliest_has_ranked_table`, add `assert "Form ranking" in html` and `assert "Indianapolis 500" in html`.

E2E:

```python
@pytest.mark.parametrize("wider_font", [False, True], ids=["site-font", "wider-font"])
@pytest.mark.parametrize("width", [320, 390])
def test_unlikeliest_open_drawers_fit_on_phones(dist, width, wider_font):
    # open every <details> in .rank-list, then no element inside .rank-wrap ends past its right edge
```

- [ ] **Step 2: Run them.** `.venv/Scripts/python.exe -m pytest tests/test_build_unlikeliest.py -q`. Expected: FAIL.

- [ ] **Step 3: Implement** the builder and CSS changes above.

- [ ] **Step 4: Run them.** `.venv/Scripts/python.exe -m pytest tests/test_build_unlikeliest.py tests/test_build_output.py tests/test_hooks.py tests/test_e2e.py -k "unlikeliest or ranked or hook or nothing_leaves" -q`. Expected: PASS.

- [ ] **Step 5: Look at it.** Run `.venv/Scripts/python.exe src/build_site.py`. Screenshot `dist/unlikeliest.html` with Playwright at 1280 and 390, with the first two drawers open. Check that the drawer reads cleanly and that names and per-driver lists line up.

- [ ] **Step 6: Commit** `src/build/build_unlikeliest.py assets/podigami.css tests/test_build_unlikeliest.py tests/test_build_output.py tests/test_e2e.py`: `"Show car, grid, form and finishers on the Unlikeliest page"`

---

### Task 6: Docs, full verification, ship

**Files:**
- Modify: `RELEASE_NOTES.md` (`## 2026-12-06` → `### Improvements`: one line on the new ranking with car/grid/form context and the Indy exclusion; PR number added once known)
- Modify: `README.md`: the Unlikeliest feature bullet, page-table row, file map (`compute_unlikeliest` inputs, new `fetch_constructors.py`, `constructor_names.json`) and the test count
- Modify: `CLAUDE.md`: the Unlikeliest row in the pages table (`Trios that happened despite the odds, ranked by the model's lights-out probability at the race they first happened`)

- [ ] **Step 1: Update the three docs** as listed.
- [ ] **Step 2: Full gate.** `.venv/Scripts/python.exe -m ruff check .`, `.venv/Scripts/python.exe -m ruff format --check .`, `PYTHONPATH=src .venv/Scripts/python.exe -m datalib.validate`, `.venv/Scripts/python.exe -m pytest -q`. Expected: all clean. E2E runs locally because Playwright is installed.
- [ ] **Step 3: Commit and ship** per CLAUDE.md. Open a PR into `develop` (template body, auto-merge `--squash`) and wait with `bash .claude/scripts/wait_for_pr.sh <pr>`, using the Bash tool with `gh` on PATH. Then open the promotion PR `develop → main` (auto-merge `--merge`). If it conflicts on `data/`, regenerate rather than pick a side: merge main into the promotion branch, rerun `compute_unlikeliest.py` (plus `compute_podigami.py`, `backtest.py` and `compute_scorecard.py` if their files conflict), and commit. Wait for the deploy. Confirm `https://nikokiru.github.io/f1podigami/unlikeliest.html` shows "Form ranking" in the drawer.
