"""GitHub Trending collector."""

import re
from collections.abc import AsyncGenerator
from datetime import datetime

import structlog
from bs4 import BeautifulSoup

from app.collectors.base import BaseCollector
from app.config import get_settings
from app.models.news import NewsItem, NewsSource

logger = structlog.get_logger(__name__)
settings = get_settings()


class GitHubTrendingCollector(BaseCollector):
    """Collector for GitHub trending repositories."""

    source = NewsSource.GITHUB
    poll_interval = settings.github_poll_interval

    TRENDING_URL = "https://github.com/trending"
    RSSHUB_URL = "https://rsshub.app/github/trending/daily"

    def __init__(self, languages: list[str] | None = None) -> None:
        """Initialize the GitHub trending collector."""
        super().__init__()
        self.languages = languages or ["", "python", "rust", "typescript", "go"]
        self._seen_ids: set[str] = set()

    async def fetch(self) -> AsyncGenerator[NewsItem, None]:
        """Fetch trending repositories from GitHub."""
        # Try RSSHub first
        async for item in self._fetch_from_rsshub():
            yield item

        # Then scrape directly for specific languages
        for language in self.languages[1:]:  # Skip empty (already covered by RSSHub)
            async for item in self._fetch_trending_page(language):
                yield item

    async def _fetch_from_rsshub(self) -> AsyncGenerator[NewsItem, None]:
        """Fetch from RSSHub GitHub trending feed."""
        try:
            response = await self.http_client.get(self.RSSHUB_URL)
            response.raise_for_status()

            import feedparser

            parsed = feedparser.parse(response.text)

            for entry in parsed.entries[:25]:
                entry_id = entry.get("link", "")
                if not entry_id or entry_id in self._seen_ids:
                    continue

                self._seen_ids.add(entry_id)

                title = entry.get("title", "").strip()
                if not title:
                    continue

                # Extract repo info from title (format: "owner/repo - description")
                repo_name = title.split(" - ")[0] if " - " in title else title
                description = (
                    title.split(" - ", 1)[1] if " - " in title else ""
                )

                # Parse summary for additional info
                summary = entry.get("summary", "")
                stars = self._extract_stars(summary)
                language = self._extract_language(summary)

                tags = ["github", "trending"]
                if language:
                    tags.append(language.lower())

                news_item = NewsItem(
                    id=self.make_id(repo_name.replace("/", "_")),
                    source=self.source,
                    title=f"🔥 {repo_name}",
                    summary=description[:200] if description else None,
                    url=entry.get("link"),
                    author=repo_name.split("/")[0] if "/" in repo_name else None,
                    published_at=datetime.utcnow(),
                    collected_at=datetime.utcnow(),
                    tags=tags,
                    language="en",
                    extra={
                        "repo_name": repo_name,
                        "stars": stars,
                        "language": language,
                    },
                )

                logger.debug(
                    "Fetched GitHub trending",
                    repo=repo_name,
                    stars=stars,
                )

                yield news_item

        except Exception as e:
            logger.error("GitHub RSSHub fetch error", error=str(e))

    async def _fetch_trending_page(
        self, language: str = ""
    ) -> AsyncGenerator[NewsItem, None]:
        """Scrape GitHub trending page directly."""
        try:
            url = f"{self.TRENDING_URL}/{language}" if language else self.TRENDING_URL

            response = await self.http_client.get(url)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")
            articles = soup.select("article.Box-row")

            for idx, article in enumerate(articles[:15]):
                try:
                    # Extract repo name
                    h2 = article.select_one("h2 a")
                    if not h2:
                        continue

                    repo_path = h2.get("href", "").strip("/")
                    if not repo_path or repo_path in self._seen_ids:
                        continue

                    self._seen_ids.add(repo_path)
                    repo_name = repo_path

                    # Extract description
                    desc_elem = article.select_one("p")
                    description = desc_elem.get_text().strip() if desc_elem else ""

                    # Extract stars
                    stars_elem = article.select_one("a[href$='/stargazers']")
                    stars = 0
                    if stars_elem:
                        stars_text = stars_elem.get_text().strip().replace(",", "")
                        try:
                            stars = int(stars_text)
                        except ValueError:
                            pass

                    # Extract today's stars
                    stars_today = 0
                    today_elem = article.select_one("span.d-inline-block.float-sm-right")
                    if today_elem:
                        match = re.search(r"([\d,]+)", today_elem.get_text())
                        if match:
                            stars_today = int(match.group(1).replace(",", ""))

                    # Extract language
                    lang_elem = article.select_one("[itemprop='programmingLanguage']")
                    repo_lang = lang_elem.get_text().strip() if lang_elem else language

                    tags = ["github", "trending"]
                    if repo_lang:
                        tags.append(repo_lang.lower())

                    news_item = NewsItem(
                        id=self.make_id(repo_name.replace("/", "_")),
                        source=self.source,
                        title=f"⭐ {repo_name}" + (f" (+{stars_today})" if stars_today else ""),
                        summary=description[:200] if description else None,
                        url=f"https://github.com/{repo_name}",
                        author=repo_name.split("/")[0],
                        published_at=datetime.utcnow(),
                        collected_at=datetime.utcnow(),
                        tags=tags,
                        language="en",
                        extra={
                            "repo_name": repo_name,
                            "stars": stars,
                            "stars_today": stars_today,
                            "language": repo_lang,
                            "rank": idx + 1,
                        },
                    )

                    yield news_item

                except Exception as e:
                    logger.warning("Failed to parse GitHub trending item", error=str(e))

        except Exception as e:
            logger.error(
                "GitHub trending page fetch error",
                language=language,
                error=str(e),
            )

    def _extract_stars(self, text: str) -> int:
        """Extract star count from text."""
        match = re.search(r"([\d,]+)\s*(?:stars?|⭐)", text, re.IGNORECASE)
        if match:
            return int(match.group(1).replace(",", ""))
        return 0

    def _extract_language(self, text: str) -> str:
        """Extract programming language from text."""
        languages = [
            "Python",
            "JavaScript",
            "TypeScript",
            "Rust",
            "Go",
            "Java",
            "C++",
            "C#",
            "Ruby",
            "Swift",
            "Kotlin",
            "PHP",
        ]
        for lang in languages:
            if lang.lower() in text.lower():
                return lang
        return ""
