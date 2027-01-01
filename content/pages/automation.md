Title: Automation Lab
SEO_Title: Automation Lab: How the News Workflow Works
Description: A daily Python script checks 23 sources and saves empty drafts. See what is automated, what needs a person, and where the limits are.

This page documents the Python tooling behind this site. I update it as the work progresses, and I only describe things that actually exist.

## What works today

- A daily timer runs a Python script that checks 23 sources (RSS feeds and one sitemap).
- It skips links already seen, keeps items from the last 30 days, filters broad feeds by keyword and takes up to 5 per source each run.
- It saves empty drafts with the source link and date. It does not write summaries.
- Publishing checks required fields, asks me to confirm, builds the site, runs tests, then commits and pushes.

## What needs a person

Reading the source, writing the summary and the Why it matters note, and approving publication. Summaries are drafted with AI help, and I check and approve each one before it goes live. Some updates are added by hand from pages outside the 23 sources.

## Known limits

- Feeds usually carry only a short excerpt, so the workflow can find an article but cannot judge its quality.
- The workflow runs on my own computer, so it only runs when that computer is on.
- It does not check that every link still works.
