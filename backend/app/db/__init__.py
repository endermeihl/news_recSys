"""Database module."""

from app.db.database import get_db, init_db
from app.db.models import FeedbackRecord, NewsRecord

__all__ = ["get_db", "init_db", "NewsRecord", "FeedbackRecord"]
