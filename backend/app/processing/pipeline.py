"""News processing pipeline - orchestrates collectors, deduplication, and scoring."""

import asyncio
from datetime import datetime, timedelta
from typing import Any, Callable

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.collectors.base import BaseCollector
from app.collectors.hackernews import HackerNewsCollector
from app.collectors.rsshub import RSSHubCollector
from app.collectors.weibo import WeiboCollector
from app.collectors.github_trending import GitHubTrendingCollector
from app.config import get_settings
from app.db.database import async_session_factory
from app.db.models import NewsRecord
from app.models.news import NewsItem
from app.processing.deduplication import Deduplicator
from app.processing.scoring.keyword import KeywordScorer

logger = structlog.get_logger(__name__)
settings = get_settings()


class NewsPipeline:
    """Orchestrates the news collection, processing, and distribution pipeline."""

    def __init__(self) -> None:
        """Initialize the pipeline."""
        self._running = False
        self._collectors: list[BaseCollector] = []
        self._deduplicator = Deduplicator()
        self._scorer = KeywordScorer()

        # Subscribers for real-time news
        self._subscribers: list[Callable[[NewsItem], Any]] = []

        # Recent items cache for quick access
        self._recent_items: dict[str, NewsItem] = {}
        self._max_recent_items = 500

    def subscribe(self, callback: Callable[[NewsItem], Any]) -> None:
        """Subscribe to receive new news items."""
        self._subscribers.append(callback)

    def unsubscribe(self, callback: Callable[[NewsItem], Any]) -> None:
        """Unsubscribe from news updates."""
        if callback in self._subscribers:
            self._subscribers.remove(callback)

    async def _notify_subscribers(self, item: NewsItem) -> None:
        """Notify all subscribers of a new item."""
        for callback in self._subscribers:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(item)
                else:
                    callback(item)
            except Exception as e:
                logger.error("Subscriber notification failed", error=str(e))

    async def _process_item(self, item: NewsItem) -> NewsItem | None:
        """Process a single news item through the pipeline.

        Returns:
            Processed item, or None if it should be filtered out.
        """
        # Deduplication
        item = self._deduplicator.process(item)
        if item.is_duplicate:
            logger.debug("Skipping duplicate", item_id=item.id, duplicate_of=item.duplicate_of)
            return None

        # Scoring
        score = await self._scorer.score(item)
        item.score = score
        item.score_breakdown["keyword"] = score
        item.update_priority()

        # Add to recent items cache
        self._recent_items[item.id] = item
        if len(self._recent_items) > self._max_recent_items:
            # Remove oldest items
            oldest_ids = sorted(
                self._recent_items.keys(),
                key=lambda x: self._recent_items[x].collected_at,
            )[: len(self._recent_items) - self._max_recent_items]
            for old_id in oldest_ids:
                del self._recent_items[old_id]

        # Store in database
        await self._store_item(item)

        return item

    async def _store_item(self, item: NewsItem) -> None:
        """Store a news item in the database."""
        async with async_session_factory() as session:
            try:
                record = NewsRecord(
                    id=item.id,
                    source=item.source,
                    title=item.title,
                    summary=item.summary,
                    url=item.url,
                    author=item.author,
                    published_at=item.published_at,
                    collected_at=item.collected_at,
                    score=item.score,
                    priority=item.priority,
                    score_breakdown=item.score_breakdown,
                    simhash=item.simhash,
                    is_duplicate=item.is_duplicate,
                    duplicate_of=item.duplicate_of,
                    tags=item.tags,
                    language=item.language,
                    extra=item.extra,
                )
                session.add(record)
                await session.commit()
            except Exception as e:
                await session.rollback()
                # Might be duplicate key, that's OK
                if "UNIQUE constraint" not in str(e):
                    logger.warning("Failed to store item", item_id=item.id, error=str(e))

    async def _on_collector_item(self, item: NewsItem) -> None:
        """Handle a new item from a collector."""
        try:
            processed = await self._process_item(item)
            if processed:
                logger.info(
                    "New item processed",
                    id=processed.id,
                    source=processed.source,
                    score=round(processed.score, 2),
                    priority=processed.priority,
                    title=processed.title[:50],
                )
                await self._notify_subscribers(processed)
        except Exception as e:
            logger.error("Item processing failed", item_id=item.id, error=str(e))

    def _init_collectors(self) -> None:
        """Initialize all collectors."""
        self._collectors = [
            HackerNewsCollector(),
            RSSHubCollector(),
            WeiboCollector(),
            GitHubTrendingCollector(),
            # CailianCollector(),  # Disabled by default - requires valid WebSocket endpoint
        ]

        # Register callback for each collector
        for collector in self._collectors:
            collector.on_news(self._on_collector_item)

    async def start(self) -> None:
        """Start the pipeline and all collectors."""
        if self._running:
            return

        self._running = True
        self._init_collectors()

        # Load existing items into deduplicator
        await self._load_existing_items()

        # Start all collectors
        for collector in self._collectors:
            try:
                await collector.start()
            except Exception as e:
                logger.error(
                    "Failed to start collector",
                    source=collector.source,
                    error=str(e),
                )

        logger.info("Pipeline started", collectors=len(self._collectors))

    async def stop(self) -> None:
        """Stop the pipeline and all collectors."""
        self._running = False

        for collector in self._collectors:
            try:
                await collector.stop()
            except Exception as e:
                logger.error(
                    "Failed to stop collector",
                    source=collector.source,
                    error=str(e),
                )

        logger.info("Pipeline stopped")

    async def _load_existing_items(self) -> None:
        """Load recent items from database into deduplicator."""
        async with async_session_factory() as session:
            try:
                # Load items from last 24 hours
                cutoff = datetime.utcnow() - timedelta(hours=24)
                result = await session.execute(
                    select(NewsRecord)
                    .where(NewsRecord.collected_at >= cutoff)
                    .order_by(NewsRecord.collected_at.desc())
                    .limit(1000)
                )
                records = result.scalars().all()

                for record in records:
                    item = NewsItem(
                        id=record.id,
                        source=record.source,
                        title=record.title,
                        summary=record.summary,
                        simhash=record.simhash,
                    )
                    self._deduplicator.add_to_index(item)
                    self._recent_items[record.id] = item

                logger.info(
                    "Loaded existing items",
                    count=len(records),
                    dedup_index_size=self._deduplicator.index_size,
                )

            except Exception as e:
                logger.error("Failed to load existing items", error=str(e))

    def get_recent_items(
        self,
        limit: int = 50,
        min_score: float | None = None,
        source: str | None = None,
    ) -> list[NewsItem]:
        """Get recent items from cache.

        Args:
            limit: Maximum number of items to return.
            min_score: Minimum score filter.
            source: Filter by source.

        Returns:
            List of recent news items.
        """
        items = list(self._recent_items.values())

        # Apply filters
        if min_score is not None:
            items = [i for i in items if i.score >= min_score]
        if source:
            items = [i for i in items if i.source == source]

        # Sort by collected_at descending
        items.sort(key=lambda x: x.collected_at, reverse=True)

        return items[:limit]
