"""Scheduler for periodic RLHF model retraining."""

import asyncio
from datetime import datetime

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import get_settings
from app.ml.trainer import RLHFTrainer
from app.ml.predictor import get_predictor

logger = structlog.get_logger(__name__)
settings = get_settings()


class TrainingScheduler:
    """Scheduler for periodic RLHF model retraining."""

    def __init__(self) -> None:
        """Initialize the scheduler."""
        self._scheduler = AsyncIOScheduler()
        self._trainer = RLHFTrainer()
        self._is_training = False

    async def _run_training(self) -> None:
        """Run the training job."""
        if self._is_training:
            logger.warning("Training already in progress, skipping")
            return

        self._is_training = True
        logger.info("Starting scheduled RLHF training")

        try:
            metrics = await self._trainer.train()
            logger.info("Scheduled training completed", **metrics)

            # Reload predictor with new model
            predictor = get_predictor()
            predictor._load_latest_model()
            logger.info("Predictor model reloaded")

        except Exception as e:
            logger.error("Scheduled training failed", error=str(e))
        finally:
            self._is_training = False

    def start(self) -> None:
        """Start the scheduler."""
        # Schedule daily training at configured hour (default 3 AM)
        trigger = CronTrigger(hour=settings.rlhf_retrain_hour, minute=0)

        self._scheduler.add_job(
            self._run_training,
            trigger=trigger,
            id="rlhf_training",
            name="RLHF Daily Training",
            replace_existing=True,
        )

        self._scheduler.start()
        logger.info(
            "Training scheduler started",
            train_hour=settings.rlhf_retrain_hour,
        )

    def stop(self) -> None:
        """Stop the scheduler."""
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            logger.info("Training scheduler stopped")

    async def trigger_training(self) -> dict:
        """Manually trigger a training run.

        Returns:
            Training metrics or error info.
        """
        if self._is_training:
            return {"status": "error", "message": "Training already in progress"}

        try:
            await self._run_training()
            return {"status": "ok", "message": "Training completed"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    @property
    def is_training(self) -> bool:
        """Check if training is in progress."""
        return self._is_training

    def get_next_training_time(self) -> datetime | None:
        """Get the next scheduled training time."""
        job = self._scheduler.get_job("rlhf_training")
        if job:
            return job.next_run_time
        return None


# Global scheduler instance
_scheduler: TrainingScheduler | None = None


def get_scheduler() -> TrainingScheduler:
    """Get the global scheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = TrainingScheduler()
    return _scheduler
