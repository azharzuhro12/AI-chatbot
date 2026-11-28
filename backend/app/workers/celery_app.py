import logging
from pathlib import Path
from celery import Celery
from sqlalchemy.orm import Session
from app.ai.embeddings import get_embedding_provider
from app.core.config import settings
from app.core.database import SessionLocal
from app.document_processing.parser import (
    chunk_document_pages,
    extract_pages_from_bytes,
)
from app.models.entities import Document, DocumentChunk, DocumentVersion, Organization

logger = logging.getLogger(__name__)

celery_app = Celery(
    "enterprise_ai_chatbot_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)


def process_document_ingestion_sync(db: Session, document_id: str) -> Document:
    """
    Executes the full document ingestion pipeline:
    1. Marks status = Processing
    2. Reads raw bytes from isolated tenant storage
    3. Extracts text and page map (PDF, DOCX, TXT, MD)
    4. Splits into page-aware semantic chunks using organization settings
    5. Generates 384-D normalized embeddings
    6. Removes any obsolete chunks for this document and persists new chunks
    7. Marks status = Indexed (or Failed with descriptive error_message)
    """
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise ValueError(f"Document {document_id} not found.")

    org = db.query(Organization).filter(Organization.id == doc.organization_id).first()
    chunk_size = org.chunk_size if org else 600
    chunk_overlap = org.chunk_overlap if org else 100

    doc.status = "Processing"
    doc.error_message = None
    db.commit()

    try:
        storage_file = Path(doc.storage_path)
        if not storage_file.exists():
            raise FileNotFoundError(f"Stored file not found at {doc.storage_path}")

        raw_bytes = storage_file.read_bytes()
        pages = extract_pages_from_bytes(raw_bytes, doc.file_extension)
        chunks_data = chunk_document_pages(
            pages=pages,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        if not chunks_data:
            raise ValueError("Document produced zero indexable text chunks.")

        embedder = get_embedding_provider()
        embeddings = embedder.embed_batch([c.content for c in chunks_data])

        latest_version = (
            db.query(DocumentVersion)
            .filter(
                DocumentVersion.document_id == doc.id,
                DocumentVersion.version_number == doc.current_version,
            )
            .first()
        )

        # Remove old chunks before inserting new version chunks
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
        db.flush()

        for c_data, vec in zip(chunks_data, embeddings):
            chunk_row = DocumentChunk(
                document_id=doc.id,
                document_version_id=latest_version.id if latest_version else None,
                organization_id=doc.organization_id,
                chunk_index=c_data.chunk_index,
                page_number=c_data.page_number,
                content=c_data.content,
                token_count=c_data.token_count,
                embedding=vec,
                metadata_json={
                    "filename": doc.filename,
                    "title": doc.title,
                    "category": doc.category,
                    "version": doc.current_version,
                    "page": c_data.page_number,
                },
            )
            db.add(chunk_row)

        doc.page_count = len(pages)
        doc.chunk_count = len(chunks_data)
        doc.status = "Indexed"
        doc.error_message = None
        db.commit()
        db.refresh(doc)
        return doc

    except Exception as exc:
        logger.warning("Document processing failed for %s: %s", document_id, exc)
        doc.status = "Failed"
        doc.error_message = str(exc)[:500]
        doc.chunk_count = 0
        db.commit()
        db.refresh(doc)
        return doc


@celery_app.task(name="workers.process_document_task")
def process_document_task(document_id: str) -> dict:
    db = SessionLocal()
    try:
        doc = process_document_ingestion_sync(db, document_id)
        return {"document_id": doc.id, "status": doc.status, "chunks": doc.chunk_count}
    finally:
        db.close()

