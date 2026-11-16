"""Build the static site into the docs/ folder."""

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
            raise SystemExit(f"error: {path.relative_to(PROJECT_ROOT)} has no Title line")
        write_page(
            env,
            "page.html",
            OUTPUT_DIR / path.stem / "index.html",
            title=f"{meta['title']} · {SITE_NAME}",
            heading=meta["title"],
            description=meta.get("description", ""),
            body=body,
        )


def main():
    env = create_environment()
    clean_output()
    copy_static()
    (OUTPUT_DIR / ".nojekyll").write_text("", encoding="utf-8")
    write_page(env, "home.html", OUTPUT_DIR / "index.html", title=SITE_NAME)
    build_pages(env)
    print("done")


if __name__ == "__main__":
    main()
