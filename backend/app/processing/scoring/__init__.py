"""Scoring engines for news relevance."""

from app.processing.scoring.base import BaseScorer
from app.processing.scoring.keyword import KeywordScorer
from app.processing.scoring.semantic import SemanticScorer
from app.processing.scoring.hybrid import HybridScorer

__all__ = ["BaseScorer", "KeywordScorer", "SemanticScorer", "HybridScorer"]
