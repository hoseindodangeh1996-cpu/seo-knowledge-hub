Title: Google explains how to move to a CDN without a crawl spike
Published: 2026-11-11
Type: Official
Source: Google Search Central Blog
Source_Title: Moving to a CDN without overwhelming your origin (or blocking Googlebot)
Source_URL: https://developers.google.com/search/blog/2026/11/crawling-cdn
Tags: crawling, technical-seo
Description: Google warns that a new CDN can briefly increase crawl load on the origin server, and lists three precautions.

Google's Search team warns that putting a site behind a CDN can briefly increase the load on the origin server instead of reducing it. Fast responses from the CDN encourage Googlebot to crawl more, while the new cache is still empty, so many of those requests fall through to the origin.

The post suggests three precautions: let verified crawlers through any bot protection, warm the cache with your most important URLs before switching, and, if the origin still struggles, return a 429 or 503 status for a short period.

## Why it matters

A CDN migration is usually treated as a pure performance win. This is a reminder to check two things first: that bot protection does not challenge or block Googlebot, and that the origin can cope with a short burst of crawling. According to Google, blocking verified crawlers can cause pages to drop out of Search.
