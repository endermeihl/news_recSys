"""HackerNews collector using Firebase API."""

from collections.abc import AsyncGenerator
from datetime import datetime

import structlog

from app.collectors.base import BaseCollector
from app.config import get_settings
from app.models.news import NewsItem, NewsSource

logger = structlog.get_logger(__name__)
settings = get_settings()


class HackerNewsCollector(BaseCollector):
    """Collector for Hacker News using the official Firebase API."""

    source = NewsSource.HACKERNEWS
    poll_interval = settings.hackernews_poll_interval

    BASE_URL = "https://hacker-news.firebaseio.com/v0"
    MAX_ITEMS = 30  # Number of stories to fetch per poll

    def __init__(self) -> None:
        """Initialize the HackerNews collector."""
        super().__init__()
        self._seen_ids: set[int] = set()

    async def _fetch_item(self, item_id: int) -> dict | None:
        """Fetch a single item by ID."""
        try:
            response = await self.http_client.get(f"{self.BASE_URL}/item/{item_id}.json")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.warning("Failed to fetch HN item", item_id=item_id, error=str(e))
            return None

    async def fetch(self) -> AsyncGenerator[NewsItem, None]:
        """Fetch top stories from Hacker News."""
        try:
            # Get top story IDs
            response = await self.http_client.get(f"{self.BASE_URL}/topstories.json")
            response.raise_for_status()
            story_ids: list[int] = response.json()

            # Process only new stories
            new_ids = [sid for sid in story_ids[: self.MAX_ITEMS] if sid not in self._seen_ids]

            for story_id in new_ids:
                item_data = await self._fetch_item(story_id)
                if not item_data or item_data.get("type") != "story":
                    continue

                # Skip dead or deleted items
                if item_data.get("dead") or item_data.get("deleted"):
                    continue

                self._seen_ids.add(story_id)

                # Extract data
                title = item_data.get("title", "")
                if not title:
                    continue

                # Determine URL (HN posts without URL are "Ask HN" etc.)
                url = item_data.get("url")
                if not url:
                    url = f"https://news.ycombinator.com/item?id={story_id}"

                # Parse timestamp
                published_at = self.parse_datetime(item_data.get("time"))

                # Create news item
                news_item = NewsItem(
                    id=self.make_id(str(story_id)),
                    source=self.source,
                    title=title,
                    summary=item_data.get("text"),  # For "Ask HN" posts
                    url=url,
                    author=item_data.get("by"),
                    published_at=published_at,
                    collected_at=datetime.utcnow(),
                    tags=self._extract_tags(title),
                    language="en",
                    extra={
                        "score": item_data.get("score", 0),
                        "comments": item_data.get("descendants", 0),
                        "type": item_data.get("type"),
                    },
                )

                logger.debug(
                    "Fetched HN story",
                    id=story_id,
                    title=title[:50],
                    score=item_data.get("score"),
                )

                yield news_item

        except Exception as e:
            logger.error("HackerNews fetch error", error=str(e), exc_info=True)

    def _extract_tags(self, title: str) -> list[str]:
        """Extract potential tags from title."""
        tags = []
        title_lower = title.lower()

        # Common tech keywords
        keywords = [
            "ai",
            "llm",
            "gpt",
            "ml",
            "rust",
            "python",
            "go",
            "typescript",
            "react",
            "startup",
            "ipo",
            "funding",
            "open source",
            "linux",
            "database",
            "api",
            "cloud",
            "aws",
            "google",
            "microsoft",
            "apple",
            "meta",
            "openai",
            "anthropic",
        ]

        for keyword in keywords:
            if keyword in title_lower:
                tags.append(keyword)

        # Check for "Show HN", "Ask HN", etc.
        if title.startswith("Show HN"):
            tags.append("show-hn")
        elif title.startswith("Ask HN"):
            tags.append("ask-hn")
        elif title.startswith("Tell HN"):
            tags.append("tell-hn")

        return tags
