"""V1.0 Keyword-based scoring engine."""

import re
from typing import Any

import structlog

from app.config import get_settings
from app.models.news import NewsItem
from app.processing.scoring.base import BaseScorer

logger = structlog.get_logger(__name__)
settings = get_settings()


class KeywordScorer(BaseScorer):
    """Keyword matching scorer (V1.0).

    Scores news items based on keyword matches in title and summary.
    Supports weighted keywords and basic pattern matching.
    """

    name = "keyword"
    weight = 0.4  # Weight in hybrid scoring

    # Default keyword weights (can be extended via config)
    DEFAULT_KEYWORDS: dict[str, float] = {
        # AI/ML - High priority
        "llm": 2.0,
        "gpt": 1.8,
        "claude": 2.0,
        "anthropic": 2.0,
        "openai": 1.8,
        "chatgpt": 1.8,
        "深度学习": 1.5,
        "机器学习": 1.5,
        "大模型": 1.8,
        "ai": 1.5,
        # Programming
        "rust": 1.5,
        "python": 1.2,
        "typescript": 1.2,
        "golang": 1.2,
        "开源": 1.3,
        "open source": 1.3,
        # Finance
        "a股": 1.5,
        "港股": 1.3,
        "美股": 1.3,
        "融资": 1.5,
        "ipo": 1.5,
        "估值": 1.3,
        "创业": 1.3,
        "startup": 1.5,
        # Tech companies
        "google": 1.2,
        "microsoft": 1.2,
        "apple": 1.2,
        "meta": 1.2,
        "nvidia": 1.5,
        "tesla": 1.3,
        # Breaking news
        "突发": 1.8,
        "breaking": 1.8,
        "独家": 1.5,
        "exclusive": 1.5,
    }

    def __init__(self, custom_keywords: dict[str, float] | None = None) -> None:
        """Initialize the keyword scorer.

        Args:
            custom_keywords: Additional keywords with their weights.
        """
        self.keywords = dict(self.DEFAULT_KEYWORDS)

        # Add keywords from config
        for keyword in settings.keywords_list:
            if keyword.lower() not in self.keywords:
                self.keywords[keyword.lower()] = 1.5

        # Add custom keywords
        if custom_keywords:
            self.keywords.update({k.lower(): v for k, v in custom_keywords.items()})

        # Compile regex patterns for efficiency
        self._patterns: dict[str, tuple[re.Pattern[str], float]] = {}
        for keyword, weight in self.keywords.items():
            # Word boundary matching for English, flexible for Chinese
            if re.match(r"[\u4e00-\u9fff]", keyword):
                # Chinese: direct match
                pattern = re.compile(re.escape(keyword), re.IGNORECASE)
            else:
                # English: word boundary match
                pattern = re.compile(rf"\b{re.escape(keyword)}\b", re.IGNORECASE)
            self._patterns[keyword] = (pattern, weight)

    async def score(self, item: NewsItem) -> float:
        """Score a news item based on keyword matches.

        Args:
            item: The news item to score.

        Returns:
            Score between 0 and 10.
        """
        # Combine text for matching
        text = item.title
        if item.summary:
            text += " " + item.summary

        text = text.lower()

        # Calculate weighted match score
        total_weight = 0.0
        matches: list[str] = []

        for keyword, (pattern, weight) in self._patterns.items():
            if pattern.search(text):
                total_weight += weight
                matches.append(keyword)

        # Apply diminishing returns for multiple matches
        # First few matches count more
        if len(matches) > 3:
            # Reduce weight for matches beyond 3
            excess_matches = len(matches) - 3
            total_weight = total_weight - (excess_matches * 0.3)

        # Normalize to 0-10 scale
        # Base score from matches (max ~8 from keywords alone)
        base_score = min(total_weight * 1.5, 8.0)

        # Bonus for title matches (more important than summary)
        title_lower = item.title.lower()
        title_bonus = 0.0
        for keyword, (pattern, weight) in self._patterns.items():
            if pattern.search(title_lower):
                title_bonus += weight * 0.3

        title_bonus = min(title_bonus, 2.0)

        # Source-based adjustments
        source_bonus = self._get_source_bonus(item)

        # Final score
        final_score = base_score + title_bonus + source_bonus
        final_score = max(0.0, min(10.0, final_score))

        # Log scoring details for debugging
        if matches:
            logger.debug(
                "Keyword scoring",
                item_id=item.id,
                matches=matches[:5],
                score=round(final_score, 2),
            )

        return final_score

    def _get_source_bonus(self, item: NewsItem) -> float:
        """Get bonus score based on source-specific signals."""
        bonus = 0.0

        # HackerNews score bonus
        if item.source == "hackernews":
            hn_score = item.extra.get("score", 0)
            if hn_score >= 100:
                bonus += 1.0
            elif hn_score >= 50:
                bonus += 0.5

        # Weibo hot rank bonus
        elif item.source == "weibo":
            rank = item.extra.get("rank", 50)
            if rank <= 5:
                bonus += 1.0
            elif rank <= 15:
                bonus += 0.5

        # GitHub stars bonus
        elif item.source == "github":
            stars_today = item.extra.get("stars_today", 0)
            if stars_today >= 500:
                bonus += 1.0
            elif stars_today >= 100:
                bonus += 0.5

        # Cailian level bonus (financial importance)
        elif item.source == "cailian":
            level = item.extra.get("level", 0)
            if level >= 2:
                bonus += 0.5

        return bonus

    def add_keyword(self, keyword: str, weight: float = 1.5) -> None:
        """Add a new keyword dynamically.

        Args:
            keyword: The keyword to add.
            weight: Weight for the keyword.
        """
        keyword_lower = keyword.lower()
        self.keywords[keyword_lower] = weight

        if re.match(r"[\u4e00-\u9fff]", keyword):
            pattern = re.compile(re.escape(keyword), re.IGNORECASE)
        else:
            pattern = re.compile(rf"\b{re.escape(keyword)}\b", re.IGNORECASE)

        self._patterns[keyword_lower] = (pattern, weight)

    def remove_keyword(self, keyword: str) -> None:
        """Remove a keyword.

        Args:
            keyword: The keyword to remove.
        """
        keyword_lower = keyword.lower()
        self.keywords.pop(keyword_lower, None)
        self._patterns.pop(keyword_lower, None)
