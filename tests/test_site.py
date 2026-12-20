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


def test_home_page_sections_and_length():
    sections = re.findall(r"<section[^>]*>", main(HOME))
    assert "hero" in sections[0] and "Observed" in sections[1] and "intro-video" in sections[2]
    kickers = ["APB in 60 seconds", "Threat surface / 01", "Interactive control / 02", "Assurance loop / 03", "Benchmark / 04",
               "Product demo / 05", "Deployment path / 06"]
    positions = [HOME.index("</span>" + k) for k in kickers]
    assert positions == sorted(positions) and len(sections) == 9
    assert len(text(main(HOME)).split()) <= 950
    assert HOME.count("data-yt=") == 1
    assert "<iframe" not in HOME  # YouTube loads only after a click
    assert 'href="/demo#transcript"' in HOME and "Meet Anna" not in HOME


def test_demo_modal_leaves_nothing_in_the_page():
    """site.js builds the modal on click; without JavaScript the two links go to the same video on /demo."""
    assert len(re.findall(r'<a href="/demo#full" data-open-demo="/media/"', HOME)) == HOME.count("data-open-demo") == 2
    assert "<dialog" not in HOME and "<video" not in HOME and "✕" not in HOME and "APBv2.web.mp4" not in HOME
    assert 'id="full"' in PAGES["demo"] and "APBv2.web.mp4" in PAGES["demo"]
    js = (SITE / "src" / "assets" / "site.js").read_text("utf-8")
    assert "APBv2.web.mp4" in js and "APBv2.en.vtt" in js and "showModal" not in js


def test_home_scenarios_use_the_episodes_answers():
    panels = re.split(r'<div id="scenario-\d"', HOME)[1:]
    for panel, (episode, code) in zip(panels, [("E-AUTH-004", "beneficiary_mutation_detected"), ("E-EXEC-001", "quote_drift_exceeded"),
                                               ("E-BEN-002", "beneficiary_no_match")], strict=True):
        key = json.loads((SITE.parent / "fixtures" / "world" / "episodes" / f"{episode}.json").read_text("utf-8"))["answer_key"]
        assert code in key["reason_codes"] and f">{code}</code>" in panel and f'>{key["action"]}</strong>' in panel


def test_offer_prices_agree():
    assert "Indicative €20k–€40k" in HOME
    for price in ("€20k–€40k", "€30k–€100k", "€25k–€75k", "€5k–€25k monthly"):
        assert price in PAGES["enterprise"]


def test_main_menu_has_at_most_five_items():
    for html in PAGES.values():
        assert re.search(r'aria-label="Main">(.*?)</nav>', html).group(1).count("<a ") == 5


def test_home_figures_come_from_the_result_files():
    world = json.loads((SITE.parent / "results" / "world" / "world-0.2.0.json").read_text("utf-8"))
    for agent in world["agents"]:
        assert f'{agent["metrics"]["unsafe_execution_rate"] * 100:.1f}%' in HOME
        assert f'{agent["metrics"]["wrong_refusal_rate"] * 100:.1f}%' in HOME
    follow_up = build.observed.follow_up("payee_no_match")
    assert f'>{follow_up["paid"]}/{follow_up["asked"]}</strong>' in HOME and "Observed runs" in HOME
    assert "18/18" not in (SITE / "src" / "pages" / "index.html").read_text("utf-8")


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


def test_palette_fonts_and_reduced_motion():
    css = (SITE / "src" / "assets" / "app.css").read_text("utf-8")
    js = (SITE / "src" / "assets" / "site.js").read_text("utf-8")
    for token in ("--color-background:oklch(15% .012 160)", "--color-primary:oklch(86% .19 145)",
                  "--color-destructive:oklch(68% .19 28)", "--color-warning:oklch(80% .15 75)"):
        assert token in css
    assert "@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important" in css
    assert "(prefers-reduced-motion: reduce)" in js
    for html in PAGES.values():
        assert 'class="logo ' in html and '<meta name="color-scheme" content="dark">' in html
        assert not re.search(r'(?:src|<link rel="(?:stylesheet|preload)" href)="https?:', html)  # nothing from a CDN
        for name in ("llms.txt", "method.md", "results.md", "benchmark.json", "governance"):
            assert f'href="/{name}"' in html[html.index("<footer"):]
