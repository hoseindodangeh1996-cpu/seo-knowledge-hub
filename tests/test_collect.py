import gzip
import json
from datetime import date

import pytest

import collect
from collect import Item

TODAY = date(2026, 12, 26)

RSS = b"""<?xml version="1.0"?>
<rss version="2.0"><channel>
  <item>
    <title>New Search Console report</title>
    <link>https://example.com/search-console-report</link>
    <pubDate>Wed, 09 Dec 2026 00:00:00 +0000</pubDate>
  </item>
  <item>
    <title>Old post</title>
    <link>https://example.com/old</link>
    <pubDate>Mon, 01 Jun 2026 00:00:00 +0000</pubDate>
  </item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <title>Atom entry about web search</title>
    <link rel="alternate" href="https://example.com/atom-entry"/>
    <published>2026-12-20T10:00:00Z</published>
  </entry>
</feed>"""

SITEMAP = b"""<?xml version="1.0"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://example.com/news/claude-web-search</loc><lastmod>2026-12-21T19:36:21.053Z</lastmod></url>
  <url><loc>https://example.com/news/</loc><lastmod>2026-12-21</lastmod></url>
  <url><loc>https://example.com/careers</loc><lastmod>2026-12-21</lastmod></url>
</urlset>"""


def source(**overrides):
    base = {"name": "Example", "kind": "rss", "url": "https://example.com/feed", "type": "Official", "keywords": []}
    base.update(overrides)
    return base


# ------------------------------------------------------------ parsing


def test_parse_rss_reads_title_link_and_date():
    items = collect.parse_feed(RSS)
    assert items[0] == Item("New Search Console report", "https://example.com/search-console-report", date(2026, 12, 9))
    assert len(items) == 2


def test_parse_atom_reads_alternate_link():
    items = collect.parse_feed(ATOM)
    assert items == [Item("Atom entry about web search", "https://example.com/atom-entry", date(2026, 12, 20))]


def test_parse_sitemap_keeps_only_articles_under_prefix():
    items = collect.parse_sitemap(SITEMAP, "https://example.com/news/")
    assert [item.link for item in items] == ["https://example.com/news/claude-web-search"]
    assert items[0].title == "Claude web search"
    assert items[0].published == date(2026, 12, 21)


def test_gzip_feed_is_unpacked():
    assert collect.gunzip_if_needed(gzip.compress(RSS)) == RSS
    assert collect.gunzip_if_needed(RSS) == RSS


def test_gzip_bomb_is_refused(monkeypatch):
    monkeypatch.setattr(collect, "MAX_BYTES", 1000)
    with pytest.raises(ValueError, match="larger than"):
        collect.gunzip_if_needed(gzip.compress(b"x" * 5000))


def test_clean_text_removes_newlines_so_fields_cannot_be_injected():
    assert collect.clean_text("Title\nPublished: 2020-01-01") == "Title Published: 2020-01-01"


def test_parse_date_handles_bad_values():
    assert collect.parse_date("not a date") is None
    assert collect.parse_date(None) is None


# ------------------------------------------------------------ filters


def test_is_recent_uses_the_day_window():
    assert collect.is_recent(Item("a", "https://x", date(2026, 12, 1)), TODAY, 30)
    assert not collect.is_recent(Item("a", "https://x", date(2026, 11, 1)), TODAY, 30)
    assert not collect.is_recent(Item("a", "https://x", None), TODAY, 30)


def test_is_relevant_matches_keywords_in_title_or_link():
    item = Item("Introducing ChatGPT search", "https://example.com/a", TODAY)
    assert collect.is_relevant(item, [])
    assert collect.is_relevant(item, ["search"])
    assert not collect.is_relevant(item, ["robots"])


def test_keyword_must_start_a_word():
    research = Item("New AI research grants", "https://example.com/grants", TODAY)
    searches = Item("How people searched in 2026", "https://example.com/year", TODAY)
    assert not collect.is_relevant(research, ["search"])
    assert collect.is_relevant(searches, ["search"])


def test_keywords_ignore_the_link_path():
    item = Item("Try the new Finance app", "https://blog.example/products/search/finance", TODAY)
    assert not collect.is_relevant(item, ["search"])


def test_known_links_reads_source_urls_from_markdown(tmp_path):
    (tmp_path / "a.md").write_text("Title: A\nSource_URL: https://example.com/a\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("Source_URL: https://example.com/ignored\n", encoding="utf-8")
    assert collect.known_links(tmp_path) == {"https://example.com/a"}


def test_clean_title_drops_author_handles():
    assert collect.clean_title("Google Ads Update via @sejournal, @MattGSouthern") == "Google Ads Update"
    assert collect.clean_title("A plain title") == "A plain title"


# ------------------------------------------------------------ run


def test_run_drafts_new_items_and_skips_seen_old_and_insecure(tmp_path):
    feed = RSS.replace(b"</channel>", b"""
      <item><title>Plain http link</title><link>http://example.com/insecure</link>
      <pubDate>Wed, 09 Dec 2026 00:00:00 +0000</pubDate></item></channel>""")
    seen = {}
    drafted, failed = collect.run([source()], lambda url: feed, TODAY, seen, tmp_path, 30)

    assert [item.title for item in drafted] == ["New Search Console report"]
    assert failed == []
    assert list(seen) == ["https://example.com/search-console-report"]

    # A second run finds nothing new.
    drafted_again, _ = collect.run([source()], lambda url: feed, TODAY, seen, tmp_path, 30)
    assert drafted_again == []
    assert len(list(tmp_path.glob("*.md"))) == 1


def test_one_failing_source_does_not_stop_the_others(tmp_path):
    def fetcher(url):
        if "broken" in url:
            raise OSError("connection refused")
        return RSS

    sources = [source(name="Broken", url="https://broken.example/feed"), source(name="Working")]
    drafted, failed = collect.run(sources, fetcher, TODAY, {}, tmp_path, 30)
    assert failed == ["Broken"]
    assert len(drafted) == 1


def test_same_post_in_two_feeds_is_drafted_once(tmp_path):
    sources = [source(name="Search blog"), source(name="AI blog", url="https://example.com/ai-feed")]
    drafted, _ = collect.run(sources, lambda url: RSS, TODAY, {}, tmp_path, 30, dry_run=True)
    assert len(drafted) == 1


def test_max_items_keeps_only_the_newest(tmp_path):
    entries = "".join(
        f"<item><title>Post {day}</title><link>https://example.com/{day}</link>"
        f"<pubDate>{day:02d} Dec 2026 00:00:00 +0000</pubDate></item>"
        for day in range(1, 9)
    )
    feed = f"<rss><channel>{entries}</channel></rss>".encode()
    seen = {}
    drafted, _ = collect.run([source(max_items=3)], lambda url: feed, TODAY, seen, tmp_path, 30)
    assert [item.title for item in drafted] == ["Post 8", "Post 7", "Post 6"]
    # Older items are not marked as seen, so a later run can still pick them up.
    assert "https://example.com/1" not in seen


def test_dry_run_writes_nothing(tmp_path):
    seen = {}
    drafted, _ = collect.run([source()], lambda url: RSS, TODAY, seen, tmp_path, 30, dry_run=True)
    assert len(drafted) == 1
    assert seen == {}
    assert list(tmp_path.iterdir()) == []


# ------------------------------------------------------------ drafts


def test_draft_has_required_fields_and_no_copied_text(tmp_path):
    item = Item("New Search Console report", "https://example.com/r", date(2026, 12, 9))
    path = collect.write_draft(item, source(), tmp_path)
    text = path.read_text(encoding="utf-8")

    assert path.name == "2026-12-09-new-search-console-report.md"
    for field in ("Title:", "Published: 2026-12-09", "Type: Official", "Source: Example",
                  "Source_Title: New Search Console report", "Source_URL: https://example.com/r", "Description:"):
        assert field in text
    assert "## Why it matters" in text


def test_sitemap_draft_asks_to_check_the_date(tmp_path):
    item = Item("Claude web search", "https://example.com/news/claude-web-search", date(2026, 12, 21))
    path = collect.write_draft(item, source(kind="sitemap"), tmp_path)
    assert "Published: CHECK (sitemap last modified 2026-12-21)" in path.read_text(encoding="utf-8")


def test_write_draft_never_overwrites(tmp_path):
    item = Item("Same title", "https://example.com/1", TODAY)
    first = collect.write_draft(item, source(), tmp_path)
    second = collect.write_draft(item, source(), tmp_path)
    assert first != second
    assert second.name.endswith("-2.md")


# ------------------------------------------------------------ sources file


def test_real_sources_file_is_valid():
    sources = collect.load_sources()
    assert sources, "data/sources.json has no sources"
    for item in sources:
        assert item["url"].startswith("https://")


def test_load_sources_rejects_unknown_type(tmp_path):
    bad = tmp_path / "sources.json"
    bad.write_text(json.dumps({"sources": [source(type="News")]}), encoding="utf-8")
    with pytest.raises(ValueError, match="type must be one of"):
        collect.load_sources(bad)
