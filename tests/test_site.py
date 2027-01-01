"""Checks on the built site in docs/: HTML structure, links, SEO tags, contrast.

Run "make build" first ("make test" does this for you).
"""

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag

import build_site
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DOCS = PROJECT_ROOT / "docs"
CSS = PROJECT_ROOT / "static" / "css" / "main.css"

VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr", "path", "circle"}

# Search Console verification files are plain text, not pages.
pages = sorted(p for p in DOCS.rglob("*.html") if not p.name.startswith("google")) if DOCS.exists() else []
public_pages = [page for page in pages if page.name != "404.html"]

if not pages:
    pytest.skip("docs/ is empty: run make build first", allow_module_level=True)


class PageParser(HTMLParser):
    """Collect what the checks need and note any badly nested tags."""

    def __init__(self):
        super().__init__()
        self.stack = []
        self.problems = []
        self.ids = []
        self.links = []
        self.h1_count = 0
        self.html_lang = None
        self.meta = {}
        self.canonical = None
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag not in VOID_TAGS:
            self.stack.append(tag)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "html":
            self.html_lang = attrs.get("lang")
        if tag == "h1":
            self.h1_count += 1
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            key = attrs.get("name") or attrs.get("property")
            if key:
                self.meta[key] = attrs.get("content", "")
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs.get("href")
        for name in ("href", "src"):
            if attrs.get(name) is not None:
                self.links.append(attrs[name])

    def handle_startendtag(self, tag, attrs):
        # <tag/> written as self-closing: treat it as opened and closed.
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in VOID_TAGS:
            return
        if not self.stack or self.stack[-1] != tag:
            self.problems.append(f"unexpected </{tag}>, open: {self.stack[-3:]}")
            return
        self.stack.pop()

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def parse(page):
    parser = PageParser()
    parser.feed(page.read_text(encoding="utf-8"))
    parser.close()
    return parser


def label(page):
    return page.relative_to(DOCS).as_posix()


# ------------------------------------------------------------ HTML structure


@pytest.mark.parametrize("page", pages, ids=label)
def test_html_is_well_formed(page):
    parser = parse(page)
    assert parser.problems == []
    assert parser.stack == [], f"tags never closed: {parser.stack}"


@pytest.mark.parametrize("page", pages, ids=label)
def test_page_basics(page):
    parser = parse(page)
    assert parser.html_lang == "en"
    assert parser.title.strip(), "empty <title>"
    assert parser.h1_count == 1, "each page needs exactly one <h1>"
    duplicates = {i for i in parser.ids if parser.ids.count(i) > 1}
    assert not duplicates, f"duplicate ids: {duplicates}"


# ------------------------------------------------------------ SEO tags


@pytest.mark.parametrize("page", public_pages, ids=label)
def test_public_pages_have_seo_tags(page):
    parser = parse(page)
    description = parser.meta.get("description", "")
    assert 50 <= len(description) <= 170, f"description is {len(description)} characters"
    assert parser.canonical and parser.canonical.startswith("https://")
    assert parser.meta.get("og:url") == parser.canonical
    assert "robots" not in parser.meta, "public pages must not be noindex"


def test_404_page_is_not_indexed():
    parser = parse(DOCS / "404.html")
    assert parser.meta.get("robots") == "noindex"
    assert parser.canonical is None


def test_titles_are_unique():
    titles = [parse(page).title.strip() for page in public_pages]
    assert len(titles) == len(set(titles))


def test_sitemap_lists_every_public_page():
    sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
    listed = set(re.findall(r"<loc>([^<]+)</loc>", sitemap))
    canonicals = {parse(page).canonical for page in public_pages}
    assert listed == canonicals


# ------------------------------------------------------------ links


@pytest.mark.parametrize("page", [p for p in pages if p.name != "404.html"], ids=label)
def test_internal_links_point_to_real_files(page):
    broken = []
    for link in parse(page).links:
        link, _ = urldefrag(link)
        if not link or link.startswith(("https://", "mailto:")):
            continue
        assert not link.startswith("http://"), f"insecure link: {link}"
        target = (page.parent / link).resolve()
        if target.is_dir():
            target = target / "index.html"
        if not target.exists():
            broken.append(link)
    assert broken == []


def test_404_links_use_the_site_path():
    for link in parse(DOCS / "404.html").links:
        assert link.startswith(("/seo-knowledge-hub/", "https://", "#")), link


# ------------------------------------------------------------ updates and structured data


def update_links(page):
    """Links from one page to single update pages, in page order."""
    return [link for link in parse(page).links if re.search(r"updates/[^/]+/$", link)]


def home_results():
    """The links in the search results list of the built home page."""
    html = (DOCS / "index.html").read_text(encoding="utf-8")
    block = re.search(r'<ol id="results"[^>]*>(.*?)</ol>', html, re.DOTALL)[1]
    return re.findall(r'href="(updates/[^"]+/)"', block)


def test_home_shows_the_newest_updates_first():
    latest = home_results()
    listed = [link.removeprefix("../") for link in update_links(DOCS / "updates" / "index.html")]
    listed = [link if link.startswith("updates/") else f"updates/{link}" for link in listed]
    assert latest == listed[:5]


def test_home_numbers_come_from_the_data():
    html = (DOCS / "index.html").read_text(encoding="utf-8")
    sources = json.loads((PROJECT_ROOT / "data" / "sources.json").read_text())["sources"]
    updates = list((PROJECT_ROOT / "content" / "updates").glob("*.md"))
    strip = re.search(r'<ul class="numbers">(.*?)</ul>', html, re.DOTALL)[1]
    assert f"<strong>{len(sources)}</strong> sources checked daily" in strip
    assert f"<strong>{len(updates)}</strong> updates published" in strip


@pytest.mark.parametrize("asset", ["static/js/home.js", "static/css/home.css"])
def test_home_assets_are_only_on_the_home_page(asset):
    assert [label(p) for p in pages if asset in p.read_text(encoding="utf-8")] == ["index.html"]


def test_home_never_shows_drafted_titles():
    assert "drafted:" not in (DOCS / "index.html").read_text(encoding="utf-8")


def test_run_log_keeps_only_counts_and_source_names(tmp_path):
    log = tmp_path / "research.log"
    log.write_text(
        "2027-01-01 10:00:00,000 INFO done: 0 new drafts, 0 sources failed\n"
        "2027-01-01 17:00:00,000 INFO drafted: drafts/secret-title.md\n"
        "2027-01-01 17:00:01,000 INFO Feed A: 20 items, 3 new, 9 older left for later\n"
        "2027-01-01 17:00:02,000 WARNING Feed B: failed (https://example.com/secret)\n"
        "2027-01-01 17:00:03,000 INFO done: 3 new drafts, 1 sources failed\n"
        "2027-01-01 18:00:00,000 INFO Feed A: 20 items, 0 new\n",
        encoding="utf-8",
    )
    run = build_site.read_log(log, ["Feed A", "Feed B"])
    assert [line["name"] for line in run["lines"]] == ["Feed A", "Feed B", "done"]
    assert "secret" not in str(run)


def test_home_omits_the_run_section_without_a_log(tmp_path):
    env = build_site.create_environment()
    env.globals["avatar_photo"] = False
    context = build_site.home_context(build_site.load_updates(), tmp_path / "missing.log")
    html = env.get_template("home.html").render(root="", section="home", **context)
    assert 'id="run-title"' not in html and 'id="results"' in html


def test_each_month_has_one_group():
    html = (DOCS / "updates" / "index.html").read_text(encoding="utf-8")
    months = re.findall(r'<h2 id="month-\d+">([^<]+)</h2>', html)
    assert months and len(months) == len(set(months))


@pytest.mark.parametrize("page", public_pages, ids=label)
def test_json_ld_is_valid(page):
    html = page.read_text(encoding="utf-8")
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL):
        data = json.loads(block)
        assert data["@context"] == "https://schema.org"
        assert "datePublished" not in data


# ------------------------------------------------------------ contrast


def hex_to_luminance(color):
    channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a, b):
    high, low = sorted((hex_to_luminance(a), hex_to_luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def theme_colors(block_start):
    css = CSS.read_text(encoding="utf-8")
    block = css[css.index(block_start) :]
    block = block[: block.index("}")]
    return dict(re.findall(r"--color-(\w+):\s*(#[0-9a-fA-F]{6})", block))


@pytest.mark.parametrize("theme", [":root", '[data-theme="dark"]'])
@pytest.mark.parametrize("name", ["text", "muted", "accent", "signal"])
def test_text_colors_meet_wcag_aa(theme, name):
    colors = theme_colors(theme)
    assert contrast(colors[name], colors["bg"]) >= 4.5


@pytest.mark.parametrize("theme", [":root", '[data-theme="dark"]'])
@pytest.mark.parametrize("name", ["text", "muted", "ok", "wait"])
def test_console_colors_meet_wcag_aa(theme, name):
    css = CSS.read_text(encoding="utf-8")
    block = css[css.index(theme) :]
    block = block[: block.index("}")]
    colors = dict(re.findall(r"--color-([\w-]+):\s*(#[0-9a-fA-F]{6})", block))
    assert contrast(colors[f"console-{name}"], colors["console"]) >= 4.5


def test_search_console_file_is_at_site_root():
    for source in (PROJECT_ROOT / "site_root").glob("google*.html"):
        assert (DOCS / source.name).read_text() == source.read_text()


@pytest.mark.parametrize("name", ["index.html", "about/index.html"])
def test_identity_line_works_without_javascript(name):
    html = (DOCS / name).read_text(encoding="utf-8")
    if (PROJECT_ROOT / "static" / "avatar.jpg").exists():
        assert 'static/avatar.jpg" alt=""' in html
    else:
        assert '<span class="avatar" aria-hidden="true">HD</span>' in html
    assert re.search(r'<script src="[^"]*static/js/clock\.js" defer></script>', html)
    assert 'Yerevan<span class="clock" hidden>' in html
