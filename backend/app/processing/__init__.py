"""News processing module - deduplication and scoring."""

from app.processing.deduplication import Deduplicator
from app.processing.pipeline import NewsPipeline

__all__ = ["Deduplicator", "NewsPipeline"]
