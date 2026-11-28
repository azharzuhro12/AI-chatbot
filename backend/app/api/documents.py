import os
import shutil
from pathlib import Path
from typing import List, Optional
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_context, require_company_admin
from app.document_processing.parser import (
    compute_sha256,
    validate_upload_file,
)
from app.models.entities import (
    Document,
    DocumentChunk,
    DocumentVersion,
    User,
)
from app.schemas.api_schemas import (
    DocumentChunkOut,
    DocumentDetailOut,
    DocumentOut,
    DocumentUpdateRequest,
    DocumentVersionOut,
)
from app.services.audit_service import record_audit_log
from app.workers.celery_app import process_document_ingestion_sync

router = APIRouter(prefix="/documents", tags=["Knowledge Base & Documents"])


def _to_doc_out(db: Session, doc: Document) -> DocumentOut:
    uploader = (
        db.query(User).filter(User.id == doc.uploaded_by_id).first()
        if doc.uploaded_by_id
        else None
    )
    return DocumentOut(
        id=doc.id,
        organization_id=doc.organization_id,
        title=doc.title,
        filename=doc.filename,
        file_extension=doc.file_extension,
        mime_type=doc.mime_type,
        file_size=doc.file_size,
        category=doc.category,
        status=doc.status,
        error_message=doc.error_message,
        current_version=doc.current_version,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        uploader_name=uploader.full_name if uploader else "System",
        uploader_email=uploader.email if uploader else None,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.post("/upload", response_model=List[DocumentOut], status_code=status.HTTP_201_CREATED)
async def upload_documents(
    request: Request,
    files: List[UploadFile] = File(...),
    category: str = Form(default="HR & People"),
    title: Optional[str] = Form(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    org = ctx.organization
    if not org:
        raise HTTPException(status_code=400, detail="No active organization context.")

    if not ctx.is_company_admin and not org.allow_employee_upload:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Company Administrators are permitted to upload documents in this organization.",
        )

    if not files:
        raise HTTPException(status_code=400, detail="No files provided for upload.")

    uploaded_docs: List[DocumentOut] = []

    for idx, up_file in enumerate(files):
        raw_bytes = await up_file.read()
        safe_filename, ext = validate_upload_file(up_file.filename or "document.txt", raw_bytes)
        checksum = compute_sha256(raw_bytes)
        doc_title = (
            title.strip()
            if (title and len(files) == 1)
            else Path(safe_filename).stem.replace("_", " ").replace("-", " ")
        )

        doc = Document(
            organization_id=org.id,
            uploaded_by_id=ctx.user.id,
            title=doc_title,
            filename=safe_filename,
            file_extension=ext,
            mime_type=up_file.content_type or "application/octet-stream",
            file_size=len(raw_bytes),
            storage_path="",
            category=category.strip() or "General",
            status="Pending",
            current_version=1,
        )
        db.add(doc)
        db.flush()

        org_dir = Path(settings.STORAGE_DIR) / org.id / doc.id
        org_dir.mkdir(parents=True, exist_ok=True)
        stored_path = org_dir / f"v1_{safe_filename}"
        stored_path.write_bytes(raw_bytes)

        doc.storage_path = str(stored_path)

        ver = DocumentVersion(
            document_id=doc.id,
            organization_id=org.id,
            version_number=1,
            filename=safe_filename,
            file_size=len(raw_bytes),
            storage_path=str(stored_path),
            checksum_sha256=checksum,
            uploaded_by_id=ctx.user.id,
            change_notes="Initial document upload",
        )
        db.add(ver)
        db.commit()

        # Execute ingestion & vector indexing
        doc = process_document_ingestion_sync(db, doc.id)

        record_audit_log(
            db=db,
            actor_email=ctx.user.email,
            action="document.upload",
            resource_type="document",
            organization_id=org.id,
            user_id=ctx.user.id,
            resource_id=doc.id,
            ip_address=request.client.host if request.client else "127.0.0.1",
            details={
                "filename": doc.filename,
                "category": doc.category,
                "status": doc.status,
                "chunks": doc.chunk_count,
            },
        )
        uploaded_docs.append(_to_doc_out(db, doc))

    return uploaded_docs


@router.get("", response_model=List[DocumentOut])
def list_documents(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    q = db.query(Document).filter(Document.organization_id == org_id)

    if search:
        like_pat = f"%{search.strip()}%"
        q = q.filter(
            (Document.title.ilike(like_pat)) | (Document.filename.ilike(like_pat))
        )
    if category and category != "ALL":
        q = q.filter(Document.category == category)
    if status_filter and status_filter != "ALL":
        q = q.filter(Document.status == status_filter)

    docs = q.order_by(Document.updated_at.desc()).offset(skip).limit(limit).all()
    return [_to_doc_out(db, d) for d in docs]


@router.get("/{document_id}", response_model=DocumentDetailOut)
def get_document_detail(
    document_id: str,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    doc = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.organization_id == org_id,
        )
        .first()
    )
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found in your organization.",
        )

    base = _to_doc_out(db, doc)
    versions = (
        db.query(DocumentVersion)
        .filter(DocumentVersion.document_id == doc.id)
        .order_by(DocumentVersion.version_number.desc())
        .all()
    )
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == doc.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )

    return DocumentDetailOut(
        **base.model_dump(),
        versions=[
            DocumentVersionOut(
                id=v.id,
                version_number=v.version_number,
                filename=v.filename,
                file_size=v.file_size,
                checksum_sha256=v.checksum_sha256,
                change_notes=v.change_notes,
                created_at=v.created_at,
            )
            for v in versions
        ],
        chunks=[
            DocumentChunkOut(
                id=c.id,
                chunk_index=c.chunk_index,
                page_number=c.page_number,
                content=c.content,
                token_count=c.token_count,
            )
            for c in chunks
        ],
    )


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(
    document_id: str,
    payload: DocumentUpdateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    doc = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.organization_id == org_id,
        )
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    changes = {}
    if payload.title is not None:
        doc.title = payload.title.strip()
        changes["title"] = doc.title
    if payload.category is not None:
        doc.category = payload.category.strip()
        changes["category"] = doc.category
    if payload.status is not None:
        doc.status = payload.status
        changes["status"] = doc.status

    db.commit()
    db.refresh(doc)

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="document.update",
        resource_type="document",
        organization_id=org_id,
        user_id=ctx.user.id,
        resource_id=doc.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details=changes,
    )
    return _to_doc_out(db, doc)


@router.post("/{document_id}/reprocess", response_model=DocumentOut)
def reprocess_document(
    document_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    doc = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.organization_id == org_id,
        )
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    doc = process_document_ingestion_sync(db, doc.id)
    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="document.reprocess",
        resource_type="document",
        organization_id=org_id,
        user_id=ctx.user.id,
        resource_id=doc.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details={"status": doc.status, "chunks": doc.chunk_count},
    )
    return _to_doc_out(db, doc)


@router.post("/{document_id}/replace", response_model=DocumentOut)
async def replace_document_version(
    document_id: str,
    request: Request,
    file: UploadFile = File(...),
    change_notes: Optional[str] = Form(default="Updated document version"),
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    doc = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.organization_id == org_id,
        )
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    raw_bytes = await file.read()
    safe_filename, ext = validate_upload_file(file.filename or doc.filename, raw_bytes)
    checksum = compute_sha256(raw_bytes)

    new_ver_num = doc.current_version + 1
    org_dir = Path(settings.STORAGE_DIR) / org_id / doc.id
    org_dir.mkdir(parents=True, exist_ok=True)
    stored_path = org_dir / f"v{new_ver_num}_{safe_filename}"
    stored_path.write_bytes(raw_bytes)

    doc.filename = safe_filename
    doc.file_extension = ext
    doc.mime_type = file.content_type or doc.mime_type
    doc.file_size = len(raw_bytes)
    doc.storage_path = str(stored_path)
    doc.current_version = new_ver_num

    ver = DocumentVersion(
        document_id=doc.id,
        organization_id=org_id,
        version_number=new_ver_num,
        filename=safe_filename,
        file_size=len(raw_bytes),
        storage_path=str(stored_path),
        checksum_sha256=checksum,
        uploaded_by_id=ctx.user.id,
        change_notes=change_notes,
    )
    db.add(ver)
    db.commit()

    # Re-index and purge obsolete chunks
    doc = process_document_ingestion_sync(db, doc.id)

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="document.replace_version",
        resource_type="document",
        organization_id=org_id,
        user_id=ctx.user.id,
        resource_id=doc.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details={"new_version": new_ver_num, "chunks": doc.chunk_count},
    )
    return _to_doc_out(db, doc)


@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    doc = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.organization_id == org_id,
        )
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    doc_title = doc.title
    doc_dir = Path(settings.STORAGE_DIR) / org_id / doc.id

    # Explicitly delete chunks and document (cascade handles versions and chunks)
    db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
    db.delete(doc)
    db.commit()

    if doc_dir.exists() and doc_dir.is_dir():
        shutil.rmtree(doc_dir, ignore_errors=True)

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="document.delete",
        resource_type="document",
        organization_id=org_id,
        user_id=ctx.user.id,
        resource_id=document_id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details={"deleted_title": doc_title},
    )
    return {"status": "ok", "message": f"Document '{doc_title}' and all its vector embeddings have been deleted."}

