"""Pydantic models for news items and feedback."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class NewsSource(str, Enum):
    """News source identifiers."""

    HACKERNEWS = "hackernews"
    BLOOMBERG = "bloomberg"
    REUTERS = "reuters"
    CAILIAN = "cailian"
    WEIBO = "weibo"
    GITHUB = "github"
    RSS = "rss"


class NewsPriority(str, Enum):
    """News priority levels based on score."""

    HIGH = "high"  # >= 8.0, triggers alert
    MEDIUM = "medium"  # 6.0 - 7.9
    LOW = "low"  # < 6.0


class FeedbackType(str, Enum):
    """Types of user feedback."""

    DISMISS = "dismiss"  # Closed alert directly
    HOVER = "hover"  # Hovered/read briefly
    READ = "read"  # Read for longer time
    CONFIRM = "confirm"  # Marked as important
    ARCHIVE_REOPEN = "archive_reopen"  # Reopened from archive


class NewsItem(BaseModel):
    """Unified news item format across all sources."""

    id: str = Field(..., description="Unique identifier (source:original_id)")
    source: NewsSource = Field(..., description="News source")
    title: str = Field(..., description="News title")
    summary: str | None = Field(default=None, description="Brief summary or excerpt")
    url: str | None = Field(default=None, description="Link to original article")
    author: str | None = Field(default=None, description="Author name")
    published_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Publication timestamp",
    )
    collected_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Collection timestamp",
    )

    # Scoring
    score: float = Field(default=0.0, description="Relevance score (0-10)")
    priority: NewsPriority = Field(default=NewsPriority.LOW, description="Priority level")
    score_breakdown: dict[str, float] = Field(
        default_factory=dict,
        description="Score breakdown by component",
    )

    # Deduplication
    simhash: str | None = Field(default=None, description="SimHash for deduplication")
    is_duplicate: bool = Field(default=False, description="Whether this is a duplicate")
    duplicate_of: str | None = Field(default=None, description="ID of original if duplicate")

    # Metadata
    tags: list[str] = Field(default_factory=list, description="Extracted tags/keywords")
    language: str = Field(default="en", description="Content language")
    extra: dict[str, Any] = Field(default_factory=dict, description="Source-specific metadata")

    # State
    is_read: bool = Field(default=False, description="Whether user has read this")
    is_archived: bool = Field(default=False, description="Whether archived")

    def update_priority(self) -> None:
        """Update priority based on score."""
        if self.score >= 8.0:
            self.priority = NewsPriority.HIGH
        elif self.score >= 6.0:
            self.priority = NewsPriority.MEDIUM
        else:
            self.priority = NewsPriority.LOW

    class Config:
        """Pydantic config."""

        use_enum_values = True


class FeedbackSignal(BaseModel):
    """User feedback signal for RLHF."""

    news_id: str = Field(..., description="ID of the news item")
    feedback_type: FeedbackType = Field(..., description="Type of feedback")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Feedback timestamp",
    )
    duration_ms: int | None = Field(
        default=None,
        description="Duration in milliseconds (for hover/read)",
    )
    score_at_feedback: float = Field(
        default=0.0,
        description="Score when feedback was given",
    )

    @property
    def weight(self) -> float:
        """Calculate feedback weight for RLHF training."""
        weights = {
            FeedbackType.DISMISS: -1.0,
            FeedbackType.HOVER: 0.2,
            FeedbackType.READ: 0.5,
            FeedbackType.CONFIRM: 1.0,
            FeedbackType.ARCHIVE_REOPEN: 0.5,
        }
        base_weight = weights.get(self.feedback_type, 0.0)

        # Adjust hover/read weight based on duration
        if self.feedback_type == FeedbackType.HOVER and self.duration_ms:
            # Scale from 0.2 to 0.5 based on duration (1-10 seconds)
            duration_factor = min(self.duration_ms / 10000, 1.0)
            return 0.2 + (0.3 * duration_factor)
        elif self.feedback_type == FeedbackType.READ and self.duration_ms:
            # Scale from 0.3 to 0.8 based on duration (5-30 seconds)
            duration_factor = min(max(self.duration_ms - 5000, 0) / 25000, 1.0)
            return 0.3 + (0.5 * duration_factor)

        return base_weight

    class Config:
        """Pydantic config."""

        use_enum_values = True


class NewsListResponse(BaseModel):
    """Response for news list endpoint."""

    items: list[NewsItem]
    total: int
    has_more: bool


class WebSocketMessage(BaseModel):
    """WebSocket message format."""

    type: str = Field(..., description="Message type: news, alert, feedback_ack")
    payload: dict[str, Any] = Field(default_factory=dict, description="Message payload")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
