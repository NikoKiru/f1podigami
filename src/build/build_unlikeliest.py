"""Render data/unlikeliest.json into dist/unlikeliest.html.

The mirror of the Overdue page: podium trios that *did* happen, ranked by how
unlikely they were on the day. Every rank is a row in the shared ranked table
(``_rows.render_row``) that expands to show where each driver started and in
what car, where the model ranked them at lights out, how many cars were classified,
and how many times the trio hit. The #1 trio — the single most improbable
podium in F1 history — is the same closed row, marked only by an accent rail.

The headline "1 in N" is 1 / the model's lights-out probability of exactly this
trio at the race where it first happened (see compute_unlikeliest.py).
"""

from __future__ import annotations

import html
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "src"))
from _hooks import explore_grid  # noqa: E402
from _layout import (  # noqa: E402
    FOOTER,
    WELCOME,
    abbr_name,
    asset,
    breadcrumb_schema,
    combos_link,
    driver_name,
    head,
    nav,
    organization_schema,
    race_url,
)
from _rows import (  # noqa: E402
    render_link,
    render_race_link,
    render_row,
    render_section,
    render_stat,
    render_table,
)

from datalib import UnlikeliestTrio, load_race_links, load_unlikeliest  # noqa: E402

OUT_PATH = ROOT / "dist" / "unlikeliest.html"

# Grid tracks shared by the label strip and every row face: trio, odds,
# race, chevron.
COLS = "minmax(0,1fr) 110px 240px 26px"


def esc(s: str) -> str:
    return html.escape(str(s))


def _round_sig2(n: float) -> int:
    """Round to 2 significant figures (e.g. 154 -> 150, 1234 -> 1200); integers
    below 10 are returned as-is so we never print '1 in 5.8'."""
    if n < 10:
        return round(n)
    factor = 10 ** (math.floor(math.log10(n)) - 1)
    return int(round(n / factor) * factor)


def format_odds(probability: float) -> str:
    """'1 in N' odds of exactly this trio, from its lights-out probability."""
    return f"1 in {_round_sig2(1.0 / probability):,}"


def ordinal(n: int) -> str:
    """1st, 2nd, 3rd, 4th ... 11th, 12th, 13th ... 21st, 22nd."""
    if n % 100 in (11, 12, 13):
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def render_trio(names: list[str]) -> str:
    """The three drivers, each carrying a full and an abbreviated form so CSS can
    swap to 'E. Ocon' on narrow screens (matching the combos table). Each name
    carries the "/" after it, so inline a trio wraps only after a separator,
    and on a phone it stacks one name per line."""
    sep = '<span class="sep">/</span>'
    driver = (
        '<span class="undriver">'
        '<span class="dn-full">{full}</span>'
        '<span class="dn-abbr" aria-hidden="true">{abbr}</span>'
        "{sep}</span>"
    )
    names = [driver_name(n) for n in names]
    return "".join(
        driver.format(full=esc(n), abbr=esc(abbr_name(n)), sep=sep if i < len(names) - 1 else "")
        for i, n in enumerate(names)
    )


def started_cell(e: UnlikeliestTrio) -> str:
    """Each driver's grid slot and car, kept whole so a phone wraps the line
    only between drivers. Grid 0 is a pit-lane start."""
    parts = []
    for p in e.perDriver:
        slot = f"P{p.grid}" if p.grid > 0 else "Pit lane"
        parts.append(f'<span class="rr-each">{slot} {esc(p.constructor)}</span>')
    return " &middot; ".join(parts)


def _form_cell(e: UnlikeliestTrio) -> str:
    ranks = " &middot; ".join(ordinal(p.formRank) for p in e.perDriver)
    return f"{ranks} of {e.starters}"


def _race_link(e: UnlikeliestTrio, links: dict | None = None) -> str:
    h = e.happened
    return render_race_link(
        race_url(links or {}, h.season, h.round, h.raceName), h.season, h.raceName
    )


def _stats(e: UnlikeliestTrio, race: str) -> str:
    """Stat cells for the expanded drawer. The race repeats here because CSS
    moves it off the row face and into the drawer on phones."""
    return (
        render_stat("Started", started_cell(e), extra_class="rr-stat-wide")
        + render_stat("Model ranking", _form_cell(e))
        + render_stat("Classified", f"{e.finishers} of {e.starters} starters")
        + render_stat("Times it happened", str(e.count))
        + render_stat("Race", race, extra_class="rr-stat-race")
        + render_link(combos_link(e.names), "See this trio")
    )


def render_row_entry(e: UnlikeliestTrio, links: dict | None = None, hero: bool = False) -> str:
    """One leaderboard row. ``hero`` marks the top entry with an accent rail."""
    race = _race_link(e, links)
    return render_row(
        render_trio(e.names),
        format_odds(e.probability),
        _stats(e, race),
        race_html=race,
        hero=hero,
    )


def render_cards(entries: list[UnlikeliestTrio], links: dict | None = None) -> str:
    if not entries:
        return '<p class="rank-sub">No trios.</p>'
    rows = "".join(render_row_entry(e, links, hero=(i == 1)) for i, e in enumerate(entries, 1))
    # "Odds" rather than "Chance it ever happened": the label strip truncates
    # anything wider than its track, and the combinations table sets the
    # precedent for short column labels.
    return render_table(
        rows,
        value_label="Odds",
        cols=COLS,
        race_label="Race",
    )


def main() -> int:
    data = load_unlikeliest()
    as_of = data.asOf
    body = render_section(
        "Against the odds",
        "Every trio ranked by how improbable their podium was on the day &mdash; the odds of "
        "exactly these three finishing in the top three, judged from the starting grid and "
        "each driver&rsquo;s form in the car they drove.",
        render_cards(data.trios, load_race_links()),
    )

    page = f"""{
        head(
            "F1 Unlikeliest Podiums — Most Improbable Trios Ever",
            "podigami.css",
            description="The most improbable podiums in F1 history, judged from the grid: trios who reached the rostrum together against the odds, given their cars, their form and where they started.",
            page_path="unlikeliest.html",
            json_ld=[
                organization_schema(),
                breadcrumb_schema("Unlikeliest Podiums", "unlikeliest.html"),
            ],
        )
    }
<body>
{nav("unlikeliest.html")}
{WELCOME}
<header>
    <div class="container">
        <h1><span class="accent">F1</span> Unlikeliest Podiums</h1>
        <p class="tagline">The podiums that <em>almost shouldn't have happened</em> &mdash; judged from the grid each race started from, with every driver's car and form taken into account.</p>
    </div>
</header>
<main>
    <div class="container">
        {body}
        <p class="as-of">The odds are the chance of exactly this trio filling the podium at the race where it first happened, as the site's prediction model saw it at lights out: each driver's form and car up to that race, plus the grid it started from. <em>Model ranking</em> is where it placed each driver at lights out, grid slot included, and <em>Classified</em> counts the cars that were still running or close enough to the end to be classified. Indianapolis 500 podiums (1950&ndash;1960) are left out: their drivers rarely raced anywhere else in the championship, so the model has nothing to judge them by. Up to date through the {
        esc(as_of.season)
    } {esc(as_of.raceName)} (round {esc(as_of.round)}).</p>
        {explore_grid("unlikeliest.html")}
    </div>
</main>
{FOOTER}
<script src="{asset("theme.js")}"></script>
</body>
</html>
"""

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(page, encoding="utf-8")
    print(f"Wrote {OUT_PATH}")
    print(f"  trios: {len(data.trios)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
