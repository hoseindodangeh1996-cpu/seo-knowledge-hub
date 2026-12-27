"""Publish finished drafts with one command.

A draft is finished when it has no "TODO" left, every required field is
filled in, and Published is a real date. Finished drafts move to
content/updates/, the site is rebuilt and tested, and the result is
committed. If the repository has a GitHub remote, it is also pushed, so
GitHub Pages shows the new updates.

Unfinished drafts stay in drafts/ and are listed with the reason.
Before anything is published, the list of finished drafts is shown and
you must type "yes", so nothing goes live without your review.

Usage:
    python automation/publish.py             # ask, then publish, commit and push
    python automation/publish.py --dry-run   # only show what is ready
    python automation/publish.py --no-push   # publish and commit, no push
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DRAFTS_DIR = PROJECT_ROOT / "drafts"
UPDATES_DIR = PROJECT_ROOT / "content" / "updates"

REQUIRED_FIELDS = ["Title", "Published", "Type", "Source", "Source_Title", "Source_URL", "Description"]
ALLOWED_TYPES = {"Official", "Research", "Opinion", "Commentary"}


def read_fields(text: str) -> dict[str, str]:
    """Read the "Key: value" lines at the top of a draft."""
    fields = {}
    for line in text.splitlines():
        if not line.strip():
            break
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60].rstrip("-") or "untitled"


def target_path(fields: dict[str, str], updates_dir: Path = UPDATES_DIR) -> Path:
    return updates_dir / f"{fields['Published']}-{slugify(fields['Title'])}.md"


def check_draft(path: Path, updates_dir: Path = UPDATES_DIR) -> list[str]:
    """Return the reasons a draft is not ready. An empty list means ready."""
    text = path.read_text(encoding="utf-8")
    fields = read_fields(text)
    problems = []
    if "TODO" in text:
        problems.append("still has TODO")
    missing = [field for field in REQUIRED_FIELDS if not fields.get(field)]
    if missing:
        problems.append("missing " + ", ".join(missing))
    if fields.get("Type") and fields["Type"] not in ALLOWED_TYPES:
        problems.append(f"Type must be one of {sorted(ALLOWED_TYPES)}")
    if fields.get("Source_URL") and not fields["Source_URL"].startswith("https://"):
        problems.append("Source_URL must start with https://")
    try:
        date.fromisoformat(fields.get("Published", ""))
    except ValueError:
        problems.append("Published is not a date yet (check it on the article)")
    if not problems and target_path(fields, updates_dir).exists():
        problems.append("an update with this date and title already exists")
    return problems


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=PROJECT_ROOT, check=check, capture_output=True, text=True)


def run_step(name: str, command: list[str]) -> None:
    print(f"-> {name}")
    result = subprocess.run(command, cwd=PROJECT_ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout[-2000:], result.stderr[-2000:], sep="\n")
        raise RuntimeError(f"{name} failed")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Publish finished drafts.")
    parser.add_argument("--dry-run", action="store_true", help="only list what is ready")
    parser.add_argument("--no-push", action="store_true", help="commit but do not push")
    parser.add_argument("--yes", action="store_true", help="skip the confirmation question")
    args = parser.parse_args(argv)

    ready = []
    for path in sorted(DRAFTS_DIR.glob("*.md")):
        problems = check_draft(path)
        if problems:
            print(f"   waiting: {path.name} ({'; '.join(problems)})")
        else:
            ready.append(path)

    if not ready:
        print("Nothing is ready to publish.")
        return 0
    print(f"Ready to publish: {len(ready)}")
    for path in ready:
        print(f"   {path.name}")
    if args.dry_run:
        return 0
    if not args.yes:
        if not sys.stdin.isatty():
            print("Not published: run this in a terminal to confirm, or add --yes.")
            return 1
        answer = input("Publish these now? Type 'yes' to continue: ").strip().lower()
        if answer != "yes":
            print("Nothing was published.")
            return 0

    moved = []
    try:
        for path in ready:
            target = target_path(read_fields(path.read_text(encoding="utf-8")))
            path.rename(target)
            moved.append((path, target))
        run_step("build the site", [sys.executable, "build/build_site.py"])
        run_step("run the tests", [sys.executable, "-m", "pytest", "-q"])
    except (RuntimeError, OSError) as error:
        # Put the drafts back so nothing is half published.
        for original, target in moved:
            target.rename(original)
        subprocess.run([sys.executable, "build/build_site.py"], cwd=PROJECT_ROOT, capture_output=True)
        print(f"Stopped: {error}. The drafts are back in drafts/ and nothing was committed.")
        return 1

    git("add", "content/updates", "docs", "data/seen.json")
    count = len(moved)
    git("commit", "-m", f"Publish {count} update{'s' if count != 1 else ''}")
    print(f"-> committed {count} update(s)")

    has_remote = git("remote", "get-url", "origin", check=False).returncode == 0
    if args.no_push or not has_remote:
        reason = "--no-push was given" if args.no_push else "there is no GitHub remote yet"
        print(f"Not pushed: {reason}. The site is updated on this computer.")
        return 0
    push = git("push", "origin", "main", check=False)
    if push.returncode != 0:
        print(push.stderr.strip())
        print("Push failed. The commit is saved here; run 'git push' when the connection works.")
        return 1
    print("-> pushed: GitHub Pages will show the new updates in a minute or two.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
