"""SimHash-based deduplication for news items."""

import re
from typing import Any

import structlog
from simhash import Simhash

from app.models.news import NewsItem

logger = structlog.get_logger(__name__)


class Deduplicator:
    """SimHash-based deduplication engine."""

    # Hamming distance threshold for considering items as duplicates
    # Lower value = more strict (fewer duplicates detected)
    # 3-5 is typical for near-duplicate detection
    DISTANCE_THRESHOLD = 4

    def __init__(self) -> None:
        """Initialize the deduplicator."""
        # Store simhashes with their news IDs
        self._index: dict[str, tuple[Simhash, str]] = {}

    def compute_simhash(self, item: NewsItem) -> str:
        """Compute SimHash for a news item."""
        # Combine title and summary for hashing
        text = item.title
        if item.summary:
            text += " " + item.summary

        # Preprocess text
        text = self._preprocess(text)

        # Compute simhash
        sh = Simhash(text)

        # Store in index
        self._index[item.id] = (sh, item.id)

        # Return hex string representation
        return format(sh.value, "016x")

    def _preprocess(self, text: str) -> str:
        """Preprocess text for SimHash computation."""
        # Convert to lowercase
        text = text.lower()

        # Remove URLs
        text = re.sub(r"https?://\S+", "", text)

        # Remove special characters but keep CJK characters
        text = re.sub(r"[^\w\s\u4e00-\u9fff]", " ", text)

        # Normalize whitespace
        text = " ".join(text.split())

        return text

    def is_duplicate(self, item: NewsItem) -> tuple[bool, str | None]:
        """Check if an item is a duplicate of any existing item.

        Returns:
            Tuple of (is_duplicate, duplicate_of_id)
        """
        # Compute simhash for this item
        text = item.title
        if item.summary:
            text += " " + item.summary

        text = self._preprocess(text)
        new_hash = Simhash(text)

        # Check against all existing items
        for existing_id, (existing_hash, _) in self._index.items():
            if existing_id == item.id:
                continue

            distance = new_hash.distance(existing_hash)

            if distance <= self.DISTANCE_THRESHOLD:
                logger.debug(
                    "Duplicate detected",
                    new_id=item.id,
                    existing_id=existing_id,
                    distance=distance,
                )
                return True, existing_id

        return False, None

    def process(self, item: NewsItem) -> NewsItem:
        """Process an item through deduplication.

        Computes simhash and checks for duplicates.
        Modifies the item in place.

        Returns:
            The processed NewsItem with simhash and duplicate info set.
        """
        # Compute and store simhash
        item.simhash = self.compute_simhash(item)

        # Check for duplicates
        is_dup, dup_of = self.is_duplicate(item)
        item.is_duplicate = is_dup
        item.duplicate_of = dup_of

        return item

    def add_to_index(self, item: NewsItem) -> None:
        """Add an item to the index without checking for duplicates."""
        text = item.title
        if item.summary:
            text += " " + item.summary

        text = self._preprocess(text)
        sh = Simhash(text)
        self._index[item.id] = (sh, item.id)

    def remove_from_index(self, item_id: str) -> None:
        """Remove an item from the index."""
        self._index.pop(item_id, None)

    def clear_old_items(self, keep_ids: set[str]) -> int:
        """Remove items not in keep_ids from the index.

        Returns:
            Number of items removed.
        """
        to_remove = [id for id in self._index if id not in keep_ids]
        for id in to_remove:
            del self._index[id]
        return len(to_remove)

    @property
    def index_size(self) -> int:
        """Get the current size of the index."""
        return len(self._index)
