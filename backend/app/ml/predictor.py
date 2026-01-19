"""RLHF predictor for inference."""

from pathlib import Path
from typing import Any

import numpy as np
import structlog
import xgboost as xgb

from app.config import get_settings
from app.ml.embeddings import get_embedding_service
from app.models.news import NewsItem

logger = structlog.get_logger(__name__)
settings = get_settings()


class RLHFPredictor:
    """Predictor for RLHF-trained model."""

    def __init__(self, model: xgb.XGBRegressor | None = None) -> None:
        """Initialize the predictor.

        Args:
            model: Pre-loaded XGBoost model. If None, will try to load from disk.
        """
        self._model = model
        self._embedding_cache: dict[str, list[float]] = {}

        if self._model is None:
            self._load_latest_model()

    def _load_latest_model(self) -> bool:
        """Load the latest trained model."""
        import pickle

        model_path = settings.models_dir / "rlhf_model_latest.pkl"

        if not model_path.exists():
            logger.info("No trained model found")
            return False

        try:
            with open(model_path, "rb") as f:
                self._model = pickle.load(f)
            logger.info("Loaded RLHF model")
            return True
        except Exception as e:
            logger.error("Failed to load model", error=str(e))
            return False

    @property
    def is_ready(self) -> bool:
        """Check if predictor has a loaded model."""
        return self._model is not None

    def predict(self, item: NewsItem) -> float:
        """Predict user interest score for a news item.

        Args:
            item: The news item to score.

        Returns:
            Predicted score between 0 and 10.
        """
        if self._model is None:
            return 5.0  # Neutral score if no model

        try:
            features = self._extract_features_sync(item)
            features_array = np.array([features])

            # Predict (output is 0-1 from training normalization)
            prediction = self._model.predict(features_array)[0]

            # Map back to 0-10 scale
            score = float(prediction) * 10

            return max(0, min(10, score))

        except Exception as e:
            logger.warning("Prediction failed", error=str(e))
            return 5.0

    def predict_batch(self, items: list[NewsItem]) -> list[float]:
        """Predict scores for multiple items.

        Args:
            items: List of news items.

        Returns:
            List of predicted scores.
        """
        if self._model is None:
            return [5.0] * len(items)

        try:
            features = [self._extract_features_sync(item) for item in items]
            features_array = np.array(features)

            predictions = self._model.predict(features_array)

            # Map to 0-10 scale
            scores = [max(0, min(10, float(p) * 10)) for p in predictions]

            return scores

        except Exception as e:
            logger.warning("Batch prediction failed", error=str(e))
            return [5.0] * len(items)

    def _extract_features_sync(self, item: NewsItem) -> list[float]:
        """Extract features from a NewsItem (synchronous version for inference).

        Args:
            item: The news item.

        Returns:
            Feature vector.
        """
        features = []

        # Score features
        features.append(item.score)
        features.extend([
            item.score_breakdown.get("keyword", 0),
            item.score_breakdown.get("semantic", 0),
        ])

        # Source features (one-hot encoding)
        sources = ["hackernews", "github", "weibo", "rss", "cailian", "bloomberg", "reuters"]
        source_features = [1 if item.source == s else 0 for s in sources]
        features.extend(source_features)

        # Time features
        hour = item.collected_at.hour
        features.append(hour / 24)
        features.append(1 if item.collected_at.weekday() >= 5 else 0)

        # Language feature
        features.append(1 if item.language == "en" else 0)

        # Content length features
        title_len = len(item.title) if item.title else 0
        summary_len = len(item.summary) if item.summary else 0
        features.append(min(title_len / 200, 1))
        features.append(min(summary_len / 1000, 1))

        # Tag count
        features.append(min(len(item.tags) / 10, 1))

        # Extra metadata features
        extra = item.extra or {}
        features.append(min(extra.get("score", 0) / 500, 1))
        features.append(min(extra.get("comments", 0) / 200, 1))
        features.append(min(extra.get("rank", 50) / 50, 1))
        features.append(min(extra.get("stars_today", 0) / 500, 1))

        # Embedding features (zeros if not cached - async would be needed for full embedding)
        # For inference, we use a simplified feature set without embeddings
        # This is a trade-off for synchronous prediction
        features.extend([0.0] * 50)

        return features


# Global predictor instance
_predictor: RLHFPredictor | None = None


def get_predictor() -> RLHFPredictor:
    """Get the global predictor instance."""
    global _predictor
    if _predictor is None:
        _predictor = RLHFPredictor()
    return _predictor
