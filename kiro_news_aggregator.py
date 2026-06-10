"""
Kiro IDE News Aggregator
========================
Script Python che scarica feed RSS, scrapa titoli da Reddit/HN,
e genera una pagina HTML locale stile social feed.

Uso:
    python kiro_news_aggregator.py

Output:
    kiro_news_dashboard.html (nella stessa cartella)

Dipendenze:
    pip install feedparser requests beautifulsoup4
"""

import feedparser
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timezone
from dataclasses import dataclass, field
from typing import Optional
import json
import html
import re
import os
import time

# ============================================================
# CONFIGURAZIONE
# ============================================================

SOURCES = {
    "kiro_changelog": {
        "name": "Kiro Changelog",
        "type": "rss",
        "url": "https://kiro.dev/changelog/feed.rss",
        "icon": "📋",
        "category": "official",
        "color": "#FF9900",
    },
    "kiro_blog": {
        "name": "Kiro Blog",
        "type": "rss",
        "url": "https://kiro.dev/blog/feed.rss",
        "icon": "📝",
        "category": "official",
        "color": "#232F3E",
    },
    "reddit_cursor": {
        "name": "r/cursor",
        "type": "reddit_rss",
        "url": "https://www.reddit.com/r/cursor/search.rss?q=kiro&sort=new&limit=10&restrict_sr=on",
        "icon": "🔴",
        "category": "community",
        "color": "#FF4500",
    },
    "reddit_vibecoding": {
        "name": "r/vibecoding",
        "type": "reddit_rss",
        "url": "https://www.reddit.com/r/vibecoding/search.rss?q=kiro&sort=new&limit=10&restrict_sr=on",
        "icon": "🎵",
        "category": "community",
        "color": "#FF4500",
    },
    "reddit_aiprogramming": {
        "name": "r/aiprogramming",
        "type": "reddit_rss",
        "url": "https://www.reddit.com/r/aiprogramming/search.rss?q=kiro&sort=new&limit=10&restrict_sr=on",
        "icon": "🤖",
        "category": "community",
        "color": "#FF4500",
    },
    "reddit_aws": {
        "name": "r/aws",
        "type": "reddit_rss",
        "url": "https://www.reddit.com/r/aws/search.rss?q=kiro&sort=new&limit=10&restrict_sr=on",
        "icon": "☁️",
        "category": "community",
        "color": "#FF9900",
    },
    "hackernews": {
        "name": "Hacker News",
        "type": "hackernews",
        "url": "https://hn.algolia.com/api/v1/search_by_date?query=kiro+IDE&tags=story&hitsPerPage=15",
        "icon": "🟠",
        "category": "community",
        "color": "#F06000",
    },
    "devto": {
        "name": "DEV.to",
        "type": "devto",
        "url": "https://dev.to/search/feed_content?per_page=10&page=0&search_fields=kiro+IDE&sort_by=published_at&sort_direction=desc&class_name=Article",
        "icon": "👩‍💻",
        "category": "editorial",
        "color": "#0A0A0A",
    },
}

USER_AGENT = "KiroNewsAggregator/1.0 (personal dashboard)"
REQUEST_TIMEOUT = 15
DELAY_BETWEEN_REQUESTS = 1.5  # seconds, be polite


# ============================================================
# DATA MODEL
# ============================================================

@dataclass
class NewsItem:
    title: str
    url: str
    source: str
    source_icon: str
    category: str
    color: str
    published: Optional[datetime] = None
    snippet: str = ""
    score: Optional[int] = None
    comments: Optional[int] = None

    @property
    def published_str(self) -> str:
        if self.published:
            return self.published.strftime("%d %b %Y %H:%M")
        return "Data non disponibile"

    @property
    def age_str(self) -> str:
        if not self.published:
            return ""
        now = datetime.now(timezone.utc)
        pub = self.published if self.published.tzinfo else self.published.replace(tzinfo=timezone.utc)
        delta = now - pub
        if delta.days > 30:
            return f"{delta.days // 30}m fa"
        elif delta.days > 0:
            return f"{delta.days}g fa"
        elif delta.seconds > 3600:
            return f"{delta.seconds // 3600}h fa"
        else:
            return "adesso"


# ============================================================
# FETCHERS
# ============================================================

def fetch_rss(source_config: dict) -> list[NewsItem]:
    """Fetch from RSS/Atom feed."""
    items = []
    try:
        feed = feedparser.parse(source_config["url"])
        for entry in feed.entries[:15]:
            published = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
            elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
                published = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)

            snippet = ""
            if hasattr(entry, "summary"):
                snippet = BeautifulSoup(entry.summary, "html.parser").get_text()[:200]

            items.append(NewsItem(
                title=entry.title,
                url=entry.link,
                source=source_config["name"],
                source_icon=source_config["icon"],
                category=source_config["category"],
                color=source_config["color"],
                published=published,
                snippet=snippet,
            ))
    except Exception as e:
        print(f"  ⚠️  Errore fetch RSS {source_config['name']}: {e}")
    return items


def fetch_reddit(source_config: dict) -> list[NewsItem]:
    """Fetch from Reddit JSON API."""
    items = []
    try:
        headers = {"User-Agent": USER_AGENT}
        resp = requests.get(source_config["url"], headers=headers, timeout=REQUEST_TIMEOUT)
        if resp.status_code == 200:
            data = resp.json()
            for post in data.get("data", {}).get("children", []):
                p = post["data"]
                published = datetime.fromtimestamp(p["created_utc"], tz=timezone.utc)
                items.append(NewsItem(
                    title=p["title"],
                    url=f"https://reddit.com{p['permalink']}",
                    source=source_config["name"],
                    source_icon=source_config["icon"],
                    category=source_config["category"],
                    color=source_config["color"],
                    published=published,
                    snippet=p.get("selftext", "")[:200],
                    score=p.get("score"),
                    comments=p.get("num_comments"),
                ))
        elif resp.status_code == 429:
            print(f"  ⚠️  Reddit rate limit per {source_config['name']}, skip")
        else:
            print(f"  ⚠️  Reddit status {resp.status_code} per {source_config['name']}")
    except Exception as e:
        print(f"  ⚠️  Errore fetch Reddit {source_config['name']}: {e}")
    return items


def fetch_hackernews(source_config: dict) -> list[NewsItem]:
    """Fetch from HN Algolia API."""
    items = []
    try:
        resp = requests.get(source_config["url"], timeout=REQUEST_TIMEOUT)
        if resp.status_code == 200:
            data = resp.json()
            for hit in data.get("hits", []):
                published = None
                if hit.get("created_at"):
                    try:
                        published = datetime.fromisoformat(hit["created_at"].replace("Z", "+00:00"))
                    except:
                        pass
                items.append(NewsItem(
                    title=hit.get("title", "Untitled"),
                    url=f"https://news.ycombinator.com/item?id={hit['objectID']}",
                    source=source_config["name"],
                    source_icon=source_config["icon"],
                    category=source_config["category"],
                    color=source_config["color"],
                    published=published,
                    score=hit.get("points"),
                    comments=hit.get("num_comments"),
                ))
    except Exception as e:
        print(f"  ⚠️  Errore fetch HN: {e}")
    return items


def fetch_devto(source_config: dict) -> list[NewsItem]:
    """Fetch from DEV.to API."""
    items = []
    try:
        # Use the articles API with tag search
        url = "https://dev.to/api/articles?tag=kiro&per_page=10&state=rising"
        headers = {"User-Agent": USER_AGENT}
        resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        if resp.status_code == 200:
            articles = resp.json()
            for article in articles:
                published = None
                if article.get("published_at"):
                    try:
                        published = datetime.fromisoformat(article["published_at"].replace("Z", "+00:00"))
                    except:
                        pass
                items.append(NewsItem(
                    title=article.get("title", ""),
                    url=article.get("url", ""),
                    source=source_config["name"],
                    source_icon=source_config["icon"],
                    category=source_config["category"],
                    color=source_config["color"],
                    published=published,
                    snippet=article.get("description", "")[:200],
                    score=article.get("positive_reactions_count"),
                    comments=article.get("comments_count"),
                ))
        # Also try search
        url2 = "https://dev.to/api/articles?per_page=10&state=rising&tag=ai"
        resp2 = requests.get(url2, headers=headers, timeout=REQUEST_TIMEOUT)
        if resp2.status_code == 200:
            for article in resp2.json():
                if "kiro" in article.get("title", "").lower() or "kiro" in article.get("description", "").lower():
                    published = None
                    if article.get("published_at"):
                        try:
                            published = datetime.fromisoformat(article["published_at"].replace("Z", "+00:00"))
                        except:
                            pass
                    items.append(NewsItem(
                        title=article.get("title", ""),
                        url=article.get("url", ""),
                        source=source_config["name"],
                        source_icon=source_config["icon"],
                        category=source_config["category"],
                        color=source_config["color"],
                        published=published,
                        snippet=article.get("description", "")[:200],
                        score=article.get("positive_reactions_count"),
                        comments=article.get("comments_count"),
                    ))
    except Exception as e:
        print(f"  ⚠️  Errore fetch DEV.to: {e}")
    return items


def fetch_reddit_rss(source_config: dict) -> list[NewsItem]:
    """Fetch from Reddit RSS feed (no auth required)."""
    items = []
    try:
        # feedparser can handle RSS from Reddit search
        feed = feedparser.parse(
            source_config["url"],
            request_headers={"User-Agent": USER_AGENT},
        )
        for entry in feed.entries[:10]:
            published = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
            elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
                published = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)

            title = entry.get("title", "Untitled")
            link = entry.get("link", "")

            snippet = ""
            if hasattr(entry, "summary"):
                snippet = BeautifulSoup(entry.summary, "html.parser").get_text()[:200]

            items.append(NewsItem(
                title=title,
                url=link,
                source=source_config["name"],
                source_icon=source_config["icon"],
                category=source_config["category"],
                color=source_config["color"],
                published=published,
                snippet=snippet,
            ))
    except Exception as e:
        print(f"  ⚠️  Errore fetch Reddit RSS {source_config['name']}: {e}")
    return items


FETCHERS = {
    "rss": fetch_rss,
    "reddit": fetch_reddit,
    "reddit_rss": fetch_reddit_rss,
    "hackernews": fetch_hackernews,
    "devto": fetch_devto,
}


# ============================================================
# HTML GENERATOR
# ============================================================

def generate_html(all_items: list[NewsItem], generation_time: str) -> str:
    """Generate the full HTML dashboard."""

    # Sort by date (newest first), items without date go last
    dated_items = sorted(
        [i for i in all_items if i.published],
        key=lambda x: x.published,
        reverse=True,
    )
    undated_items = [i for i in all_items if not i.published]
    sorted_items = dated_items + undated_items

    # Build cards HTML
    cards_html = ""
    for item in sorted_items:
        score_badge = ""
        if item.score is not None:
            score_badge = f'<span class="badge score">⬆️ {item.score}</span>'
        comments_badge = ""
        if item.comments is not None:
            comments_badge = f'<span class="badge comments">💬 {item.comments}</span>'

        snippet_html = ""
        if item.snippet:
            snippet_html = f'<p class="card-snippet">{html.escape(item.snippet[:180])}</p>'

        cards_html += f"""
        <article class="card" data-category="{item.category}">
            <div class="card-header">
                <span class="source-badge" style="background-color: {item.color}20; color: {item.color}; border: 1px solid {item.color}40;">
                    {item.source_icon} {html.escape(item.source)}
                </span>
                <span class="card-date" title="{item.published_str}">{item.age_str}</span>
            </div>
            <h3 class="card-title">
                <a href="{html.escape(item.url)}" target="_blank" rel="noopener">{html.escape(item.title)}</a>
            </h3>
            {snippet_html}
            <div class="card-footer">
                {score_badge}
                {comments_badge}
                <span class="category-tag {item.category}">{item.category}</span>
            </div>
        </article>
"""

    # Stats
    total = len(sorted_items)
    official_count = sum(1 for i in sorted_items if i.category == "official")
    community_count = sum(1 for i in sorted_items if i.category == "community")
    editorial_count = sum(1 for i in sorted_items if i.category == "editorial")

    return f"""<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Kiro IDE News Dashboard</title>
    <style>
        :root {{
            --bg-primary: #0f0f0f;
            --bg-secondary: #1a1a2e;
            --bg-card: #16213e;
            --text-primary: #e0e0e0;
            --text-secondary: #a0a0a0;
            --text-muted: #6c6c6c;
            --accent: #FF9900;
            --accent-light: #FFB84D;
            --border: #2a2a4a;
            --official-bg: #FF990015;
            --community-bg: #FF450015;
            --editorial-bg: #6C63FF15;
            --shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.3);
            --radius: 12px;
        }}

        .light-mode {{
            --bg-primary: #f5f5f7;
            --bg-secondary: #ffffff;
            --bg-card: #ffffff;
            --text-primary: #1d1d1f;
            --text-secondary: #6e6e73;
            --text-muted: #aeaeb2;
            --border: #e5e5ea;
            --shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.07);
        }}

        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Segoe UI', Roboto, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            min-height: 100vh;
            line-height: 1.6;
        }}

        /* Header */
        .header {{
            background: var(--bg-secondary);
            border-bottom: 1px solid var(--border);
            padding: 1.5rem 2rem;
            position: sticky;
            top: 0;
            z-index: 100;
            backdrop-filter: blur(20px);
        }}

        .header-content {{
            max-width: 1400px;
            margin: 0 auto;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 1rem;
        }}

        .header-left {{
            display: flex;
            align-items: center;
            gap: 1rem;
        }}

        .logo {{
            font-size: 1.8rem;
            font-weight: 700;
            background: linear-gradient(135deg, var(--accent), var(--accent-light));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }}

        .header-meta {{
            font-size: 0.85rem;
            color: var(--text-muted);
        }}

        .header-actions {{
            display: flex;
            gap: 0.5rem;
            align-items: center;
        }}

        /* Filters */
        .filter-bar {{
            display: flex;
            gap: 0.5rem;
            flex-wrap: wrap;
        }}

        .filter-btn {{
            padding: 0.4rem 1rem;
            border: 1px solid var(--border);
            border-radius: 20px;
            background: transparent;
            color: var(--text-secondary);
            cursor: pointer;
            font-size: 0.85rem;
            transition: all 0.2s;
        }}

        .filter-btn:hover, .filter-btn.active {{
            background: var(--accent);
            color: #fff;
            border-color: var(--accent);
        }}

        .theme-toggle {{
            padding: 0.4rem 0.8rem;
            border: 1px solid var(--border);
            border-radius: 20px;
            background: transparent;
            color: var(--text-secondary);
            cursor: pointer;
            font-size: 1rem;
            transition: all 0.2s;
        }}

        .theme-toggle:hover {{
            border-color: var(--accent);
        }}

        /* Stats Bar */
        .stats-bar {{
            max-width: 1400px;
            margin: 1.5rem auto 0;
            padding: 0 2rem;
            display: flex;
            gap: 1.5rem;
            flex-wrap: wrap;
        }}

        .stat-item {{
            display: flex;
            align-items: center;
            gap: 0.5rem;
            font-size: 0.9rem;
            color: var(--text-secondary);
        }}

        .stat-number {{
            font-weight: 700;
            color: var(--accent);
        }}

        /* Main Content */
        .main {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 1.5rem 2rem 3rem;
        }}

        /* Quick Links Section */
        .quick-links {{
            margin-bottom: 2rem;
            padding: 1.5rem;
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: var(--radius);
        }}

        .quick-links h2 {{
            font-size: 1.1rem;
            margin-bottom: 1rem;
            color: var(--accent);
        }}

        .quick-links-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
            gap: 0.75rem;
        }}

        .quick-link {{
            display: flex;
            align-items: center;
            gap: 0.5rem;
            padding: 0.6rem 1rem;
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 8px;
            text-decoration: none;
            color: var(--text-primary);
            font-size: 0.85rem;
            transition: all 0.2s;
        }}

        .quick-link:hover {{
            border-color: var(--accent);
            transform: translateY(-1px);
            box-shadow: var(--shadow);
        }}

        /* Cards Grid */
        .cards-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
            gap: 1.25rem;
        }}

        .card {{
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: var(--radius);
            padding: 1.25rem;
            transition: all 0.2s;
            display: flex;
            flex-direction: column;
        }}

        .card:hover {{
            border-color: var(--accent);
            transform: translateY(-2px);
            box-shadow: var(--shadow);
        }}

        .card.hidden {{
            display: none;
        }}

        .card-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.75rem;
        }}

        .source-badge {{
            padding: 0.2rem 0.6rem;
            border-radius: 12px;
            font-size: 0.75rem;
            font-weight: 600;
        }}

        .card-date {{
            font-size: 0.8rem;
            color: var(--text-muted);
        }}

        .card-title {{
            font-size: 1rem;
            font-weight: 600;
            margin-bottom: 0.5rem;
            line-height: 1.4;
        }}

        .card-title a {{
            color: var(--text-primary);
            text-decoration: none;
            transition: color 0.2s;
        }}

        .card-title a:hover {{
            color: var(--accent);
        }}

        .card-snippet {{
            font-size: 0.85rem;
            color: var(--text-secondary);
            margin-bottom: 0.75rem;
            flex-grow: 1;
        }}

        .card-footer {{
            display: flex;
            align-items: center;
            gap: 0.5rem;
            margin-top: auto;
        }}

        .badge {{
            padding: 0.15rem 0.5rem;
            border-radius: 8px;
            font-size: 0.75rem;
            background: var(--bg-primary);
            color: var(--text-secondary);
        }}

        .category-tag {{
            margin-left: auto;
            padding: 0.15rem 0.5rem;
            border-radius: 8px;
            font-size: 0.7rem;
            text-transform: uppercase;
            font-weight: 600;
        }}

        .category-tag.official {{
            background: var(--official-bg);
            color: #FF9900;
        }}

        .category-tag.community {{
            background: var(--community-bg);
            color: #FF6B6B;
        }}

        .category-tag.editorial {{
            background: var(--editorial-bg);
            color: #6C63FF;
        }}

        /* Empty State */
        .empty-state {{
            text-align: center;
            padding: 3rem;
            color: var(--text-muted);
        }}

        /* Footer */
        .footer {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 2rem;
            text-align: center;
            color: var(--text-muted);
            font-size: 0.85rem;
            border-top: 1px solid var(--border);
        }}

        /* Responsive */
        @media (max-width: 768px) {{
            .header-content {{
                flex-direction: column;
                align-items: flex-start;
            }}
            .cards-grid {{
                grid-template-columns: 1fr;
            }}
            .quick-links-grid {{
                grid-template-columns: 1fr 1fr;
            }}
        }}

        /* Search */
        .search-input {{
            padding: 0.4rem 1rem;
            border: 1px solid var(--border);
            border-radius: 20px;
            background: var(--bg-primary);
            color: var(--text-primary);
            font-size: 0.85rem;
            width: 200px;
            outline: none;
            transition: border-color 0.2s;
        }}

        .search-input:focus {{
            border-color: var(--accent);
        }}

        .search-input::placeholder {{
            color: var(--text-muted);
        }}
    </style>
</head>
<body>
    <header class="header">
        <div class="header-content">
            <div class="header-left">
                <div class="logo">⚡ Kiro News</div>
                <span class="header-meta">Aggiornato: {generation_time}</span>
            </div>
            <div class="header-actions">
                <input type="text" class="search-input" placeholder="🔍 Cerca..." id="searchInput">
                <div class="filter-bar">
                    <button class="filter-btn active" data-filter="all">Tutti ({total})</button>
                    <button class="filter-btn" data-filter="official">📋 Ufficiali ({official_count})</button>
                    <button class="filter-btn" data-filter="community">💬 Community ({community_count})</button>
                    <button class="filter-btn" data-filter="editorial">📰 Editoriali ({editorial_count})</button>
                </div>
                <button class="theme-toggle" id="themeToggle" title="Toggle tema">🌙</button>
            </div>
        </div>
    </header>

    <div class="stats-bar">
        <div class="stat-item"><span class="stat-number">{total}</span> notizie raccolte</div>
        <div class="stat-item"><span class="stat-number">{len(SOURCES)}</span> fonti monitorate</div>
        <div class="stat-item">⏱️ Ultimo aggiornamento: {generation_time}</div>
    </div>

    <main class="main">
        <section class="quick-links">
            <h2>🔗 Quick Links — Esplora le Fonti</h2>
            <div class="quick-links-grid">
                <a class="quick-link" href="https://kiro.dev/changelog/" target="_blank">📋 Kiro Changelog</a>
                <a class="quick-link" href="https://kiro.dev/blog/" target="_blank">📝 Kiro Blog</a>
                <a class="quick-link" href="https://kiro.dev/community/" target="_blank">🏠 Kiro Community</a>
                <a class="quick-link" href="https://discord.gg/kirodotdev" target="_blank">💬 Discord Ufficiale</a>
                <a class="quick-link" href="https://github.com/kirodotdev/Kiro" target="_blank">🐙 GitHub Issues</a>
                <a class="quick-link" href="https://www.reddit.com/r/cursor/search/?q=kiro&sort=new" target="_blank">🔴 r/cursor — Kiro</a>
                <a class="quick-link" href="https://www.reddit.com/r/vibecoding/search/?q=kiro&sort=new" target="_blank">🎵 r/vibecoding — Kiro</a>
                <a class="quick-link" href="https://www.reddit.com/r/aiprogramming/search/?q=kiro&sort=new" target="_blank">🤖 r/aiprogramming</a>
                <a class="quick-link" href="https://www.reddit.com/r/aws/search/?q=kiro&sort=new" target="_blank">☁️ r/aws — Kiro</a>
                <a class="quick-link" href="https://hn.algolia.com/?q=kiro+IDE&type=story&dateRange=pastMonth&sort=byDate" target="_blank">🟠 Hacker News</a>
                <a class="quick-link" href="https://dev.to/search?q=kiro%20IDE" target="_blank">👩‍💻 DEV.to</a>
                <a class="quick-link" href="https://x.com/kirodotdev" target="_blank">🐦 X / Twitter</a>
                <a class="quick-link" href="https://bsky.app/profile/kiro.dev" target="_blank">🦋 Bluesky</a>
                <a class="quick-link" href="https://www.youtube.com/@kirodotdev" target="_blank">▶️ YouTube</a>
                <a class="quick-link" href="https://kiro.dev/changelog/feed.rss" target="_blank">📡 RSS Feed</a>
            </div>
        </section>

        <div class="cards-grid" id="cardsGrid">
{cards_html}
        </div>

        <div class="empty-state" id="emptyState" style="display:none;">
            <p>🔍 Nessun risultato trovato per il filtro selezionato</p>
        </div>
    </main>

    <footer class="footer">
        <p>Kiro IDE News Aggregator — Dashboard personale per restare aggiornati</p>
        <p>Genera con: <code>python kiro_news_aggregator.py</code> | Fonti: Kiro.dev, Reddit, HN, DEV.to</p>
    </footer>

    <script>
        // Theme Toggle
        const themeToggle = document.getElementById('themeToggle');
        const body = document.body;
        let isDark = true;

        themeToggle.addEventListener('click', () => {{
            isDark = !isDark;
            body.classList.toggle('light-mode');
            themeToggle.textContent = isDark ? '🌙' : '☀️';
        }});

        // Filters
        const filterBtns = document.querySelectorAll('.filter-btn');
        const cards = document.querySelectorAll('.card');
        const emptyState = document.getElementById('emptyState');

        function applyFilters() {{
            const activeFilter = document.querySelector('.filter-btn.active').dataset.filter;
            const searchText = document.getElementById('searchInput').value.toLowerCase();
            let visibleCount = 0;

            cards.forEach(card => {{
                const matchesFilter = activeFilter === 'all' || card.dataset.category === activeFilter;
                const matchesSearch = !searchText || card.textContent.toLowerCase().includes(searchText);
                const visible = matchesFilter && matchesSearch;
                card.classList.toggle('hidden', !visible);
                if (visible) visibleCount++;
            }});

            emptyState.style.display = visibleCount === 0 ? 'block' : 'none';
        }}

        filterBtns.forEach(btn => {{
            btn.addEventListener('click', () => {{
                filterBtns.forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                applyFilters();
            }});
        }});

        // Search
        document.getElementById('searchInput').addEventListener('input', applyFilters);
    </script>
</body>
</html>"""


# ============================================================
# MAIN
# ============================================================

def main():
    print("⚡ Kiro IDE News Aggregator")
    print("=" * 50)
    print()

    all_items: list[NewsItem] = []

    for source_id, config in SOURCES.items():
        fetcher = FETCHERS.get(config["type"])
        if fetcher:
            print(f"  📡 Scaricando da {config['name']}...")
            items = fetcher(config)
            print(f"      → {len(items)} elementi trovati")
            all_items.extend(items)
            time.sleep(DELAY_BETWEEN_REQUESTS)

    # Deduplicate by URL
    seen_urls = set()
    unique_items = []
    for item in all_items:
        if item.url not in seen_urls:
            seen_urls.add(item.url)
            unique_items.append(item)

    print()
    print(f"  ✅ Totale: {len(unique_items)} notizie uniche raccolte")

    generation_time = datetime.now().strftime("%d/%m/%Y alle %H:%M")
    html_content = generate_html(unique_items, generation_time)

    output_dir = os.path.dirname(os.path.abspath(__file__))
    output_path = os.path.join(output_dir, "kiro_news_dashboard.html")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"  📄 Dashboard generata: {output_path}")
    print()
    print("  💡 Apri il file HTML nel browser per consultare le news.")
    print("     Rilancia lo script quando vuoi aggiornare.")


if __name__ == "__main__":
    main()
