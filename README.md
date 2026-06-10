# ⚡ Kiro News Aggregator

A lightweight Python script that fetches news about [Kiro IDE](https://kiro.dev) from multiple sources and generates a beautiful local HTML dashboard — no server required.

![Dashboard Preview](https://img.shields.io/badge/status-working-brightgreen) ![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue) ![License MIT](https://img.shields.io/badge/license-MIT-green)

## What it does

Run the script, open the HTML file — done. You get a social-feed-style page with the latest Kiro IDE news aggregated from:

### Official Sources
- **Kiro Changelog** (RSS) — IDE, CLI, Web, Models releases
- **Kiro Blog** (RSS) — Deep dives, announcements, tutorials

### Community
- **r/cursor** — Cursor vs Kiro comparisons
- **r/vibecoding** — Vibe coding discussions mentioning Kiro
- **r/aws** — AWS ecosystem + Kiro
- **r/aiprogramming** — AI programming tools
- **Hacker News** — Technical discussions (via Algolia API)

### Editorial
- **DEV.to** — Articles and tutorials

## Features

- 🌙 Dark / Light mode toggle
- 🔍 Real-time text search
- 🏷️ Filter by category (Official / Community / Editorial)
- 🔗 Quick Links section with direct access to all sources
- 📊 Score and comment count for Reddit and HN posts
- 📱 Responsive design
- 🚀 Zero dependencies at runtime (single HTML file)

## Setup

```bash
pip install feedparser requests beautifulsoup4
```

## Usage

```bash
python kiro_news_aggregator.py
```

This generates `kiro_news_dashboard.html` in the same folder. Open it in your browser.

### Windows one-click

Double-click `aggiorna_news.bat` — it runs the script and opens the dashboard automatically.

## How it works

1. Fetches RSS feeds from Kiro's official changelog and blog
2. Queries Reddit RSS search endpoints for Kiro mentions
3. Hits the HN Algolia API for recent stories
4. Checks DEV.to for relevant articles
5. Deduplicates by URL
6. Generates a single self-contained HTML file with inline CSS/JS

No API keys required. Respects rate limits with delays between requests.

## Customization

Edit the `SOURCES` dict in `kiro_news_aggregator.py` to add/remove sources, change search queries, or adjust limits.

## License

MIT — do whatever you want with it.
