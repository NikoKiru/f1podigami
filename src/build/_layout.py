"""Shared page chrome used by every page builder.

Centralising the ``<head>``, nav, and footer here guarantees every page
shares identical chrome (and stops the drift bugs that come from copy-pasting
them). The import works both when a builder is run as a script
(``python src/build/build_*.py``) and when the builders are imported as
``build.*`` by the test-suite, because each builder adds its own directory to
``sys.path`` before importing this module.
"""

from __future__ import annotations

import hashlib
import html
import json
import sys
import urllib.parse
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brand import BRAND_NAME_HTML, plate_svg  # noqa: E402  (needs the sys.path entry above)

_ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"

REPO_URL = "https://github.com/NikoKiru/f1podigami"
DATA_URL = "https://api.jolpi.ca/ergast/f1/"
SITE_URL = "https://nikokiru.github.io/f1podigami"

# Nav links in order: (href, label).
NAV_LINKS = [
    ("index.html", "Podigami"),
    ("combos.html", "Combinations"),
    ("overdue.html", "Overdue"),
    ("unlikeliest.html", "Unlikeliest"),
    ("soulmates.html", "Soulmates"),
    ("scorecard.html", "Scorecard"),
]

# Applied before first paint so the stored/OS theme never flashes. Kept as a
# plain string (not an f-string) so its braces need no escaping by callers.
_THEME_INIT = (
    "<script>(function(){"
    'document.documentElement.classList.add("js");'
    'try{var t=localStorage.getItem("theme");'
    'if(t!=="light"&&t!=="dark")'
    't=window.matchMedia("(prefers-color-scheme: light)").matches?"light":"dark";'
    'document.documentElement.setAttribute("data-theme",t);}'
    "catch(e){}})();</script>"
)


def wiki_url(season: str, race_name: str) -> str:
    """Wikipedia race-report URL — the same source the Ergast/Jolpica API cites."""
    title = f"{season} {race_name}".replace(" ", "_")
    return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title)


def organization_schema() -> dict:
    """schema.org Organization for the site (stable entity + logo for search)."""
    return {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": "F1 Podigami",
        "url": f"{SITE_URL}/",
        "logo": f"{SITE_URL}/apple-touch-icon.png",
    }


def breadcrumb_schema(label: str, page_path: str) -> dict:
    """schema.org BreadcrumbList: ``Home`` then, for a sub-page, this page.

    A homepage/empty ``page_path`` yields a single ``Home`` item.
    """
    items = [{"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE_URL}/"}]
    if page_path and page_path != "index.html":
        items.append(
            {
                "@type": "ListItem",
                "position": 2,
                "name": label,
                "item": f"{SITE_URL}/{page_path}",
            }
        )
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": items,
    }


def race_url(links: dict, season: str, rnd, race_name: str) -> str:
    """Official F1 result-page URL for a race, falling back to Wikipedia.

    ``links`` is the ``season -> round -> RaceLink`` map from
    ``datalib.load_race_links``. A race absent from the map (data gap, brand-new
    race, or a season F1 and we disagree on) falls back to its Wikipedia report.
    """
    link = links.get(season, {}).get(str(rnd))
    if link is not None:
        return (
            f"https://www.formula1.com/en/results/{season}/races/{link.id}/{link.slug}/race-result"
        )
    return wiki_url(season, race_name)


# API name -> the name F1 bills the driver by, where the two differ. The API
# keeps Antonelli's full given names; F1 and Mercedes call him Kimi Antonelli.
# Display only: data/ keeps the API's spelling, so every page renders names
# through driver_name() instead.
DISPLAY_NAMES = {"Andrea Kimi Antonelli": "Kimi Antonelli"}


def driver_name(name: str) -> str:
    """The name the site shows for a driver (see ``DISPLAY_NAMES``)."""
    return DISPLAY_NAMES.get(name, name)


def combos_link(names: list[str]) -> str:
    """Combinations-page URL filtered to these drivers (a trio, or a pair).

    The page reads these ``d`` params into its driver filters. They carry the
    names the table shows (``driver_name``), which is what the filters match.
    """
    query = urllib.parse.urlencode([("d", driver_name(n)) for n in names])
    return f"combos.html?{query}"


PARTICLES = {"de", "da", "di", "del", "della", "van", "von", "der", "den", "la", "le"}
SUFFIXES = {"Jr.", "Sr."}


def surname(name: str) -> str:
    """Surname of a driver, keeping lower-case particles and a Jr./Sr. suffix."""
    parts = driver_name(str(name)).split()
    if not parts:
        return str(name)
    end = len(parts)
    if end > 1 and parts[-1] in SUFFIXES:
        end -= 1
    start = end - 1
    while start > 0 and parts[start - 1] in PARTICLES:
        start -= 1
    return " ".join(parts[start:])


def abbr_name(name: str) -> str:
    """ "Esteban Ocon" -> "E. Ocon": first initial + surname, for narrow screens.

    The surname is ``surname()``'s, so "Pedro de la Rosa" -> "P. de la Rosa" and
    "Nelson Piquet Jr." -> "N. Piquet Jr.", never "P. Rosa" or "N. Jr."."""
    parts = driver_name(name).strip().split()
    if len(parts) < 2:
        return name
    return parts[0][0] + ". " + surname(name)


@cache
def _asset_version(name: str) -> str:
    """Short content hash of an asset in ``assets/``, or "" if it isn't there."""
    try:
        digest = hashlib.sha1((_ASSETS_DIR / name).read_bytes()).hexdigest()
    except OSError:
        return ""
    return digest[:8]


def asset(name: str) -> str:
    """Asset URL carrying a content-hash ``?v=`` token.

    GitHub Pages serves static assets with ``Cache-Control: max-age=600`` and no
    fingerprinting, so a freshly deployed HTML page can pair with a stale cached
    script/stylesheet for up to 10 minutes. Versioning the URL by content makes
    every deploy bust the cache immediately and rules out that HTML/asset skew.
    Unknown files fall back to the bare name (e.g. for assets generated outside
    ``assets/``).
    """
    version = _asset_version(name)
    return f"{name}?v={version}" if version else name


def head(
    title: str,
    *css_files: str,
    description: str = "",
    page_path: str = "",
    json_ld: list[dict] | None = None,
    noindex: bool = False,
) -> str:
    """Return ``<!DOCTYPE html>`` through ``</head>`` for a page.

    ``style.css`` is always linked first; ``css_files`` are the page-specific
    stylesheets (e.g. ``"podigami.css"``). ``json_ld`` schema objects are
    embedded as ``application/ld+json`` blocks; ``noindex`` marks a page
    (the 404) as not for search indexes.

    ``title`` and ``description`` are escaped: both are repeated into ``content``
    attributes, where a bare ``&`` is already invalid (the landing page's own
    title has one) and a quote would end the attribute early.
    """
    title = html.escape(title)
    description = html.escape(description)
    links = "\n".join(
        f'<link rel="stylesheet" href="{asset(href)}">' for href in ("style.css", *css_files)
    )
    # GitHub Pages serves the homepage at both / and /index.html; canonicalise
    # on the root so search engines see a single homepage URL.
    if page_path and page_path != "index.html":
        canonical = f"{SITE_URL}/{page_path}"
    else:
        canonical = f"{SITE_URL}/"
    seo = ""
    if noindex:
        seo += '\n<meta name="robots" content="noindex">'
    if description:
        seo += f'\n<meta name="description" content="{description}">'
        seo += f'\n<meta property="og:description" content="{description}">'
    seo += f'\n<link rel="canonical" href="{canonical}">'
    seo += f'\n<meta property="og:title" content="{title}">'
    seo += '\n<meta property="og:type" content="website">'
    seo += f'\n<meta property="og:url" content="{canonical}">'
    seo += '\n<meta property="og:site_name" content="F1 Podigami">'
    seo += '\n<meta property="og:locale" content="en_US">'
    seo += f'\n<meta property="og:image" content="{SITE_URL}/og-image.png">'
    seo += '\n<meta property="og:image:width" content="1200">'
    seo += '\n<meta property="og:image:height" content="630">'
    seo += (
        '\n<meta property="og:image:alt" '
        'content="F1 Podigami — Formula 1 podium scorigami tracker">'
    )
    seo += '\n<meta name="twitter:card" content="summary_large_image">'
    seo += f'\n<meta name="twitter:title" content="{title}">'
    if description:
        seo += f'\n<meta name="twitter:description" content="{description}">'
    seo += f'\n<meta name="twitter:image" content="{SITE_URL}/og-image.png">'
    for schema in json_ld or []:
        # "</" would close the script element early if a data string ever
        # contained it; the JSON-string escape keeps the payload inert.
        payload = json.dumps(schema, separators=(",", ":")).replace("</", "<\\/")
        seo += f'\n<script type="application/ld+json">{payload}</script>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="theme-color" content="#0b0d12">
<meta name="google-site-verification" content="hLESDF63VKsCV-0eJeHsA00GDM6K4CRWjjBnPnB8Dr8">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
{_THEME_INIT}
<title>{title}</title>{seo}
{links}
</head>"""


# Progressive enhancement for the mobile drawer: the checkbox hack works with
# no JS at all; this layer only adds aria state, Escape-to-close, keyboard
# toggling on the burger label, and a body scroll lock while open.
_DRAWER_SCRIPT = (
    "<script>(function(){"
    'var t=document.getElementById("nav-drawer-toggle");if(!t)return;'
    'var b=document.querySelector(".nav-burger");'
    "function sync(){"
    'b.setAttribute("aria-expanded",t.checked?"true":"false");'
    'document.documentElement.classList.toggle("drawer-open",t.checked);}'
    't.addEventListener("change",sync);sync();'
    'b.addEventListener("keydown",function(e){'
    'if(e.key==="Enter"||e.key===" "){e.preventDefault();t.checked=!t.checked;sync();}});'
    'document.addEventListener("keydown",function(e){'
    'if(e.key==="Escape"&&t.checked){t.checked=false;sync();}});'
    "})();</script>"
)


def nav(active: str) -> str:
    """Return the sticky site header: brand (logo + wordmark), uppercase nav
    with ``active`` (an href like ``"index.html"``) underlined, and the
    light/dark theme toggle. On mobile the links collapse behind a burger that
    opens a left slide-out drawer (pure-CSS checkbox core + JS a11y layer)."""
    items = []
    drawer_items = []
    for href, label in NAV_LINKS:
        cls = ' class="active"' if href == active else ""
        items.append(f'            <a href="{href}"{cls}>{label}</a>')
        drawer_items.append(f'            <a href="{href}"{cls}>{label}</a>')
    links = "\n".join(items)
    drawer_links = "\n".join(drawer_items)
    return f"""<nav class="nav">
    <div class="container nav-inner">
        <input type="checkbox" id="nav-drawer-toggle" class="nav-drawer-toggle">
        <label for="nav-drawer-toggle" class="nav-burger" role="button" tabindex="0" aria-label="Toggle navigation menu" aria-expanded="false" aria-controls="nav-drawer">
            <span></span><span></span><span></span>
        </label>
        <a class="brand" href="index.html" aria-label="F1 Podigami home">
            {plate_svg("pm-nav", "brand-mark")}
            {BRAND_NAME_HTML}
        </a>
        <div class="nav-links">
{links}
        </div>
        <button type="button" class="theme-toggle" id="theme-toggle" aria-label="Toggle light or dark theme" title="Toggle light/dark theme"></button>
        <label for="nav-drawer-toggle" class="nav-scrim" aria-hidden="true"></label>
        <aside class="nav-drawer" id="nav-drawer" aria-label="Site navigation">
            <div class="nav-drawer-head">
                {plate_svg("pm-drawer", "brand-mark")}
                {BRAND_NAME_HTML}
            </div>
{drawer_links}
        </aside>
    </div>
</nav>
{_DRAWER_SCRIPT}"""


FOOTER = f"""<footer>
    <div class="container footer-inner">
        <nav class="footer-nav">
            <a href="index.html">Podigami</a>
            <a href="combos.html">Combinations</a>
            <a href="overdue.html">Overdue</a>
            <a href="unlikeliest.html">Unlikeliest</a>
            <a href="soulmates.html">Soulmates</a>
            <a href="scorecard.html">Scorecard</a>
            <a href="index.html#faq">FAQ</a>
        </nav>
        <p class="footer-meta">
            Data from <a href="{DATA_URL}" target="_blank" rel="noopener">Jolpica F1 API</a> (Ergast)
            &middot; F1 World Championship podiums since 1950
            &middot; For fun, not betting
            &middot; Circuit outlines <a href="https://github.com/bacinger/f1-circuits" target="_blank" rel="noopener">f1-circuits</a> (ODbL)
            &middot; <a href="{REPO_URL}" target="_blank" rel="noopener">Source on GitHub</a>
            &middot; <a href="{REPO_URL}/blob/main/RELEASE_NOTES.md" target="_blank" rel="noopener">Release Notes</a>
        </p>
    </div>
</footer>"""

# First-visit card, right after the nav so a keyboard reaches it before the page.
# welcome.js reveals it once; the 404 page leaves it out, since a lost visitor has
# better things to do than read an FAQ.
WELCOME = f"""<div class="welcome" id="welcome" role="status" hidden>
    <p class="welcome-title">New here?</p>
    <p class="welcome-text">Podigami tracks the F1 podium trios that have never happened.</p>
    <a class="welcome-link" href="index.html#faq">Check out the FAQ <span aria-hidden="true">&rarr;</span></a>
    <button type="button" class="welcome-close" aria-label="Dismiss">&times;</button>
</div>
<script src="{asset("welcome.js")}" defer></script>"""
