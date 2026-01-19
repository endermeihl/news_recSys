"""FastAPI application entry point with lifecycle management."""

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.feedback import router as feedback_router
from app.api.news import router as news_router
from app.api.websocket import router as websocket_router
from app.config import get_settings
from app.db.database import init_db
from app.processing.pipeline import NewsPipeline

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)
settings = get_settings()

# Global pipeline instance
pipeline: NewsPipeline | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application lifecycle - startup and shutdown."""
    global pipeline

    logger.info("Starting news recommendation system...")

    # Ensure data directories exist
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.models_dir.mkdir(parents=True, exist_ok=True)

    # Initialize database
    await init_db()
    logger.info("Database initialized")

    # Initialize and start the news pipeline
    pipeline = NewsPipeline()
    await pipeline.start()
    logger.info("News pipeline started")

    yield

    # Shutdown
    logger.info("Shutting down...")
    if pipeline:
        await pipeline.stop()
    logger.info("Shutdown complete")


app = FastAPI(
    title="News RecSys",
    description="Real-time personalized news recommendation system with RLHF feedback loop",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware for local network access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for local network
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(news_router, prefix="/api/news", tags=["news"])
app.include_router(feedback_router, prefix="/api/feedback", tags=["feedback"])
app.include_router(websocket_router, tags=["websocket"])


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy", "version": "0.1.0"}


def get_pipeline() -> NewsPipeline:
    """Get the global pipeline instance."""
    if pipeline is None:
        raise RuntimeError("Pipeline not initialized")
    return pipeline


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
