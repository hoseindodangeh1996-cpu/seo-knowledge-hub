"""Build the static site into the docs/ folder."""

from datetime import date
from html import unescape
import json
from pathlib import Path
import re
import shutil
import sys
from xml.sax.saxutils import escape

import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = PROJECT_ROOT / "templates"
STATIC_DIR = PROJECT_ROOT / "static"
# Files copied as-is to the site root, such as the Google Search Console check.
SITE_ROOT_DIR = PROJECT_ROOT / "site_root"
CONTENT_DIR = PROJECT_ROOT / "content"
OUTPUT_DIR = PROJECT_ROOT / "docs"
SOURCES_FILE = PROJECT_ROOT / "data" / "sources.json"
LOG_FILE = PROJECT_ROOT / "research.log"

# The home page shows what a new draft looks like, so it uses the script's own format.
sys.path.insert(0, str(PROJECT_ROOT / "automation"))
from collect import Item, draft_text  # noqa: E402

SITE_NAME = "SEO Knowledge Hub"
# The public address on GitHub Pages. Change this one line if the address changes.
SITE_URL = "https://hoseindodangeh1996-cpu.github.io/seo-knowledge-hub/"
SITE_PATH = "/seo-knowledge-hub/"

HOME_TITLE = f"Hosein Dodangeh: Junior SEO & Python | {SITE_NAME}"
HOME_DESCRIPTION = (
    "Hosein Dodangeh is looking for junior SEO, link building or Python automation "
    "work in Yerevan. See his projects and sourced SEO and AI search news."
)
UPDATES_TITLE = f"SEO and AI Search News, Summarised · {SITE_NAME}"
UPDATES_DESCRIPTION = (
    "Short summaries of SEO and AI search news, each with a source link, "
    "a type label and a note on why it matters."
)
AUTHOR_NAME = "Hosein Dodangeh"
LINKEDIN_URL = "https://www.linkedin.com/in/hosein-dodangeh-9603a52bb"
GITHUB_URL = "https://github.com/hoseindodangeh1996-cpu"
# Search results cut titles at about this length, so longer ones lose the site name.
TITLE_LIMIT = 60
HOME_LATEST = 5
NOT_FOUND_LATEST = 3
# The example searches on the home page. One with no matching update is not shown.
SEARCH_QUERIES = ("chatgpt", "search console", "google ads", "ai overviews")

# Every public page adds itself here while the site is built: (url, lastmod).
sitemap_entries = []

REQUIRED_UPDATE_FIELDS = [
    "title",
    "published",
    "type",
    "source",
    "source_title",
    "source_url",
    "description",
]
# The order of the filter buttons on the updates page.
UPDATE_TYPES = ("Official", "Research", "Opinion", "Commentary")
ALLOWED_UPDATE_TYPES = set(UPDATE_TYPES)


def fail(path, message):
    """Stop the build with a clear message about one content file."""
    raise SystemExit(f"error: {path.relative_to(PROJECT_ROOT)}: {message}")


def create_environment():
    """Set up Jinja2 to load templates and escape HTML by default."""
    return Environment(
        loader=FileSystemLoader(TEMPLATES_DIR),
        autoescape=select_autoescape(["html"]),
    )


def clean_output():
    """Remove the old build so no stale files are left behind."""
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    OUTPUT_DIR.mkdir()


def copy_static():
    """Copy CSS, JavaScript and images into the build unchanged."""
    shutil.copytree(STATIC_DIR, OUTPUT_DIR / "static")
    if SITE_ROOT_DIR.exists():
        shutil.copytree(SITE_ROOT_DIR, OUTPUT_DIR, dirs_exist_ok=True)


def load_markdown(path):
    """Read a Markdown file and return its metadata and HTML body."""
    converter = markdown.Markdown(extensions=["meta"])
    body = converter.convert(path.read_text(encoding="utf-8"))
    meta = {key: " ".join(values) for key, values in converter.Meta.items()}
    return meta, body


def page_url(output_path):
    """The public address of a built file, e.g. .../updates/ for updates/index.html."""
    relative = output_path.relative_to(OUTPUT_DIR).as_posix()
    if relative == "index.html":
        relative = ""
    elif relative.endswith("/index.html"):
        relative = relative[: -len("index.html")]
    return SITE_URL + relative


def write_page(env, template_name, output_path, in_sitemap=True, lastmod=None, root=None, **context):
    """Render one template to one HTML file."""
    depth = len(output_path.relative_to(OUTPUT_DIR).parts) - 1
    context["root"] = "../" * depth if root is None else root
    context.update(linkedin_url=LINKEDIN_URL, github_url=GITHUB_URL)
    context.setdefault("section", "")
    context.setdefault("og_type", "website")
    if in_sitemap:
        context["canonical"] = page_url(output_path)
        sitemap_entries.append((context["canonical"], lastmod))
    html = env.get_template(template_name).render(**context)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    print(f"built {output_path.relative_to(PROJECT_ROOT)}")


def slugify(text):
    """Turn a heading into an id such as "why-it-matters"."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"


def sectionize(html):
    """Split rendered Markdown at each <h2> into one <section> per heading.

    Returns the text before the first heading and the sections after it.
    """
    intro, *parts = re.split(r"<h2>(.*?)</h2>", html, flags=re.DOTALL)
    used = {"top", "main"}
    sections = []
    for heading, content in zip(parts[::2], parts[1::2]):
        name = unescape(re.sub(r"<[^>]+>", "", heading))
        base = slug = slugify(name)
        number = 2
        while slug in used:
            slug = f"{base}-{number}"
            number += 1
        used.add(slug)
        css_class = "row block why" if name == "Why it matters" else "row block"
        sections.append(
            f'<section class="{css_class}" id="{slug}">\n<h2>{heading}</h2>\n'
            f'<div class="block-body">{content.rstrip()}\n</div>\n</section>'
        )
    return intro.strip(), "\n".join(sections)


def author():
    """The JSON-LD description of the site's author."""
    return {"@type": "Person", "name": AUTHOR_NAME, "url": SITE_URL + "about/"}


def about_json_ld():
    return {
        "@context": "https://schema.org",
        "@type": "ProfilePage",
        "mainEntity": {
            **author(),
            "description": "Junior SEO learner in Yerevan",
            "address": {"@type": "PostalAddress", "addressLocality": "Yerevan", "addressCountry": "AM"},
            "sameAs": [LINKEDIN_URL, GITHUB_URL],
        },
    }


def build_pages(env):
    """Build one page for every Markdown file in content/pages/."""
    for path in sorted((CONTENT_DIR / "pages").glob("*.md")):
        meta, body = load_markdown(path)
        if "title" not in meta:
            fail(path, "missing Title line")
        # A bold "Status:" line gets its own style.
        body = body.replace("<p><strong>Status:", '<p class="status"><strong>Status:')
        intro, sections = sectionize(body)
        write_page(
            env,
            "page.html",
            OUTPUT_DIR / path.stem / "index.html",
            section=path.stem,
            title=f"{meta.get('seo_title') or meta['title']} · {SITE_NAME}",
            heading=meta["title"],
            description=meta.get("description", ""),
            intro=intro,
            sections=sections,
            json_ld=about_json_ld() if path.stem == "about" else None,
        )


def load_updates():
    """Read, check and sort every update in content/updates/."""
    updates = []
    for path in sorted((CONTENT_DIR / "updates").glob("*.md")):
        meta, body = load_markdown(path)

        for field in REQUIRED_UPDATE_FIELDS:
            if not meta.get(field):
                fail(path, f"missing {field}")
        if meta["type"] not in ALLOWED_UPDATE_TYPES:
            fail(path, f"Type must be one of {sorted(ALLOWED_UPDATE_TYPES)}")
        if not meta["source_url"].startswith("https://"):
            fail(path, "Source_URL must start with https://")
        try:
            published = date.fromisoformat(meta["published"])
        except ValueError:
            fail(path, "Published must look like 2026-11-11")
        prefix = meta["published"] + "-"
        if not path.stem.startswith(prefix):
            fail(path, "file name must start with the Published date")

        update = dict(meta)
        update["body"] = body
        update["slug"] = path.stem[len(prefix):]
        update["published_label"] = f"{published.day} {published.strftime('%B %Y')}"
        update["day_label"] = f"{published.day} {published.strftime('%b')}"
        update["month_label"] = published.strftime("%B %Y")
        update["tags_list"] = [tag.strip() for tag in meta.get("tags", "").split(",") if tag.strip()]
        updates.append(update)

    updates.sort(key=lambda item: item["published"], reverse=True)
    for index, update in enumerate(updates):
        update["newer"] = updates[index - 1] if index else None
        update["older"] = updates[index + 1] if index + 1 < len(updates) else None
    return updates


def group_by_month(updates):
    """(month label, updates) pairs, keeping the newest-first order."""
    months = {}
    for update in updates:
        months.setdefault(update["month_label"], []).append(update)
    return list(months.items())


def count_types(updates):
    """(type, number of updates) pairs for the types that are in use."""
    counts = [(name, sum(update["type"] == name for update in updates)) for name in UPDATE_TYPES]
    return [(name, count) for name, count in counts if count]


def update_title(update):
    """Add the site name to the title only when there is room for it."""
    full = f"{update['title']} · {SITE_NAME}"
    return full if len(full) <= TITLE_LIMIT else update["title"]


def build_updates(env, updates):
    """Build the updates list page and one page per update."""
    write_page(
        env,
        "updates.html",
        OUTPUT_DIR / "updates" / "index.html",
        section="updates",
        lastmod=updates[0]["published"] if updates else None,
        title=UPDATES_TITLE,
        description=UPDATES_DESCRIPTION,
        total=len(updates),
        months=group_by_month(updates),
        type_counts=count_types(updates),
    )
    for update in updates:
        output_path = OUTPUT_DIR / "updates" / update["slug"] / "index.html"
        intro, sections = sectionize(update["body"])
        write_page(
            env,
            "update.html",
            output_path,
            section="updates",
            lastmod=update["published"],
            title=update_title(update),
            description=update["description"],
            og_type="article",
            update=update,
            intro=intro,
            sections=sections,
            # No datePublished: "published" is the date of the original source.
            json_ld={
                "@context": "https://schema.org",
                "@type": "Article",
                "headline": update["title"],
                "description": update["description"],
                "mainEntityOfPage": page_url(output_path),
                "author": author(),
                "isBasedOn": update["source_url"],
            },
        )


def short_date(value):
    """2026-12-29 -> 29 Dec 2026."""
    day = date.fromisoformat(value)
    return f"{day.day} {day.strftime('%b %Y')}"


def words(text):
    """Lower-case words with a space at both ends, so that only whole words match."""
    return f" {' '.join(re.findall(r'[a-z0-9]+', text.lower()))} "


def search_data(updates):
    """The newest updates for each example search, matched on title and tags."""
    items = []
    queries = []

    def add(query, matches):
        ids = []
        for update in matches[:HOME_LATEST]:
            row = {
                "slug": update["slug"],
                "title": update["title"],
                "date": short_date(update["published"]),
                "source": update["source"],
                "type": update["type"],
            }
            if row not in items:
                items.append(row)
            ids.append(items.index(row))
        queries.append({"q": query, "count": len(matches), "ids": ids})

    add("latest", updates)
    for query in SEARCH_QUERIES:
        matches = [
            update
            for update in updates
            if any(words(query) in words(text) for text in [update["title"], *update["tags_list"]])
        ]
        if matches:
            add(query, matches)
    return {"items": items, "queries": queries}


def read_log(path, names):
    """The last finished run in research.log, or None if there is none.

    Only counts and source names are kept. Draft titles, paths, addresses and
    error messages in the log are never copied to the site.
    """
    if not path.exists():
        return None
    current = []
    last = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = re.fullmatch(r"(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d),\d+ (?:INFO|WARNING) (.*)", line)
        if not match:
            continue
        day, time, message = match.groups()
        if re.fullmatch(r"done: \d+ new drafts, \d+ sources failed", message):
            entry = {"time": time, "name": "done", "items": message[len("done: ") :]}
            day = date.fromisoformat(day)
            last = {"date": f"{day.day} {day.strftime('%B %Y')}", "lines": current + [entry]}
            current = []
            continue
        for name in names:
            if not message.startswith(f"{name}: "):
                continue
            rest = message[len(name) + 2 :]
            counts = re.fullmatch(r"(\d+ items), (\d+ new)(, \d+ older left for later)?", rest)
            if counts:
                items, new, older = counts.groups()
                current.append({"time": time, "name": name, "items": items, "new": new, "older": older})
            elif rest.startswith("failed ("):
                current.append({"time": time, "name": name, "failed": True})
    return last


def home_context(updates, log_path=LOG_FILE):
    """Everything the home page shows, all of it from data/, content/ and the log."""
    sources = json.loads(SOURCES_FILE.read_text(encoding="utf-8"))["sources"]
    names = [source["name"] for source in sources]
    story = next((update for update in updates if update["type"] == "Official"), None)
    draft = None
    if story:
        kind = next((s["kind"] for s in sources if s["name"] == story["source"]), "rss")
        item = Item(story["source_title"], story["source_url"], date.fromisoformat(story["published"]))
        draft = draft_text(item, {"kind": kind, "type": story["type"], "name": story["source"]})
    return {
        "total": len(updates),
        "source_names": names,
        "newest_date": short_date(updates[0]["published"]) if updates else None,
        "search": search_data(updates),
        "story": story,
        "draft": draft,
        "log": read_log(log_path, names),
    }


def build_not_found(env, latest):
    """Build the 404 page GitHub Pages shows for unknown addresses.

    It can be shown at any depth, so its links start from the site path
    instead of using ../ steps.
    """
    write_page(
        env,
        "404.html",
        OUTPUT_DIR / "404.html",
        in_sitemap=False,
        root=SITE_PATH,
        title=f"Page not found · {SITE_NAME}",
        noindex=True,
        latest=latest,
    )


def write_sitemap():
    """Write sitemap.xml from the pages built in this run."""
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for url, lastmod in sitemap_entries:
        lines.append("  <url>")
        lines.append(f"    <loc>{escape(url)}</loc>")
        if lastmod:
            lines.append(f"    <lastmod>{escape(lastmod)}</lastmod>")
        lines.append("  </url>")
    lines.append("</urlset>")
    (OUTPUT_DIR / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"built docs/sitemap.xml ({len(sitemap_entries)} pages)")


def main():
    env = create_environment()
    # A photo in static/avatar.jpg replaces the "HD" initials.
    env.globals["avatar_photo"] = (STATIC_DIR / "avatar.jpg").exists()
    clean_output()
    copy_static()
    (OUTPUT_DIR / ".nojekyll").write_text("", encoding="utf-8")
    sitemap_entries.clear()
    updates = load_updates()
    write_page(
        env,
        "home.html",
        OUTPUT_DIR / "index.html",
        section="home",
        title=HOME_TITLE,
        description=HOME_DESCRIPTION,
        **home_context(updates),
        json_ld={
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": SITE_NAME,
            "url": SITE_URL,
            "inLanguage": "en",
            "author": author(),
        },
    )
    build_pages(env)
    build_updates(env, updates)
    build_not_found(env, updates[:NOT_FOUND_LATEST])
    write_sitemap()
    print("done")


if __name__ == "__main__":
    main()
