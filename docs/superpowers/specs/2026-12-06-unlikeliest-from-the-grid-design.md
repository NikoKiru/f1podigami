# Unlikeliest podiums, judged from the grid

## Intent

The Unlikeliest page ranks podium trios that did happen by how improbable they
were. Its #1 is Moreno / Piquet / Suzuki at the 1990 Japanese GP, and the owner
pointed out why that feels wrong: Moreno was standing in for Nannini in a
Benetton that finished 3rd in the constructors' championship, so his podium was
not the shock his career numbers suggest.

The score today is `racesTogether × rate_A × rate_B × rate_C`, where each rate
is a driver's career podiums ÷ starts. That has three faults:

1. **Career, not car.** Moreno's 1-in-43 rate is diluted by backmarker years
   (Coloni, EuroBrun, Forti). Wurz's one-off McLaren drive (Imola 2005, #7) has
   the same problem.
2. **Hindsight.** A career rate includes everything after the race.
3. **Short overlaps count as surprise.** Collins / Frère / Perdisa (1956, #5)
   rank high mostly because the three only ever started one race together.

The new score is the probability, at the race where the trio first happened, that
exactly those three filled the podium. It's judged from what was known at lights
out: the site's prediction model (v2), run walk-forward over all history in its
grid-aware mode, plus that race's starting grid.

## Goals

- Rank every trio by the model's lights-out probability of that exact trio, at
  the race where it first happened. Lowest first, top 30 kept.
- Explain each entry with race context: each driver's car and starting slot, the
  model's ranking at lights out, and how many of the starters were classified.
- Leave out trios first produced by an Indianapolis 500 (1950–1960). The model
  knows nothing about Indy-only drivers, so every Indy podium looks like a shock.

## Non-goals

- No change to the prediction model, its parameters or the backtest numbers.
- No new page, no new nav entry, no visual restyle. The ranked table, its columns
  and its row behaviour stay as they are.
- No per-season constructor standings history: the model ranking carries the
  car's strength.

## Anti-goals

- The backtest's `model_eval.json` must not change by a byte. The grid-offset
  code moves into the model module, and the backtest has to reproduce itself
  exactly.
- The output must stay deterministic: same inputs, byte-identical
  `unlikeliest.json` (fixed seeds, rounded floats). The auto-update PRs depend
  on that.
- No network in the build stage. Constructor names reach the page through
  `unlikeliest.json`, not by the builder reading another dataset.

## Evidence (spike, 2026-12-06)

A throwaway pass scored every real podium with model v2:

| Trio | Today | From the grid |
|---|---|---|
| Moreno / Piquet / Suzuki, Japan 1990 | #1 | #14 (1 in 54,000) |
| Alonso / Schumacher / Wurz, Imola 2005 | #7 | #228 |
| Collins / Frère / Perdisa, Belgium 1956 | #5 | #161 |
| Button / de la Rosa / Heidfeld, Hungary 2006 | #10 | #6 |
| Ocon / Pérez / Stroll, Sakhir 2020 | #9 | #7 |

The new top five: Nürburgring 1999, Monza 2020, Zandvoort 1968, Austria 1975,
Brazil 2019. That spike used the noisy `predict_race` estimate. With the
shipped estimator (see Decisions) the top five are Brazil 2019, Zandvoort 1968,
Monza 2020, Sakhir 2020 and São Paulo 2024, and Japan 1990 is #19 (1 in 12,000). Race morning (before qualifying) was rejected: it puts Dijon 1979
at #1 (1 in 1.7 million) even though the Renaults started 1–2. From the grid it
drops to #36.

## Approaches

1. **Chosen: Unlikeliest runs its own grid-aware pass.** `compute_unlikeliest.py`
   runs `HistoryFilter(DEFAULT_PARAMS_V2, grid_aware=True)` over
   `race_results.json` + `qualifying.json`, with `snapshot_after_quali=True`. At
   each race that produced a never-seen trio, it scores that trio with a
   dedicated estimator (see Decisions). The grid offsets come from a helper moved
   out of the backtest's post-qualifying branch into `model_v2`, which the
   backtest then calls.
2. **Reuse the forecast's grid pass** in `compute_podigami.py`. Rejected: that
   pass only runs on race weekends after qualifying, and it builds the grid from
   the official grid and penalty data rather than the classification.
3. **Have the backtest write the data.** Rejected: the backtest is the integrity
   check, and tying page data to it mixes the two jobs.

## Decisions

The owner chose the grid-based approach and the Indy exclusion. The owner left
everything else to Claude, so the rest of this section is Claude's call.

- **Which race scores a trio:** the first race it happened at, from
  `podium_trios()` (so shared-car races before 1961 produce every trio they
  made). `count` and `happened` come from `combos.json` as today.
- **Indy exclusion:** a trio whose first race is the Indianapolis 500 is dropped.
  Indy races still feed the model's history pass, the same as the backtest.
- **Trios the model can't score:** if a trio's driver didn't start the race in
  his own right (absent from `starters()`), the trio is left out, and the count
  is reported in `params`.
- **Probability: a dedicated low-noise estimator, not `predict_race`.** A
  second spike found `predict_race` far too noisy in the tail. Even at 2,048
  draws, two seeds disagreed by up to 10 places in the top 30, and the median
  trio's odds differed by a factor of about 1.7. A long-shot podium gets its
  probability almost entirely from rare draws where the long shots have a great
  day and the favourites retire. The new `model_v2.trio_probability` uses the
  same model (Gaussian skill noise, independent finish probabilities,
  Plackett–Luce over the finishers at the circuit temperature) with two changes:
  - **The trio's own skill draws are tilted** by their noise ÷ temperature and
    weighted back (importance sampling).
  - **The 5 rivals whose survival moves the field total most**
    (worth × √(p(1−p))) have every finish/retire combination summed exactly. The
    other rivals' survival is still sampled, so the estimate stays unbiased.

  At 256 draws, two seeds agree within 3 places and about 7% on the odds
  (median). The final review found the mid-table looser (Monaco 1996 varied by
  35% between seeds), so a second pass rescores the lowest 2 × top_n trios at
  4,096 draws, cutting that to about 7%. The step takes about 50 s. Seeds follow the backtest
  convention, `20260704 + season*100 + round`. Stored to 4 significant figures.
- **Per-driver context:** car = the constructor on the driver's starting row,
  shown by its display name. Grid = the classification's `grid` value (0 means a
  pit-lane start). Model ranking (`formRank`) = the driver's place among that
  race's starters by lights-out strength, grid term included, ties broken by
  driverId. That's the same strength the odds use. Ratings from before the
  grid term were rejected: before 1994 they never see qualifying, so they
  rank pole-sitters as low as 13th. Also stored: starter and classified counts.
- **Constructor names:** a new dataset `data/constructor_names.json`
  (`constructorId → name`) and a fetcher `src/fetch/fetch_constructors.py`. The
  fetcher reads Jolpica's paged `/constructors.json`, but only when
  `race_results.json` names a constructor the map lacks, or under `--full`.
  Ordinary runs make no request. Compute falls back to a title-cased ID if a
  name is still missing. The Postman collection gets the matching request.
- **Schema:** `UnlikeliestTrio` becomes driverIds, names, probability, count,
  happened, starters, finishers, and perDriver[name, constructor, grid,
  formRank]. `racesTogether` and `score` go, and so do perDriver's podiums,
  starts and rate. `params` records topN, draws and the excluded/unscored
  counts.
- **Page:** the odds column shows `1 in N` = 1 / probability, rounded to 2
  significant figures. The drawer shows Started (`P8 Benetton · P6 Benetton · P9
  Larrousse`), Model ranking (`8th · 5th · 22nd of 25`), Classified (`10 of 25
  starters`), Times it happened, the race (phone), and See this trio. Names keep
  today's order (sorted driverId), and every per-driver list follows it. The
  tagline, section intro, method note and meta description are rewritten for
  the new meaning.
- **Docs:** RELEASE_NOTES, README (feature bullet, page table, file map, test
  count) and CLAUDE.md (page table line) are updated in the same PR.

## Left to the builder

- How the drawer's Started line wraps on phones, checked with `WIDER_FONT`.
- Where the new fetcher sits in `update.py`: after the race results fetch,
  before `compute_unlikeliest`.
