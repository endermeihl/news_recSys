"""Base collector class defining the unified interface."""

import asyncio
from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator
from datetime import datetime
from typing import Any

import httpx
import structlog

from app.models.news import NewsItem, NewsSource

logger = structlog.get_logger(__name__)


class BaseCollector(ABC):
    """Abstract base class for all news collectors."""

    source: NewsSource
    poll_interval: int = 60  # Default polling interval in seconds

    def __init__(self) -> None:
        """Initialize the collector."""
        self._running = False
        self._task: asyncio.Task[None] | None = None
        self._http_client: httpx.AsyncClient | None = None
        self._callbacks: list[Any] = []

    @property
    def http_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0),
                follow_redirects=True,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                },
            )
        return self._http_client

    def on_news(self, callback: Any) -> None:
        """Register callback for new news items."""
        self._callbacks.append(callback)

    async def emit(self, item: NewsItem) -> None:
        """Emit a news item to all registered callbacks."""
        for callback in self._callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(item)
                else:
                    callback(item)
            except Exception as e:
                logger.error("Callback error", error=str(e), source=self.source)

    @abstractmethod
    async def fetch(self) -> AsyncGenerator[NewsItem, None]:
        """Fetch news items from the source.

        Yields:
            NewsItem instances as they are collected.
        """
        yield  # type: ignore

    async def connect(self) -> None:
        """Connect to the data source (optional override for WebSocket sources)."""
        pass

    async def disconnect(self) -> None:
        """Disconnect from the data source."""
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None

    async def _poll_loop(self) -> None:
        """Internal polling loop."""
        while self._running:
            try:
                async for item in self.fetch():
                    await self.emit(item)
            except Exception as e:
                logger.error(
                    "Fetch error",
                    error=str(e),
                    source=self.source,
                    exc_info=True,
                )

            await asyncio.sleep(self.poll_interval)

    async def start(self) -> None:
        """Start the collector."""
        if self._running:
            return

        self._running = True
        await self.connect()

        # Start polling loop in background
        self._task = asyncio.create_task(self._poll_loop())
        logger.info("Collector started", source=self.source)

    async def stop(self) -> None:
        """Stop the collector."""
        self._running = False

        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

        await self.disconnect()
        logger.info("Collector stopped", source=self.source)

    def make_id(self, original_id: str) -> str:
        """Create a unique ID combining source and original ID."""
        return f"{self.source.value}:{original_id}"

    @staticmethod
    def parse_datetime(
        value: str | int | datetime | None,
        default: datetime | None = None,
    ) -> datetime:
        """Parse various datetime formats into datetime object."""
        if value is None:
            return default or datetime.utcnow()

        if isinstance(value, datetime):
            return value

        if isinstance(value, int):
            # Unix timestamp
            return datetime.utcfromtimestamp(value)

        # Try various string formats
        formats = [
            "%Y-%m-%dT%H:%M:%S.%fZ",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%S%z",
            "%Y-%m-%d %H:%M:%S",
            "%a, %d %b %Y %H:%M:%S %z",  # RFC 2822
            "%a, %d %b %Y %H:%M:%S %Z",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue

        return default or datetime.utcnow()
