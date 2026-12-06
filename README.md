<div align="center">

# 🏁 F1 Podigami

### A scorigami-style predictor for Formula 1 podiums — *which trio of drivers will share a podium for the very first time next?*

Turns **76 years** of F1 race data (1950–2026) into a fast, framework-free static site.
No server. No database. No JavaScript framework. Just Python, one `requests` dependency, and vanilla JS.

<br>

[![CI](https://github.com/NikoKiru/f1podigami/actions/workflows/ci.yml/badge.svg)](https://github.com/NikoKiru/f1podigami/actions/workflows/ci.yml)
[![CodeQL](https://github.com/NikoKiru/f1podigami/actions/workflows/codeql.yml/badge.svg)](https://github.com/NikoKiru/f1podigami/actions/workflows/codeql.yml)
[![Security](https://github.com/NikoKiru/f1podigami/actions/workflows/security.yml/badge.svg)](https://github.com/NikoKiru/f1podigami/actions/workflows/security.yml)
[![Deploy to GitHub Pages](https://github.com/NikoKiru/f1podigami/actions/workflows/deploy.yml/badge.svg)](https://github.com/NikoKiru/f1podigami/actions/workflows/deploy.yml)
[![Live site](https://img.shields.io/badge/live-nikokiru.github.io-e10600?style=flat-square&logo=githubpages&logoColor=white)](https://nikokiru.github.io/f1podigami/)

[![Python](https://img.shields.io/badge/python-3.11%20|%203.12%20|%203.13-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/tests-1516%20passing-brightgreen?style=flat-square&logo=pytest&logoColor=white)](tests/)
[![Coverage](https://img.shields.io/badge/coverage-%E2%89%A570%25-brightgreen?style=flat-square&logo=codecov&logoColor=white)](pyproject.toml)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json&style=flat-square)](https://github.com/astral-sh/ruff)
[![Data: Jolpica F1](https://img.shields.io/badge/data-Jolpica%20F1%20API-15151E?style=flat-square&logo=formula1&logoColor=white)](https://api.jolpi.ca)
[![Seasons](https://img.shields.io/badge/seasons-1950–2026-e10600?style=flat-square)](https://nikokiru.github.io/f1podigami/)

**[🔮 Live demo →](https://nikokiru.github.io/f1podigami/)**

</div>

---

## ✨ Features

- 🔮 **Podigami predictor** — ranks the never-before podium trios most likely to debut next, with a scorigami-style *"% chance the next race is brand-new"*.
- 🏷️ **Plate-style brand** — a white slanted P on a red plate, with matching favicon, touch icon and share image, and badges styled as number plates site-wide (red only for NEW / PODIGAMI).
- 📱 **Short landing page on phones** — the race card, chance box, trio lists, season list and FAQ fold down (the page is about 1.8 screens instead of 4½), and nothing collapses without JavaScript.
- 👋 **First-visit welcome** — a small card points new visitors to the FAQ, once, on whichever page they land on.
- 🧮 **Backtested model** — the algorithm was *chosen by data*, not guesswork (see [the model](#-how-the-predictor-works)).
- 🤝 **Shared drives** — until 1960 two drivers could share one car and both be classified, so those 18 races put more than one trio on the podium at once; every trio they produced counts, and the combinations table marks them.
- 🏁 **Next race + last race** — when and where the upcoming GP runs, in your local time, plus a compact recap of the last race's podium trio with its podigami status and linked history. On desktop the next circuit is drawn large across the band's right side, turned to whatever angle fills the space best.
- 🗓️ **Season timeline** — drag a year slider to see every trio that debuted on a podium in each season since 1950.
- ⏳ **Overdue trios** — driver pairs whose individual form says they *should* share a podium, but haven't yet.
- 🎲 **Unlikeliest podiums** — the mirror of Overdue: trios that *did* happen despite the odds, ranked by how big a fluke they were on the day. Each is judged from the grid that race started from, with every driver's car and form, and shows where each started, in what car, and where the model ranked them.
- 🤝 **Soulmates** — the shared-podium matrix showing which drivers have stood on the box together most.
- 📋 **Prediction scorecard** — every prediction as it was published, frozen at lights out and scored against the real podium.
- 🔗 **Cited sources** — every race links to its official Formula 1 result page, with a Wikipedia fallback.
- 📊 **Combinations table** — every unique 3-driver podium combination since 1950, sortable and filterable by driver or by season range (behind a slide-out filter panel on phones).
- 📱 **Mobile-first** — fully responsive, dark theme, locked in by CSS regression tests.
- ⚙️ **Zero-ops deploy** — rebuilds from committed JSON in CI; a guarded 15-minute poll auto-opens and merges a data-refresh PR after each race, which ships straight to GitHub Pages.

---

## 🏎️ Pages

| | Page | What it shows |
|---|---|---|
| 🔮 | **`index.html`** | The **Podigami predictor** — next/last race (with the upcoming qualifying time; the last race reads "NO PODIGAMI (n)" or "PODIGAMI"), most likely brand-new trio and a **trio board** ranking every trio in play for the next race — already-happened ones muted with their history on hover/tap, never-happened ones highlighted — all of which **refresh after qualifying using the starting grid** (with a collapsible current-form tower), season debut timeline (with quick-pick season chips), FAQ, plus live-stat discovery hooks and a "Keep exploring" grid routing to every other page (on phones: one "Explore" list, the FAQ behind "Questions & answers", the top 3 trios and the newest 3 new trios with buttons for the rest) |
| 🧩 | `combos.html` | Every unique three-driver combination that has shared a podium since 1950 — sortable, filterable by driver and season range (on mobile the filters fold into a slide-out panel), expandable (on phones each trio collapses to one row — its three drivers stacked one per line beside the podium count — with its detail on tap), with shared-drive podiums marked |
| ⏳ | `overdue.html` | Trios "overdue" to appear — driver pairs whose current form suggests a shared podium is imminent |
| 🎲 | `unlikeliest.html` | The mirror of Overdue — podium trios that *did* happen, ranked by the prediction model's lights-out odds of exactly that trio at the race where it first happened (Indianapolis 500 podiums left out), led by the single biggest fluke in F1 history |
| 🤝 | `soulmates.html` | Shared-podium matrix — which drivers have stood on the box together most often |
| 📋 | `scorecard.html` | How the predictions held up — each race's published prediction against its real podium, with the totals |

---

## 🔮 How the predictor works

![Backtested](https://img.shields.io/badge/backtested-1950–2026-1f6feb?style=flat-square)
![Engine](https://img.shields.io/badge/engine-Bayesian_ratings_(dbpl--v2)-e10600?style=flat-square)
![Top-1](https://img.shields.io/badge/exact_trio_top--1-16%25-brightgreen?style=flat-square)
![Top-3](https://img.shields.io/badge/trio_top--3-35%25-brightgreen?style=flat-square)
![Hold-outs](https://img.shields.io/badge/frozen_test_races-172-8957e5?style=flat-square)

A *podigami* = a 3-driver podium **set** that has **never** finished a podium together before.

The predictor is a **dynamic Bayesian rating engine** ([`src/compute/model_v2.py`](src/compute/model_v2.py)):

- **Pace** — every driver *and* every car carries a Gaussian rating (mean + uncertainty) over its log-worth. Each qualifying session and race classification since 1950 updates both with a closed-form truncated **Plackett–Luce** step; team lineage carries ratings across rebrands (Toro Rosso → AlphaTauri → RB, Jordan → … → Aston Martin).
- **Time** — ratings diffuse a little every race, more over a winter, a lot for cars when the technical regulations reset (2009, 2014, 2022, 2026…).
- **Survival** — exponentially-decayed DNF hazards, era-relative: mechanical failures charge the car, incidents charge the driver.
- **Chaos** — each circuit's grid→finish shuffle and DNF propensity adjust the prediction temperature and finish odds.
- **Grid** — once a race's qualifying is classified, the headline refreshes from a second rating pass that is **grid-aware**: it explains every past race by rating *plus* the grid it started from, so a win from pole counts for less than a podium from the back and the ratings are pace net of track position. The new qualifying order feeds through those ratings, and a **track-position term** then adds each car's advantage from the slot it starts in. The race-morning forecast keeps the plain ratings, which carry each car's usual starting position: with no grid yet, that is the right thing to know. The starting slots are **F1's official starting grid** — penalties applied, drivers without a lap time included — picked up automatically a few hours after qualifying and re-checked by the race-day watch in the hours before the start, so race-morning changes such as pit-lane starts count too; until it is published, hand-curated penalties in `data/grid_penalties.json` rebuild the grid from the qualifying order. The qualifying order itself still counts at face value — a penalised driver demonstrated that pace regardless of where they start. Mid-race retirements can be recorded by hand (`data/retirements.json`), taking a crashed or broken-down car out of the running field so the headline can be refreshed while the race is live.
- **Prediction** — the engine simulates the next race (deterministic seed): skill noise + who survives, with *exact* conditional Plackett–Luce trio probabilities per draw. `P(next race is new)` is the exact complement of every already-seen trio.

> **Why this model?** Walk-forward evaluation — tuned on 2010–2018 only, then scored on a frozen 2019–2026 test window (172 races) it never saw:
>
> | model | top-1 | top-3 | top-5 | log-loss |
> |---|---|---|---|---|
> | recency Plackett–Luce (previous) | 11.6% | 28.5% | 41.3% | 4.074 |
> | **rating engine (live, pre-qualifying)** | **16.3%** | **34.9%** | **43.6%** | **3.872** |
> | + qualifying order (post-qualifying) | 18.6% | 35.5% | 47.7% | 3.706 |
> | + grid position (post-qualifying) | 26.7% | 47.7% | 55.2% | 3.221 |
> | **+ ratings learned net of the grid (live, post-qualifying)** | **28.5%** | **46.5%** | **55.8%** | **3.172** |
>
>
> **One knob is not blind to the hold-out.** The driver-rating prior `sigma0_drv` was widened
> from 0.5 to 1.0 in Sept 2026 because at 0.5 the driver term carried only ~5% of a car+driver
> strength, so a driver could not overhaul a team-mate within a season however decisively he beat
> him. It wins both headline scores on the test window *and* on each of its halves separately, but
> the 2010–2018 tuner still prefers 0.5 — that window is peak car hegemony. It was therefore chosen
> with knowledge of post-2018 results, so 2019+ is no longer a clean out-of-sample estimate for that
> one knob; the next genuinely frozen check needs seasons after 2026. Every other knob is
> validation-tuned as described.
>
> Ablations: pace + reliability alone already beat v1; adding the qualifying order gave the biggest jump; a failure-order (attrition) channel earned zero weight and is off, as does an adaptive car-diffusion channel that lets a constructor's rating loosen when its form keeps shifting the same way — it won the tuning window and lost the hold-out, so it ships dormant. Once a race's qualifying is in, the grid order replays through the ratings, a grid-position term is added, and the ratings themselves are learned net of the grid; each step is gate-accepted on the same hold-out. Full ladder in [`data/model_eval.json`](data/model_eval.json).
>
> **The post-qualifying model was re-derived in Nov 2026.** The first grid term was scored against qualifying positions and its weight stopped at the top of a tuning grid that ended at 0.4. Scored against the grid each race really started from, with room to move, the weight settles at 1.0, the circuit modulation earns nothing and is off, and grid-aware learning wins its own gate. Measured the same way (on real starting grids), post-qualifying top-3 went from 41.9% to 46.5% and log-loss from 3.379 to 3.172 on the hold-out. Those figures assume the race's real grid; before F1 publishes it the site rebuilds the grid from qualifying and hand-entered penalties, and on that grid the model scores 44.7% and 3.232. Top-k is counted from a coarser simulation than log-loss, which is why the last row can trail the one above it on top-3 while beating it on both gated scores. The same review tried to improve the race-morning forecast and found nothing worth shipping. A wider re-tune of every knob won the tuning seasons and tied on the hold-out; simulating the grid before the race improved the new-trio chance but lost on trio log-loss; re-tuning season by season gained less than its own noise. Team-mates sharing one car draw and a wild-race mixture did not even win the tuning seasons, and qualifying lap-time gaps added too little on top of the corrected grid term to justify a new dataset. The race-morning model is unchanged.

---

## 🧱 Architecture

A three-stage pipeline: **fetch → compute → build**. Each stage reads committed JSON and writes the next.

```mermaid
flowchart TD
    classDef fetch fill:#15151E,stroke:#e10600,color:#fff
    classDef compute fill:#1f2630,stroke:#8b949e,color:#fff
    classDef build fill:#262d38,stroke:#f4c430,color:#fff
    classDef page fill:#0b0d12,stroke:#e10600,color:#fff
    classDef json fill:#161b22,stroke:#58a6ff,color:#8b949e

    API(("Jolpica F1 API"))
    OF(("OpenF1 API"))

    subgraph FETCH ["① Fetch  →  data/*.json"]
        direction LR
        FP["fetch_podiums"]:::fetch
        FR["fetch_race_results"]:::fetch
        FQ["fetch_qualifying"]:::fetch
        FG["fetch_current_drivers"]:::fetch
        FS["fetch_schedule"]:::fetch
        FO["fetch_openf1"]:::fetch
        FSG["fetch_starting_grid"]:::fetch
        FCN["fetch_constructors"]:::fetch
    end

    API -.-> FETCH
    OF -.-> FO
    OF -.-> FSG

    subgraph COMPUTE ["② Compute  →  data/*.json"]
        direction LR
        CC["count_combos"]:::compute
        CP["compute_podigami"]:::compute
        CO["compute_overdue"]:::compute
        CU["compute_unlikeliest"]:::compute
        CM["compute_soulmates"]:::compute
        BT["backtest"]:::compute
        CS["compute_scorecard"]:::compute
    end

    FETCH ==> COMPUTE

    subgraph BUILD ["③ Build  →  dist/"]
        direction LR
        BP["index.html"]:::build
        BC["combos.html"]:::build
        BO["overdue.html"]:::build
        BU["unlikeliest.html"]:::build
        BS["soulmates.html"]:::build
        BSC["scorecard.html"]:::build
    end

    COMPUTE ==> BUILD

    BUILD ==> GH["GitHub Pages"]:::page
```

All access to `data/*.json` goes through **`src/datalib/`** — Pydantic v2 schemas that validate every read and write. `load_*` returns typed model objects; `save_*` validates the payload and writes its canonical schema form — byte-identical to a load/dump round-trip, so regenerating never reformats committed data.

<details>
<summary>📁 <strong>Repository layout</strong></summary>

```text
src/
  fetch/        API fetchers              → data/*.json
  compute/      aggregation / modelling   → data/*.json
  build/        page renderers            → dist/*.html
  datalib/      Pydantic schemas + typed load/save (the data contract)
  build_site.py     render all pages + copy assets → dist/
  update.py         refresh data, then build
assets/         source CSS + JS (copied into dist/ at build time)
.claude/        Claude Code rules, commit hook and helper scripts
data/           committed JSON datasets the site builds from
dist/           generated, deployable site (git-ignored)
tests/          pytest suite (1516 tests, run in CI)
```

</details>

---

## 🚀 Quick start

```bash
# 1 · create + activate a virtual environment
python -m venv .venv
.venv\Scripts\activate         # Windows
source .venv/bin/activate      # macOS / Linux

# 2 · install dependencies
pip install -r requirements.txt

# 3 · build the site from the committed data (no network needed)
python src/build_site.py
#    → open dist/index.html
```

---

## 🛠️ Usage

| Command | When | What it does |
|---|---|---|
| `python src/build_site.py` | Anytime (offline) | Re-render all pages from committed data → `dist/` |
| `python src/update.py` | After each race | Incrementally fetch new podiums, classifications, qualifying + grid, recompute, rebuild |
| `python src/update.py --full` | First run / full rebuild | Re-fetch the entire race history from 1950 (slow), then rebuild |
| `PYTHONPATH=src python -m datalib.validate` | After editing data | Validate every dataset against its Pydantic schema |

---

## 🧪 Tests & CI

```bash
pip install -r requirements-dev.txt   # tooling: ruff, pytest-cov, pip-audit
ruff check . && ruff format --check .  # lint + format
pytest --cov                          # 1516 tests + coverage gate (≥70%)
```

The suite covers **pure helpers**, **cross-dataset integrity** (combos derive from podiums, podigami
from combos + grid…), **build determinism & link resolution**, **mobile-CSS regressions**, **schema
fidelity** (byte-identical load/save round-trips), and the **prediction model** (including edge cases
and backtesting).

Every push and PR runs a hardened pipeline:

| Workflow | What it enforces |
|---|---|
| [`ci.yml`](.github/workflows/ci.yml) | **Lint & format** (Ruff) · **tests** on Python 3.11 / 3.12 / 3.13 with a **coverage gate** · **build** + offline **link-check** of the generated HTML |
| [`codeql.yml`](.github/workflows/codeql.yml) | **CodeQL** static analysis of Python *and* the workflow files (weekly + on PRs) |
| [`security.yml`](.github/workflows/security.yml) | **pip-audit** for vulnerable dependencies · **gitleaks** secret scanning |
| [`deploy.yml`](.github/workflows/deploy.yml) | Test-gated publish to **GitHub Pages** |
| [`update.yml`](.github/workflows/update.yml) | Guarded **data refresh** — arms 3 h before every race and qualifying session (the post-qualifying prediction update included), then waits for F1's official starting grid and re-checks it on race morning, so a run is already waiting when results appear. It polls upstream in-run for up to 5 h and hands over to a fresh run if the results still aren't out, then opens an auto-merging PR; a weekly run forces a full reconciliation. A **watchdog** job checks that PR on every tick and raises an alert issue if it has sat unmerged for 45 min (failing check, conflict, auto-merge off); the issue stays quiet while the failure is unchanged and closes itself once no data PR is left open, so each new incident notifies afresh. A data update that changes an **already-published podium** is flagged — the PR is retitled and labelled `podium-revised` and an issue opens — without blocking the merge. |
| [`dependabot.yml`](.github/dependabot.yml) + [auto-merge](.github/workflows/dependabot-automerge.yml) | Weekly dependency PRs; patch/minor bumps auto-merge once CI is green |

All workflows run with **least-privilege permissions**, **concurrency cancellation**, and **pip
caching**. Quality settings live in [`pyproject.toml`](pyproject.toml).

---

## ☁️ Deployment

[`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) builds `dist/` and publishes it to
**GitHub Pages** on every push to `main` — **but only if the test suite passes first.** A failing
test fails the build job, so the deploy step is skipped and the live site stays on the last good build.

```mermaid
flowchart LR
    classDef ok fill:#1f2630,stroke:#2ea043,color:#fff
    classDef bad fill:#1f2630,stroke:#e10600,color:#fff
    classDef gate fill:#262d38,stroke:#f4c430,color:#fff
    classDef ci fill:#161b22,stroke:#58a6ff,color:#8b949e

    P[push to main] --> L[lint + format]:::ci --> T{tests<br/>py3.11–3.13}:::gate
    T -- pass --> V[validate schemas]:::ci --> B[build dist/]:::ok --> D[(GitHub Pages)]:::ok
    T -- fail --> X[deploy skipped<br/>site unchanged]:::bad
```

> **One-time setup:** *Settings → Pages → Build and deployment → Source: **GitHub Actions***.

---

## 🗂️ File map

| Script | Role |
|---|---|
| **Fetch** | |
| `src/fetch/fetch_podiums.py` | Fetch P1/P2/P3 for every race → `data/podiums.json` |
| `src/fetch/fetch_race_results.py` | Fetch full race classifications (grid, laps, status) → `data/race_results.json` |
| `src/fetch/fetch_qualifying.py` | Fetch qualifying session order (1994→) → `data/qualifying.json` |
| `src/fetch/fetch_current_drivers.py` | Fetch the current racing grid → `data/current_drivers.json` |
| `src/fetch/fetch_schedule.py` | Fetch race calendar + circuit track outlines → `data/schedule.json` |
| `src/fetch/fetch_constructor_standings.py` | Fetch constructor championship standings → `data/constructor_standings.json` |
| `src/fetch/fetch_driver_races.py` | Fetch per-driver race participation → `data/driver_races.json` |
| `src/fetch/fetch_constructors.py` | Every team's display name, fetched only when a team is missing → `data/constructor_names.json` |
| `src/fetch/fetch_openf1.py` | OpenF1 fast lane: fill the newest race/qualifying before Jolpica publishes |
| `src/fetch/fetch_starting_grid.py` | F1's official starting grid (penalties applied) for the next race, via OpenF1 → `data/starting_grids.json` |
| `src/fetch/api_cache.py` | Cache-buster for freshness-critical API reads (see below) |
| `src/fetch/track_geo.py` | Resolve circuit SVG track paths from geo data |
| **Compute** | |
| `src/compute/count_combos.py` | Aggregate podiums into unique trios → `data/combos.json` |
| `src/compute/shared_drives.py` | Expand a shared-drive podium (one car, two classified drivers) into every real trio |
| `src/compute/compute_podigami.py` | 🔮 Predict the next brand-new trio → `data/podigami.json` |
| `src/compute/compute_overdue.py` | Find trios overdue based on driver form → `data/overdue.json` |
| `src/compute/compute_unlikeliest.py` | Rank podium trios that happened by model v2's lights-out odds at their first race → `data/unlikeliest.json` |
| `src/compute/compute_soulmates.py` | Shared-podium matrix for the top 40 → `data/soulmates.json` |
| `src/compute/model.py` | Plackett–Luce strength model core (v1, fallback) |
| `src/compute/model_v2.py` | 🔮 Dynamic Bayesian rating engine (pace + reliability + chaos + simulation) |
| `src/compute/backtest.py` | Walk-forward ladder + tuners across hold-out seasons → `data/model_eval.json` |
| `src/compute/metrics.py` | Scoring metrics for model evaluation |
| `src/compute/compute_scorecard.py` | Freeze each prediction at lights out and score it → `data/prediction_log.json`, `data/scorecard.json` |
| **Build** | |
| `src/build/build_podigami_html.py` | Render `dist/index.html` (the predictor + next/last race) |
| `src/build/build_combos_html.py` | Render `dist/combos.html` |
| `src/build/build_overdue_html.py` | Render `dist/overdue.html` |
| `src/build/build_unlikeliest.py` | Render `dist/unlikeliest.html` |
| `src/build/build_soulmates_html.py` | Render `dist/soulmates.html` |
| `src/build/build_scorecard_html.py` | Render `dist/scorecard.html` |
| `src/build/build_404_html.py` | Render `dist/404.html` |
| `src/build/_layout.py` | Shared page chrome: `head()`, `nav()`, footer |
| `src/build/_rows.py` | Shared ranked table (Overdue / Unlikeliest / Soulmates), mirroring the combinations table: section heading, framed container, column labels, expandable rows |
| `src/build/flags.py` | Country flag SVGs |
| `src/build/track_art.py` | Turns the next circuit's outline to fill the race band (plus the hand-picked list of circuits shown the other way up) |
| `src/build/brand.py` | Plate logo mark and stacked "FORMULA 1 / PODIGAMI" wordmark |
| `src/build/_names.py` | Particle-aware surnames ("von Trips", "Piquet Jr.") and season-wide initials |
| `src/build/render_brand_assets.py` | Dev tool (hand-run, Playwright): regenerates `assets/apple-touch-icon.png` and `assets/og-image.png` |
| `src/build/team_colors.py` | Constructor colour lookup + contrast-safe text colour |
| **Data layer** | |
| `src/datalib/schemas.py` | Pydantic v2 schemas for every `data/*.json` |
| `src/datalib/repository.py` | Typed `load_*` / `save_*` functions |
| `src/datalib/validate.py` | CLI validator: `python -m datalib.validate` |
| **Orchestrators** | |
| `src/build_site.py` | Build `dist/` (render all pages + copy assets) |
| `src/update.py` | Refresh data, then build the site |

---

## 📡 Data source

All race data comes from the **[Jolpica F1 API](https://api.jolpi.ca)** — an Ergast-compatible
endpoint, no API key required. Race reports link to the **official Formula 1** result pages (with a Wikipedia fallback for any race not yet mapped).

The **newest** race and qualifying session come first from **[OpenF1](https://openf1.org)**: at the one race measured so far (the 2026 Spanish GP) it had the classification about three hours after the start, nearly four hours before Jolpica. OpenF1's rows are written in Jolpica's exact format, held back while the stewards could still change the podium, and replaced by Jolpica's as soon as it publishes (a changed podium raises an alert). All history comes from Jolpica. The post-qualifying prediction's starting grid is F1's official one, from OpenF1's mirror of formula1.com's starting-grid page.

To check the sources yourself, `postman/collections/` has a [Postman](https://www.postman.com) collection of every request the pipeline makes to Jolpica, OpenF1 and formula1.com, with a table of each response in Postman's Visualize tab. It's stored in Postman's folder format, where Postman's Collections panel finds it when the repo is opened as a Postman workspace.

<div align="center">
<sub>Includes the Indy 500 (1950–1960) · excludes Sprint races · predictions are for fun, not betting 🏎️</sub>
</div>
