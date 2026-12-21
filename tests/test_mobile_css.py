"""Mobile-CSS regression guards.

These lock in the responsive work so a future edit can't silently drop the
mobile layout. They read the source CSS in assets/ (not the build output).
"""

from pathlib import Path

import pytest

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def css(name: str) -> str:
    return (ASSETS / name).read_text(encoding="utf-8")


def test_index_table_becomes_cards():
    s = css("index.css")
    assert "@media (max-width: 600px)" in s
    assert "display: block" in s  # table -> block/card layout


def test_index_combo_row_collapses_to_one_line():
    """On phones a combination is one line — trio, podium count, chevron — with
    the last-race cell revealed only on expand, so 754 rows stay scannable.
    """
    import re

    s = css("index.css")
    block = s[s.index("@media (max-width: 600px)") :]
    assert re.search(
        r"tbody tr\.combo td\.last\s*\{[^}]*display:\s*none",
        block,
    ), "collapsed combo rows must hide the last-race cell on phones"
    assert re.search(
        r"tbody tr\.combo\.expanded td\.last\s*\{[^}]*display:\s*block",
        block,
    ), "expanding a combo row must reveal the last-race cell"
    assert 'content: "Last"' in block  # CSS-generated label on the revealed cell


def test_index_combo_rows_stay_one_table_on_mobile():
    """Rows divide with a hairline inside the table frame instead of floating as
    separate rounded cards — 754 of them must read as a list, not a stack."""
    import re

    s = css("index.css")
    block = s[s.index("@media (max-width: 600px)") :]
    row = re.search(r"tbody tr\.combo \{([^}]*)\}", block)
    assert row, "no mobile rule for tbody tr.combo"
    body = row.group(1)
    assert "border-top:" in body, "mobile combo rows need a hairline divider"
    assert "border-radius" not in body, "mobile combo rows must not be rounded cards"
    assert "margin-bottom" not in body, "mobile combo rows must not be gapped apart"


@pytest.mark.parametrize("name", ["index.css", "podigami.css"])
def test_trio_driver_names_never_split_across_lines(name):
    """A trio may wrap, but only between names — "M. Verstappen / L. Norris /"
    then "O. Piastri", never "O." stranded above "Piastri". Driver spans are
    nowrap; no breakpoint may switch one back to white-space: normal.
    """
    import re

    assert not re.search(r"driver\s*\{[^}]*white-space:\s*normal", css(name)), (
        "a breakpoint re-enables wrapping inside a driver's name"
    )


def test_combo_driver_names_are_nowrap():
    import re

    s = css("index.css")
    assert re.search(r"td\.drivers \.driver\s*\{[^}]*white-space:\s*nowrap", s)


def test_leaderboard_and_timeline_trios_stack_on_mobile():
    """Overdue and Unlikeliest stack a trio one driver per line on phones,
    hairline between, as the combinations table does. (Soulmates pairs are two
    short names and stay inline; the landing-page season list wraps surnames.)"""
    import re

    s = css("podigami.css")
    block = s[s.index("@media (max-width: 600px)") :]
    for drv in (r"\.rr-drivers \.oddriver", r"\.rr-drivers \.undriver"):
        assert re.search(drv + r"[^{]*\{[^}]*display:\s*block", block), f"{drv} must stack"
    for pair in (
        r"\.oddriver \+ \.oddriver",
        r"\.undriver \+ \.undriver",
    ):
        assert re.search(pair + r"[^{]*\{[^}]*border-top:\s*1px solid", block), (
            f"{pair} needs a hairline between stacked names"
        )
    assert not re.search(r"\.smdriver[^{]*\{[^}]*display:\s*block", block)


def test_trio_boundaries_outweigh_the_lines_inside_them_on_mobile():
    """Stacked, a trio's inner hairlines must read fainter than the rule between
    trios, or one trio's three names blur into the next three."""
    import re

    faint = r"border-top:\s*1px solid color-mix\("
    idx = css("index.css")
    idx = idx[idx.index("@media (max-width: 600px)") :]
    assert re.search(r"tbody tr\.combo \{[^}]*border-top:\s*1px solid var\(--border-strong\)", idx)
    assert re.search(r"\.driver \+ \.driver\s*\{[^}]*" + faint, idx)

    pod = css("podigami.css")
    pod = pod[pod.index("@media (max-width: 600px)") :]
    assert re.search(r"\.rankrow \+ \.rankrow > details\s*\{[^}]*var\(--border-strong\)", pod)
    assert re.search(r"\.tl-item\s*\{[^}]*var\(--border-strong\)", pod)
    assert re.search(r"\.undriver \+ \.undriver\s*\{[^}]*" + faint, pod)


def test_combo_trio_stacks_one_driver_per_line_on_mobile():
    """On a phone each trio is three lines, one name apiece, with a hairline
    between names in place of the "/" separators."""
    import re

    s = css("index.css")
    block = s[s.index("@media (max-width: 600px)") :]
    assert re.search(r"tbody tr\.combo td\.drivers \.driver\s*\{[^}]*display:\s*block", block)
    assert re.search(r"tbody tr\.combo td\.drivers \.sep\s*\{[^}]*display:\s*none", block)
    assert re.search(
        r"tbody tr\.combo td\.drivers \.driver \+ \.driver\s*\{[^}]*border-top:\s*1px solid",
        block,
    ), "stacked names need a hairline between them"


def test_index_inputs_prevent_ios_zoom():
    # >=16px font-size on inputs stops iOS auto-zoom on focus
    assert "font-size: 16px" in css("index.css")


@pytest.mark.parametrize("name", ["index.css", "podigami.css"])
def test_secondary_pages_have_phone_breakpoint(name):
    assert "@media (max-width: 600px)" in css(name)


def test_hero_team_name_truncates_on_mobile():
    """.hd-team must stay single-line on mobile so long team names ("Cadillac F1
    Team") don't wrap and grow one hero card taller than its siblings (#149).
    """
    import re

    s = css("podigami.css")
    assert re.search(
        r"@media \(max-width: 600px\).*?\.hd-team\s*\{[^}]*white-space:\s*nowrap",
        s,
        re.DOTALL,
    ), "Hero .hd-team must be forced to a single line inside the mobile breakpoint (fixes #149)"


def test_hook_grids_collapse_on_mobile():
    """The 2-up hook row and 2x2 explore grid must stack to one column on phones."""
    import re

    s = css("podigami.css")
    assert ".hook-card" in s and ".explore-grid" in s
    assert re.search(
        r"@media \(max-width: 600px\).*?\.hook-row[\s\S]*?grid-template-columns:\s*1fr",
        s,
        re.DOTALL,
    ), "hook-row/explore-grid must collapse to 1 column inside the 600px breakpoint"


def test_podigami_hero_trio_stacks_on_mobile():
    """The hero's three driver columns must stack on a phone.

    Replaces the old 720px check: the hero is no longer a two-column grid, so
    the 601-720px dead zone it guarded (#116) cannot recur. The surviving risk
    is the 3-up trio row, which at 600px would leave ~158px a column — no room
    to spare for a post-qualifying "Aston Martin · starts 12th" line.
    """
    import re

    s = css("podigami.css")
    mobile = re.search(r"@media \(max-width: 600px\)[\s\S]*", s)
    assert mobile, "podigami.css must keep the 600px breakpoint"
    assert re.search(
        r"\.hero-drivers\s*\{[^}]*grid-template-columns:\s*1fr",
        mobile.group(0),
    ), ".hero-drivers must collapse to one column inside the 600px breakpoint"


def test_band_track_shows_only_where_the_band_has_room():
    """The next circuit is drawn large beside the race rows, in full red. Where the
    band is too narrow to give it its own space the line would run under text, so
    the drawing is off by default and only a desktop min-width query turns it on."""
    import re

    s = css("podigami.css")
    base = re.sub(r"@media[^{]*\{(?:[^{}]*\{[^}]*\})*[^{}]*\}", "", s)
    assert re.search(r"\.band-track\s*\{[^}]*display:\s*none", base), (
        ".band-track must be hidden outside its media query"
    )
    block = r"@media \(min-width: (\d+)px\)\s*\{((?:[^{}]*\{[^}]*\})*[^{}]*)\}"
    queries = [
        m
        for m in re.finditer(block, s)
        if re.search(r"\.band-track\s*\{[^}]*display:\s*block", m.group(2))
    ]
    assert queries, ".band-track must be shown inside a min-width query"
    assert int(queries[0].group(1)) > 720, "the drawing is a desktop-only piece"


def test_circuit_plate_is_gone():
    """The framed plate and its caption were replaced by the band drawing."""
    s = css("podigami.css")
    for sel in (".nr-art", ".nr-track", ".nr-plate-cap", ".nr-noplate"):
        assert sel not in s, f"{sel} is dead CSS once the plate is gone"


def test_shared_nav_collapses_to_drawer_on_mobile():
    """At <=720px the inline nav links hide behind a burger that opens a left
    slide-out drawer (CSS checkbox core, so it works without JS)."""
    import re

    s = css("style.css")
    m = re.search(r"@media \(max-width: 720px\)[\s\S]*", s)
    assert m, "style.css must keep the 720px breakpoint"
    mobile = m.group(0)
    assert re.search(r"\.nav-links\s*\{[^}]*display:\s*none", mobile), (
        "inline nav links must hide on mobile"
    )
    assert re.search(r"\.nav-burger\s*\{[^}]*display:\s*(inline-)?flex", mobile), (
        "burger must appear on mobile"
    )
    # drawer starts off-canvas left and slides in when the checkbox is checked
    assert re.search(r"\.nav-drawer\s*\{[^}]*translateX\(-", s)
    assert ".nav-drawer-toggle:checked" in s


def test_rank_rows_keep_the_race_on_the_face_on_mobile():
    """Leaderboard rows: on phones the race takes a line of its own under the
    trio, so a closed row still says which race it was (Scorecard, Unlikeliest).
    It doesn't take taps there (the row opens instead); the drawer keeps the
    linked race cell. Driver names abbreviate."""
    import re

    s = css("podigami.css")
    assert "od-toggle" not in s, "the old JS Details-toggle CSS must be gone"
    block = re.search(r"@media \(max-width: 600px\)[\s\S]*", s).group(0)
    race = re.search(r"\n\s*\.rr-race\s*\{([^}]*)\}", block)
    assert race, "mobile must place the race on the row face"
    assert "display: none" not in race.group(1)
    assert re.search(r"grid-column:\s*1\s*/\s*-1", race.group(1)), race.group(1)
    assert re.search(r"\.rr-race a\s*\{[^}]*pointer-events:\s*none", block), (
        "the face race must not swallow the tap that opens the row"
    )
    assert re.search(r"\.rr-stat-race\s*\{[^}]*display:\s*flex", block), (
        "the drawer keeps the linked race, the phone's way to the race report"
    )
    assert ".rr-drivers .dn-full" in block and ".rr-drivers .dn-abbr" in block, (
        "row driver names must swap to abbreviated form on mobile"
    )


def test_season_slider_swaps_for_selects_on_mobile():
    """The dual-handle slider is a pointer control: below the 720px breakpoint
    it gives way to the From/To selects, the way .mobile-sort mirrors the
    sortable table headers.
    """
    import re

    s = css("index.css")
    assert ".filter-group.mobile-seasons {\n    display: none;\n}" in s

    block = re.search(r"@media \(max-width: 720px\) \{.*?\n\}\n", s, re.S)
    assert block, "expected a 720px breakpoint block"
    mobile = block.group(0)
    assert re.search(r"\.season-range \{\s*display: none;", mobile)
    assert re.search(r"\.filter-group\.mobile-seasons \{\s*display: flex;", mobile)


def test_filters_become_a_slide_out_panel_on_mobile():
    """The filter block is the tallest thing on the combinations page; below
    720px it must leave the flow for a drawer behind the "Filters" trigger so
    the table, not the controls, owns the top of a phone screen.
    """
    import re

    s = css("index.css")
    # Inert on widescreen: the trigger and the panel chrome are hidden.
    assert re.search(r"\.filter-toggle \{\s*display: none;", s)
    assert re.search(r"\.fp-head,\n\.fp-foot \{\s*display: none;", s)

    block = re.search(r"@media \(max-width: 720px\) \{.*?\n\}\n", s, re.S)
    assert block, "expected a 720px breakpoint block"
    mobile = block.group(0)
    assert re.search(r"\.filter-toggle \{\s*display: inline-flex;", mobile)
    assert re.search(r"\.filter-panel \{[^}]*position: fixed", mobile), (
        "the panel must be a fixed drawer inside the 720px breakpoint"
    )
    assert re.search(r"\.filter-panel \{[^}]*transform: translateX\(105%\)", mobile), (
        "the panel must start off-canvas"
    )
    assert re.search(r"\.fp-toggle:checked ~ \.filter-panel \{[^}]*translateX\(0\)", mobile), (
        "the checkbox core must slide the panel in with no JS"
    )


def test_season_slider_thumbs_stay_grabbable():
    """The two range inputs overlap, so the input surfaces must be
    click-through with pointer events restored on the thumbs alone.
    """
    s = css("index.css")
    assert ".sr-input {" in s
    assert "pointer-events: none;" in s
    assert s.count("pointer-events: auto;") >= 2  # webkit + moz thumb


def test_trio_board_window_shrinks_on_mobile():
    """A 12-row window is desktop-sized; on a phone it outgrows the viewport and
    the panel swallows the page, so the breakpoint must shorten it."""
    import re

    s = css("podigami.css")
    assert "--board-rows: 12" in s  # desktop default
    mobile = s[s.index("@media (max-width: 600px)") :]
    block = re.search(r"\.cand-scroll\s*\{([^}]*)\}", mobile)
    assert block, ".cand-scroll has no mobile override"
    rows = re.search(r"--board-rows:\s*(\d+)", block.group(1))
    assert rows and int(rows.group(1)) < 12


def test_trio_board_chains_scroll_to_the_page():
    """The board is a panel mid-page, not a modal: reaching the end of the list
    must hand the gesture back to the page instead of trapping the reader."""
    import re

    s = css("podigami.css")
    block = re.search(r"\.cand-scroll \{([^}]*)\}", s)
    assert block, ".cand-scroll rule missing"
    assert not re.search(r"overscroll-behavior:\s*contain", block.group(1)), (
        ".cand-scroll must not contain overscroll — it strands the reader in the board"
    )


def test_trio_board_bubble_fits_phone_width():
    """Capped well inside the viewport, not merely to it: allowed to fill the
    screen the bubble stopped reading as a tooltip and became a band across the
    list."""
    s = css("podigami.css")
    mobile = s[s.index("@media (max-width: 600px)") :]
    assert "max-width: min(300px, calc(100vw - 32px))" in mobile


def test_trio_board_fade_is_an_overlay_not_a_mask():
    """A mask on the scroll container makes it a containing block for
    position:fixed descendants and clips them, which truncated the history
    bubbles to a sliver. The fade must stay an overlay on the wrapper."""
    s = css("podigami.css")
    assert "mask-image" not in s, "a mask on the board would clip the fixed bubbles"
    assert ".cand-board.has-more::after" in s


def test_trio_board_scrollbar_clears_the_percentages():
    """The percentages sit flush right, so a scrollbar beside them touches the
    digits unless the board leaves room, and a full-width fade washes it out."""
    import re

    s = css("podigami.css")
    start = s.index("@media (hover: hover) and (pointer: fine)")
    mouse = s[start : s.index("@supports not selector(::-webkit-scrollbar)")]

    room = re.search(r"\.cand-scroll \{[^}]*padding-right:\s*(\d+)px", mouse)
    assert room and int(room.group(1)) >= 8, "the rows must stop short of the scrollbar"
    bar = re.search(r"\.cand-scroll::-webkit-scrollbar \{[^}]*width:\s*(\d+)px", mouse)
    assert bar, "the scrollbar must be styled, not the native bar with arrows"
    fade = re.search(r"\.cand-board::after \{[^}]*right:\s*(\d+)px", mouse)
    assert fade and int(fade.group(1)) >= int(room.group(1)) + int(bar.group(1))


def test_trio_board_scrollbar_keeps_webkit_styling_alive():
    """Chromium drops every ::-webkit-scrollbar rule once scrollbar-width or
    scrollbar-color is set, so those two must only reach Firefox."""
    import re

    s = css("podigami.css")
    guarded = re.search(r"@supports not selector\(::-webkit-scrollbar\) \{.*?\n\}", s, re.S)
    assert guarded, "Firefox has no ::-webkit-scrollbar and needs its own rule"
    assert "scrollbar-color" in guarded.group(0)
    rest = s.replace(guarded.group(0), "")
    assert "scrollbar-width" not in rest
    assert "scrollbar-color" not in rest


def _hides(selector: str, css_text: str) -> bool:
    """A rule whose selector list names ``selector`` (a whole class, not a
    prefix of a longer one) sets ``display: none``."""
    import re

    sel = re.escape(selector) + r"(?![\w-])"
    return bool(re.search(r"(?:^|[},])\s*[^{}]*" + sel + r"[^{]*\{[^}]*display:\s*none", css_text))


def test_phone_first_screen_trims_the_landing_page():
    """On a phone "Most likely trios" has to start in the first screen, so the
    race card loses its locality line and session times (the track drawing is
    desktop-only), and the chance box its long sentence, full-name cards and
    accuracy line. Each rule is scoped to the landing page: podigami.css also
    styles four other pages."""
    s = css("podigami.css")
    phone = s[s.index("@media (max-width: 600px)") :]
    for sel in (
        ".nr-circuit",
        ".nr-date",
        ".hc-label-long",
        ".hero-pick",
        ".hp-prob",
        ".gp-full",
    ):
        assert _hides(".landing " + sel, phone), (
            f"{sel} must hide on the landing page's phone layout"
        )


def test_phone_only_pieces_stay_hidden_on_desktop():
    """The short label, short pick line, "GP" and the start time exist only for
    phones: outside the breakpoint they must not show, so desktop stays as it was."""
    s = css("podigami.css")
    base = s[: s.index("@media (max-width: 600px)")]
    for sel in (".hc-label-short", ".hero-pick-short", ".gp-abbr", ".nr-start"):
        assert _hides(sel, base), f"{sel} must be hidden outside the phone breakpoint"


def test_landing_title_is_hidden_from_view_not_from_readers():
    """The landing page's title strip is off screen at every width, but its <h1>
    stays in the DOM for search engines and screen readers: the clip pattern,
    never display:none, and in no media query. The other pages keep theirs."""
    import re

    s = css("podigami.css")
    rules = list(re.finditer(r"\.landing-head\s*\{([^}]*)\}", s))
    assert len(rules) == 1, ".landing-head needs exactly one rule"
    rule = rules[0]
    preceding = s[: rule.start()]
    assert preceding.count("{") == preceding.count("}"), (
        ".landing-head must not sit in a media query"
    )
    body = rule.group(1)
    assert "display: none" not in body
    assert re.search(r"clip-path:\s*inset\(50%\)", body)
    assert re.search(r"position:\s*absolute", body)


def test_badge_classes_have_no_round_pill_radius():
    """Badges take their corners from the plate family, never a 999px pill."""
    import re

    badges = {
        ".race-pill",
        ".shared-badge",
        ".sc-tag",
        ".cand-pill",
        ".tl-chip",
        ".nr-tag",
        ".lr-tag",
    }
    for path in ASSETS.glob("*.css"):
        text = path.read_text(encoding="utf-8")
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
            if "999px" not in body or "border-radius" not in body:
                continue
            for sel in selectors.split(","):
                base = re.match(
                    r"\s*(?:a)?(\.[\w-]+)", sel.strip().split()[-1] if sel.strip() else ""
                )
                assert not base or base.group(1) not in badges, f"{path.name}: {sel.strip()}"


def test_hook_kickers_wrap_instead_of_overflowing_the_card():
    """A kicker is a nowrap plate, but "Next up: {long race name}" must wrap."""
    s = css("style.css")
    block = s[s.index(".hook-kicker.plate {") :].split("}", 1)[0]
    assert "white-space: normal;" in block


def test_selected_season_chip_keeps_its_border_on_hover():
    s = css("podigami.css")
    assert ".tl-chip:not(.is-on):hover" in s


def test_plate_chip_sets_its_own_padding():
    s = css("style.css")
    block = s[s.index(".plate-chip {") :].split("}", 1)[0]
    assert "padding: 4px 9px;" in block


def test_hero_accuracy_note_keeps_a_space_before_its_link():
    """.hp-prob is a flex row, which drops the space between the sentence and
    "See the scorecard"; the column gap puts it back."""
    import re

    s = css("podigami.css")
    rule = re.search(r"\n\.hp-prob\s*\{([^}]*)\}", s).group(1)
    gap = re.search(r"gap:\s*([^;]+);", rule).group(1).split()
    assert len(gap) == 2 and gap[1] not in ("0", "0px"), rule
