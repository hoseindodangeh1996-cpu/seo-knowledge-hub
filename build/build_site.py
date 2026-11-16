"""Build the static site into the docs/ folder."""

from pathlib import Path
import shutil

from jinja2 import Environment, FileSystemLoader, select_autoescape

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = PROJECT_ROOT / "templates"
STATIC_DIR = PROJECT_ROOT / "static"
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


def write_page(env, template_name, output_path, **context):
    """Render one template to one HTML file."""
    depth = len(output_path.relative_to(OUTPUT_DIR).parts) - 1
    context["root"] = "../" * depth
    html = env.get_template(template_name).render(**context)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    print(f"built {output_path.relative_to(PROJECT_ROOT)}")


def main():
    env = create_environment()
    clean_output()
    copy_static()
    (OUTPUT_DIR / ".nojekyll").write_text("", encoding="utf-8")
    write_page(env, "home.html", OUTPUT_DIR / "index.html", title=SITE_NAME)
    print("done")


if __name__ == "__main__":
    main()
