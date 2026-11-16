Title: Automation Lab
Description: How the Python workflow behind SEO Knowledge Hub works, what it automates, and what is still done by hand.

This page documents the Python tooling behind this site. I update it as the work progresses, and I only describe things that actually exist.

## What works today

- **Site build.** A Python script turns Markdown files and Jinja2 templates into the finished HTML pages. One command rebuilds the whole site.

## What I'm building next

- **Source discovery.** Reading the RSS feeds of official blogs and established SEO publications to find new articles.
- **Duplicate and relevance checks.** Skipping items that were already seen, are out of date, or are off-topic.
- **Draft preparation.** Creating a draft for each item with its source, original publication date, and type.
- **Validation.** Checking every draft for required fields and working links before it can be published.

## What stays manual

I read the original article and write the summary myself. Nothing is published until I have reviewed it.

## Known limits

- Feeds usually carry only a short excerpt, so the workflow can find an article but cannot judge its quality.
- The workflow runs on my own computer, so it only runs when that computer is on.
