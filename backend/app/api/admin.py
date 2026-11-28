from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.api.auth import ensure_default_roles, slugify_org
from app.core.database import get_db
from app.core.deps import (
    AuthContext,
    get_current_context,
    require_company_admin,
    require_super_admin,
)
from app.core.security import hash_password
from app.models.entities import (
    AuditLog,
    Conversation,
    Document,
    DocumentChunk,
    Feedback,
    Message,
    MessageSource,
    Organization,
    OrganizationMember,
    User,
)
from app.schemas.api_schemas import (
    AuditLogOut,
    FeedbackCreateRequest,
    FeedbackOut,
    OrganizationOut,
    SuperAdminOrgCreateRequest,
    SuperAdminOrgUpdateRequest,
)
from app.services.audit_service import record_audit_log

router = APIRouter(tags=["Feedback, Admin Analytics & Super Admin"])


# ==============================================================================
# FEEDBACK ENDPOINTS
# ==============================================================================
@router.post("/feedback", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    msg = (
        db.query(Message)
        .filter(
            Message.id == payload.message_id,
            Message.organization_id == org_id,
        )
        .first()
    )
    if not msg:
        raise HTTPException(status_code=404, detail="Target message not found in your organization.")

    conv = db.query(Conversation).filter(Conversation.id == msg.conversation_id).first()
    if not conv or conv.user_id != ctx.user.id:
        raise HTTPException(status_code=403, detail="You can only submit feedback on your own conversations.")

    existing = (
        db.query(Feedback)
        .filter(
            Feedback.message_id == msg.id,
            Feedback.user_id == ctx.user.id,
        )
        .first()
    )
    if existing:
        existing.rating = payload.rating
        existing.comment = payload.comment
        db.commit()
        db.refresh(existing)
        fb = existing
    else:
        fb = Feedback(
            organization_id=org_id,
            user_id=ctx.user.id,
            conversation_id=msg.conversation_id,
            message_id=msg.id,
            rating=payload.rating,
            comment=payload.comment,
        )
        db.add(fb)
        db.commit()
        db.refresh(fb)

    return FeedbackOut(
        id=fb.id,
        organization_id=fb.organization_id,
        user_id=fb.user_id,
        user_email=ctx.user.email,
        user_name=ctx.user.full_name,
        conversation_id=fb.conversation_id,
        message_id=fb.message_id,
        question_preview=conv.title,
        answer_preview=msg.content[:220],
        rating=fb.rating,
        comment=fb.comment,
        created_at=fb.created_at,
    )


@router.get("/admin/feedback", response_model=List[FeedbackOut])
def list_organization_feedback(
    rating: Optional[str] = Query(default=None),
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    q = db.query(Feedback).filter(Feedback.organization_id == org_id)
    if rating in ("positive", "negative"):
        q = q.filter(Feedback.rating == rating)

    items = q.order_by(Feedback.created_at.desc()).limit(100).all()
    results: List[FeedbackOut] = []
    for fb in items:
        u = db.query(User).filter(User.id == fb.user_id).first()
        msg = db.query(Message).filter(Message.id == fb.message_id).first()
        conv = db.query(Conversation).filter(Conversation.id == fb.conversation_id).first()
        results.append(
            FeedbackOut(
                id=fb.id,
                organization_id=fb.organization_id,
                user_id=fb.user_id,
                user_email=u.email if u else "unknown@company.com",
                user_name=u.full_name if u else "Employee",
                conversation_id=fb.conversation_id,
                message_id=fb.message_id,
                question_preview=conv.title if conv else "Question",
                answer_preview=(msg.content[:240] if msg else ""),
                rating=fb.rating,
                comment=fb.comment,
                created_at=fb.created_at,
            )
        )
    return results


# ==============================================================================
# ADMIN ANALYTICS & AUDIT LOG ENDPOINTS (100% REAL DATABASE QUERIES)
# ==============================================================================
@router.get("/admin/analytics/overview")
def get_admin_analytics_overview(
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id

    total_employees = (
        db.query(func.count(OrganizationMember.id))
        .filter(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.is_active.is_(True),
        )
        .scalar()
        or 0
    )
    total_documents = (
        db.query(func.count(Document.id))
        .filter(Document.organization_id == org_id)
        .scalar()
        or 0
    )
    indexed_documents = (
        db.query(func.count(Document.id))
        .filter(
            Document.organization_id == org_id,
            Document.status == "Indexed",
        )
        .scalar()
        or 0
    )
    failed_documents = (
        db.query(func.count(Document.id))
        .filter(
            Document.organization_id == org_id,
            Document.status == "Failed",
        )
        .scalar()
        or 0
    )
    total_chunks = (
        db.query(func.count(DocumentChunk.id))
        .filter(DocumentChunk.organization_id == org_id)
        .scalar()
        or 0
    )
    total_conversations = (
        db.query(func.count(Conversation.id))
        .filter(Conversation.organization_id == org_id)
        .scalar()
        or 0
    )
    total_questions = (
        db.query(func.count(Message.id))
        .filter(
            Message.organization_id == org_id,
            Message.role == "user",
        )
        .scalar()
        or 0
    )
    assistant_msgs = (
        db.query(Message)
        .filter(
            Message.organization_id == org_id,
            Message.role == "assistant",
        )
        .all()
    )
    grounded_count = sum(1 for m in assistant_msgs if m.is_grounded)
    grounded_rate = (
        round((grounded_count / len(assistant_msgs)) * 100, 1)
        if assistant_msgs
        else 100.0
    )
    avg_latency_ms = (
        int(round(sum(m.latency_ms for m in assistant_msgs) / len(assistant_msgs)))
        if assistant_msgs
        else 0
    )

    pos_fb = (
        db.query(func.count(Feedback.id))
        .filter(Feedback.organization_id == org_id, Feedback.rating == "positive")
        .scalar()
        or 0
    )
    neg_fb = (
        db.query(func.count(Feedback.id))
        .filter(Feedback.organization_id == org_id, Feedback.rating == "negative")
        .scalar()
        or 0
    )
    total_fb = pos_fb + neg_fb
    satisfaction_rate = round((pos_fb / total_fb) * 100, 1) if total_fb > 0 else 100.0

    return {
        "organization_id": org_id,
        "organization_name": ctx.organization.name if ctx.organization else "",
        "total_employees": total_employees,
        "total_documents": total_documents,
        "indexed_documents": indexed_documents,
        "failed_documents": failed_documents,
        "total_chunks": total_chunks,
        "total_conversations": total_conversations,
        "total_questions": total_questions,
        "grounded_answer_rate": grounded_rate,
        "avg_latency_ms": avg_latency_ms,
        "positive_feedback": pos_fb,
        "negative_feedback": neg_fb,
        "satisfaction_rate": satisfaction_rate,
    }


@router.get("/admin/analytics/usage")
def get_admin_analytics_usage(
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    user_messages = (
        db.query(Message)
        .filter(
            Message.organization_id == org_id,
            Message.role == "user",
        )
        .order_by(Message.created_at.desc())
        .all()
    )

    # Daily usage over last 7 days
    now = datetime.now(timezone.utc)
    daily_counts = {}
    for i in range(6, -1, -1):
        d_str = (now - timedelta(days=i)).strftime("%Y-%m-%d")
        daily_counts[d_str] = 0

    question_counter: Counter[str] = Counter()
    user_activity_counter: Counter[str] = Counter()

    for m in user_messages:
        d_key = m.created_at.strftime("%Y-%m-%d") if m.created_at else now.strftime("%Y-%m-%d")
        if d_key in daily_counts:
            daily_counts[d_key] += 1
        q_text = m.content.strip()
        if q_text:
            question_counter[q_text] += 1
        if m.user_id:
            user_activity_counter[m.user_id] += 1

    top_questions = [
        {"question": q, "count": count}
        for q, count in question_counter.most_common(8)
    ]

    user_activity = []
    for uid, count in user_activity_counter.most_common(10):
        u = db.query(User).filter(User.id == uid).first()
        if u:
            user_activity.append(
                {
                    "user_id": u.id,
                    "full_name": u.full_name,
                    "email": u.email,
                    "questions_asked": count,
                }
            )

    pos_fb = (
        db.query(func.count(Feedback.id))
        .filter(Feedback.organization_id == org_id, Feedback.rating == "positive")
        .scalar()
        or 0
    )
    neg_fb = (
        db.query(func.count(Feedback.id))
        .filter(Feedback.organization_id == org_id, Feedback.rating == "negative")
        .scalar()
        or 0
    )

    return {
        "daily_chat_usage": [
            {"date": d, "questions": c} for d, c in daily_counts.items()
        ],
        "most_frequently_asked_questions": top_questions,
        "user_activity": user_activity,
        "feedback_distribution": {
            "positive": pos_fb,
            "negative": neg_fb,
        },
    }


@router.get("/admin/analytics/documents")
def get_admin_analytics_documents(
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    docs = db.query(Document).filter(Document.organization_id == org_id).all()

    citation_rows = (
        db.query(MessageSource.document_id, func.count(MessageSource.id))
        .join(Message, Message.id == MessageSource.message_id)
        .filter(Message.organization_id == org_id)
        .group_by(MessageSource.document_id)
        .all()
    )
    citation_map = {doc_id: cnt for doc_id, cnt in citation_rows if doc_id}

    doc_usage = []
    category_counts: Counter[str] = Counter()
    total_storage_bytes = 0

    for d in docs:
        category_counts[d.category] += 1
        total_storage_bytes += d.file_size or 0
        doc_usage.append(
            {
                "document_id": d.id,
                "title": d.title,
                "filename": d.filename,
                "category": d.category,
                "status": d.status,
                "chunk_count": d.chunk_count,
                "page_count": d.page_count,
                "times_cited": citation_map.get(d.id, 0),
                "file_size": d.file_size,
            }
        )

    doc_usage.sort(key=lambda x: x["times_cited"], reverse=True)

    return {
        "documents": doc_usage,
        "category_breakdown": [
            {"category": cat, "count": cnt} for cat, cnt in category_counts.items()
        ],
        "total_storage_bytes": total_storage_bytes,
    }


@router.get("/admin/audit-logs", response_model=List[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=60, ge=1, le=200),
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    return (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )


# ==============================================================================
# SUPER ADMIN PLATFORM ENDPOINTS (TENANT PRIVACY PRESERVED)
# ==============================================================================
@router.get("/super-admin/overview")
def get_super_admin_overview(
    ctx: AuthContext = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    orgs = db.query(Organization).order_by(Organization.created_at.desc()).all()
    total_users = db.query(func.count(User.id)).scalar() or 0
    total_docs = db.query(func.count(Document.id)).scalar() or 0
    total_convs = db.query(func.count(Conversation.id)).scalar() or 0
    total_msgs = db.query(func.count(Message.id)).scalar() or 0

    org_summaries = []
    for o in orgs:
        m_cnt = (
            db.query(func.count(OrganizationMember.id))
            .filter(OrganizationMember.organization_id == o.id)
            .scalar()
            or 0
        )
        d_cnt = (
            db.query(func.count(Document.id))
            .filter(Document.organization_id == o.id)
            .scalar()
            or 0
        )
        q_cnt = (
            db.query(func.count(Message.id))
            .filter(Message.organization_id == o.id, Message.role == "user")
            .scalar()
            or 0
        )
        org_summaries.append(
            {
                "id": o.id,
                "name": o.name,
                "slug": o.slug,
                "domain": o.domain,
                "industry": o.industry,
                "plan": o.plan,
                "is_active": o.is_active,
                "member_count": m_cnt,
                "document_count": d_cnt,
                "question_count": q_cnt,
                "created_at": o.created_at,
            }
        )

    return {
        "total_organizations": len(orgs),
        "active_organizations": sum(1 for o in orgs if o.is_active),
        "total_platform_users": total_users,
        "total_platform_documents": total_docs,
        "total_platform_conversations": total_convs,
        "total_platform_messages": total_msgs,
        "organizations": org_summaries,
    }


@router.post("/super-admin/organizations", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
def super_admin_create_organization(
    payload: SuperAdminOrgCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    roles_map = ensure_default_roles(db)
    base_slug = slugify_org(payload.name)
    slug = base_slug
    idx = 1
    while db.query(Organization).filter(Organization.slug == slug).first():
        idx += 1
        slug = f"{base_slug}-{idx}"

    org = Organization(
        name=payload.name.strip(),
        slug=slug,
        domain=payload.domain,
        industry=payload.industry,
        plan=payload.plan,
        is_active=True,
    )
    db.add(org)
    db.flush()

    admin_email = payload.admin_email.strip().lower()
    admin_user = db.query(User).filter(User.email == admin_email).first()
    if not admin_user:
        admin_user = User(
            email=admin_email,
            full_name=payload.admin_name.strip(),
            password_hash=hash_password(payload.admin_password),
            is_active=True,
            is_super_admin=False,
        )
        db.add(admin_user)
        db.flush()

    mem = OrganizationMember(
        organization_id=org.id,
        user_id=admin_user.id,
        role_id=roles_map["COMPANY_ADMIN"].id,
        department="Executive & IT",
        job_title="Company Administrator",
        is_active=True,
    )
    db.add(mem)
    db.commit()
    db.refresh(org)

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="super_admin.organization_create",
        resource_type="organization",
        organization_id=org.id,
        user_id=ctx.user.id,
        resource_id=org.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details={"name": org.name, "admin_email": admin_email, "plan": org.plan},
    )
    return org


@router.patch("/super-admin/organizations/{org_id}", response_model=OrganizationOut)
def super_admin_update_organization(
    org_id: str,
    payload: SuperAdminOrgUpdateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found.")

    changes = {}
    if payload.is_active is not None:
        org.is_active = payload.is_active
        changes["is_active"] = payload.is_active
    if payload.plan is not None:
        org.plan = payload.plan
        changes["plan"] = payload.plan

    db.commit()
    db.refresh(org)

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="super_admin.organization_update",
        resource_type="organization",
        organization_id=org.id,
        user_id=ctx.user.id,
        resource_id=org.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details=changes,
    )
    return org

