"""微博热搜 (Weibo Hot Search) collector."""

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


class WeiboCollector(BaseCollector):
    """Collector for Weibo trending topics."""

    source = NewsSource.WEIBO
    poll_interval = settings.weibo_poll_interval

    # Weibo hot search API/page
    HOT_SEARCH_URL = "https://weibo.com/ajax/side/hotSearch"
    RSSHUB_URL = "https://rsshub.app/weibo/search/hot"

    def __init__(self) -> None:
        """Initialize the Weibo collector."""
        super().__init__()
        self._seen_ids: set[str] = set()

    async def fetch(self) -> AsyncGenerator[NewsItem, None]:
        """Fetch Weibo hot search topics."""
        # Try RSSHub first (more reliable)
        async for item in self._fetch_from_rsshub():
            yield item

    async def _fetch_from_rsshub(self) -> AsyncGenerator[NewsItem, None]:
        """Fetch from RSSHub Weibo hot search feed."""
        try:
            response = await self.http_client.get(self.RSSHUB_URL)
            response.raise_for_status()

            import feedparser

            parsed = feedparser.parse(response.text)

            for idx, entry in enumerate(parsed.entries[:30]):  # Top 30
                entry_id = entry.get("id") or entry.get("link") or f"weibo_{idx}"
                if entry_id in self._seen_ids:
                    continue

                self._seen_ids.add(entry_id)

                title = entry.get("title", "").strip()
                if not title:
                    continue

                # Parse hot value from description if available
                hot_value = 0
                summary = entry.get("summary", "")
                if summary:
                    soup = BeautifulSoup(summary, "html.parser")
                    text = soup.get_text()
                    # Try to extract hot value
                    match = re.search(r"(\d+(?:\.\d+)?)[万亿]?", text)
                    if match:
                        hot_value = int(float(match.group(1)))

                # Parse timestamp
                published_at = datetime.utcnow()
                if "published_parsed" in entry and entry.published_parsed:
                    published_at = datetime(*entry.published_parsed[:6])

                # Determine topic type
                tags = self._classify_topic(title)

                news_item = NewsItem(
                    id=self.make_id(entry_id),
                    source=self.source,
                    title=title,
                    summary=None,
                    url=entry.get("link", f"https://s.weibo.com/weibo?q={title}"),
                    published_at=published_at,
                    collected_at=datetime.utcnow(),
                    tags=tags,
                    language="zh",
                    extra={
                        "rank": idx + 1,
                        "hot_value": hot_value,
                    },
                )

                logger.debug(
                    "Fetched Weibo topic",
                    rank=idx + 1,
                    title=title[:30],
                )

                yield news_item

        except Exception as e:
            logger.error("Weibo RSSHub fetch error", error=str(e))

    async def _fetch_from_api(self) -> AsyncGenerator[NewsItem, None]:
        """Fetch directly from Weibo API (backup method)."""
        try:
            headers = {
                "Referer": "https://weibo.com/",
                "X-Requested-With": "XMLHttpRequest",
            }
            response = await self.http_client.get(
                self.HOT_SEARCH_URL,
                headers=headers,
            )
            response.raise_for_status()

            data = response.json()
            realtime = data.get("data", {}).get("realtime", [])

            for idx, item in enumerate(realtime[:30]):
                word = item.get("word", "")
                if not word:
                    continue

                item_id = f"weibo_{item.get('mid', word)}"
                if item_id in self._seen_ids:
                    continue

                self._seen_ids.add(item_id)

                # Get additional info
                hot_value = item.get("num", 0)
                is_hot = item.get("is_hot", False)
                is_new = item.get("is_new", False)
                is_boom = item.get("is_boom", False)

                tags = self._classify_topic(word)
                if is_hot:
                    tags.append("hot")
                if is_new:
                    tags.append("new")
                if is_boom:
                    tags.append("boom")

                news_item = NewsItem(
                    id=self.make_id(item_id),
                    source=self.source,
                    title=word,
                    url=f"https://s.weibo.com/weibo?q=%23{word}%23",
                    published_at=datetime.utcnow(),
                    collected_at=datetime.utcnow(),
                    tags=tags,
                    language="zh",
                    extra={
                        "rank": idx + 1,
                        "hot_value": hot_value,
                        "is_hot": is_hot,
                        "is_new": is_new,
                        "is_boom": is_boom,
                    },
                )

                yield news_item

        except Exception as e:
            logger.error("Weibo API fetch error", error=str(e))

    def _classify_topic(self, title: str) -> list[str]:
        """Classify topic into categories."""
        tags = []

        # Entertainment
        entertainment_keywords = [
            "明星",
            "演员",
            "电影",
            "电视剧",
            "综艺",
            "演唱会",
            "偶像",
            "出道",
            "恋情",
            "结婚",
            "离婚",
        ]
        if any(kw in title for kw in entertainment_keywords):
            tags.append("entertainment")

        # Tech
        tech_keywords = [
            "AI",
            "人工智能",
            "ChatGPT",
            "科技",
            "手机",
            "iPhone",
            "华为",
            "小米",
            "特斯拉",
            "新能源",
        ]
        if any(kw in title for kw in tech_keywords):
            tags.append("tech")

        # Finance
        finance_keywords = [
            "股市",
            "A股",
            "大盘",
            "基金",
            "房价",
            "经济",
            "央行",
            "利率",
        ]
        if any(kw in title for kw in finance_keywords):
            tags.append("finance")

        # Social/News
        news_keywords = [
            "突发",
            "地震",
            "事故",
            "官方",
            "通报",
            "警方",
            "政策",
        ]
        if any(kw in title for kw in news_keywords):
            tags.append("news")

        return tags
