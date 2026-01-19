"""财联社 (Cailian Press) WebSocket collector for real-time financial news."""

import asyncio
import json
from collections.abc import AsyncGenerator
from datetime import datetime

import structlog
import websockets
from websockets.client import WebSocketClientProtocol

from app.collectors.base import BaseCollector
from app.models.news import NewsItem, NewsSource

logger = structlog.get_logger(__name__)


class CailianCollector(BaseCollector):
    """Collector for 财联社 real-time telegraph news via WebSocket."""

    source = NewsSource.CAILIAN
    poll_interval = 1  # Check WebSocket connection every second

    # Cailian WebSocket endpoint
    WS_URL = "wss://newsapi.cailianpress.com/ws"

    def __init__(self) -> None:
        """Initialize the Cailian collector."""
        super().__init__()
        self._ws: WebSocketClientProtocol | None = None
        self._reconnect_delay = 5
        self._seen_ids: set[str] = set()

    async def connect(self) -> None:
        """Connect to Cailian WebSocket."""
        await self._connect_ws()

    async def _connect_ws(self) -> None:
        """Establish WebSocket connection."""
        try:
            self._ws = await websockets.connect(
                self.WS_URL,
                ping_interval=30,
                ping_timeout=10,
                extra_headers={
                    "Origin": "https://www.cls.cn",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                },
            )
            logger.info("Connected to Cailian WebSocket")

            # Subscribe to telegraph channel
            await self._ws.send(
                json.dumps({"type": "subscribe", "channel": "telegraph"})
            )

        except Exception as e:
            logger.error("Failed to connect to Cailian WebSocket", error=str(e))
            self._ws = None

    async def disconnect(self) -> None:
        """Disconnect from WebSocket."""
        if self._ws:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None
        await super().disconnect()

    async def _poll_loop(self) -> None:
        """Override poll loop to handle WebSocket messages."""
        while self._running:
            try:
                if self._ws is None:
                    await self._connect_ws()
                    if self._ws is None:
                        await asyncio.sleep(self._reconnect_delay)
                        continue

                try:
                    message = await asyncio.wait_for(
                        self._ws.recv(),
                        timeout=60,
                    )
                    await self._handle_message(message)
                except asyncio.TimeoutError:
                    # Send heartbeat
                    await self._ws.ping()
                except websockets.exceptions.ConnectionClosed:
                    logger.warning("Cailian WebSocket connection closed, reconnecting...")
                    self._ws = None
                    await asyncio.sleep(self._reconnect_delay)

            except Exception as e:
                logger.error("Cailian WebSocket error", error=str(e))
                self._ws = None
                await asyncio.sleep(self._reconnect_delay)

    async def _handle_message(self, message: str) -> None:
        """Handle incoming WebSocket message."""
        try:
            data = json.loads(message)

            # Handle different message types
            msg_type = data.get("type", "")

            if msg_type == "telegraph" or "data" in data:
                news_data = data.get("data", data)

                # Handle list of items or single item
                items = news_data if isinstance(news_data, list) else [news_data]

                for item in items:
                    news_item = self._parse_item(item)
                    if news_item:
                        await self.emit(news_item)

        except json.JSONDecodeError:
            logger.warning("Invalid JSON from Cailian WebSocket")
        except Exception as e:
            logger.error("Error handling Cailian message", error=str(e))

    def _parse_item(self, data: dict) -> NewsItem | None:
        """Parse a telegraph item into NewsItem."""
        try:
            item_id = str(data.get("id", ""))
            if not item_id or item_id in self._seen_ids:
                return None

            self._seen_ids.add(item_id)

            # Get content
            title = data.get("title", "") or data.get("content", "")
            if not title:
                return None

            # Clean and truncate title
            title = title.strip()
            summary = title if len(title) > 100 else None
            if len(title) > 100:
                title = title[:97] + "..."

            # Parse timestamp
            ctime = data.get("ctime") or data.get("created_at")
            published_at = self.parse_datetime(ctime)

            # Extract tags from content
            tags = self._extract_tags(data)

            # Determine importance level
            level = data.get("level", 0)
            extra = {
                "level": level,
                "subjects": data.get("subjects", []),
                "stocks": data.get("stocks", []),
            }

            return NewsItem(
                id=self.make_id(item_id),
                source=self.source,
                title=title,
                summary=summary,
                url=f"https://www.cls.cn/detail/{item_id}",
                published_at=published_at,
                collected_at=datetime.utcnow(),
                tags=tags,
                language="zh",
                extra=extra,
            )

        except Exception as e:
            logger.warning("Failed to parse Cailian item", error=str(e))
            return None

    def _extract_tags(self, data: dict) -> list[str]:
        """Extract tags from Cailian data."""
        tags = []

        # Add subject tags
        subjects = data.get("subjects", [])
        for subject in subjects[:3]:  # Limit to 3 subjects
            if isinstance(subject, dict):
                tags.append(subject.get("name", ""))
            elif isinstance(subject, str):
                tags.append(subject)

        # Add stock tags
        stocks = data.get("stocks", [])
        for stock in stocks[:2]:  # Limit to 2 stocks
            if isinstance(stock, dict):
                code = stock.get("code", "")
                if code:
                    tags.append(code)

        return [t for t in tags if t]

    async def fetch(self) -> AsyncGenerator[NewsItem, None]:
        """Fetch is handled by WebSocket, this is a no-op."""
        # WebSocket collector doesn't use fetch()
        return
        yield  # type: ignore
