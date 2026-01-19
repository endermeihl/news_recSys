"""V3.0 Hybrid scoring engine combining keyword, semantic, and RLHF scores."""

import structlog

from app.config import get_settings
from app.models.news import NewsItem
from app.processing.scoring.base import BaseScorer
from app.processing.scoring.keyword import KeywordScorer
from app.processing.scoring.semantic import SemanticScorer

logger = structlog.get_logger(__name__)
settings = get_settings()


class HybridScorer(BaseScorer):
    """Hybrid scorer combining multiple scoring methods (V3.0).

    Combines:
    - V1.0 Keyword matching
    - V2.0 Semantic similarity
    - V3.0 RLHF predictor (when available)
    """

    name = "hybrid"
    weight = 1.0

    def __init__(
        self,
        keyword_weight: float = 0.35,
        semantic_weight: float = 0.35,
        rlhf_weight: float = 0.30,
    ) -> None:
        """Initialize the hybrid scorer.

        Args:
            keyword_weight: Weight for keyword scoring.
            semantic_weight: Weight for semantic scoring.
            rlhf_weight: Weight for RLHF predictions.
        """
        self.keyword_scorer = KeywordScorer()
        self.semantic_scorer = SemanticScorer()
        self._rlhf_predictor = None  # Lazy loaded

        # Weights should sum to 1.0
        total = keyword_weight + semantic_weight + rlhf_weight
        self.keyword_weight = keyword_weight / total
        self.semantic_weight = semantic_weight / total
        self.rlhf_weight = rlhf_weight / total

        self._semantic_initialized = False

    async def initialize(self) -> None:
        """Initialize all sub-scorers."""
        if not self._semantic_initialized:
            await self.semantic_scorer.initialize()
            self._semantic_initialized = True

    def set_rlhf_predictor(self, predictor: "RLHFPredictor") -> None:  # type: ignore
        """Set the RLHF predictor.

        Args:
            predictor: Trained RLHF predictor instance.
        """
        self._rlhf_predictor = predictor

    async def score(self, item: NewsItem) -> float:
        """Score a news item using all available methods.

        Args:
            item: The news item to score.

        Returns:
            Combined score between 0 and 10.
        """
        await self.initialize()

        # Get keyword score
        keyword_score = await self.keyword_scorer.score(item)
        item.score_breakdown["keyword"] = keyword_score

        # Get semantic score
        semantic_score = await self.semantic_scorer.score(item)
        item.score_breakdown["semantic"] = semantic_score

        # Get RLHF score if available
        rlhf_score = 5.0  # Neutral default
        if self._rlhf_predictor is not None:
            try:
                rlhf_score = self._rlhf_predictor.predict(item)
                item.score_breakdown["rlhf"] = rlhf_score
            except Exception as e:
                logger.warning("RLHF prediction failed", error=str(e))

        # Compute weighted combination
        if self._rlhf_predictor is not None:
            # Use all three scorers
            final_score = (
                self.keyword_weight * keyword_score
                + self.semantic_weight * semantic_score
                + self.rlhf_weight * rlhf_score
            )
        else:
            # Redistribute RLHF weight to other scorers
            adjusted_keyword = self.keyword_weight + self.rlhf_weight / 2
            adjusted_semantic = self.semantic_weight + self.rlhf_weight / 2
            final_score = (
                adjusted_keyword * keyword_score + adjusted_semantic * semantic_score
            )

        # Apply boost for high agreement between scorers
        if all(s >= 7 for s in [keyword_score, semantic_score]):
            final_score = min(10, final_score + 0.5)

        # Ensure score is in valid range
        final_score = max(0, min(10, final_score))

        logger.debug(
            "Hybrid scoring",
            item_id=item.id,
            keyword=round(keyword_score, 2),
            semantic=round(semantic_score, 2),
            rlhf=round(rlhf_score, 2),
            final=round(final_score, 2),
        )

        return final_score

    async def batch_score(self, items: list[NewsItem]) -> list[float]:
        """Score multiple items efficiently.

        Args:
            items: List of news items to score.

        Returns:
            List of scores.
        """
        await self.initialize()

        # Get keyword scores
        keyword_scores = await self.keyword_scorer.batch_score(items)

        # Get semantic scores
        semantic_scores = await self.semantic_scorer.batch_score(items)

        # Get RLHF scores if available
        if self._rlhf_predictor is not None:
            rlhf_scores = [self._rlhf_predictor.predict(item) for item in items]
        else:
            rlhf_scores = [5.0] * len(items)

        # Combine scores
        final_scores = []
        for i, item in enumerate(items):
            kw = keyword_scores[i]
            sem = semantic_scores[i]
            rlhf = rlhf_scores[i]

            item.score_breakdown["keyword"] = kw
            item.score_breakdown["semantic"] = sem

            if self._rlhf_predictor is not None:
                item.score_breakdown["rlhf"] = rlhf
                score = (
                    self.keyword_weight * kw
                    + self.semantic_weight * sem
                    + self.rlhf_weight * rlhf
                )
            else:
                adj_kw = self.keyword_weight + self.rlhf_weight / 2
                adj_sem = self.semantic_weight + self.rlhf_weight / 2
                score = adj_kw * kw + adj_sem * sem

            # Agreement boost
            if kw >= 7 and sem >= 7:
                score = min(10, score + 0.5)

            final_scores.append(max(0, min(10, score)))

        return final_scores
