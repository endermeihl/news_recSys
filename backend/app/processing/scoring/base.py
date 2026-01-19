"""Base scorer interface."""

from abc import ABC, abstractmethod

from app.models.news import NewsItem


class BaseScorer(ABC):
    """Abstract base class for scoring engines."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Scorer name for score breakdown."""
        pass

    @property
    def weight(self) -> float:
        """Weight of this scorer in hybrid scoring (0-1)."""
        return 1.0

    @abstractmethod
    async def score(self, item: NewsItem) -> float:
        """Score a news item.

        Args:
            item: The news item to score.

        Returns:
            Score between 0 and 10.
        """
        pass

    async def batch_score(self, items: list[NewsItem]) -> list[float]:
        """Score multiple items (can be overridden for efficiency).

        Args:
            items: List of news items to score.

        Returns:
            List of scores.
        """
        return [await self.score(item) for item in items]
