"""REST API for user feedback (RLHF signals)."""

from datetime import datetime, timedelta
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db.models import FeedbackRecord, NewsRecord
from app.models.news import FeedbackSignal, FeedbackType

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.post("")
async def submit_feedback(
    feedback: FeedbackSignal,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Submit user feedback for a news item.

    Args:
        feedback: The feedback signal.
        db: Database session.

    Returns:
        Success message.
    """
    # Verify news item exists
    result = await db.execute(
        select(NewsRecord).where(NewsRecord.id == feedback.news_id)
    )
    news_record = result.scalar_one_or_none()

    if not news_record:
        raise HTTPException(status_code=404, detail="News item not found")

    # Create feedback record
    record = FeedbackRecord(
        news_id=feedback.news_id,
        feedback_type=feedback.feedback_type,
        timestamp=feedback.timestamp,
        duration_ms=feedback.duration_ms,
        score_at_feedback=news_record.score,
        weight=feedback.weight,
    )

    db.add(record)
    await db.commit()

    logger.info(
        "Feedback recorded",
        news_id=feedback.news_id,
        type=feedback.feedback_type,
        weight=round(feedback.weight, 2),
    )

    return {"status": "ok", "message": "Feedback recorded"}


@router.post("/batch")
async def submit_batch_feedback(
    feedbacks: list[FeedbackSignal],
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Submit multiple feedback signals at once.

    Args:
        feedbacks: List of feedback signals.
        db: Database session.

    Returns:
        Success message with count.
    """
    # Get all news IDs
    news_ids = {f.news_id for f in feedbacks}

    # Verify all news items exist and get their scores
    result = await db.execute(
        select(NewsRecord).where(NewsRecord.id.in_(news_ids))
    )
    news_records = {r.id: r for r in result.scalars().all()}

    records = []
    for feedback in feedbacks:
        if feedback.news_id not in news_records:
            continue

        news_record = news_records[feedback.news_id]

        record = FeedbackRecord(
            news_id=feedback.news_id,
            feedback_type=feedback.feedback_type,
            timestamp=feedback.timestamp,
            duration_ms=feedback.duration_ms,
            score_at_feedback=news_record.score,
            weight=feedback.weight,
        )
        records.append(record)

    if records:
        db.add_all(records)
        await db.commit()

    logger.info("Batch feedback recorded", count=len(records))

    return {"status": "ok", "message": f"Recorded {len(records)} feedback signals"}


@router.get("/stats")
async def get_feedback_stats(
    hours: Annotated[int, Query(ge=1, le=168)] = 24,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get feedback statistics.

    Args:
        hours: Time window in hours.
        db: Database session.

    Returns:
        Feedback statistics.
    """
    cutoff = datetime.utcnow() - timedelta(hours=hours)

    # Total feedback count by type
    result = await db.execute(
        select(
            FeedbackRecord.feedback_type,
            func.count(FeedbackRecord.id).label("count"),
        )
        .where(FeedbackRecord.timestamp >= cutoff)
        .group_by(FeedbackRecord.feedback_type)
    )
    type_counts = {row.feedback_type: row.count for row in result}

    # Average weight (positive signal strength)
    result = await db.execute(
        select(func.avg(FeedbackRecord.weight))
        .where(FeedbackRecord.timestamp >= cutoff)
        .where(FeedbackRecord.weight > 0)
    )
    avg_positive_weight = result.scalar() or 0

    # Total unique news items with feedback
    result = await db.execute(
        select(func.count(func.distinct(FeedbackRecord.news_id)))
        .where(FeedbackRecord.timestamp >= cutoff)
    )
    unique_items = result.scalar() or 0

    # Positive vs negative feedback ratio
    positive_count = sum(
        count for ftype, count in type_counts.items()
        if ftype in [FeedbackType.CONFIRM.value, FeedbackType.READ.value, FeedbackType.ARCHIVE_REOPEN.value]
    )
    negative_count = type_counts.get(FeedbackType.DISMISS.value, 0)

    return {
        "period_hours": hours,
        "total_feedback": sum(type_counts.values()),
        "unique_news_items": unique_items,
        "type_breakdown": type_counts,
        "positive_count": positive_count,
        "negative_count": negative_count,
        "positive_ratio": positive_count / max(positive_count + negative_count, 1),
        "avg_positive_weight": round(avg_positive_weight, 3),
    }


@router.get("/recent")
async def get_recent_feedback(
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    """Get recent feedback signals.

    Args:
        limit: Maximum number of items.
        db: Database session.

    Returns:
        List of recent feedback.
    """
    result = await db.execute(
        select(FeedbackRecord)
        .order_by(FeedbackRecord.timestamp.desc())
        .limit(limit)
    )
    records = result.scalars().all()

    return [
        {
            "id": r.id,
            "news_id": r.news_id,
            "feedback_type": r.feedback_type,
            "timestamp": r.timestamp.isoformat(),
            "duration_ms": r.duration_ms,
            "weight": r.weight,
            "score_at_feedback": r.score_at_feedback,
        }
        for r in records
    ]
