# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**news_recSys** is a real-time personalized news recommendation and intelligence system. It combines AI-powered news filtering, a desktop dashboard interface, and RLHF (Reinforcement Learning from Human Feedback) for continuous improvement based on user interactions.

## Architecture

The system follows a four-tier modular architecture:

### Layer 1: Collection Layer (The Collector)
- Low-latency data acquisition from multiple sources
- Sources include: Cailian Finance API (WebSockets/Polling), Weibo Hot Trends, Bloomberg/Reuters via RSSHub, Hacker News, GitHub Trending
- Outputs unified JSON objects with standardized fields (id, source, timestamp, content, raw_priority)

### Layer 2: Processing Layer (The Brain)
- Python backend for data processing
- **Deduplication:** SimHash or Cosine Similarity
- **Scoring Engine:** Three-level hybrid model:
  - V1.0: Keyword matching against user whitelist
  - V2.0: Semantic matching using embeddings (text-embedding-3-small or bge-m3)
  - V3.0: LLM-based arbitration (Llama-3-8B or Gemini Flash)

### Layer 3: Display Layer (The Face)
- Desktop app using Tauri (Rust + React) or Electron
- Three interaction states: Monitor (ticker widget), Alert (popups for high-score items >8.0), Archive (sidebar timeline)
- Designed for secondary display with GlazeWM integration

### Layer 4: Feedback Loop (The Loop)
- RLHF implementation tracking user interactions
- Signals: popup close (-1), hover/read (+0.2), confirm/highlight (+1), auto-collapse (0), re-open from archive (+0.5)
- Daily model retraining using (news_vector, user_score) pairs with Logistic Regression or XGBoost

## Technology Stack

**Backend:**
- Python with FastAPI (WebSocket support)
- Embedding models: OpenAI text-embedding-3-small or local bge-m3
- ML models: Logistic Regression, XGBoost
- Database: SQLite for local user behavior tracking

**Frontend:**
- Tauri (Rust + React) or Electron
- Dark theme, cyberpunk aesthetic

**Data Transport:**
- WebSockets for real-time updates
- JSON serialization

## Project Status

Currently in design/architecture phase. Implementation should proceed in order:
1. Python backend (data collection and scoring engine)
2. Frontend desktop app (Tauri/Electron)
3. ML model training and feedback loop
