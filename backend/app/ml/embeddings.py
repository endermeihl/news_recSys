"""Embedding service using OpenAI's text-embedding-3-small model."""

import asyncio
from typing import Any

import numpy as np
import structlog
from openai import AsyncOpenAI

from app.config import get_settings

logger = structlog.get_logger(__name__)
settings = get_settings()


class EmbeddingService:
    """Service for computing text embeddings using OpenAI API."""

    def __init__(self) -> None:
        """Initialize the embedding service."""
        self._client: AsyncOpenAI | None = None
        self._model = settings.embedding_model
        self._cache: dict[str, list[float]] = {}
        self._max_cache_size = 10000

    @property
    def client(self) -> AsyncOpenAI:
        """Get or create OpenAI client."""
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=settings.openai_api_key,
                base_url=settings.openai_base_url,
            )
        return self._client

    async def get_embedding(self, text: str) -> list[float]:
        """Get embedding for a single text.

        Args:
            text: The text to embed.

        Returns:
            Embedding vector as list of floats.
        """
        # Check cache
        cache_key = text[:500]  # Truncate for cache key
        if cache_key in self._cache:
            return self._cache[cache_key]

        try:
            response = await self.client.embeddings.create(
                model=self._model,
                input=text[:8000],  # Truncate to model limit
            )
            embedding = response.data[0].embedding

            # Cache the result
            self._cache[cache_key] = embedding
            self._cleanup_cache()

            return embedding

        except Exception as e:
            logger.error("Embedding API error", error=str(e))
            # Return zero vector on error
            return [0.0] * 1536  # Default dimension for text-embedding-3-small

    async def get_embeddings_batch(
        self,
        texts: list[str],
        batch_size: int = 100,
    ) -> list[list[float]]:
        """Get embeddings for multiple texts in batches.

        Args:
            texts: List of texts to embed.
            batch_size: Maximum texts per API call.

        Returns:
            List of embedding vectors.
        """
        embeddings = []
        uncached_texts = []
        uncached_indices = []

        # Check cache first
        for i, text in enumerate(texts):
            cache_key = text[:500]
            if cache_key in self._cache:
                embeddings.append(self._cache[cache_key])
            else:
                embeddings.append(None)
                uncached_texts.append(text)
                uncached_indices.append(i)

        # Fetch uncached embeddings in batches
        for batch_start in range(0, len(uncached_texts), batch_size):
            batch_texts = uncached_texts[batch_start : batch_start + batch_size]
            batch_indices = uncached_indices[batch_start : batch_start + batch_size]

            try:
                response = await self.client.embeddings.create(
                    model=self._model,
                    input=[t[:8000] for t in batch_texts],
                )

                for j, data in enumerate(response.data):
                    idx = batch_indices[j]
                    embedding = data.embedding
                    embeddings[idx] = embedding

                    # Cache
                    cache_key = batch_texts[j][:500]
                    self._cache[cache_key] = embedding

            except Exception as e:
                logger.error("Batch embedding error", error=str(e), batch_size=len(batch_texts))
                # Fill with zero vectors on error
                for idx in batch_indices:
                    if embeddings[idx] is None:
                        embeddings[idx] = [0.0] * 1536

        self._cleanup_cache()

        return [e if e is not None else [0.0] * 1536 for e in embeddings]

    def _cleanup_cache(self) -> None:
        """Remove oldest entries if cache exceeds max size."""
        if len(self._cache) > self._max_cache_size:
            # Remove 20% of oldest entries
            remove_count = int(self._max_cache_size * 0.2)
            keys_to_remove = list(self._cache.keys())[:remove_count]
            for key in keys_to_remove:
                del self._cache[key]

    @staticmethod
    def cosine_similarity(vec1: list[float], vec2: list[float]) -> float:
        """Compute cosine similarity between two vectors.

        Args:
            vec1: First vector.
            vec2: Second vector.

        Returns:
            Cosine similarity score between -1 and 1.
        """
        a = np.array(vec1)
        b = np.array(vec2)

        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return float(np.dot(a, b) / (norm_a * norm_b))

    @staticmethod
    def batch_cosine_similarity(
        query_vec: list[float],
        vectors: list[list[float]],
    ) -> list[float]:
        """Compute cosine similarity between query and multiple vectors.

        Args:
            query_vec: Query vector.
            vectors: List of vectors to compare against.

        Returns:
            List of similarity scores.
        """
        if not vectors:
            return []

        query = np.array(query_vec)
        matrix = np.array(vectors)

        query_norm = np.linalg.norm(query)
        if query_norm == 0:
            return [0.0] * len(vectors)

        norms = np.linalg.norm(matrix, axis=1)
        norms[norms == 0] = 1  # Avoid division by zero

        similarities = np.dot(matrix, query) / (norms * query_norm)

        return similarities.tolist()


# Global embedding service instance
_embedding_service: EmbeddingService | None = None


def get_embedding_service() -> EmbeddingService:
    """Get the global embedding service instance."""
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service
