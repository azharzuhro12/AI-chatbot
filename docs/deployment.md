# Enterprise AI Chatbot — Deployment & Operations Guide

## 1. Containerized Architecture (Docker Compose)

The platform includes a complete production-ready Docker setup:
- `postgres`: PostgreSQL 16 with `pgvector` support (`pgvector/pgvector:pg16`).
- `redis`: Redis 7 Alpine for caching, rate limiting, and Celery task brokering.
- `backend`: FastAPI application server (`infrastructure/docker/Dockerfile.backend`).
- `worker`: Celery asynchronous background worker for document parsing and embedding (`infrastructure/docker/Dockerfile.backend`).
- `frontend`: Next.js standalone production server (`infrastructure/docker/Dockerfile.frontend`).
- `nginx`: Production reverse proxy (`infrastructure/nginx/nginx.conf`).

### Quick Start with Docker Compose
```bash
cp .env.example .env
docker compose up -d --build
```

---

## 2. Local / Hybrid Development Setup

When PostgreSQL and Redis are already running locally (or in Docker containers):

### Backend & Database Initialization
```bash
cd backend
alembic upgrade head
python -m app.core.seed
uvicorn app.main:app --host 0.0.0.0 --port 8040 --reload
```

### Frontend Server
```bash
cd frontend
npm install
npm run dev -- -p 3040
```

---

## 3. Health Checks & Monitoring
- **Liveness Probe**: `GET /health`
- **Deep Readiness Probe (DB + Vector Engine + Redis + LLM Provider)**: `GET /api/v1/health`

---

## 4. Database Backup & Recovery

### Automated Backup Command
```bash
pg_dump -h $POSTGRES_HOST -p $POSTGRES_PORT -U $POSTGRES_USER -Fc enterprise_chatbot_db > backup_$(date +%Y%m%d_%H%M%S).dump
```

### Restore Command
```bash
pg_restore -h $POSTGRES_HOST -p $POSTGRES_PORT -U $POSTGRES_USER -d enterprise_chatbot_db --clean backup.dump
```

