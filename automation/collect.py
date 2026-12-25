"""Find new articles in trusted feeds and save them as drafts for review.

This script only discovers articles and prepares empty drafts. It never
writes summaries, never publishes anything and never touches Git.

Usage:
    python automation/collect.py            # look back 30 days
    python automation/collect.py --days 14
    python automation/collect.py --dry-run  # show what would be drafted
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCES_FILE = PROJECT_ROOT / "data" / "sources.json"
SEEN_FILE = PROJECT_ROOT / "data" / "seen.json"
DRAFTS_DIR = PROJECT_ROOT / "drafts"
LOG_FILE = PROJECT_ROOT / "research.log"

ALLOWED_TYPES = {"Official", "Research", "Opinion", "Commentary"}
ALLOWED_KINDS = {"rss", "sitemap"}
USER_AGENT = "SEOKnowledgeHub-research/1.0"
MAX_BYTES = 10 * 1024 * 1024  # refuse feeds larger than 10 MB
DEFAULT_MAX_ITEMS = 5  # newest drafts per source in one run
TIMEOUT_SECONDS = 20

ATOM = "{http://www.w3.org/2005/Atom}"
SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

log = logging.getLogger("research")


@dataclass
class Item:
    """One article found in a feed or sitemap."""

    title: str
    link: str
    published: date | None


# ---------------------------------------------------------------- sources


def load_sources(path: Path = SOURCES_FILE) -> list[dict]:
    """Read sources.json and attach each source's keyword list."""
    data = json.loads(path.read_text(encoding="utf-8"))
    sources = []
    for source in data["sources"]:
        for field in ("name", "kind", "url", "type"):
            if not source.get(field):
                raise ValueError(f"source is missing {field}: {source}")
        if source["kind"] not in ALLOWED_KINDS:
            raise ValueError(f"{source['name']}: kind must be one of {sorted(ALLOWED_KINDS)}")
        if source["type"] not in ALLOWED_TYPES:
            raise ValueError(f"{source['name']}: type must be one of {sorted(ALLOWED_TYPES)}")
        if not source["url"].startswith("https://"):
            raise ValueError(f"{source['name']}: url must start with https://")
        if source["kind"] == "sitemap" and not source.get("url_prefix"):
            raise ValueError(f"{source['name']}: sitemap sources need url_prefix")
        filter_name = source.get("filter")
        source["keywords"] = data.get(filter_name, []) if filter_name else []
        source.setdefault("max_items", data.get("max_items_per_source", DEFAULT_MAX_ITEMS))
        sources.append(source)
    return sources


# ---------------------------------------------------------------- fetching


def gunzip_if_needed(body: bytes) -> bytes:
    """Unpack gzip data, which some servers send even when not asked.

    The unpacked size is limited too, so a tiny "gzip bomb" cannot fill
    the memory.
    """
    if body[:2] != b"\x1f\x8b":
        return body
    unpacker = zlib.decompressobj(wbits=16 + zlib.MAX_WBITS)
    data = unpacker.decompress(body, MAX_BYTES + 1)
    if len(data) > MAX_BYTES or unpacker.unconsumed_tail:
        raise ValueError("unpacked feed is larger than the 10 MB limit")
    return data


def fetch(url: str) -> bytes:
    """Download a feed, with a timeout and a size limit."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("feed is larger than the 10 MB limit")
    return gunzip_if_needed(body)


# ---------------------------------------------------------------- parsing


def clean_text(value: str | None) -> str:
    """Collapse whitespace so feed text cannot add extra lines to a draft."""
    if not value:
        return ""
    value = re.sub(r"[\x00-\x1f\x7f]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def clean_title(value: str | None) -> str:
    """Clean a feed title and drop author handles like "via @sejournal"."""
    title = clean_text(value)
    return re.sub(r"\s+via\s+@\S+(?:\s*,\s*@\S+)*$", "", title)


def parse_date(value: str | None) -> date | None:
    """Read RSS (RFC 822) or Atom/sitemap (ISO 8601) dates."""
    value = clean_text(value)
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).date()
    except (TypeError, ValueError, IndexError):
        pass
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.date()


def parse_feed(body: bytes) -> list[Item]:
    """Read items from an RSS 2.0 or Atom feed."""
    root = ET.fromstring(body)
    items = []
    for node in root.iter("item"):
        items.append(
            Item(
                title=clean_title(node.findtext("title")),
                link=clean_text(node.findtext("link")),
                published=parse_date(node.findtext("pubDate")),
            )
        )
    for node in root.iter(f"{ATOM}entry"):
        link_node = node.find(f"{ATOM}link[@rel='alternate']")
        if link_node is None:
            link_node = node.find(f"{ATOM}link")
        items.append(
            Item(
                title=clean_title(node.findtext(f"{ATOM}title")),
                link=clean_text(link_node.get("href") if link_node is not None else ""),
                published=parse_date(
                    node.findtext(f"{ATOM}published") or node.findtext(f"{ATOM}updated")
                ),
            )
        )
    return items


def title_from_url(url: str) -> str:
    """Turn the last part of a URL into a readable placeholder title."""
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    return clean_text(slug.replace("-", " ")).capitalize()


def parse_sitemap(body: bytes, prefix: str) -> list[Item]:
    """Read pages under one URL prefix from a sitemap.

    A sitemap has no titles and only a last-modified date, so the title is
    a placeholder and the date must be checked on the article itself.
    """
    root = ET.fromstring(body)
    items = []
    for node in root.iter(f"{SITEMAP}url"):
        link = clean_text(node.findtext(f"{SITEMAP}loc"))
        if not link.startswith(prefix) or link.rstrip("/") == prefix.rstrip("/"):
            continue
        items.append(
            Item(
                title=title_from_url(link),
                link=link,
                published=parse_date(node.findtext(f"{SITEMAP}lastmod")),
            )
        )
    return items


# ---------------------------------------------------------------- filtering


def is_relevant(item: Item, keywords: list[str]) -> bool:
    """Keep every item when there are no keywords, otherwise match one.

    Only the title is checked, because many links contain words like
    "search" in their path. A keyword must start a word, so "search"
    matches "searches" but not "research".
    """
    if not keywords:
        return True
    title = item.title.lower()
    return any(re.search(rf"\b{re.escape(keyword.lower())}", title) for keyword in keywords)


def is_recent(item: Item, today: date, days: int) -> bool:
    """Keep items published within the last `days` days."""
    if item.published is None:
        return False
    return today - timedelta(days=days) <= item.published <= today


# ---------------------------------------------------------------- drafts


def load_seen(path: Path = SEEN_FILE) -> dict[str, str]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def known_links(*folders: Path) -> set[str]:
    """Source URLs already used in published updates or existing drafts."""
    links = set()
    for folder in folders:
        for path in folder.glob("*.md"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("Source_URL:"):
                    links.add(line.split(":", 1)[1].strip())
    return links


def save_seen(seen: dict[str, str], path: Path = SEEN_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(dict(sorted(seen.items())), indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60].rstrip("-") or "untitled"


def draft_text(item: Item, source: dict) -> str:
    """Build a draft with the required fields and TODO markers."""
    if source["kind"] == "sitemap":
        published = f"CHECK (sitemap last modified {item.published.isoformat()})"
    else:
        published = item.published.isoformat()
    return (
        "Title: TODO: write our own headline\n"
        f"Published: {published}\n"
        f"Type: {source['type']}\n"
        f"Source: {source['name']}\n"
        f"Source_Title: {item.title}\n"
        f"Source_URL: {item.link}\n"
        "Tags:\n"
        "Description: TODO: one sentence in our own words.\n"
        "\n"
        "TODO: Read the original article and write a short summary in our own words.\n"
        "\n"
        "## Why it matters\n"
        "\n"
        "TODO\n"
    )


def write_draft(item: Item, source: dict, drafts_dir: Path) -> Path:
    """Save one draft without overwriting an existing file."""
    drafts_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{item.published.isoformat()}-{slugify(item.title)}"
    path = drafts_dir / f"{stem}.md"
    number = 2
    while path.exists():
        path = drafts_dir / f"{stem}-{number}.md"
        number += 1
    path.write_text(draft_text(item, source), encoding="utf-8")
    return path


# ---------------------------------------------------------------- main run


def collect_source(source: dict, fetcher) -> list[Item]:
    body = fetcher(source["url"])
    if source["kind"] == "sitemap":
        return parse_sitemap(body, source["url_prefix"])
    return parse_feed(body)


def run(sources, fetcher, today, seen, drafts_dir, days, dry_run=False):
    """Check every source and draft new items. Returns (drafted, failed)."""
    drafted = []
    failed = []
    links_this_run = set()  # the same post can appear in two feeds
    for source in sources:
        try:
            items = collect_source(source, fetcher)
        except Exception as error:  # one broken feed must not stop the others
            log.warning("%s: failed (%s)", source["name"], error)
            failed.append(source["name"])
            continue

        candidates = [
            item
            for item in items
            if item.link.startswith("https://")
            and item.title
            and item.link not in seen
            and item.link not in links_this_run
            and is_recent(item, today, days)
            and is_relevant(item, source["keywords"])
        ]
        candidates.sort(key=lambda item: item.published, reverse=True)
        limit = source.get("max_items", DEFAULT_MAX_ITEMS)
        skipped = max(0, len(candidates) - limit)

        new = 0
        for item in candidates[:limit]:
            links_this_run.add(item.link)
            if dry_run:
                log.info("would draft: %s | %s", source["name"], item.title)
            else:
                path = write_draft(item, source, drafts_dir)
                seen[item.link] = today.isoformat()
                log.info("drafted: %s", path.relative_to(drafts_dir.parent))
            drafted.append(item)
            new += 1
        note = f", {skipped} older left for later" if skipped else ""
        log.info("%s: %d items, %d new%s", source["name"], len(items), new, note)
    return drafted, failed


def setup_logging() -> None:
    log.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for handler in (logging.StreamHandler(sys.stdout), logging.FileHandler(LOG_FILE, encoding="utf-8")):
        handler.setFormatter(formatter)
        log.addHandler(handler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=30, help="how many days back to look")
    parser.add_argument("--dry-run", action="store_true", help="show results without writing files")
    args = parser.parse_args(argv)

    setup_logging()
    sources = load_sources()
    seen = load_seen()
    today = datetime.now(timezone.utc).date()
    for link in known_links(PROJECT_ROOT / "content" / "updates", DRAFTS_DIR):
        seen.setdefault(link, today.isoformat())

    drafted, failed = run(sources, fetch, today, seen, DRAFTS_DIR, args.days, args.dry_run)
    if not args.dry_run:
        save_seen(seen)
    log.info("done: %d new drafts, %d sources failed", len(drafted), len(failed))
    return 1 if failed and len(failed) == len(sources) else 0


if __name__ == "__main__":
    sys.exit(main())
