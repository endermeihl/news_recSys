"""REST API for news items."""

from datetime import datetime, timedelta
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db.models import NewsRecord
from app.models.news import NewsItem, NewsListResponse, NewsSource

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.get("", response_model=NewsListResponse)
async def list_news(
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    min_score: Annotated[float | None, Query(ge=0, le=10)] = None,
    max_score: Annotated[float | None, Query(ge=0, le=10)] = None,
    source: Annotated[str | None, Query()] = None,
    hours: Annotated[int | None, Query(ge=1, le=168)] = 24,
    include_duplicates: Annotated[bool, Query()] = False,
    db: AsyncSession = Depends(get_db),
) -> NewsListResponse:
    """List news items with filtering.

    Args:
        limit: Maximum number of items to return.
        offset: Number of items to skip.
        min_score: Minimum score filter.
        max_score: Maximum score filter.
        source: Filter by source.
        hours: Only include items from the last N hours.
        include_duplicates: Whether to include duplicate items.
        db: Database session.

    Returns:
        Paginated list of news items.
    """
    # Build query conditions
    conditions = []

    if hours:
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        conditions.append(NewsRecord.collected_at >= cutoff)

    if min_score is not None:
        conditions.append(NewsRecord.score >= min_score)

    if max_score is not None:
        conditions.append(NewsRecord.score <= max_score)

    if source:
        conditions.append(NewsRecord.source == source)

    if not include_duplicates:
        conditions.append(NewsRecord.is_duplicate == False)  # noqa: E712

    # Execute query
    query = (
        select(NewsRecord)
        .where(and_(*conditions))
        .order_by(NewsRecord.collected_at.desc())
        .offset(offset)
        .limit(limit + 1)  # Fetch one extra to check if there are more
    )

    result = await db.execute(query)
    records = result.scalars().all()

    # Check if there are more items
    has_more = len(records) > limit
    records = records[:limit]

    # Convert to NewsItem models
    items = [
        NewsItem(
            id=r.id,
            source=r.source,
            title=r.title,
            summary=r.summary,
            url=r.url,
            author=r.author,
            published_at=r.published_at,
            collected_at=r.collected_at,
            score=r.score,
            priority=r.priority,
            score_breakdown=r.score_breakdown,
            simhash=r.simhash,
            is_duplicate=r.is_duplicate,
            duplicate_of=r.duplicate_of,
            tags=r.tags,
            language=r.language,
            extra=r.extra,
            is_read=r.is_read,
            is_archived=r.is_archived,
        )
        for r in records
    ]

    return NewsListResponse(
        items=items,
        total=len(items),
        has_more=has_more,
    )


@router.get("/high-priority", response_model=NewsListResponse)
async def list_high_priority_news(
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    hours: Annotated[int, Query(ge=1, le=24)] = 6,
    db: AsyncSession = Depends(get_db),
) -> NewsListResponse:
    """List high-priority news items (score >= 8.0).

    Args:
        limit: Maximum number of items to return.
        hours: Only include items from the last N hours.
        db: Database session.

    Returns:
        List of high-priority news items.
    """
    return await list_news(
        limit=limit,
        offset=0,
        min_score=8.0,
        max_score=None,
        source=None,
        hours=hours,
        include_duplicates=False,
        db=db,
    )


@router.get("/{news_id}", response_model=NewsItem)
async def get_news_item(
    news_id: str,
    db: AsyncSession = Depends(get_db),
) -> NewsItem:
    """Get a specific news item by ID.

    Args:
        news_id: The news item ID.
        db: Database session.

    Returns:
        The news item.

    Raises:
        HTTPException: If item not found.
    """
    result = await db.execute(
        select(NewsRecord).where(NewsRecord.id == news_id)
    )
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="News item not found")

    return NewsItem(
        id=record.id,
        source=record.source,
        title=record.title,
        summary=record.summary,
        url=record.url,
        author=record.author,
        published_at=record.published_at,
        collected_at=record.collected_at,
        score=record.score,
        priority=record.priority,
        score_breakdown=record.score_breakdown,
        simhash=record.simhash,
        is_duplicate=record.is_duplicate,
        duplicate_of=record.duplicate_of,
        tags=record.tags,
        language=record.language,
        extra=record.extra,
        is_read=record.is_read,
        is_archived=record.is_archived,
    )


@router.post("/{news_id}/read")
async def mark_as_read(
    news_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Mark a news item as read.

    Args:
        news_id: The news item ID.
        db: Database session.

    Returns:
        Success message.
    """
    result = await db.execute(
        select(NewsRecord).where(NewsRecord.id == news_id)
    )
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="News item not found")

    record.is_read = True
    await db.commit()

    return {"status": "ok", "message": "Marked as read"}


@router.post("/{news_id}/archive")
async def archive_item(
    news_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Archive a news item.

    Args:
        news_id: The news item ID.
        db: Database session.

    Returns:
        Success message.
    """
    result = await db.execute(
        select(NewsRecord).where(NewsRecord.id == news_id)
    )
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="News item not found")

    record.is_archived = True
    await db.commit()

    return {"status": "ok", "message": "Archived"}


@router.get("/sources/list")
async def list_sources() -> list[dict[str, str]]:
    """List available news sources.

    Returns:
        List of source info.
    """
    return [
        {"id": source.value, "name": source.name}
        for source in NewsSource
    ]
