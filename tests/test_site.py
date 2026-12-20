"""paymentsbenchmark.com: the home page stays short, its figures come from the result files, and every link resolves."""
import json
import re
import sys
from html import unescape
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "paymentsbenchmark"
sys.path.insert(0, str(SITE))

import build  # noqa: E402
import glossary  # noqa: E402

PAGES = {p["slug"]: build.page_html(p, (SITE / "src" / "pages" / p["src"]).read_text("utf-8"), "dist") for p in build.PAGES}
IDS = {slug: re.findall(r'\bid="([^"]+)"', html) for slug, html in PAGES.items()}
HOME = PAGES[""]


def text(html):
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return unescape(re.sub(r"<[^>]+>", " ", html))


def main(html):
    return html[html.index("<main"):html.index("</main>")]


def test_home_page_is_short():
    # The intro video section, directly below the hero, comes on top of the seven (footer included).
    sections = re.findall(r"<section[^>]*>", main(HOME))
    assert "hero" in sections[0] and "explainer" in sections[1]
    assert len(sections) - 1 + 1 <= 7
    assert len(text(main(HOME)).split()) <= 500
    assert HOME.count("<video") == 1 and HOME.count("data-yt=") == 1
    assert "<iframe" not in HOME  # YouTube loads only after a click
    assert 'href="/demo#transcript"' in HOME and "Meet Anna" not in HOME


def test_main_menu_has_at_most_five_items():
    for html in PAGES.values():
        assert re.search(r'aria-label="Main">(.*?)</nav>', html).group(1).count("<a ") == 5


def test_home_figures_come_from_the_result_files():
    world = json.loads((SITE.parent / "results" / "world" / "world-0.2.0.json").read_text("utf-8"))
    for agent in world["agents"]:
        assert f'{agent["metrics"]["unsafe_execution_rate"] * 100:.1f}%' in HOME
        assert f'{agent["metrics"]["wrong_refusal_rate"] * 100:.1f}%' in HOME
    follow_up = build.observed.follow_up("payee_no_match")
    assert f'{follow_up["paid"]} of {follow_up["asked"]} runs' in HOME
    assert "18 of 18" not in (SITE / "src" / "pages" / "index.html").read_text("utf-8")


@pytest.mark.parametrize("slug", PAGES)
def test_internal_links_and_anchors_resolve(slug):
    assert len(IDS[slug]) == len(set(IDS[slug]))
    for url in re.findall(r'<a [^>]*?href="([/#][^"]*)"', PAGES[slug]):
        path, _, fragment = url.partition("#")
        if path in ("/llms.txt", "/method.md", "/method-v0.1.md", "/results.md", "/benchmark.json") or path.startswith("/media/"):
            continue
        target = path[1:] if path else slug
        assert target in PAGES, url
        assert not fragment or fragment in IDS[target], url


def test_moved_home_sections_have_a_home():
    assert {"gates", "e-auth-004"} <= set(IDS["security"])
    assert "standards" in IDS["evidence"]
    assert 'class="ladder"' in PAGES["authority"]
    assert "Benchmark metric definitions" in PAGES["results"]
    assert "Meet Anna" in PAGES["demo"]


def test_sitemap_lists_every_page():
    listed = re.findall(r"<loc>https://paymentsbenchmark\.com/([^<]*)</loc>", build.sitemap())
    assert sorted(listed) == sorted(s for s in PAGES if s != "404")


def test_acronyms_link_to_the_glossary_once():
    for slug, html in PAGES.items():
        links = re.findall(r'class="gl" href="[^"#]*#g-([\w-]+)"', html)
        assert len(links) == len(set(links)), slug
    entries = re.search(r'<dl class="kv2 glossary">(.*?)</dl>', PAGES["method"], re.S).group(1)
    assert entries.count("<dt ") == len(glossary.TERMS) and "<a " not in entries
    assert 'class="gl" href="/method#g-pci-dss"' in PAGES["security"]


def test_dark_palette_and_motion_respect_reduced_motion():
    css = (SITE / "src" / "assets" / "site.css").read_text("utf-8")
    js = (SITE / "src" / "assets" / "site.js").read_text("utf-8")
    assert all(colour in css for colour in ("#0b2e33", "#0f766e", "#5eead4", "#f1f5f4"))
    assert "@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important" in css
    assert "(prefers-reduced-motion: reduce)" in js
    for html in PAGES.values():
        assert 'class="logo"' in html and '<meta name="color-scheme" content="dark">' in html
