# Signal Stack Intelligence Engine

Local-first market intelligence, competitive monitoring, internal file ingestion, and automated Monday Morning Brief generation.

## Architecture
- **Backend:** FastAPI, async SQLAlchemy (SQLite), `APScheduler` (`Weekly_Brief` and `Monthly_Audit` jobs)
- **Frontend:** Next.js (Turbopack), Tailwind CSS, 10-section Monday Morning Brief dashboard

## Core Capabilities
- Multi-company onboarding with initial research extraction (facts vs. assumptions/limitations)
- Adaptive 10-question interview with skip and follow-up support
- 4-category Signal Stack (`Customers`, `Competitors`, `Market`, `Internal`) with custom source CRUD and `.csv`, `.xlsx`, `.pdf`, and `.txt` ingestion
- Signal scoring, deduplication, and 10-section Monday Morning Brief synthesis

## Local Setup
1. Start backend (`http://127.0.0.1:8000`) from `backend/` using your Python virtual environment and `uvicorn`.
2. Start frontend (`http://localhost:3000`) from `frontend/` with `npm install` and `npm run dev`.
