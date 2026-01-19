"""WebSocket endpoint for real-time news updates."""

import asyncio
import json
from datetime import datetime
from typing import Any

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.models.news import FeedbackSignal, FeedbackType, NewsItem

logger = structlog.get_logger(__name__)
router = APIRouter()


class ConnectionManager:
    """Manages WebSocket connections."""

    def __init__(self) -> None:
        """Initialize the connection manager."""
        self.active_connections: list[WebSocket] = []
        self._pipeline_subscription = None

    async def connect(self, websocket: WebSocket) -> None:
        """Accept a new WebSocket connection."""
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(
            "WebSocket connected",
            total_connections=len(self.active_connections),
        )

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a WebSocket connection."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(
            "WebSocket disconnected",
            total_connections=len(self.active_connections),
        )

    async def broadcast(self, message: dict[str, Any]) -> None:
        """Broadcast a message to all connected clients."""
        if not self.active_connections:
            return

        message_json = json.dumps(message, default=str)
        disconnected = []

        for connection in self.active_connections:
            try:
                await connection.send_text(message_json)
            except Exception:
                disconnected.append(connection)

        # Clean up disconnected clients
        for conn in disconnected:
            self.disconnect(conn)

    async def send_personal(
        self,
        websocket: WebSocket,
        message: dict[str, Any],
    ) -> None:
        """Send a message to a specific client."""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.warning("Failed to send personal message", error=str(e))

    async def broadcast_news(self, item: NewsItem) -> None:
        """Broadcast a new news item to all clients."""
        message = {
            "type": "news",
            "payload": item.model_dump(),
            "timestamp": datetime.utcnow().isoformat(),
        }
        await self.broadcast(message)

        # Also send alert for high-priority items
        if item.priority == "high":
            alert_message = {
                "type": "alert",
                "payload": {
                    "id": item.id,
                    "title": item.title,
                    "source": item.source,
                    "score": item.score,
                    "url": item.url,
                },
                "timestamp": datetime.utcnow().isoformat(),
            }
            await self.broadcast(alert_message)


# Global connection manager
manager = ConnectionManager()


def get_connection_manager() -> ConnectionManager:
    """Get the global connection manager."""
    return manager


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    """WebSocket endpoint for real-time news updates.

    Clients can:
    - Receive news items as they arrive
    - Receive alerts for high-priority items
    - Send feedback signals
    """
    await manager.connect(websocket)

    # Subscribe to pipeline if available
    from app.main import get_pipeline

    try:
        pipeline = get_pipeline()
        pipeline.subscribe(manager.broadcast_news)
    except RuntimeError:
        pass  # Pipeline not yet initialized

    try:
        # Send initial greeting
        await manager.send_personal(
            websocket,
            {
                "type": "connected",
                "payload": {"message": "Connected to news stream"},
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

        # Handle incoming messages
        while True:
            try:
                data = await websocket.receive_json()
                await handle_client_message(websocket, data)
            except json.JSONDecodeError:
                await manager.send_personal(
                    websocket,
                    {"type": "error", "payload": {"message": "Invalid JSON"}},
                )

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error("WebSocket error", error=str(e))
        manager.disconnect(websocket)


async def handle_client_message(websocket: WebSocket, data: dict) -> None:
    """Handle incoming messages from clients.

    Supported message types:
    - feedback: Submit feedback for a news item
    - subscribe: Subscribe to specific sources or score thresholds
    - ping: Keep-alive ping
    """
    msg_type = data.get("type", "")

    if msg_type == "feedback":
        await handle_feedback(websocket, data)
    elif msg_type == "subscribe":
        await handle_subscribe(websocket, data)
    elif msg_type == "ping":
        await manager.send_personal(
            websocket,
            {"type": "pong", "timestamp": datetime.utcnow().isoformat()},
        )
    else:
        await manager.send_personal(
            websocket,
            {
                "type": "error",
                "payload": {"message": f"Unknown message type: {msg_type}"},
            },
        )


async def handle_feedback(websocket: WebSocket, data: dict) -> None:
    """Handle feedback submission via WebSocket."""
    try:
        payload = data.get("payload", {})

        feedback = FeedbackSignal(
            news_id=payload["news_id"],
            feedback_type=FeedbackType(payload["feedback_type"]),
            duration_ms=payload.get("duration_ms"),
            timestamp=datetime.utcnow(),
        )

        # Store feedback in database
        from app.db.database import async_session_factory
        from app.db.models import FeedbackRecord, NewsRecord
        from sqlalchemy import select

        async with async_session_factory() as session:
            # Get news item score
            result = await session.execute(
                select(NewsRecord).where(NewsRecord.id == feedback.news_id)
            )
            news = result.scalar_one_or_none()

            if news:
                record = FeedbackRecord(
                    news_id=feedback.news_id,
                    feedback_type=feedback.feedback_type,
                    timestamp=feedback.timestamp,
                    duration_ms=feedback.duration_ms,
                    score_at_feedback=news.score,
                    weight=feedback.weight,
                )
                session.add(record)
                await session.commit()

                logger.debug(
                    "WebSocket feedback recorded",
                    news_id=feedback.news_id,
                    type=feedback.feedback_type,
                )

        await manager.send_personal(
            websocket,
            {
                "type": "feedback_ack",
                "payload": {
                    "news_id": feedback.news_id,
                    "status": "recorded",
                },
            },
        )

    except Exception as e:
        logger.error("Feedback handling error", error=str(e))
        await manager.send_personal(
            websocket,
            {
                "type": "error",
                "payload": {"message": f"Feedback error: {str(e)}"},
            },
        )


async def handle_subscribe(websocket: WebSocket, data: dict) -> None:
    """Handle subscription preferences."""
    # For future: implement per-client filtering
    await manager.send_personal(
        websocket,
        {
            "type": "subscribe_ack",
            "payload": {"status": "ok"},
        },
    )
