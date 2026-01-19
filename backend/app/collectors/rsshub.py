"""RSS/RSSHub collector for Bloomberg, Reuters, and other feeds."""

from collections.abc import AsyncGenerator
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

import feedparser
import structlog

from app.collectors.base import BaseCollector
from app.config import get_settings
from app.models.news import NewsItem, NewsSource

logger = structlog.get_logger(__name__)
settings = get_settings()


class RSSFeed:
    """RSS feed configuration."""

    def __init__(self, url: str, name: str, language: str = "en") -> None:
        self.url = url
        self.name = name
        self.language = language


# Default RSS feeds - can be extended via config
DEFAULT_FEEDS = [
    RSSFeed("https://rsshub.app/bloomberg/markets", "Bloomberg Markets", "en"),
    RSSFeed("https://rsshub.app/reuters/world", "Reuters World", "en"),
    RSSFeed("https://rsshub.app/wsj/en-us/articles", "WSJ", "en"),
    RSSFeed("https://rsshub.app/ft/news", "Financial Times", "en"),
    RSSFeed("https://rsshub.app/36kr/newsflash", "36Kr", "zh"),
    RSSFeed("https://rsshub.app/cls/telegraph", "财联社快讯", "zh"),
]


class RSSHubCollector(BaseCollector):
    """Collector for RSS/RSSHub feeds."""

    source = NewsSource.RSS
    poll_interval = settings.rss_poll_interval

    def __init__(self, feeds: list[RSSFeed] | None = None) -> None:
        """Initialize the RSS collector."""
        super().__init__()
        self.feeds = feeds or DEFAULT_FEEDS
        self._seen_ids: set[str] = set()

    def _parse_entry(self, entry: Any, feed: RSSFeed) -> NewsItem | None:
        """Parse a single RSS entry into a NewsItem."""
        try:
            # Get unique ID
            entry_id = entry.get("id") or entry.get("link") or entry.get("title", "")
            if not entry_id or entry_id in self._seen_ids:
                return None

            self._seen_ids.add(entry_id)

            # Parse title
            title = entry.get("title", "").strip()
            if not title:
                return None

            # Parse summary/content
            summary = None
            if "summary" in entry:
                summary = entry.summary
            elif "content" in entry and entry.content:
                summary = entry.content[0].get("value", "")

            # Clean HTML from summary
            if summary:
                from bs4 import BeautifulSoup

                soup = BeautifulSoup(summary, "html.parser")
                summary = soup.get_text()[:500]  # Limit length

            # Parse URL
            url = entry.get("link", "")

            # Parse timestamp
            published_at = None
            if "published_parsed" in entry and entry.published_parsed:
                published_at = datetime(*entry.published_parsed[:6])
            elif "updated_parsed" in entry and entry.updated_parsed:
                published_at = datetime(*entry.updated_parsed[:6])
            else:
                published_at = datetime.utcnow()

            # Extract author
            author = entry.get("author")

            # Determine source name from feed
            source_name = feed.name

            return NewsItem(
                id=self.make_id(entry_id),
                source=self.source,
                title=title,
                summary=summary,
                url=url,
                author=author,
                published_at=published_at,
                collected_at=datetime.utcnow(),
                tags=self._extract_tags(title, summary or ""),
                language=feed.language,
                extra={
                    "feed_name": source_name,
                    "feed_url": feed.url,
                },
            )
        except Exception as e:
            logger.warning("Failed to parse RSS entry", error=str(e))
            return None

    async def fetch(self) -> AsyncGenerator[NewsItem, None]:
        """Fetch news from all configured RSS feeds."""
        for feed in self.feeds:
            try:
                # Fetch feed content
                response = await self.http_client.get(feed.url)
                response.raise_for_status()

                # Parse feed
                parsed = feedparser.parse(response.text)

                if parsed.bozo and not parsed.entries:
                    logger.warning("RSS parse error", feed=feed.name, error=str(parsed.bozo_exception))
                    continue

                # Process entries
                for entry in parsed.entries:
                    news_item = self._parse_entry(entry, feed)
                    if news_item:
                        logger.debug(
                            "Fetched RSS item",
                            feed=feed.name,
                            title=news_item.title[:50],
                        )
                        yield news_item

            except Exception as e:
                logger.error(
                    "RSS feed fetch error",
                    feed=feed.name,
                    url=feed.url,
                    error=str(e),
                )

    def _extract_tags(self, title: str, summary: str) -> list[str]:
        """Extract tags from title and summary."""
        tags = []
        text = f"{title} {summary}".lower()

        # Financial keywords
        financial_keywords = [
            "stock",
            "market",
            "fed",
            "rate",
            "inflation",
            "gdp",
            "earnings",
            "ipo",
            "merger",
            "acquisition",
            "股市",
            "A股",
            "港股",
            "美股",
            "央行",
            "利率",
        ]

        # Tech keywords
        tech_keywords = [
            "ai",
            "llm",
            "gpt",
            "openai",
            "anthropic",
            "startup",
            "funding",
            "tech",
            "software",
            "cloud",
            "人工智能",
            "融资",
            "科技",
        ]

        for keyword in financial_keywords:
            if keyword in text:
                tags.append("finance")
                break

        for keyword in tech_keywords:
            if keyword in text:
                tags.append("tech")
                break

        return list(set(tags))
