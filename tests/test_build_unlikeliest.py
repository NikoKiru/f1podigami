"""Unit tests for the unlikeliest page's pure render helpers (no IO)."""

import pytest

from build import build_unlikeliest as bu
from datalib import UnlikeliestPerDriver, UnlikeliestTrio

JAPAN_1990 = [
    ("Roberto Moreno", "Benetton", 8, 8),
    ("Nelson Piquet", "Benetton", 6, 5),
    ("Aguri Suzuki", "Larrousse", 9, 22),
]


def trio(
    drivers=JAPAN_1990,
    probability=1 / 11403,
    count=1,
    starters=25,
    finishers=10,
    season="1990",
    rnd="15",
    race_name="Japanese Grand Prix",
):
    return UnlikeliestTrio(
        driverIds=[n.split()[-1].lower() for n, *_ in drivers],
        names=[n for n, *_ in drivers],
        probability=probability,
        count=count,
        happened={"season": season, "round": rnd, "raceName": race_name},
        starters=starters,
        finishers=finishers,
        perDriver=[
            UnlikeliestPerDriver(name=n, constructor=c, grid=g, formRank=f)
            for n, c, g, f in drivers
        ],
    )


# --- odds -------------------------------------------------------------------


def test_format_odds_from_probability():
    assert bu.format_odds(1 / 154.3) == "1 in 150"
    assert bu.format_odds(1 / 11403) == "1 in 11,000"


def test_format_odds_small_n_is_integer():
    assert bu.format_odds(1 / 6) == "1 in 6"


def test_ordinal():
    got = [bu.ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 101, 111)]
    assert got == [
        "1st",
        "2nd",
        "3rd",
        "4th",
        "11th",
        "12th",
        "13th",
        "21st",
        "22nd",
        "101st",
        "111th",
    ]


# --- responsive trio names ----------------------------------------------------


def test_render_trio_emits_full_and_abbreviated_names():
    out = bu.render_trio(["Esteban Ocon", "Sergio Pérez", "Lance Stroll"])
    assert out.count('class="dn-full"') == 3
    assert out.count('class="dn-abbr"') == 3
    assert "Esteban Ocon" in out  # full
    assert "E. Ocon" in out  # abbreviated for narrow screens


def test_render_trio_bills_antonelli_as_kimi():
    out = bu.render_trio(["Andrea Kimi Antonelli", "Lando Norris", "George Russell"])
    assert '<span class="dn-full">Kimi Antonelli</span>' in out
    assert ">K. Antonelli<" in out
    assert "Andrea" not in out


def test_render_trio_escapes_names():
    out = bu.render_trio(["A & B", "C D", "E F"])
    assert "A &amp; B" in out


def test_render_trio_separator_rides_with_the_name_before_it():
    """The "/" lives inside the name before it, so an inline trio wraps only
    after a separator and a stacked one simply hides it. The last carries none."""
    out = bu.render_trio(["Esteban Ocon", "Sergio Pérez", "Lance Stroll"])
    assert out.count('<span class="sep">/</span>') == 2
    assert '</span><span class="sep">/</span></span><span class="undriver">' in out
    assert out.endswith("L. Stroll</span></span>")


# --- the drawer ---------------------------------------------------------------


def test_drawer_shows_started_form_and_finishers():
    html = bu.render_row_entry(trio())
    assert '<span class="rr-each">P8 Benetton</span>' in html
    assert '<span class="rr-each">P9 Larrousse</span>' in html
    assert "8th &middot; 5th &middot; 22nd of 25" in html
    assert "10 of 25 starters" in html
    assert "Model ranking" in html and "Started" in html and "Classified" in html
    # the number includes the grid slot, and late retirements can be classified
    assert "Form ranking" not in html and "Finished" not in html
    assert "Podium rates" not in html and "Raced together" not in html


def test_started_line_wraps_only_between_drivers():
    html = bu.render_row_entry(trio())
    assert 'class="rr-stat rr-stat-wide"' in html
    assert "</span> &middot; <span" in html


def test_pit_lane_start_is_named():
    drivers = [JAPAN_1990[0], JAPAN_1990[1], ("Aguri Suzuki", "Larrousse", 0, 22)]
    html = bu.render_row_entry(trio(drivers=drivers))
    assert '<span class="rr-each">Pit lane Larrousse</span>' in html
    assert "P0" not in html


def test_started_names_are_escaped():
    drivers = [JAPAN_1990[0], JAPAN_1990[1], ("Aguri Suzuki", "A & B", 9, 22)]
    assert "P9 A &amp; B" in bu.render_row_entry(trio(drivers=drivers))


# --- rows -------------------------------------------------------------------


def test_render_row_entry_has_every_field_in_place():
    html = bu.render_row_entry(trio())
    assert 'class="rankrow' in html
    assert 'class="rr-rank"' not in html
    assert "1 in 11,000" in html  # odds headline
    assert "https://en.wikipedia.org/wiki/1990_Japanese_Grand_Prix" in html  # race link
    assert "Roberto Moreno" in html and "R. Moreno" in html


def test_render_row_entry_uses_official_f1_url_when_links_present():
    from datalib import RaceLink

    links = {"1990": {"15": RaceLink(id="999", slug="japan")}}
    html = bu.render_row_entry(trio(), links=links)
    assert "https://www.formula1.com/en/results/1990/races/999/japan/race-result" in html


def test_render_row_entry_hero_is_open():
    assert "rankrow-hero" in bu.render_row_entry(trio(), hero=True)
    assert "rankrow-hero" not in bu.render_row_entry(trio())


def test_render_row_entry_shows_repeat_count():
    assert ">2<" in bu.render_row_entry(trio(count=2))  # count cell shows 2
    assert "Times it happened" in bu.render_row_entry(trio())


def test_render_row_entry_race_on_face_and_in_stats():
    html = bu.render_row_entry(trio())
    # race link appears twice: on the desktop row face and in the stats drawer
    assert html.count("https://en.wikipedia.org/wiki/1990_Japanese_Grand_Prix") == 2
    assert 'class="rr-race"' in html
    assert 'class="rr-stat rr-stat-race"' in html


def test_render_cards_table_with_hero_first_row():
    entries = [trio(probability=p) for p in (1e-5, 1e-4, 1e-3)]
    html = bu.render_cards(entries)
    assert 'class="rank-wrap"' in html
    assert '<span class="rh-num">Odds</span>' in html
    assert '<span class="rh-race">Race</span>' in html
    assert 'class="rank-list"' in html
    assert html.count('class="rankrow') == 3
    assert html.count("rankrow-hero") == 1
    assert "<details open>" not in html
    assert 'class="rr-rank"' not in html


def test_render_cards_empty_shows_placeholder():
    assert "No trios." in bu.render_cards([])


@pytest.mark.parametrize("p", [0.5, 1e-6])
def test_format_odds_never_shows_a_fraction(p):
    assert "." not in bu.format_odds(p)
