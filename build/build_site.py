"""Build the static site into the docs/ folder."""

from datetime import date
from pathlib import Path
import shutil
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

SITE_NAME = "SEO Knowledge Hub"
# The public address on GitHub Pages. Change this one line if the address changes.
SITE_URL = "https://hoseindodangeh1996-cpu.github.io/seo-knowledge-hub/"
SITE_PATH = "/seo-knowledge-hub/"

HOME_DESCRIPTION = (
    "Short, sourced news about SEO and AI search, plus the Python automation "
    "behind it, by Hosein Dodangeh."
)
UPDATES_DESCRIPTION = (
    "Short, sourced summaries of SEO and AI search news, with a note on why each one matters."
)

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
ALLOWED_UPDATE_TYPES = {"Official", "Research", "Opinion", "Commentary"}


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
    context.setdefault("og_type", "website")
    if in_sitemap:
        context["canonical"] = page_url(output_path)
        sitemap_entries.append((context["canonical"], lastmod))
    html = env.get_template(template_name).render(**context)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    print(f"built {output_path.relative_to(PROJECT_ROOT)}")


def build_pages(env):
    """Build one page for every Markdown file in content/pages/."""
    for path in sorted((CONTENT_DIR / "pages").glob("*.md")):
        meta, body = load_markdown(path)
        if "title" not in meta:
            fail(path, "missing Title line")
        write_page(
            env,
            "page.html",
            OUTPUT_DIR / path.stem / "index.html",
            title=f"{meta['title']} · {SITE_NAME}",
            heading=meta["title"],
            description=meta.get("description", ""),
            body=body,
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
        updates.append(update)

    updates.sort(key=lambda item: item["published"], reverse=True)
    return updates


def build_updates(env):
    """Build the updates list page and one page per update."""
    updates = load_updates()
    write_page(
        env,
        "updates.html",
        OUTPUT_DIR / "updates" / "index.html",
        lastmod=updates[0]["published"] if updates else None,
        title=f"SEO Knowledge & Updates · {SITE_NAME}",
        description=UPDATES_DESCRIPTION,
        updates=updates,
    )
    for update in updates:
        write_page(
            env,
            "update.html",
            OUTPUT_DIR / "updates" / update["slug"] / "index.html",
            lastmod=update["published"],
            title=f"{update['title']} · {SITE_NAME}",
            description=update["description"],
            og_type="article",
            update=update,
        )


def build_not_found(env):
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
    clean_output()
    copy_static()
    (OUTPUT_DIR / ".nojekyll").write_text("", encoding="utf-8")
    sitemap_entries.clear()
    write_page(env, "home.html", OUTPUT_DIR / "index.html", title=SITE_NAME, description=HOME_DESCRIPTION)
    build_pages(env)
    build_updates(env)
    build_not_found(env)
    write_sitemap()
    print("done")


if __name__ == "__main__":
    main()
