"""RLHF trainer using XGBoost for learning user preferences."""

import json
import pickle
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import structlog
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.database import async_session_factory
from app.db.models import FeedbackRecord, NewsRecord, TrainingRun
from app.ml.embeddings import get_embedding_service

logger = structlog.get_logger(__name__)
settings = get_settings()


class RLHFTrainer:
    """RLHF trainer using XGBoost for personalized scoring."""

    def __init__(self) -> None:
        """Initialize the trainer."""
        self.models_dir = settings.models_dir
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self._model: xgb.XGBRegressor | None = None

    async def prepare_training_data(
        self,
        days: int = 7,
    ) -> tuple[np.ndarray, np.ndarray] | None:
        """Prepare training data from feedback records.

        Args:
            days: Number of days of feedback to include.

        Returns:
            Tuple of (features, labels) or None if insufficient data.
        """
        async with async_session_factory() as session:
            cutoff = datetime.utcnow() - timedelta(days=days)

            # Get feedback records with associated news items
            result = await session.execute(
                select(FeedbackRecord, NewsRecord)
                .join(NewsRecord, FeedbackRecord.news_id == NewsRecord.id)
                .where(FeedbackRecord.timestamp >= cutoff)
            )
            records = result.all()

            if len(records) < settings.rlhf_min_samples:
                logger.warning(
                    "Insufficient training samples",
                    count=len(records),
                    required=settings.rlhf_min_samples,
                )
                return None

            logger.info("Preparing training data", samples=len(records))

            features = []
            labels = []

            embedding_service = get_embedding_service()

            for feedback, news in records:
                # Build feature vector
                feature = await self._extract_features(news, embedding_service)
                features.append(feature)

                # Label is the feedback weight (normalized to 0-1 for regression)
                # Weight ranges from -1 to 1, we map to 0-1
                label = (feedback.weight + 1) / 2
                labels.append(label)

            return np.array(features), np.array(labels)

    async def _extract_features(
        self,
        news: NewsRecord,
        embedding_service: Any,
    ) -> list[float]:
        """Extract features from a news record.

        Args:
            news: The news record.
            embedding_service: Embedding service for text features.

        Returns:
            Feature vector.
        """
        features = []

        # Score features
        features.append(news.score)
        features.extend([
            news.score_breakdown.get("keyword", 0),
            news.score_breakdown.get("semantic", 0),
        ])

        # Source features (one-hot encoding)
        sources = ["hackernews", "github", "weibo", "rss", "cailian", "bloomberg", "reuters"]
        source_features = [1 if news.source == s else 0 for s in sources]
        features.extend(source_features)

        # Time features
        hour = news.collected_at.hour
        features.append(hour / 24)  # Normalized hour
        features.append(1 if news.collected_at.weekday() >= 5 else 0)  # Weekend

        # Language feature
        features.append(1 if news.language == "en" else 0)

        # Content length features
        title_len = len(news.title) if news.title else 0
        summary_len = len(news.summary) if news.summary else 0
        features.append(min(title_len / 200, 1))  # Normalized
        features.append(min(summary_len / 1000, 1))

        # Tag count
        features.append(min(len(news.tags) / 10, 1))

        # Extra metadata features
        extra = news.extra or {}
        features.append(min(extra.get("score", 0) / 500, 1))  # HN score
        features.append(min(extra.get("comments", 0) / 200, 1))  # HN comments
        features.append(min(extra.get("rank", 50) / 50, 1))  # Weibo rank
        features.append(min(extra.get("stars_today", 0) / 500, 1))  # GitHub stars

        # Embedding features (reduced dimensionality)
        if news.embedding:
            # Use first 50 dimensions of embedding
            emb = news.embedding[:50]
            features.extend(emb)
        else:
            # Get embedding
            text = news.title + (" " + news.summary if news.summary else "")
            full_emb = await embedding_service.get_embedding(text)
            features.extend(full_emb[:50])

        return features

    async def train(self) -> dict[str, Any]:
        """Train the RLHF model.

        Returns:
            Training metrics.
        """
        logger.info("Starting RLHF training...")

        # Record training run
        async with async_session_factory() as session:
            training_run = TrainingRun(
                started_at=datetime.utcnow(),
                status="running",
            )
            session.add(training_run)
            await session.commit()
            run_id = training_run.id

        try:
            # Prepare data
            data = await self.prepare_training_data()
            if data is None:
                raise ValueError("Insufficient training data")

            X, y = data

            # Split data
            X_train, X_val, y_train, y_val = train_test_split(
                X, y, test_size=0.2, random_state=42
            )

            # Train XGBoost model
            self._model = xgb.XGBRegressor(
                n_estimators=100,
                max_depth=6,
                learning_rate=0.1,
                subsample=0.8,
                colsample_bytree=0.8,
                random_state=42,
                objective="reg:squarederror",
            )

            self._model.fit(
                X_train,
                y_train,
                eval_set=[(X_val, y_val)],
                verbose=False,
            )

            # Evaluate
            train_pred = self._model.predict(X_train)
            val_pred = self._model.predict(X_val)

            train_mse = float(np.mean((train_pred - y_train) ** 2))
            val_mse = float(np.mean((val_pred - y_val) ** 2))

            # Save model
            model_path = self.models_dir / f"rlhf_model_{run_id}.pkl"
            with open(model_path, "wb") as f:
                pickle.dump(self._model, f)

            # Also save as "latest"
            latest_path = self.models_dir / "rlhf_model_latest.pkl"
            with open(latest_path, "wb") as f:
                pickle.dump(self._model, f)

            metrics = {
                "train_mse": train_mse,
                "val_mse": val_mse,
                "train_samples": len(X_train),
                "val_samples": len(X_val),
                "feature_dim": X.shape[1],
            }

            # Update training run
            async with async_session_factory() as session:
                result = await session.execute(
                    select(TrainingRun).where(TrainingRun.id == run_id)
                )
                run = result.scalar_one()
                run.completed_at = datetime.utcnow()
                run.samples_count = len(X)
                run.metrics = metrics
                run.model_path = str(model_path)
                run.status = "completed"
                await session.commit()

            logger.info("RLHF training completed", **metrics)
            return metrics

        except Exception as e:
            logger.error("RLHF training failed", error=str(e))

            # Update training run
            async with async_session_factory() as session:
                result = await session.execute(
                    select(TrainingRun).where(TrainingRun.id == run_id)
                )
                run = result.scalar_one()
                run.completed_at = datetime.utcnow()
                run.status = "failed"
                run.error_message = str(e)
                await session.commit()

            raise

    def load_model(self, path: Path | None = None) -> bool:
        """Load a trained model from disk.

        Args:
            path: Model path. If None, loads the latest model.

        Returns:
            True if model was loaded successfully.
        """
        if path is None:
            path = self.models_dir / "rlhf_model_latest.pkl"

        if not path.exists():
            logger.warning("Model not found", path=str(path))
            return False

        try:
            with open(path, "rb") as f:
                self._model = pickle.load(f)
            logger.info("Model loaded", path=str(path))
            return True
        except Exception as e:
            logger.error("Failed to load model", error=str(e))
            return False

    @property
    def model(self) -> xgb.XGBRegressor | None:
        """Get the trained model."""
        return self._model
