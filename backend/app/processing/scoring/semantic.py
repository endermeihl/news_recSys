"""V2.0 Semantic scoring engine using embeddings."""

import structlog

from app.config import get_settings
from app.ml.embeddings import get_embedding_service
from app.models.news import NewsItem
from app.processing.scoring.base import BaseScorer

logger = structlog.get_logger(__name__)
settings = get_settings()


class SemanticScorer(BaseScorer):
    """Semantic similarity scorer using embeddings (V2.0).

    Compares news items against user interest profile embeddings.
    """

    name = "semantic"
    weight = 0.4  # Weight in hybrid scoring

    # Default interest topics for building profile
    DEFAULT_INTERESTS = [
        "artificial intelligence and machine learning breakthroughs",
        "large language models and GPT advancements",
        "Rust programming language developments",
        "Python ecosystem and new libraries",
        "startup funding and venture capital news",
        "stock market movements and financial analysis",
        "open source software releases",
        "cybersecurity threats and vulnerabilities",
    ]

    def __init__(self, interests: list[str] | None = None) -> None:
        """Initialize the semantic scorer.

        Args:
            interests: List of interest descriptions for building profile.
        """
        self.interests = interests or self.DEFAULT_INTERESTS
        self._interest_embeddings: list[list[float]] = []
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize interest embeddings."""
        if self._initialized:
            return

        try:
            service = get_embedding_service()
            self._interest_embeddings = await service.get_embeddings_batch(
                self.interests
            )
            self._initialized = True
            logger.info(
                "Semantic scorer initialized",
                interests_count=len(self.interests),
            )
        except Exception as e:
            logger.error("Failed to initialize semantic scorer", error=str(e))

    async def score(self, item: NewsItem) -> float:
        """Score a news item based on semantic similarity to interests.

        Args:
            item: The news item to score.

        Returns:
            Score between 0 and 10.
        """
        if not self._initialized:
            await self.initialize()

        if not self._interest_embeddings:
            return 5.0  # Neutral score if embeddings not available

        try:
            service = get_embedding_service()

            # Get embedding for news item
            text = item.title
            if item.summary:
                text += " " + item.summary

            item_embedding = await service.get_embedding(text)

            # Compute similarity to all interests
            similarities = service.batch_cosine_similarity(
                item_embedding,
                self._interest_embeddings,
            )

            # Use max similarity (best match) with some weight to average
            max_sim = max(similarities) if similarities else 0
            avg_sim = sum(similarities) / len(similarities) if similarities else 0

            # Weighted combination: 70% max, 30% avg
            combined_sim = 0.7 * max_sim + 0.3 * avg_sim

            # Convert similarity (-1 to 1) to score (0 to 10)
            # Cosine similarity is usually positive for text, so we map 0-1 to 0-10
            score = max(0, min(10, combined_sim * 10))

            logger.debug(
                "Semantic scoring",
                item_id=item.id,
                max_sim=round(max_sim, 3),
                avg_sim=round(avg_sim, 3),
                score=round(score, 2),
            )

            return score

        except Exception as e:
            logger.error("Semantic scoring error", error=str(e))
            return 5.0  # Neutral score on error

    async def batch_score(self, items: list[NewsItem]) -> list[float]:
        """Score multiple items efficiently.

        Args:
            items: List of news items to score.

        Returns:
            List of scores.
        """
        if not self._initialized:
            await self.initialize()

        if not self._interest_embeddings:
            return [5.0] * len(items)

        try:
            service = get_embedding_service()

            # Get embeddings for all items
            texts = [
                item.title + (" " + item.summary if item.summary else "")
                for item in items
            ]
            item_embeddings = await service.get_embeddings_batch(texts)

            scores = []
            for item_emb in item_embeddings:
                similarities = service.batch_cosine_similarity(
                    item_emb,
                    self._interest_embeddings,
                )
                max_sim = max(similarities) if similarities else 0
                avg_sim = sum(similarities) / len(similarities) if similarities else 0
                combined_sim = 0.7 * max_sim + 0.3 * avg_sim
                score = max(0, min(10, combined_sim * 10))
                scores.append(score)

            return scores

        except Exception as e:
            logger.error("Batch semantic scoring error", error=str(e))
            return [5.0] * len(items)

    def add_interest(self, interest: str) -> None:
        """Add a new interest topic.

        Args:
            interest: Interest description.
        """
        self.interests.append(interest)
        self._initialized = False  # Force re-initialization

    def set_interests(self, interests: list[str]) -> None:
        """Replace all interests.

        Args:
            interests: New list of interest descriptions.
        """
        self.interests = interests
        self._initialized = False
