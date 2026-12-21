"""Playwright e2e suite for interactive JS: slider, combos filter/sort, theme, tooltips.

Requires Playwright + Chromium. In CI this runs in the dedicated e2e job.
On a dev machine without Playwright installed the tests are skipped gracefully.
"""

import re
from contextlib import contextmanager
from datetime import datetime, timedelta

import pytest

pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402


def _url(dist, filename, query=""):
    return (dist / filename).resolve().as_uri() + query


def _show_a_season_with_trios(page):
    """The list opens on the current season, which can have no new trio yet in its
    first races. The first-season chip always has some."""
    page.wait_for_selector(".tl-chip")
    if not page.locator(".tl-item").count():
        page.locator(".tl-chip").first.click()
    page.wait_for_selector(".tl-item")


# ── Timeline slider + sparkline bars (podigami.js) ─────────────────────────


def test_sparkline_click_updates_year(dist):
    """Clicking a sparkline bar updates #tl-year and marks the bar .on."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1000, "height": 1600})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector("#tl-slider")

        page.locator(".tl-bar[data-season='1980']").click()

        assert page.text_content("#tl-year") == "1980"
        assert page.locator(".tl-bar.on").get_attribute("data-season") == "1980"
        browser.close()


def test_slider_input_updates_year_and_count(dist):
    """Setting the slider to 1950 via input event updates the year readout."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1000, "height": 1600})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector("#tl-slider")

        page.locator("#tl-slider").evaluate(
            "(el, v) => { el.value = v; el.dispatchEvent(new Event('input')); }",
            "1950",
        )
        page.wait_for_function("document.getElementById('tl-year').textContent === '1950'")

        assert page.text_content("#tl-year") == "1950"
        count = page.text_content("#tl-count")
        assert count and len(count) > 0
        browser.close()


# ── Trio names on phones (index.css, podigami.css, podigami.js) ────────────


@pytest.mark.parametrize(
    ("page_name", "group", "driver"),
    [
        ("combos.html", "tbody tr.combo td.drivers", ".driver"),
        ("overdue.html", ".rr-drivers", ".oddriver"),
        ("unlikeliest.html", ".rr-drivers", ".undriver"),
    ],
)
def test_trios_stack_one_whole_name_per_line_on_phones(dist, page_name, group, driver):
    """On a phone every trio is three lines, one name apiece: a name never
    splits ("M." above "Verstappen") and never shares a line with another."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.goto(_url(dist, page_name))
        page.wait_for_selector(f"{group} {driver}")
        bad = page.evaluate(
            """([group, driver]) => {
                const bad = [];
                for (const g of document.querySelectorAll(group)) {
                    const tops = [];
                    for (const d of g.querySelectorAll(driver)) {
                        const name = d.querySelector('.dn-abbr') || d;
                        const r = document.createRange();
                        r.selectNodeContents(name.firstChild);
                        const lines = r.getClientRects();
                        if (lines.length !== 1) bad.push('split: ' + name.textContent);
                        else tops.push(lines[0].top);
                    }
                    if (tops.some((t, i) => i && t <= tops[i - 1])) {
                        bad.push('shared line: ' + g.textContent);
                    }
                }
                return bad.slice(0, 5);
            }""",
            [group, driver],
        )
        browser.close()
    assert bad == []


# ── Info-tip tooltips (podigami.js) ────────────────────────────────────────


def test_info_tip_tap_toggles(dist):
    """Tapping an info-tip opens it; a second tap closes it."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 400, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".info-tip:visible")

        tip = page.locator(".info-tip:visible").first
        assert not tip.evaluate("el => el.classList.contains('open')")

        tip.click()
        assert tip.evaluate("el => el.classList.contains('open')")
        assert tip.get_attribute("aria-expanded") == "true"

        tip.click()
        assert not tip.evaluate("el => el.classList.contains('open')")
        assert tip.get_attribute("aria-expanded") == "false"
        browser.close()


def test_info_tip_outside_tap_dismisses(dist):
    """A document-level click outside the tip removes .open from it."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 400, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".info-tip:visible")

        tip = page.locator(".info-tip:visible").first
        tip.click()
        assert tip.evaluate("el => el.classList.contains('open')")

        # Dispatch directly on document — bubbles past any stopPropagation on the tip.
        page.evaluate(
            "document.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}))"
        )
        assert not tip.evaluate("el => el.classList.contains('open')")
        browser.close()


def test_info_tip_escape_dismisses(dist):
    """Pressing Escape closes an open tooltip."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 400, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".info-tip:visible")

        tip = page.locator(".info-tip:visible").first
        tip.click()
        assert tip.evaluate("el => el.classList.contains('open')")

        page.keyboard.press("Escape")
        assert not tip.evaluate("el => el.classList.contains('open')")
        browser.close()


# ── Next-race box (podigami.js) ────────────────────────────────────────────


def test_next_race_shows_local_time(dist):
    """The .nr-date element contains '(your time)' after the JS rewrites it."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1000, "height": 800})
        page.goto(_url(dist, "index.html"))

        if not page.locator(".next-race[data-datetime]").count():
            pytest.skip("no next-race box in this build")
        if not page.locator(".nr-date").count():
            pytest.skip("no .nr-date element")

        assert "your time" in (page.locator(".nr-date").text_content() or "")
        browser.close()


def test_next_race_localises_qualifying_too(dist):
    """Qualifying joins the race on one line and is converted out of UTC.

    The race time was always localised; qualifying used to ship as a separate
    UTC-only line, leaving two different clocks in one card.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1000, "height": 800})
        page.goto(_url(dist, "index.html"))

        if not page.locator(".next-race[data-quali-datetime]").count():
            pytest.skip("next race has no qualifying entry in this build")

        when = page.locator(".nr-date").text_content() or ""
        assert "Quali" in when
        assert "your time" in when
        assert "UTC" not in when
        browser.close()


def _race_start(page):
    """The next race's start as baked into the page, or skip when there is none."""
    box = page.locator(".next-race[data-datetime]")
    if not box.count():
        pytest.skip("no next-race box in this build")
    return datetime.fromisoformat(box.get_attribute("data-datetime").replace("Z", "+00:00"))


def test_next_race_shows_no_countdown(dist):
    """Before the race the card says when it is, and nothing ticks."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1000, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.clock.set_fixed_time(_race_start(page) - timedelta(days=1, hours=8))
        page.reload()

        assert page.locator(".nr-status").is_hidden()
        card = page.locator(".next-race").inner_text()
        assert "Lights out" not in card
        assert not re.search(r"\d+h \d+m", card), card
        browser.close()


@pytest.mark.parametrize(
    "hours_in, message",
    [(1, "Lights out — race underway"), (5, "Awaiting results")],
)
def test_next_race_says_so_once_the_race_has_started(dist, hours_in, message):
    """The box only rolls over when results land, which can take hours, so the
    date alone would describe a race already run as still to come."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1000, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.clock.set_fixed_time(_race_start(page) + timedelta(hours=hours_in))
        page.reload()

        assert page.locator(".nr-status-text").text_content() == message
        browser.close()


def test_next_race_status_appears_on_a_page_left_open(dist):
    """Nobody reloads to find out the race has started."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1000, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.clock.install(time=_race_start(page) - timedelta(seconds=30))
        page.reload()
        assert page.locator(".nr-status").is_hidden()

        page.clock.run_for(2 * 60 * 1000)

        assert page.locator(".nr-status-text").text_content() == "Lights out — race underway"
        browser.close()


# ── Combos filter (index.js) ───────────────────────────────────────────────


def test_combos_filter_hides_non_matching_rows(dist):
    """Typing a driver name hides rows that don't include that driver."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        total = int(page.text_content("#total-count") or "0")
        page.locator(".filters input[data-filter]").first.fill("hamilton")

        visible = int(page.text_content("#visible-count") or "0")
        assert 0 < visible < total

        all_match = page.evaluate(
            """() =>
            Array.from(document.querySelectorAll('tr.combo'))
                .filter(r => r.style.display !== 'none')
                .every(r => r.dataset.drivers.includes('hamilton'))
            """
        )
        assert all_match
        browser.close()


def test_combos_filter_two_distinct_drivers(dist):
    """Two filter inputs with distinct names narrows results to their shared rows."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        inputs = page.locator(".filters input[data-filter]")
        inputs.nth(0).fill("hamilton")
        inputs.nth(1).fill("verstappen")

        visible = int(page.text_content("#visible-count") or "0")
        assert visible > 0

        all_match = page.evaluate(
            """() =>
            Array.from(document.querySelectorAll('tr.combo'))
                .filter(r => r.style.display !== 'none')
                .every(r =>
                    r.dataset.drivers.includes('hamilton') &&
                    r.dataset.drivers.includes('verstappen')
                )
            """
        )
        assert all_match
        browser.close()


def test_combos_deep_link_prefills_filters(dist):
    """?d=Name query params pre-fill the filter inputs and narrow the table."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html", "?d=Hamilton&d=Verstappen"))
        page.wait_for_selector("tr.combo")

        inputs = page.locator(".filters input[data-filter]")
        assert inputs.nth(0).input_value() == "Hamilton"
        assert inputs.nth(1).input_value() == "Verstappen"

        visible = int(page.text_content("#visible-count") or "0")
        assert visible > 0
        browser.close()


def _combos_state(dist, query):
    """What a visitor sees after arriving at the combinations page with ``query``."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html", query))
        page.wait_for_selector("tr.combo", state="attached")
        state = {
            "visible": int(page.text_content("#visible-count") or "0"),
            "empty_shown": page.locator("#empty-state").is_visible(),
            "title": page.text_content("#empty-title"),
            "text": page.text_content("#empty-text"),
            "never": "never" in (page.get_attribute("#empty-state", "class") or ""),
            "injected": page.locator("#empty-state img").count(),
            "grid": page.get_attribute("#empty-state", "data-grid"),
        }
        browser.close()
    return state


@pytest.mark.parametrize(
    ("plain", "accented"),
    [
        ("raikkonen", "R%C3%A4ikk%C3%B6nen"),
        ("perez", "P%C3%A9rez"),
        ("hakkinen", "H%C3%A4kkinen"),
        ("hulkenberg", "H%C3%BClkenberg"),
    ],
)
def test_search_ignores_accents(dist, plain, accented):
    """Nobody has an ä on their keyboard by accident, so typing the plain letters
    has to find the same drivers, and the accented spelling has to keep working."""
    found = _combos_state(dist, f"?d={plain}")["visible"]
    assert found > 0
    assert found == _combos_state(dist, f"?d={accented}")["visible"]


def test_a_trio_that_never_happened_is_named_as_such(dist):
    state = _combos_state(dist, "?d=Fangio&d=Senna&d=Hamilton")
    assert state["visible"] == 0
    assert state["empty_shown"] and state["never"]
    assert state["title"] == "Never happened"
    assert state["text"].startswith(
        "Juan Fangio, Ayrton Senna and Lewis Hamilton have never shared a podium."
    )


def test_a_pair_that_never_happened_is_named_as_such(dist):
    state = _combos_state(dist, "?d=Fangio&d=Hamilton")
    assert state["never"]
    assert state["text"].startswith("Juan Fangio and Lewis Hamilton have never")


def test_an_ambiguous_name_is_quoted_as_typed(dist):
    """ "schumacher" could be three drivers, and the sentence holds for all of them,
    but it can't pick one to name."""
    state = _combos_state(dist, "?d=schumacher&d=Fangio&d=Senna")
    assert state["never"]
    assert state["text"].startswith("“schumacher”, Juan Fangio and Ayrton Senna have never")


def test_a_shared_surname_means_the_driver_still_racing(dist):
    state = _combos_state(dist, "?d=Verstappen&d=Fangio")
    if "Max Verstappen" not in state["grid"]:
        pytest.skip("this season's grid has no Verstappen to prefer")
    assert state["text"].startswith("Max Verstappen and Juan Fangio have never")


def test_the_same_driver_twice_is_not_a_trio_that_never_happened(dist):
    state = _combos_state(dist, "?d=Hamilton&d=Hamilton")
    assert state["visible"] == 0
    assert not state["never"]
    assert state["title"] == "No matches"


def test_a_name_nobody_has_is_still_a_plain_no_match(dist):
    state = _combos_state(dist, "?d=Hamilton&d=Nobodyatall")
    assert not state["never"]
    assert state["title"] == "No matches"
    assert state["text"] == "Try a different driver name."


def test_a_trio_outside_the_season_range_is_not_called_never_happened(dist):
    state = _combos_state(dist, "?d=Hamilton&d=Alonso&from=1950&to=1960")
    assert state["visible"] == 0
    assert not state["never"]
    assert state["title"] == "Not in these seasons"


def test_a_typed_name_cannot_inject_markup(dist):
    state = _combos_state(dist, "?d=Fangio&d=%3Cimg%20src%3Dx%3E&d=Senna")
    assert state["injected"] == 0


def test_a_never_happened_trio_on_the_grid_could_still_be_a_podigami(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")
        # The first grid trio nobody has seen, whichever season the data is in.
        names = page.evaluate(
            """() => {
                const grid = document.getElementById('empty-state').dataset.grid.split('|');
                const rows = [...document.querySelectorAll('tr.combo')];
                const seen = new Set(rows.map(r => r.dataset.drivers.split(' | ').sort().join()));
                for (let a = 0; a < grid.length; a++) {
                    for (let b = a + 1; b < grid.length; b++) {
                        for (let c = b + 1; c < grid.length; c++) {
                            const trio = [grid[a], grid[b], grid[c]];
                            const key = trio.map(n => n.toLowerCase()).sort().join();
                            if (!seen.has(key)) return trio;
                        }
                    }
                }
                return null;
            }"""
        )
        browser.close()
    assert names is not None
    query = "?" + "&".join("d=" + n.replace(" ", "%20") for n in names)
    state = _combos_state(dist, query)
    assert state["never"]
    assert "could still be a podigami" in state["text"]


@pytest.mark.parametrize(
    ("page_name", "expected"),
    [
        ("overdue.html", "never"),
        ("soulmates.html", "rows"),
        ("unlikeliest.html", "rows"),
        ("scorecard.html", "rows"),
    ],
)
def test_a_row_leads_on_to_its_drivers_on_the_combinations_page(dist, page_name, expected):
    """The three ranked pages used to be dead ends. An overdue trio has by definition
    never happened, so its link lands on the page saying exactly that."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, page_name))
        page.wait_for_load_state("load")
        row = page.locator(".rankrow").first
        row.locator("summary").click()
        row.locator(".rr-link").click()
        page.wait_for_url("**/combos.html?*")
        page.wait_for_selector("tr.combo", state="attached")
        visible = int(page.text_content("#visible-count") or "0")
        title = page.text_content("#empty-title")
        browser.close()
    if expected == "never":
        assert (visible, title) == (0, "Never happened")
    else:
        assert visible > 0


@pytest.mark.parametrize(
    "page_name", ["overdue.html", "unlikeliest.html", "soulmates.html", "scorecard.html"]
)
def test_a_ranked_page_ends_with_the_way_on(dist, page_name):
    html = (dist / page_name).read_text(encoding="utf-8")
    explore = html[html.index('class="panel explore"') :]
    explore = explore[: explore.index("</section>")]
    assert 'href="combos.html"' in explore
    assert f'href="{page_name}"' not in explore


# ── Combos filter panel (index.js) ─────────────────────────────────────────


def test_combos_filter_panel_opens_and_closes_on_mobile(dist):
    """On a phone the filters are off-canvas until the trigger is tapped, and
    the "Show N trios" button puts them away again."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 400, "height": 800})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        panel = page.locator("#filter-panel")
        toggle = page.locator(".filter-toggle")
        assert toggle.is_visible()
        assert panel.bounding_box()["x"] >= 400, "panel should start off-canvas"

        toggle.click()
        page.wait_for_function(
            "document.querySelector('#filter-panel').getBoundingClientRect().right <= 400"
        )
        assert toggle.get_attribute("aria-expanded") == "true"
        assert page.evaluate("document.documentElement.classList.contains('drawer-open')")

        page.locator(".fp-done").click()
        page.wait_for_function(
            "document.querySelector('#filter-panel').getBoundingClientRect().x >= 400"
        )
        assert toggle.get_attribute("aria-expanded") == "false"
        assert not page.evaluate("document.documentElement.classList.contains('drawer-open')")
        browser.close()


def test_combos_filter_panel_reports_active_filters(dist):
    """The trigger badge counts the filters in force, and the panel's button
    counts the rows they leave — both while the panel is shut."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 400, "height": 800})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        toggle = page.locator(".filter-toggle")
        assert not toggle.evaluate("el => el.classList.contains('has-active')")

        page.locator(".filter-toggle").click()
        page.locator(".filters input[data-filter]").first.fill("hamilton")
        page.locator("#season-from-sel").select_option("2015")

        # one driver box + a narrowed season range
        assert page.text_content("#filter-count") == "2"
        assert toggle.evaluate("el => el.classList.contains('has-active')")
        visible = page.text_content("#visible-count")
        assert page.text_content(".fp-done") == f"Show {visible} trios"
        browser.close()


def test_combos_filter_panel_is_inline_on_desktop(dist):
    """Widescreen keeps the filters in the flow above the table — no trigger,
    no drawer."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        assert not page.locator(".filter-toggle").is_visible()
        assert page.locator(".filters").is_visible()
        assert page.eval_on_selector("#filter-panel", "el => getComputedStyle(el).position") == (
            "static"
        )
        browser.close()


# ── Combos season range (index.js) ─────────────────────────────────────────


def _set_range(page, lo, hi):
    """Drive the widescreen slider the way a drag would."""
    page.evaluate(
        """([lo, hi]) => {
            const to = document.getElementById('season-to');
            const from = document.getElementById('season-from');
            to.value = hi; to.dispatchEvent(new Event('input'));
            from.value = lo; from.dispatchEvent(new Event('input'));
        }""",
        [str(lo), str(hi)],
    )


def test_season_range_keeps_only_trios_that_raced_in_it(dist):
    """A narrowed window hides every trio without a podium inside it."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        total = int(page.text_content("#visible-count") or "0")
        _set_range(page, 2001, 2003)
        visible = int(page.text_content("#visible-count") or "0")
        assert 0 < visible < total

        every_row_raced_in_window = page.evaluate(
            """() =>
            Array.from(document.querySelectorAll('tr.combo'))
                .filter(r => r.style.display !== 'none')
                .every(r => r.dataset.races.split(';').some(e => {
                    const y = Number(e.split('|')[0]);
                    return y >= 2001 && y <= 2003;
                }))
            """
        )
        assert every_row_raced_in_window
        assert page.text_content("#season-readout") == "2001 – 2003"
        browser.close()


def test_season_range_recomputes_count_and_last_seen(dist):
    """Count and Last seen describe the window, not the trio's whole life."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        _set_range(page, 2001, 2003)

        agrees = page.evaluate(
            """() =>
            Array.from(document.querySelectorAll('tr.combo'))
                .filter(r => r.style.display !== 'none')
                .every(r => {
                    const inRange = r.dataset.races.split(';')
                        .map(e => e.split('|'))
                        .filter(e => Number(e[0]) >= 2001 && Number(e[0]) <= 2003);
                    const shownCount = Number(r.querySelector('.count').textContent);
                    const shownYear = r.querySelector('.last .year').textContent;
                    const latest = inRange.reduce((a, b) =>
                        Number(a[0]) * 1000 + Number(a[1]) >= Number(b[0]) * 1000 + Number(b[1]) ? a : b);
                    return shownCount === inRange.length && shownYear === latest[0];
                })
            """
        )
        assert agrees
        browser.close()


def test_season_range_restores_lifetime_figures(dist):
    """Widening back to the full span puts the all-time numbers back."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        def counts():
            return page.evaluate(
                "() => Array.from(document.querySelectorAll('tr.combo'))"
                ".map(r => r.dataset.drivers + ':' + r.querySelector('.count').textContent)"
                ".sort().join()"
            )

        before = counts()
        _set_range(page, 2001, 2003)
        _set_range(page, 1950, int(page.get_attribute(".season-range", "data-max")))

        assert counts() == before
        assert page.text_content("#season-readout") == "All seasons"
        browser.close()


def test_season_range_hides_out_of_window_pills(dist):
    """The expanded detail shows only the seasons the window covers, so the
    pills add up to the Count beside them."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        _set_range(page, 2001, 2003)
        consistent = page.evaluate(
            """() => {
                const row = Array.from(document.querySelectorAll('tr.combo'))
                    .find(r => r.style.display !== 'none');
                const detail = row.nextElementSibling;
                const shown = Array.from(detail.querySelectorAll('.season-row'))
                    .filter(sr => sr.style.display !== 'none');
                const seasons = shown.map(sr => Number(sr.dataset.season));
                const pills = shown.reduce(
                    (n, sr) => n + sr.querySelectorAll('.race-pill').length, 0);
                return seasons.every(y => y >= 2001 && y <= 2003)
                    && pills === Number(row.querySelector('.count').textContent);
            }"""
        )
        assert consistent
        browser.close()


def test_season_range_handles_do_not_cross(dist):
    """Dragging "from" past "to" stops it at "to" rather than inverting."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        _set_range(page, 1990, 2000)
        page.evaluate(
            """() => {
                const from = document.getElementById('season-from');
                from.value = '2020'; from.dispatchEvent(new Event('input'));
            }"""
        )
        assert page.input_value("#season-from") == "2000"
        assert page.input_value("#season-to") == "2000"
        browser.close()


def test_season_selects_mirror_the_slider(dist):
    """On mobile the From/To selects drive the same state, and push past each
    other rather than clamping."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        assert page.locator("#season-from-sel").is_visible()
        assert not page.locator("#season-from").is_visible()

        page.select_option("#season-from-sel", "2010")
        page.select_option("#season-to-sel", "2012")
        assert page.input_value("#season-from") == "2010"
        assert page.input_value("#season-to") == "2012"

        # picking a From beyond the current To pushes To along
        page.select_option("#season-from-sel", "2015")
        assert page.input_value("#season-to-sel") == "2015"
        browser.close()


def test_season_range_deep_link(dist):
    """?from=&to= pre-sets the window on load."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html", "?from=2001&to=2003"))
        page.wait_for_selector("tr.combo")

        assert page.input_value("#season-from") == "2001"
        assert page.input_value("#season-to") == "2003"
        assert page.text_content("#season-readout") == "2001 – 2003"
        assert "from 2001–2003" in (page.text_content("#range-note") or "")

        total = int(page.text_content("#total-count") or "0")
        visible = int(page.text_content("#visible-count") or "0")
        assert 0 < visible < total
        browser.close()


def test_season_range_deep_link_swaps_reversed_bounds(dist):
    """A reversed ?from/?to is read as the window it describes."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html", "?from=2003&to=2001"))
        page.wait_for_selector("tr.combo")

        assert page.input_value("#season-from") == "2001"
        assert page.input_value("#season-to") == "2003"
        browser.close()


def test_clear_button_resets_the_season_range(dist):
    """Clear is enabled by a narrowed window alone, and resets it."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        total = int(page.text_content("#total-count") or "0")
        assert page.locator("#clear-filters").is_disabled()
        _set_range(page, 2001, 2003)
        assert page.locator("#clear-filters").is_enabled()

        page.locator("#clear-filters").click()
        assert page.input_value("#season-from") == "1950"
        latest = page.get_attribute(".season-range", "data-max")
        assert page.input_value("#season-to") == latest
        assert page.text_content("#season-readout") == "All seasons"
        assert int(page.text_content("#visible-count") or "0") == total
        browser.close()


def test_season_range_combines_with_driver_filter(dist):
    """The two filters intersect rather than replacing one another."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        page.locator(".filters input[data-filter]").first.fill("schumacher")
        with_driver = int(page.text_content("#visible-count") or "0")
        _set_range(page, 2001, 2003)
        both = int(page.text_content("#visible-count") or "0")
        assert 0 < both < with_driver

        all_match = page.evaluate(
            """() =>
            Array.from(document.querySelectorAll('tr.combo'))
                .filter(r => r.style.display !== 'none')
                .every(r => r.dataset.drivers.includes('schumacher')
                    && r.dataset.races.split(';').some(e => {
                        const y = Number(e.split('|')[0]);
                        return y >= 2001 && y <= 2003;
                    }))
            """
        )
        assert all_match
        browser.close()


def test_clear_button_drops_the_driver_deep_link(dist):
    """Clear empties the URL too, so a reload can't put the filter back.

    A visitor arriving from a trio link elsewhere on the site lands with ?d=
    names in the URL. Clearing has to retract those as well as the inputs —
    otherwise the table shows everything while the address bar still says it is
    filtered, and the next reload silently re-applies it.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html", "?d=Max+Verstappen&d=George+Russell"))
        # attached, not visible: the deep link hides the first row on arrival.
        page.wait_for_selector("tr.combo", state="attached")

        total = int(page.text_content("#total-count") or "0")
        assert page.input_value(".filters input[data-filter] >> nth=0") == "Max Verstappen"
        filtered = int(page.text_content("#visible-count") or "0")
        assert 0 < filtered < total

        page.locator("#clear-filters").click()

        assert page.evaluate("() => location.search") == ""
        assert int(page.text_content("#visible-count") or "0") == total
        browser.close()


def test_driver_filter_is_reflected_in_the_url(dist):
    """Typing a driver name makes the view shareable, the way ?from/?to already are."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        assert page.evaluate("() => location.search") == ""
        page.locator(".filters input[data-filter]").first.fill("hamilton")

        assert page.evaluate("() => new URLSearchParams(location.search).getAll('d')") == [
            "hamilton"
        ]
        browser.close()


# ── Combos sort (index.js) ─────────────────────────────────────────────────


def test_combos_active_column_click_toggles_direction(dist):
    """Clicking the already-active column header toggles its sort direction."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        th = page.locator("th[data-sort='count']")
        assert th.evaluate(
            "el => el.classList.contains('active') && el.classList.contains('dir-desc')"
        )

        th.click()
        assert th.evaluate(
            "el => el.classList.contains('active') && el.classList.contains('dir-asc')"
        )

        th.click()
        assert th.evaluate(
            "el => el.classList.contains('active') && el.classList.contains('dir-desc')"
        )
        browser.close()


def test_combos_clicking_new_column_makes_it_active(dist):
    """Clicking a non-active column sets it as the active sort and deactivates others."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_selector("tr.combo")

        page.locator("th[data-sort='drivers']").click()

        assert page.locator("th[data-sort='drivers']").evaluate(
            "el => el.classList.contains('active')"
        )
        assert not page.locator("th[data-sort='count']").evaluate(
            "el => el.classList.contains('active')"
        )
        browser.close()


# ── Theme toggle (theme.js) ────────────────────────────────────────────────


def test_theme_toggle_flips_data_theme(dist):
    """Clicking the theme button switches data-theme between 'dark' and 'light'."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1000, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector("#theme-toggle")

        initial = page.locator("html").get_attribute("data-theme")
        page.locator("#theme-toggle").click()
        after = page.locator("html").get_attribute("data-theme")
        assert after in ("light", "dark") and after != initial
        browser.close()


def test_theme_toggle_updates_theme_color_meta(dist):
    """Toggling the theme changes the theme-color <meta> content value."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1000, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector("#theme-toggle")

        before = page.locator("meta[name='theme-color']").get_attribute("content")
        page.locator("#theme-toggle").click()
        after = page.locator("meta[name='theme-color']").get_attribute("content")
        assert after != before
        browser.close()


def test_theme_persists_across_reload(dist):
    """Theme choice is stored in localStorage and survives a page reload."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1000, "height": 800})
        page = ctx.new_page()
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector("#theme-toggle")

        page.locator("#theme-toggle").click()
        toggled = page.locator("html").get_attribute("data-theme")

        page.reload()
        page.wait_for_selector("#theme-toggle")
        assert page.locator("html").get_attribute("data-theme") == toggled

        ctx.close()
        browser.close()


# ── Trio board scrollbar (podigami.css) ────────────────────────────────────


def test_trio_board_scrollbar_clears_the_percentages(dist):
    """The percentages sit flush right, and the native bar beside them touched
    the digits. Scrollbars have to be switched on for this: headless hides them
    by default, which would leave no bar to measure."""
    with sync_playwright() as p:
        browser = p.chromium.launch(ignore_default_args=["--hide-scrollbars"])
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".cand-prob")

        bar, gap = page.evaluate(
            """() => {
                const board = document.querySelector('.cand-scroll');
                const bar = board.offsetWidth - board.clientWidth;
                const text = document.createRange();
                text.selectNodeContents(document.querySelector('.cand-prob'));
                const barLeft = board.getBoundingClientRect().right - bar;
                return [bar, barLeft - text.getBoundingClientRect().right];
            }"""
        )
        browser.close()
    assert 0 < bar <= 6, f"expected the slim bar, got a {bar}px one"
    assert gap >= 8, f"the percentages sit {gap:.1f}px from the scrollbar"


# ── Trio board history bubbles (podigami.js) ───────────────────────────────
# A hover-dismissed popover containing a link is fragile: the pointer has to
# travel to reach the link, and whatever hides the bubble races the click.


def _open_first_board_bubble(page):
    tip = page.locator(".trio-tip").first
    tip.scroll_into_view_if_needed()
    tip.hover()
    return tip


def test_trio_bubble_opens_on_hover(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".trio-tip")

        tip = _open_first_board_bubble(page)
        assert tip.evaluate("el => el.classList.contains('open')")
        browser.close()


def test_trio_bubble_survives_pointer_travel_to_its_link(dist):
    """Regression: the bubble sat in a gap below the row that belonged to
    neither element, so moving the mouse toward "See all" fired mouseleave and
    closed it before the link could be reached."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".trio-tip")

        tip = _open_first_board_bubble(page)
        link = tip.locator(".trio-bubble a")
        box = link.bounding_box()
        # Walk the pointer down to the link the way a hand would, crossing the gap.
        start = tip.bounding_box()
        steps = 8
        for i in range(1, steps + 1):
            page.mouse.move(
                start["x"]
                + start["width"] / 2
                + (box["x"] + box["width"] / 2 - start["x"] - start["width"] / 2) * i / steps,
                start["y"]
                + start["height"] / 2
                + (box["y"] + box["height"] / 2 - start["y"] - start["height"] / 2) * i / steps,
            )
        assert tip.evaluate("el => el.classList.contains('open')"), (
            "bubble closed while the pointer travelled to its own link"
        )
        browser.close()


def test_trio_bubble_stays_flush_under_a_transformed_ancestor(dist):
    """The bubble is position:fixed, so any transformed ancestor becomes its
    containing block and its viewport coordinates land relative to that instead.

    The scroll-reveal transition (`.reveal.reveal-in` animates transform for
    0.5s) puts a transform on the enclosing panel, so hovering a row while its
    panel is still animating in used to drop the bubble hundreds of pixels below
    its row. Same trap as a mask-image or filter on any ancestor.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".trio-tip")

        # Hold the panel in the state the reveal transition passes through.
        page.evaluate(
            "() => { const t = document.querySelector('.trio-tip');"
            " t.closest('.panel').style.transform = 'translateY(12px)'; }"
        )
        tip = page.locator(".trio-tip").first
        tip.scroll_into_view_if_needed()
        tip.hover()

        gap = page.evaluate(
            """() => {
                const t = document.querySelector('.trio-tip.open');
                const b = t.querySelector('.trio-bubble').getBoundingClientRect();
                const a = t.getBoundingClientRect();
                // Flush below the row, or flush above it when flipped.
                return Math.min(Math.abs(b.top - a.bottom), Math.abs(b.bottom - a.top));
            }"""
        )
        assert gap < 2, f"bubble sits {gap:.0f}px from its row instead of flush against it"
        browser.close()


def test_trio_bubble_link_navigates_to_combos(dist):
    """Regression: the document-level close ran during the same click dispatch
    and hid the anchor, cancelling its navigation."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".trio-tip")

        tip = _open_first_board_bubble(page)
        tip.locator(".trio-bubble a").click()
        page.wait_for_url("**/combos.html*")
        assert "combos.html" in page.url
        assert "d=" in page.url
        browser.close()


def test_trio_bubble_opens_on_touch_tap(dist):
    """Regression: a tap synthesises mouseenter (which opened the bubble) before
    click (which toggled it shut), so the first tap appeared to do nothing."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True)
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".trio-tip")

        tip = page.locator(".trio-tip").first
        tip.scroll_into_view_if_needed()
        tip.tap()
        assert tip.evaluate("el => el.classList.contains('open')"), (
            "first tap left the bubble closed"
        )
        browser.close()


def test_trio_bubble_stays_tooltip_sized_on_a_phone(dist):
    """It read as a band across the list rather than a tooltip: 366px of a
    390px viewport."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True)
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".trio-tip")

        tip = page.locator(".trio-tip").first
        tip.scroll_into_view_if_needed()
        tip.tap()
        width = tip.evaluate("el => el.querySelector('.trio-bubble').getBoundingClientRect().width")
        assert width <= 320, f"bubble is {width}px wide on a 390px screen"
        # ...but still fully on screen
        rect = tip.evaluate(
            "el => { const r = el.querySelector('.trio-bubble').getBoundingClientRect();"
            " return {left: r.left, right: r.right}; }"
        )
        assert rect["left"] >= 0 and rect["right"] <= 390
        browser.close()


# ── Compact layout ─────────────────────────────────────────────────────────

ALL_PAGES = [
    "index.html",
    "combos.html",
    "overdue.html",
    "unlikeliest.html",
    "soulmates.html",
    "scorecard.html",
    "404.html",
]


# Visitors get whichever font their OS has, and Segoe UI (Windows) is narrower than
# what Mac, Android and Linux render, so layouts that only just fit on one machine
# overflow on another. Letter-spacing widens text the same way on any platform.
WIDER_FONT = "* { letter-spacing: 0.05em !important; }"


@pytest.mark.parametrize("wider_font", [False, True], ids=["site-font", "wider-font"])
@pytest.mark.parametrize("width", [320, 390, 721, 768, 1024, 1280])
@pytest.mark.parametrize("page_name", ALL_PAGES)
def test_nothing_leaves_its_card_or_the_page(dist, page_name, width, wider_font):
    """Compact rows put more side by side, and ``overflow-x: hidden`` on the
    page would silently cut off whatever no longer fits, so check the elements
    rather than the scroll width. The viewport alone isn't enough: a row can run
    past its card and over its neighbour while still ending on screen. Off-canvas
    drawers and popovers are meant to sit outside; tables scroll inside themselves."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.goto(_url(dist, page_name))
        page.wait_for_load_state("load")
        if wider_font:
            page.add_style_tag(content=WIDER_FONT)
        cut_off = page.evaluate(
            """() => {
                const skip = '.nav-drawer, .filter-panel, .fp-scrim, .nav-scrim, '
                    + '.info-bubble, .table-wrap';
                const cards = '.panel, .hero, .next-race, .last-race, .hook-card, '
                    + '.rank-wrap, .fact-card';
                const bad = [];
                for (const el of document.querySelectorAll('body *')) {
                    if (el.closest(skip)) continue;
                    const r = el.getBoundingClientRect();
                    if (!r.width) continue;
                    const card = el.parentElement.closest(cards);
                    const edge = card ? card.getBoundingClientRect().right : innerWidth;
                    if (r.right > Math.min(edge, innerWidth) + 0.5) {
                        bad.push(el.tagName + '.' + el.className + ' right=' + r.right);
                    }
                }
                return bad.slice(0, 5);
            }"""
        )
        browser.close()
    assert cut_off == []


@pytest.mark.parametrize("wider_font", [False, True], ids=["site-font", "wider-font"])
@pytest.mark.parametrize("width", [320, 390])
def test_unlikeliest_open_drawers_fit_on_phones(dist, width, wider_font):
    """The drawer names every driver's car, and some team names are long
    ("De Tomaso-Alfa Romeo"). Closed drawers render nothing, so the page-wide
    check above can't see them: open every one and check nothing inside the
    table runs past its right edge."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.goto(_url(dist, "unlikeliest.html"))
        page.wait_for_load_state("load")
        if wider_font:
            page.add_style_tag(content=WIDER_FONT)
        cut_off = page.evaluate(
            """() => {
                document.querySelectorAll('.rank-list details').forEach(d => { d.open = true; });
                const edge = document.querySelector('.rank-wrap').getBoundingClientRect().right;
                const bad = [];
                for (const el of document.querySelectorAll('.rank-wrap .rr-stats *')) {
                    const r = el.getBoundingClientRect();
                    if (r.width && r.right > Math.min(edge, innerWidth) + 0.5) {
                        bad.push(el.className + ' ' + el.textContent.slice(0, 40));
                    }
                }
                return bad.slice(0, 5);
            }"""
        )
        browser.close()
    assert cut_off == []


@pytest.mark.parametrize("wider_font", [False, True], ids=["site-font", "wider-font"])
@pytest.mark.parametrize("width", [1024, 1280])
def test_combos_rows_stay_on_one_line_on_desktop(dist, width, wider_font):
    """A season range can make any race a trio ran the "Last seen" one, so every
    name has to fit, not only the lifetime ones. The trios are checked too: they
    give up the width the race column takes, which is why it only widens at 1024px."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.goto(_url(dist, "combos.html"))
        page.wait_for_load_state("load")
        if wider_font:
            page.add_style_tag(content=WIDER_FONT)
        result = page.evaluate(
            """() => {
                const rows = [...document.querySelectorAll('tr.combo')];
                const cell = rows[0].querySelector('td.last');
                const name = cell.querySelector('.race-name');
                const range = document.createRange();
                range.selectNodeContents(cell);
                const height = () => range.getBoundingClientRect().height;
                name.textContent = 'Monaco';
                const oneLine = height();
                const races = new Set(rows.flatMap(
                    r => r.dataset.races.split(';').map(race => race.split('|')[2])
                ));
                return {
                    races: races.size,
                    wrappedRaces: [...races].filter(race => {
                        name.textContent = race;
                        return height() > oneLine;
                    }),
                    wrappedTrios: rows.filter(r => new Set(
                        [...r.querySelectorAll('.driver')].map(
                            d => Math.round(d.getBoundingClientRect().top)
                        )
                    ).size > 1).map(r => r.dataset.drivers),
                };
            }"""
        )
        browser.close()
    assert result["races"] > 50
    assert result["wrappedRaces"] == []
    assert result["wrappedTrios"] == []


@pytest.mark.parametrize("width", [390, 1000, 1200, 1280])
def test_every_season_row_stays_inside_its_list(dist, width):
    """Each season has its own longest trio and race name, so one year fitting
    says nothing about the next. A row that outgrows its width must wrap between
    names rather than run over the column beside it."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 900}, reduced_motion="reduce")
        page.goto(_url(dist, "index.html"))
        _show_a_season_with_trios(page)
        page.add_style_tag(content=WIDER_FONT)
        result = page.evaluate(
            """async () => {
                const data = JSON.parse(document.getElementById('podigami-data').textContent);
                // The site's own control, whichever one this width shows.
                const select = document.getElementById('tl-select');
                const slider = document.getElementById('tl-slider');
                const pick = year => {
                    const el = select.offsetParent ? select : slider;
                    el.value = year;
                    el.dispatchEvent(new Event(el === select ? 'change' : 'input', {bubbles: true}));
                };
                // Renders are coalesced to one per animation frame.
                const frame = () => new Promise(
                    done => requestAnimationFrame(() => requestAnimationFrame(done))
                );
                let seen = 0;
                const bad = [];
                for (const year of Object.keys(data.bySeason)) {
                    pick(year);
                    await frame();
                    for (const item of document.querySelectorAll('.tl-item')) {
                        seen += 1;
                        const edge = item.getBoundingClientRect().right;
                        for (const cell of item.children) {
                            if (cell.getBoundingClientRect().right > edge + 0.5) {
                                bad.push(year + ': ' + item.textContent.trim().slice(0, 60));
                            }
                        }
                    }
                }
                const total = Object.values(data.bySeason).flat().length;
                return {seen, total, bad: bad.slice(0, 5), count: bad.length};
            }"""
        )
        browser.close()
    assert result["seen"] == result["total"], "the loop didn't reach every season's rows"
    assert result["count"] == 0, result["bad"]


@pytest.mark.parametrize(
    "page_name, row, width, low, high",
    [
        # Desktop: compact, but one line of text still has room around it.
        ("combos.html", "tbody tr.combo", 1280, 34, 40),
        ("overdue.html", ".rr-face", 1280, 34, 40),
        ("unlikeliest.html", ".rr-face", 1280, 34, 40),
        ("soulmates.html", ".rr-face", 1280, 34, 40),
        ("scorecard.html", ".rr-face", 1280, 34, 40),
        # Phone: three stacked names, and still a comfortable tap target.
        ("combos.html", "tbody tr.combo", 390, 60, 84),
        ("overdue.html", ".rr-face", 390, 60, 84),
        ("soulmates.html", ".rr-face", 390, 34, 44),
        # Three names and the race under them (a closed row says which race).
        ("unlikeliest.html", ".rr-face", 390, 80, 104),
        # ...plus a line of tags on a new trio the model called.
        ("scorecard.html", ".rr-face", 390, 80, 128),
        # Surnames on one wrapping line, the race under it.
        ("index.html", ".tl-item", 390, 57, 81),
    ],
)
def test_table_rows_are_compact_but_not_squished(dist, page_name, row, width, low, high):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.goto(_url(dist, page_name))
        if page_name == "index.html":
            _show_a_season_with_trios(page)
        page.wait_for_selector(row)
        height = page.locator(row).first.bounding_box()["height"]
        browser.close()
    assert low <= height <= high, f"{page_name} {row} is {height}px at {width}px wide"


def _phone_timeline(browser, dist, width=390, height=844, year=None):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.add_init_script("localStorage.setItem('welcomed','1')")
    page.goto(_url(dist, "index.html"))
    page.wait_for_selector("#tl-select")
    data = page.evaluate("JSON.parse(document.getElementById('podigami-data').textContent)")
    if year is not None:
        page.select_option("#tl-select", str(year))
        page.wait_for_function(f"document.getElementById('tl-year').textContent === '{year}'")
    return page, data


def _visible_items(page):
    return page.evaluate(
        """() => [...document.querySelectorAll('.tl-item')]
            .filter(i => i.offsetParent !== null).map(i => i.textContent.trim())"""
    )


def test_phone_season_lists_newest_three_then_all(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page, data = _phone_timeline(browser, dist)
        season = data["currentSeason"]
        n = len(data["bySeason"].get(season, []))
        if n <= 3:
            browser.close()
            pytest.skip("current season has 3 or fewer new trios")
        page.select_option("#tl-select", season)
        rounds = page.evaluate(
            """() => [...document.querySelectorAll('.tl-item .tl-where')].map(
                a => parseInt(a.textContent.trim().slice(1)))"""
        )
        assert rounds == sorted(rounds, reverse=True), "newest first"
        assert len(_visible_items(page)) == 3
        more = page.locator("#tl-more")
        assert more.is_visible()
        assert more.text_content().strip() == f"All {n} this season ▾"
        assert more.get_attribute("aria-expanded") == "false"
        more.click()
        assert len(_visible_items(page)) == n
        assert more.get_attribute("aria-expanded") == "true"
        assert more.text_content().strip() == "Show fewer ▴"
        more.click()
        assert len(_visible_items(page)) == 3
        assert more.text_content().strip() == f"All {n} this season ▾"
        assert page.locator(".tl-item .tl-where").first.text_content().strip().endswith(" GP")
        assert more.get_attribute("aria-controls") == "tl-list"
        browser.close()


def test_phone_other_season_label_names_the_year(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page, data = _phone_timeline(browser, dist, year=1962)
        n = len(data["bySeason"]["1962"])
        assert n > 3
        assert page.locator("#tl-more").text_content().strip() == f"All {n} in 1962 ▾"
        browser.close()


def test_phone_small_seasons_have_no_more_button(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page, data = _phone_timeline(browser, dist)
        small = [y for y, c in data["seasonCounts"].items() if c <= 3]
        assert small
        for y in small[:6] + [y for y, c in data["seasonCounts"].items() if c == 0][:1]:
            page.select_option("#tl-select", str(y))
            page.wait_for_function(f"document.getElementById('tl-year').textContent === '{y}'")
            assert page.locator("#tl-more").is_hidden(), y
            if data["seasonCounts"][y] == 0:
                assert page.text_content("#tl-count").strip() == "no new trios"
        browser.close()


def test_phone_season_names_are_surnames_on_one_line(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page, data = _phone_timeline(browser, dist, year=1962)
        first = data["bySeason"]["1962"][-1]
        # Newest first, so the last-listed entry is the first item's opposite:
        # check the newest one, which the page shows at the top.
        newest = data["bySeason"]["1962"][-1]
        text = " ".join(page.locator(".tl-item .trio").first.text_content().split())
        assert text == "/ ".join(newest["short"]), (text, first["short"])
        assert text != text.upper()
        browser.close()


def test_phone_season_list_fits_a_narrow_wide_font_screen(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page, _ = _phone_timeline(browser, dist, width=320, height=800, year=1999)
        page.add_style_tag(content=WIDER_FONT)
        page.locator("#tl-more").click()
        bad = page.evaluate(
            """() => {
                const edge = document.querySelector('.timeline').getBoundingClientRect().right;
                const bad = [];
                for (const el of document.querySelectorAll('.tl-item, .tl-item .pdriver')) {
                    if (el.getBoundingClientRect().right > edge + 0.5) bad.push('overflow: ' + el.textContent);
                }
                for (const d of document.querySelectorAll('.tl-item .pdriver')) {
                    const r = document.createRange();
                    r.selectNodeContents(d);
                    const tops = new Set([...r.getClientRects()].map(x => Math.round(x.top)));
                    if (tops.size > 1) bad.push('split: ' + d.textContent);
                }
                return bad.slice(0, 5);
            }"""
        )
        browser.close()
    assert not bad, bad


def test_next_race_card_is_a_single_band_on_desktop(dist):
    """Race and session times share one band, so the prediction it introduces
    starts near the top of the page instead of a screen down."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".next-race")
        if page.locator(".nr-empty").count():
            browser.close()
            pytest.skip("no next race to show between seasons")
        card = page.locator(".next-race").bounding_box()
        circuit = page.locator(".nr-circuit").bounding_box()
        when = page.locator(".nr-when").bounding_box()
        browser.close()
    assert card["height"] <= 110, f"next-race card is {card['height']}px tall"
    assert abs(when["y"] - circuit["y"]) < 4, "the session times should sit beside the place"


_BAND_TEXT_UNDER_TRACK = """() => {
    const band = document.querySelector('.race-band.has-track');
    if (!band) return null;
    const svg = band.querySelector('.band-track');
    if (getComputedStyle(svg).display === 'none') return {shown: false, hits: []};
    // The whole box, not this circuit's line: a wide circuit fills all of it.
    const t = svg.getBoundingClientRect();
    const drawn = svg.querySelector('path').getBoundingClientRect();
    const over = b => b.width && b.right > t.left && b.left < t.right
        && b.bottom > t.top && b.top < t.bottom;
    const hits = [];
    const walker = document.createTreeWalker(band, NodeFilter.SHOW_TEXT);
    for (let n; (n = walker.nextNode());) {
        if (!n.textContent.trim()) continue;
        const range = document.createRange();
        range.selectNodeContents(n);
        if ([...range.getClientRects()].some(over)) hits.push(n.textContent.trim());
    }
    for (const el of band.querySelectorAll('.nr-flag, .plate'))
        if (over(el.getBoundingClientRect())) hits.push(el.className.baseVal || el.className);
    return {shown: true, hits, height: drawn.height};
}"""


@pytest.mark.parametrize(("width", "wider_font"), [(1280, False), (1280, True), (960, True)])
def test_band_track_never_runs_under_text(dist, width, wider_font):
    """The next circuit is drawn in full red across the race rows' right side.
    The rows keep clear of its whole box, so no text, flag or plate is ever under
    the line, whichever circuit is next."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.wait_for_load_state("load")
        if wider_font:
            page.add_style_tag(content=WIDER_FONT)
        result = page.evaluate(_BAND_TEXT_UNDER_TRACK)
        browser.close()
    if result is None:
        pytest.skip("no circuit outline for the next race in this build")
    assert result["shown"], f"the drawing should show at {width}px"
    assert result["height"] > 60, "the drawing should fill the band's height"
    assert not result["hits"], f"text under the track drawing: {result['hits']}"


def test_band_track_is_off_on_phones(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.wait_for_load_state("load")
        result = page.evaluate(_BAND_TEXT_UNDER_TRACK)
        browser.close()
    if result is None:
        pytest.skip("no circuit outline for the next race in this build")
    assert not result["shown"]


def test_trio_board_window_matches_its_rows(dist):
    """--board-row-h is a hand-kept number: it has to track the real row height,
    or the window stops showing twelve rows and a sliver of the next."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".cand")
        window, row = page.evaluate(
            """() => [
                document.querySelector('.cand-scroll').clientHeight,
                document.querySelector('.cand').getBoundingClientRect().height,
            ]"""
        )
        browser.close()
    assert row <= 36, f"a board row is {row}px tall with its bar inline"
    assert 12 < window / row < 12.8, f"the window shows {window / row:.2f} rows"


def test_faq_and_season_list_use_the_width_on_desktop(dist):
    """A short question and a one-line trio leave half a row empty; two columns
    halve both sections on a wide screen."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(_url(dist, "index.html"))
        _show_a_season_with_trios(page)
        columns = page.evaluate(
            """() => ['.faq-item', '.tl-item'].map(sel => new Set(
                [...document.querySelectorAll(sel)].map(el => el.getBoundingClientRect().left)
            ).size)"""
        )
        browser.close()
    assert columns == [2, 2]


def test_tooltips_stay_on_screen_on_a_phone(dist):
    """Every info icon a phone shows opens its bubble fully inside the viewport.
    The hero's icon belongs to the long sentence, which a phone swaps for the
    short one, so the hero shows none there."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".info-tip:visible")
        hero_tips = page.locator(".hero .info-tip:visible").count()
        tips = page.locator(".info-tip:visible")
        rects = []
        for i in range(tips.count()):
            tip = tips.nth(i)
            tip.tap()
            rects.append(
                tip.evaluate(
                    # The page nudges the bubble inside the viewport on the frame
                    # after the tap, so measure after two frames, not instantly.
                    "el => new Promise(done => requestAnimationFrame(() =>"
                    " requestAnimationFrame(() => {"
                    " const r = el.querySelector('.info-bubble').getBoundingClientRect();"
                    " done({left: r.left, right: r.right}); })))"
                )
            )
            tip.tap()
        browser.close()
    assert hero_tips == 0
    assert rects, "the page shows no tooltip on a phone"
    for rect in rects:
        assert rect["left"] >= 0 and rect["right"] <= 360, rect


def test_board_rows_stay_on_one_line_with_grid_chips(dist):
    """After qualifying every driver carries a grid chip, the widest state a row
    has. Committed data rarely shows it, so add the chips here: a row that wraps
    pushes its NEW pill under the names and breaks --board-row-h."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".cand")
        tallest = page.evaluate(
            """() => {
                document.querySelectorAll('.cd:not(:has(.cd-grid))').forEach(driver => {
                    const chip = document.createElement('span');
                    chip.className = 'cd-grid';
                    chip.textContent = 'P22';
                    driver.appendChild(chip);
                });
                return Math.max(...[...document.querySelectorAll('.cand')].map(
                    row => row.getBoundingClientRect().height
                ));
            }"""
        )
        browser.close()
    assert tallest <= 36, f"a board row wrapped to {tallest}px with grid chips"


# ── Phone first screen (podigami.css, podigami.js) ─────────────────────────


def test_most_likely_trios_starts_above_the_fold_on_a_phone(dist):
    """The race card and the chance box are trimmed on a phone so the trio board
    starts in the first screen. Measured with the race status showing, the
    tallest the race card gets."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "index.html"))
        if page.locator(".next-race[data-datetime]").count():
            page.clock.set_fixed_time(_race_start(page) + timedelta(hours=5))
            page.reload()
        page.wait_for_selector(".cand-list > li")
        top, bottom = page.evaluate(
            "() => { window.scrollTo(0, 0);"
            " const r = document.querySelector('.cand-list > li').getBoundingClientRect();"
            " return [r.top, r.bottom]; }"
        )
        titles = page.locator(".landing-head h1").count()
        browser.close()
    assert titles == 1, "the page title stays in the DOM for search and screen readers"
    assert top < 844, f"the first likely trio starts at {top}px"
    # A phone's browser bars take roughly the last 100px of those 844 (the fold
    # line in the approved mockup), and the whole first row has to clear them.
    assert bottom < 736, f"the first likely trio ends at {bottom}px, under the browser bar"


@pytest.mark.parametrize("width", [390, 1280])
def test_landing_title_is_read_but_not_shown(dist, width):
    """The nav already names the site, so the landing page's title strip is off
    screen at every width. Its <h1> stays in the DOM for search and screen
    readers, and the race card starts right under the nav."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 844})
        page.goto(_url(dist, "index.html"))
        page.wait_for_load_state("load")
        head = page.locator(".landing-head").bounding_box()
        title = page.locator(".landing-head h1").text_content()
        nav = page.locator("nav.nav").bounding_box()
        card = page.locator(".next-race").bounding_box()
        browser.close()
    assert title == "F1 Podigami"
    assert head is not None, "visually hidden, not display:none"
    assert head["width"] <= 1 and head["height"] <= 1, head
    assert card["y"] - (nav["y"] + nav["height"]) < 30, "the title strip still takes room"


@pytest.mark.parametrize(
    "width, start_shows, date_shows", [(390, True, False), (1280, False, True)]
)
def test_race_start_shows_in_local_time_on_a_phone(dist, width, start_shows, date_shows):
    """A phone's race strip says when the race starts, in the visitor's clock,
    in place of the longer session line; desktop keeps the session line."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": width, "height": 844}, locale="en-GB", timezone_id="Asia/Tokyo"
        )
        page.goto(_url(dist, "index.html"))
        start = _race_start(page)
        if not (page.locator(".nr-start").text_content() or "").strip():
            browser.close()
            pytest.skip("the next race has no start time in this build")
        page.clock.set_fixed_time(start - timedelta(days=1))
        page.reload()
        shown = page.locator(".nr-start").is_visible()
        text = page.locator(".nr-start").text_content()
        date_visible = page.locator(".nr-date").is_visible()
        browser.close()
    tokyo = start + timedelta(hours=9)  # no daylight saving in Tokyo
    assert text == f"{tokyo:%a} {tokyo:%H:%M}"
    assert shown is start_shows
    assert date_visible is date_shows


def test_nr_start_keeps_a_24_hour_clock_on_the_tag_line(dist):
    """A 12-hour clock ("Sun 03:00 PM") is wide enough to push the round and the
    start off the tag's line on a narrow phone, so the time is always 24-hour.
    en-US is the locale that would otherwise ask for AM/PM."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 320, "height": 700}, locale="en-US")
        page.goto(_url(dist, "index.html"))
        start = _race_start(page)
        if not (page.locator(".nr-start").text_content() or "").strip():
            browser.close()
            pytest.skip("the next race has no start time in this build")
        page.clock.set_fixed_time(start - timedelta(days=1))
        page.reload()
        page.add_style_tag(content=WIDER_FONT)
        text = page.locator(".nr-start").text_content()
        tops = page.evaluate(
            """() => ['.nr-tag', '.nr-start'].map(
                sel => document.querySelector('.next-race ' + sel).getBoundingClientRect().top
            )"""
        )
        browser.close()
    assert re.fullmatch(r"\S+ \d{2}:\d{2}", text), text
    assert abs(tops[0] - tops[1]) <= 2, f"tag at {tops[0]}px, start at {tops[1]}px"


def test_nr_start_names_the_date_when_the_race_is_over_a_week_away(dist):
    """A bare "SUN" for a race 12 days off reads as this Sunday, so beyond 6
    days the phone strip carries the date instead of a time, on the tag's line."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": 320, "height": 700}, locale="en-US", timezone_id="UTC"
        )
        page.goto(_url(dist, "index.html"))
        start = _race_start(page)
        if not (page.locator(".nr-start").text_content() or "").strip():
            browser.close()
            pytest.skip("the next race has no start time in this build")
        page.clock.set_fixed_time(start - timedelta(days=12))
        page.reload()
        page.add_style_tag(content=WIDER_FONT)
        text = page.locator(".nr-start").text_content()
        tops = page.evaluate(
            """() => ['.nr-tag', '.nr-start'].map(
                sel => document.querySelector('.next-race ' + sel).getBoundingClientRect().top
            )"""
        )
        browser.close()
    assert not re.search(r"\d{2}:\d{2}", text), text
    assert str(start.day) in text, text
    assert abs(tops[0] - tops[1]) <= 2, f"tag at {tops[0]}px, start at {tops[1]}px"


def test_race_start_gives_way_to_the_status_on_a_phone(dist):
    """Once the race is underway the status plate says so, and a start time
    beside it would describe a moment already past."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "index.html"))
        page.clock.set_fixed_time(_race_start(page) + timedelta(hours=1))
        page.reload()
        status = page.locator(".nr-status").is_visible()
        start = page.locator(".nr-start").is_visible()
        browser.close()
    assert status and not start


def test_last_race_reads_gp_on_a_phone(dist):
    """The last race's name fits one line on a phone by shortening "Grand
    Prix", and the trio and its verdict start the next line together."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "index.html"))
        if not page.locator(".last-race").count():
            browser.close()
            pytest.skip("no last race in this build")
        name = page.locator(".lr-name").inner_text()
        rows = page.evaluate(
            """() => {
                const top = sel => Math.round(
                    document.querySelector('.last-race ' + sel).getBoundingClientRect().top);
                const mid = sel => {
                    const r = document.querySelector('.last-race ' + sel).getBoundingClientRect();
                    return r.top + r.height / 2;
                };
                const trio = document.querySelector('.last-race .lr-trio');
                const verdict = document.querySelector('.last-race .lr-verdict');
                return {
                    tag: mid('.lr-tag'), name: mid('.lr-name'),
                    trio: mid('.lr-trio'), verdict: mid('.lr-verdict'),
                    gap: verdict.getBoundingClientRect().left - trio.getBoundingClientRect().right,
                    nameTop: top('.lr-name'), trioTop: top('.lr-trio'),
                };
            }"""
        )
        browser.close()
    assert "Grand Prix" not in name, f"the last race reads {name!r} on a phone"
    assert abs(rows["tag"] - rows["name"]) < 4, "tag, flag and race share the first line"
    assert rows["trioTop"] > rows["nameTop"] + 10, "the trio starts a new line"
    assert abs(rows["trio"] - rows["verdict"]) < 4, "the verdict sits beside the trio"
    assert 0 <= rows["gap"] < 24, "the verdict follows the trio directly"


@pytest.mark.parametrize("wider_font", [False, True], ids=["site-font", "wider-font"])
def test_trio_lines_stay_on_one_line_after_qualifying(tmp_path, wider_font):
    """Two-digit grid plates on all three drivers make a trio its widest; even
    then a board row and the hero's pick line keep the trio (and its NEW pill)
    on one line, from the narrowest phone to desktop. Rendered on its own
    because no committed build is post-qualifying."""
    from pathlib import Path

    from build import build_podigami_html as bp
    from datalib import load_current_drivers, load_podigami

    assets = Path(__file__).resolve().parents[1] / "assets"
    meta = {d.driverId: d.model_dump() for d in load_current_drivers().drivers}
    form = [d.model_dump() for d in load_podigami().driverForm if d.driverId in meta][:3]
    form = [{**d, "gridPosition": g} for d, g in zip(form, (18, 20, 22), strict=True)]
    ids = [d["driverId"] for d in form]
    board = [{"driverIds": ids, "prob": 5.0, "happened": False}]
    hero = bp.render_hero({"prob": 5.0, "perDriver": form}, 40.0, meta, pre_chance=31.0)
    panel = bp.render_candidates([], meta, grid_aware=True, board=board, driver_form=form)
    page_file = tmp_path / "trios.html"
    page_file.write_text(
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<link rel='stylesheet' href='{(assets / 'style.css').as_uri()}'>"
        f"<link rel='stylesheet' href='{(assets / 'podigami.css').as_uri()}'>"
        "</head><body><main class='landing'><div class='container'>"
        f"{hero}{panel}</div></main></body></html>",
        encoding="utf-8",
    )
    lines_js = """sel => {
        const box = document.querySelector(sel);
        const kids = [...box.querySelectorAll('.cd, .plate-new')]
            .filter(e => getComputedStyle(e).display !== 'none');
        return new Set(kids.map(e => {
            const r = e.getBoundingClientRect();
            return Math.round((r.top + r.bottom) / 2);
        })).size;
    }"""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        seen = {}
        for width in (320, 360, 375, 390, 430, 1280):
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.goto(page_file.as_uri())
            if wider_font:
                page.add_style_tag(content=WIDER_FONT)
            seen[width] = {"board": page.evaluate(lines_js, ".cand-names")}
            if width <= 600:
                seen[width]["hero"] = page.evaluate(lines_js, ".hps-trio")
            page.close()
        browser.close()
    assert all(n == 1 for lines in seen.values() for n in lines.values()), seen


def test_compact_hero_fits_after_qualifying(tmp_path):
    """After qualifying every driver in the short pick line carries a grid
    plate, the widest it gets, and the movement line joins the head. No
    committed build is post-qualifying, so render that hero on its own."""
    from pathlib import Path

    from build import build_podigami_html as bp
    from datalib import load_current_drivers, load_podigami

    assets = Path(__file__).resolve().parents[1] / "assets"
    meta = {d.driverId: d.model_dump() for d in load_current_drivers().drivers}
    form = [d.model_dump() for d in load_podigami().driverForm if d.driverId in meta][:3]
    top = {
        "prob": 2.4,
        "perDriver": [{**d, "gridPosition": i} for i, d in enumerate(form, start=1)],
    }
    hero = bp.render_hero(top, 40.0, meta, pre_chance=31.0, race_name="Mexico City Grand Prix")
    page_file = tmp_path / "hero.html"
    page_file.write_text(
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<link rel='stylesheet' href='{(assets / 'style.css').as_uri()}'>"
        f"<link rel='stylesheet' href='{(assets / 'podigami.css').as_uri()}'>"
        "</head><body><main class='landing'><div class='container'>"
        f"{hero}</div></main></body></html>",
        encoding="utf-8",
    )
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(page_file.as_uri())
        page.add_style_tag(content=WIDER_FONT)
        sub = page.locator(".hc-sub").is_visible()
        pick = page.locator(".hero-pick-short").is_visible()
        grid = page.locator(".hero-pick-short .cd-grid").count()
        widths = page.evaluate(
            """() => ({
                pick: document.querySelector('.hero-pick-short').scrollWidth,
                pickBox: document.querySelector('.hero-pick-short').clientWidth,
                hero: document.querySelector('.hero').clientWidth,
            })"""
        )
        browser.close()
    assert sub and pick
    assert grid == 3
    assert widths["pick"] <= widths["hero"], widths
    assert widths["pick"] <= widths["pickBox"], "nothing runs past the line"


# ── First-visit card (welcome.js) ──────────────────────────────────────────

CONTENT_PAGES = [name for name in ALL_PAGES if name != "404.html"]
# Long past any reasonable reveal delay, so a later reveal can't pass as "stayed away".
WELL_AFTER_LOAD_MS = 60_000


@contextmanager
def _new_visitor(dist, page_name, *, width=1000, height=800, fragment="", init_script=None):
    """A page opened with empty storage, on a clock the test moves by hand."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height})
        if init_script:
            page.add_init_script(init_script)
        page.clock.install()
        page.goto(_url(dist, page_name, fragment))
        yield page
        browser.close()


def _card_on_screen(page):
    assert page.locator("#welcome").count() == 1
    return page.locator("#welcome").is_visible()


@pytest.mark.new_visitor
@pytest.mark.parametrize("page_name", CONTENT_PAGES)
def test_new_visitor_is_pointed_to_the_faq_on_any_page(dist, page_name):
    """Search sends people straight to the sub-pages, so the card can't rely on
    them coming through the landing page."""
    with _new_visitor(dist, page_name) as page:
        page.clock.run_for(WELL_AFTER_LOAD_MS)
        assert _card_on_screen(page)
        assert "FAQ" in page.locator("#welcome").inner_text()


@pytest.mark.new_visitor
def test_card_waits_for_the_page_to_settle(dist):
    with _new_visitor(dist, "index.html") as page:
        assert not _card_on_screen(page)


@pytest.mark.new_visitor
def test_card_only_ever_shows_once(dist):
    """Even when it's ignored rather than dismissed: a card that returned on each
    page would nag someone who has already decided not to read it."""
    with _new_visitor(dist, "overdue.html") as page:
        page.clock.run_for(WELL_AFTER_LOAD_MS)
        assert _card_on_screen(page)

        page.reload()
        page.clock.run_for(WELL_AFTER_LOAD_MS)
        assert not _card_on_screen(page)


@pytest.mark.new_visitor
def test_card_closes_from_its_button(dist):
    with _new_visitor(dist, "overdue.html") as page:
        page.clock.run_for(WELL_AFTER_LOAD_MS)
        page.locator(".welcome-close").click()
        assert not _card_on_screen(page)


@pytest.mark.new_visitor
def test_card_closes_on_escape(dist):
    with _new_visitor(dist, "overdue.html") as page:
        page.clock.run_for(WELL_AFTER_LOAD_MS)
        page.keyboard.press("Escape")
        assert not _card_on_screen(page)


@pytest.mark.parametrize("width", [390, 1366])
def test_landing_page_is_full_height_once_its_scripts_have_run(dist, width):
    """The browser jumps to #faq early in the load, so if the timeline above it
    then eased open, a phone would land with the FAQ pushed about 900px down and
    off the screen. Whether that shows up depends on load timing, so the test
    checks the cause: nothing above the FAQ may still be growing."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.add_init_script(
            """document.addEventListener('DOMContentLoaded', () => {
                window.heightOnceScriptsRan = document.documentElement.scrollHeight;
            });"""
        )
        page.goto(_url(dist, "index.html"))
        page.wait_for_timeout(600)
        grew_by = page.evaluate(
            "document.documentElement.scrollHeight - window.heightOnceScriptsRan"
        )
        browser.close()
    assert grew_by == 0


# A laptop can't scroll the FAQ to the very top, since it's near the end of the page.
LANDING_SCREENS = [(390, 844), (1366, 768)]


def _assert_landed_on_the_faq(page):
    """The FAQ heading ends up in the top half of the screen, with the first answer
    open. It's read after a pause, because the browser jumps to the anchor early
    and anything growing above it afterwards pushes the FAQ back off the screen."""
    page.wait_for_timeout(600)
    first = page.locator("#faq .faq-item").first
    assert first.get_attribute("open") is not None
    assert "podigami" in first.locator("summary").inner_text()
    heading_top = page.locator("#faq h2").evaluate("h => h.getBoundingClientRect().top")
    assert 0 <= heading_top < page.viewport_size["height"] / 2
    nav_bottom = page.locator("nav.nav").bounding_box()
    assert heading_top >= nav_bottom["y"] + nav_bottom["height"], "the nav covers the heading"


@pytest.mark.parametrize("page_name", CONTENT_PAGES)
@pytest.mark.parametrize("width", [390, 1280])
def test_nav_stays_at_the_top_of_a_scrolled_page(dist, page_name, width):
    """``overflow-x: hidden`` on both html and body makes body a scroll container,
    and a sticky element sticks to that (never scrolling) box, not the screen."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 600})
        page.goto(_url(dist, page_name))
        page.wait_for_load_state("load")
        page.evaluate("window.scrollTo(0, 500)")
        page.wait_for_function("window.scrollY >= 400")
        top = page.locator("nav.nav").evaluate("n => n.getBoundingClientRect().top")
        browser.close()
    assert top == 0


def test_page_still_cannot_scroll_sideways(dist):
    """What the old ``overflow-x: hidden`` was there for."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 800})
        page.goto(_url(dist, "index.html"))
        page.wait_for_load_state("load")
        page.add_style_tag(content="body::after {content: ''; display: block; width: 900px}")
        page.evaluate("window.scrollTo(300, 0)")
        scrolled = page.evaluate("window.scrollX")
        browser.close()
    assert scrolled == 0


@pytest.mark.parametrize("page_name", CONTENT_PAGES)
def test_phone_links_are_big_enough_to_tap(dist, page_name):
    """Anything that stands on its own needs a 32px target. A link inside running
    text is exempt: it takes the line height of the sentence it sits in."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, page_name))
        page.wait_for_load_state("load")
        small = page.evaluate(
            """() => {
                // Links in drawers and FAQ answers are tapped like any other.
                document.querySelectorAll('details').forEach(d => { d.open = true; });
                document.querySelectorAll('tr.detail').forEach(d => d.classList.add('open'));
                const bad = [];
                for (const el of document.querySelectorAll('a, summary, button')) {
                    const r = el.getBoundingClientRect();
                    if (!r.height || r.height >= 31.5 || el.closest('.nav-drawer')) continue;
                    // A label that takes no taps (the phone row's race line) isn't a target.
                    if (getComputedStyle(el).pointerEvents === 'none') continue;
                    const inSentence = getComputedStyle(el).display === 'inline'
                        && [...el.parentElement.childNodes].some(
                            n => n.nodeType === 3 && n.textContent.trim().length > 2
                        );
                    if (!inSentence) bad.push(el.className + ' ' + r.height + ': '
                        + el.textContent.trim().slice(0, 30));
                }
                return [...new Set(bad)].slice(0, 12);
            }"""
        )
        browser.close()
    assert small == []


def test_phone_season_chips_stay_tap_sized_in_a_shorter_font(dist):
    """CI renders Liberation Sans, whose 11px line box is 12px against Segoe UI's
    15px, so a chip that only reaches 32px through its line height measured 30px
    there. Local Arial still rounds to 15px, so pin the line box CI measured."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "index.html"))
        page.wait_for_load_state("load")
        page.add_style_tag(
            content='* { font-family: Arial, "Liberation Sans", sans-serif !important;'
            " line-height: 12px !important; }"
        )
        heights = page.evaluate(
            """() => [...document.querySelectorAll('.tl-chip')]
                .map(el => el.getBoundingClientRect().height)"""
        )
        browser.close()
    assert heights
    assert min(heights) >= 31.5, heights


@pytest.mark.new_visitor
@pytest.mark.parametrize(("width", "height"), LANDING_SCREENS)
def test_faq_link_from_a_sub_page_lands_on_an_open_answer(dist, width, height):
    with _new_visitor(dist, "overdue.html", width=width, height=height) as page:
        page.clock.run_for(WELL_AFTER_LOAD_MS)
        page.locator(".welcome-link").click()
        page.wait_for_url("**/index.html#faq")
        _assert_landed_on_the_faq(page)


@pytest.mark.new_visitor
@pytest.mark.parametrize(("width", "height"), LANDING_SCREENS)
def test_faq_link_on_the_landing_page_lands_on_an_open_answer(dist, width, height):
    """No page load happens here, only a hash change, so the card has to close
    itself and the answer has to open without a fresh script run."""
    with _new_visitor(dist, "index.html", width=width, height=height) as page:
        page.clock.run_for(WELL_AFTER_LOAD_MS)
        page.locator(".welcome-link").click()
        assert not _card_on_screen(page)
        _assert_landed_on_the_faq(page)


@pytest.mark.new_visitor
@pytest.mark.parametrize(("width", "height"), LANDING_SCREENS)
def test_new_visitor_arriving_at_the_faq_gets_no_card(dist, width, height):
    with _new_visitor(dist, "index.html", width=width, height=height, fragment="#faq") as page:
        page.clock.run_for(WELL_AFTER_LOAD_MS)
        assert not _card_on_screen(page)
        _assert_landed_on_the_faq(page)


@pytest.mark.new_visitor
@pytest.mark.parametrize(
    "block",
    [
        "Object.defineProperty(window, 'localStorage', {get() { throw new Error('denied'); }});",
        "Storage.prototype.setItem = function () { throw new Error('quota'); };",
    ],
    ids=["no-storage", "read-only-storage"],
)
def test_card_stays_away_when_it_could_not_be_remembered(dist, block):
    """Without storage every page load is a "first" visit: better no card than
    the same card on every page."""
    with _new_visitor(dist, "overdue.html", init_script=block) as page:
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.clock.run_for(WELL_AFTER_LOAD_MS)
        assert not _card_on_screen(page)
    assert errors == []


@pytest.mark.new_visitor
def test_card_fits_a_narrow_phone_in_a_wider_font(dist):
    with _new_visitor(dist, "index.html", width=320, height=640) as page:
        page.add_style_tag(content=WIDER_FONT)
        page.clock.run_for(WELL_AFTER_LOAD_MS)
        card = page.locator("#welcome").bounding_box()
        close = page.locator(".welcome-close").bounding_box()
        text = page.locator(".welcome-text").bounding_box()
    assert card["x"] >= 0 and card["x"] + card["width"] <= 320
    assert card["y"] + card["height"] <= 640
    assert text["x"] + text["width"] <= close["x"], "the close button sits on the text"


@pytest.mark.new_visitor
def test_open_nav_drawer_covers_the_card(dist):
    with _new_visitor(dist, "index.html", width=390, height=800) as page:
        page.clock.run_for(WELL_AFTER_LOAD_MS)
        page.locator(".nav-burger").click()
        on_top = page.locator("#welcome").evaluate(
            """card => {
                const r = card.getBoundingClientRect();
                return card.contains(
                    document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)
                );
            }"""
        )
    assert on_top is False


def test_phone_board_shows_three_then_all(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".cand")
        total = page.locator(".cand-list > li").count()
        visible = page.locator(".cand-list > li:visible").count()
        more = page.locator(".cand-more")
        assert more.count() == 1
        more_top = more.bounding_box()["y"]
        form_top = page.locator(".form-details > summary").bounding_box()["y"]
        more.click()
        opened = page.locator(".cand-list > li:visible").count()
        expanded = more.get_attribute("aria-expanded")
        label = more.inner_text()
        browser.close()
    assert visible == 3
    assert opened == total
    assert expanded == "true"
    assert "Top 3" in label
    assert abs(more_top - form_top) < 1, "the two buttons should sit side by side"


def test_phone_board_more_button_is_hidden_on_desktop(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(_url(dist, "index.html"))
        page.wait_for_selector(".cand")
        shown = page.locator(".cand-more").is_visible()
        browser.close()
    assert not shown


# ── Phone Explore list and folded FAQ ──────────────────────────────────────


def test_phone_shows_explore_list_not_hook_cards(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "index.html"))
        page.wait_for_load_state("load")
        assert not page.locator(".hook-row").first.is_visible()
        assert not page.locator(".landing .explore").is_visible()
        assert page.locator(".explore-list").is_visible()
        assert page.locator(".explore-list .ex-row:visible").count() == 5
        browser.close()


def test_phone_explore_stats_share_a_left_edge(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "index.html"))
        page.wait_for_load_state("load")
        page.add_style_tag(content=WIDER_FONT)
        lefts = page.evaluate(
            """() => [...document.querySelectorAll('.explore-list .ex-stat')].map(
                e => e.getBoundingClientRect().left
            )"""
        )
        browser.close()
    assert len(lefts) == 5
    assert max(lefts) - min(lefts) <= 1, lefts


def test_phone_faq_reopens_on_a_second_tap_of_a_faq_link(dist):
    """After arriving at #faq and closing the fold, the hash is already #faq, so
    tapping a link to it fires no hashchange: the click has to reopen the fold."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "index.html", "#faq"))
        page.wait_for_load_state("load")
        fold = page.locator(".faq-fold")
        fold.click()
        assert page.locator(".faq-item:visible").count() == 0
        page.locator('footer a[href$="#faq"]').first.click()
        first = page.locator(".faq-item").first
        visible = first.is_visible()
        expanded = fold.get_attribute("aria-expanded")
        browser.close()
    assert visible
    assert expanded == "true"


def test_phone_faq_is_folded_until_the_row_is_tapped(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "index.html"))
        page.wait_for_load_state("load")
        assert page.locator(".faq-item:visible").count() == 0
        fold = page.locator(".faq-fold")
        assert fold.is_visible()
        assert fold.get_attribute("aria-expanded") == "false"
        fold.click()
        assert page.locator(".faq-item:visible").count() == 8
        assert fold.get_attribute("aria-expanded") == "true"
        fold.click()
        assert page.locator(".faq-item:visible").count() == 0
        browser.close()


def test_desktop_keeps_hook_cards_and_open_faq(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(_url(dist, "index.html"))
        page.wait_for_load_state("load")
        assert not page.locator(".explore-list").is_visible()
        assert not page.locator(".faq-fold").is_visible()
        assert page.locator(".hook-row").first.is_visible()
        assert page.locator(".landing .explore").is_visible()
        assert page.locator(".faq-item:visible").count() == 8
        browser.close()


def test_phone_landing_is_about_two_screens(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "index.html"))
        page.wait_for_load_state("load")
        height = page.evaluate("document.documentElement.scrollHeight")
        browser.close()
    # Measured 1516px (1.80 screens) at 390x844 with the FAQ folded.
    assert height <= 2.6 * 844, height


def test_phone_without_javascript_shows_everything(dist):
    """CSS that collapses content only JS can reopen would strand these visitors."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            viewport={"width": 390, "height": 844}, java_script_enabled=False
        )
        page = context.new_page()
        page.goto(_url(dist, "index.html"))
        page.wait_for_load_state("load")
        rows = page.locator(".cand-list > li")
        assert rows.count() > 3
        assert rows.count() == page.locator(".cand-list > li:visible").count()
        assert not page.locator(".cand-more").is_visible()
        assert not page.locator(".faq-fold").is_visible()
        assert page.locator(".faq-item:visible").count() == 8
        browser.close()


def test_phone_faq_fold_closes_after_arriving_via_the_hash(dist):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(_url(dist, "index.html", "#faq"))
        page.wait_for_load_state("load")
        fold = page.locator(".faq-fold")
        assert page.locator(".faq-item").first.is_visible()
        assert fold.get_attribute("aria-expanded") == "true"
        fold.click()
        assert page.locator(".faq-item:visible").count() == 0
        assert fold.get_attribute("aria-expanded") == "false"
        fold.click()
        assert page.locator(".faq-item:visible").count() == 8
        browser.close()
