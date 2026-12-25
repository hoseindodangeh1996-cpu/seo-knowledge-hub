"""Build the static site into the docs/ folder."""

from datetime import date
from pathlib import Path
import shutil

import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = PROJECT_ROOT / "templates"
STATIC_DIR = PROJECT_ROOT / "static"
CONTENT_DIR = PROJECT_ROOT / "content"
OUTPUT_DIR = PROJECT_ROOT / "docs"

SITE_NAME = "SEO Knowledge Hub"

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


def load_markdown(path):
    """Read a Markdown file and return its metadata and HTML body."""
    converter = markdown.Markdown(extensions=["meta"])
    body = converter.convert(path.read_text(encoding="utf-8"))
    meta = {key: " ".join(values) for key, values in converter.Meta.items()}
    return meta, body


def write_page(env, template_name, output_path, **context):
    """Render one template to one HTML file."""
    depth = len(output_path.relative_to(OUTPUT_DIR).parts) - 1
    context["root"] = "../" * depth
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
        title=f"SEO Knowledge & Updates · {SITE_NAME}",
        updates=updates,
    )
    for update in updates:
        write_page(
            env,
            "update.html",
            OUTPUT_DIR / "updates" / update["slug"] / "index.html",
            title=f"{update['title']} · {SITE_NAME}",
            description=update["description"],
            update=update,
        )


def main():
    env = create_environment()
    clean_output()
    copy_static()
    (OUTPUT_DIR / ".nojekyll").write_text("", encoding="utf-8")
    write_page(env, "home.html", OUTPUT_DIR / "index.html", title=SITE_NAME)
    build_pages(env)
    build_updates(env)
    print("done")


if __name__ == "__main__":
    main()
