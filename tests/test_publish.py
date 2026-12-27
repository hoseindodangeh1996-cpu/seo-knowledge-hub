import publish

FINISHED = """Title: Search Console now shows AI clicks
Published: 2026-12-01
Type: Official
Source: Google Search Central Blog
Source_Title: Deeper insights
Source_URL: https://developers.google.com/search/blog/2026/12/x
Tags: search-console
Description: Search Console now shows clicks from AI features.

Our own summary.

## Why it matters

Our own note.
"""


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_finished_draft_is_ready(tmp_path):
    draft = write(tmp_path, "d.md", FINISHED)
    assert publish.check_draft(draft, tmp_path / "updates") == []


def test_draft_with_todo_waits(tmp_path):
    draft = write(tmp_path, "d.md", FINISHED.replace("Our own note.", "TODO"))
    assert "still has TODO" in publish.check_draft(draft, tmp_path)


def test_sitemap_date_must_be_checked_first(tmp_path):
    draft = write(tmp_path, "d.md", FINISHED.replace("Published: 2026-12-01", "Published: CHECK (sitemap last modified 2026-12-21)"))
    problems = publish.check_draft(draft, tmp_path)
    assert any("Published is not a date" in problem for problem in problems)


def test_missing_field_and_bad_values_are_reported(tmp_path):
    text = FINISHED.replace("Type: Official", "Type: News").replace("https://developers", "http://developers")
    text = text.replace("Description: Search Console now shows clicks from AI features.\n", "")
    problems = publish.check_draft(write(tmp_path, "d.md", text), tmp_path)
    assert "missing Description" in problems
    assert any("Type must be one of" in problem for problem in problems)
    assert "Source_URL must start with https://" in problems


def test_target_name_uses_date_and_title(tmp_path):
    fields = publish.read_fields(FINISHED)
    assert publish.target_path(fields, tmp_path).name == "2026-12-01-search-console-now-shows-ai-clicks.md"


def test_existing_update_is_not_overwritten(tmp_path):
    updates = tmp_path / "updates"
    updates.mkdir()
    (updates / "2026-12-01-search-console-now-shows-ai-clicks.md").write_text("old", encoding="utf-8")
    problems = publish.check_draft(write(tmp_path, "d.md", FINISHED), updates)
    assert problems == ["an update with this date and title already exists"]
