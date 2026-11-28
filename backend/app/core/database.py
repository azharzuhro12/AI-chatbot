import logging
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from app.core.config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

PGVECTOR_AVAILABLE = False


def check_pgvector_support() -> bool:
    global PGVECTOR_AVAILABLE
    if settings.DATABASE_URL.startswith("sqlite"):
        PGVECTOR_AVAILABLE = False
        return False
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        PGVECTOR_AVAILABLE = True
        logger.info("pgvector extension is active in PostgreSQL.")
    except Exception as exc:
        PGVECTOR_AVAILABLE = False
        logger.info(
            "pgvector C extension not installed on host Postgres (%s); using JSONB/Float-Array vector engine with exact cosine & hybrid BM25 retrieval.",
            str(exc).splitlines()[0] if str(exc) else "unavailable",
        )
    return PGVECTOR_AVAILABLE


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

