import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import (
    AuthContext,
    get_chat_context_or_guest,
    require_company_admin,
)
from app.core.rate_limit import enforce_rate_limit
from app.document_processing.parser import compute_sha256
from app.models.entities import (
    Conversation,
    Document,
    DocumentVersion,
    EscalationTicket,
    Feedback,
    Message,
    MessageSource,
)
from app.rag.engine import execute_rag_pipeline
from app.schemas.api_schemas import (
    ChatRequest,
    ChatResponse,
    ConversationCreateRequest,
    ConversationDetailOut,
    ConversationOut,
    ConversationUpdateRequest,
    EscalationCreateRequest,
    EscalationOut,
    EscalationResolveRequest,
    MessageOut,
    SourceCitationOut,
)
from app.services.audit_service import record_audit_log
from app.workers.celery_app import process_document_ingestion_sync

router = APIRouter(tags=["AI Chat, Conversations & Human Escalation"])


def _generate_conversation_title(question: str) -> str:
    cleaned = " ".join(question.strip().split())
    if len(cleaned) <= 52:
        return cleaned
    return cleaned[:49].rstrip() + "..."


def _detect_recommended_pic(question: str) -> str:
    q = question.lower()
    if any(k in q for k in ("reimburse", "klaim", "biaya", "uang", "gaji", "payroll", "finance", "dinas", "hotel")):
        return "PIC Finance & Payroll (finance-helpdesk@nusantaratech.co.id)"
    if any(k in q for k in ("laptop", "vpn", "password", "mfa", "it", "akun", "server", "wifi", "keamanan")):
        return "PIC IT Support & Security (it-helpdesk@nusantaratech.co.id)"
    return "PIC HR & People Operations (hr-helpdesk@nusantaratech.co.id)"


def _to_message_out(db: Session, msg: Message, current_user_id: str) -> MessageOut:
    sources = (
        db.query(MessageSource)
        .filter(MessageSource.message_id == msg.id)
        .order_by(MessageSource.rank_order.asc())
        .all()
    )
    fb = (
        db.query(Feedback)
        .filter(
            Feedback.message_id == msg.id,
            Feedback.user_id == current_user_id,
        )
        .first()
    )
    needs_escalation = False
    reason = None
    if msg.role == "assistant":
        if not msg.is_grounded or len(sources) == 0:
            needs_escalation = True
            reason = "Topik ini belum tercatat di dokumen sumber perusahaan. Teruskan ke PIC/Tim terkait untuk mendapatkan jawaban resmi."
        elif msg.confidence_score < 0.38:
            needs_escalation = True
            reason = f"Tingkat keyakinan dokumen cukup rendah ({int(round(msg.confidence_score * 100))}%). Disarankan konfirmasi langsung ke PIC terkait."

    return MessageOut(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=msg.role,
        content=msg.content,
        is_grounded=msg.is_grounded,
        confidence_score=msg.confidence_score,
        needs_human_escalation=needs_escalation,
        escalation_reason=reason,
        llm_provider=msg.llm_provider,
        llm_model=msg.llm_model,
        latency_ms=msg.latency_ms,
        sources=[
            SourceCitationOut(
                id=s.id,
                document_id=s.document_id,
                chunk_id=s.chunk_id,
                document_name=s.document_name,
                category=s.category,
                page_number=s.page_number,
                excerpt=s.excerpt,
                similarity_score=s.similarity_score,
                rank_order=s.rank_order,
            )
            for s in sources
        ],
        user_feedback=fb.rating if fb else None,
        created_at=msg.created_at,
    )


def _to_conversation_out(db: Session, conv: Conversation) -> ConversationOut:
    msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.created_at.desc())
        .all()
    )
    last_preview = msgs[0].content[:100] if msgs else None
    return ConversationOut(
        id=conv.id,
        organization_id=conv.organization_id,
        user_id=conv.user_id,
        title=conv.title,
        is_archived=conv.is_archived,
        message_count=len(msgs),
        last_message_preview=last_preview,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.get("/conversations", response_model=List[ConversationOut])
def list_conversations(
    search: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    ctx: AuthContext = Depends(get_chat_context_or_guest),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    q = db.query(Conversation).filter(
        Conversation.organization_id == org_id,
        Conversation.user_id == ctx.user.id,
    )
    if search:
        q = q.filter(Conversation.title.ilike(f"%{search.strip()}%"))

    convs = q.order_by(Conversation.updated_at.desc()).offset(skip).limit(limit).all()
    return [_to_conversation_out(db, c) for c in convs]


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreateRequest,
    ctx: AuthContext = Depends(get_chat_context_or_guest),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    conv = Conversation(
        organization_id=org_id,
        user_id=ctx.user.id,
        title=(payload.title or "New Conversation").strip() or "New Conversation",
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return _to_conversation_out(db, conv)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation_detail(
    conversation_id: str,
    ctx: AuthContext = Depends(get_chat_context_or_guest),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.organization_id == org_id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if conv.user_id != ctx.user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view another user's private conversation.",
        )

    base = _to_conversation_out(db, conv)
    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.created_at.asc())
        .all()
    )
    return ConversationDetailOut(
        **base.model_dump(),
        messages=[_to_message_out(db, m, ctx.user.id) for m in messages],
    )


@router.patch("/conversations/{conversation_id}", response_model=ConversationOut)
def update_conversation(
    conversation_id: str,
    payload: ConversationUpdateRequest,
    ctx: AuthContext = Depends(get_chat_context_or_guest),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.organization_id == org_id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if conv.user_id != ctx.user.id:
        raise HTTPException(status_code=403, detail="Cannot modify another user's conversation.")

    if payload.title is not None:
        conv.title = payload.title.strip()
    if payload.is_archived is not None:
        conv.is_archived = payload.is_archived

    conv.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conv)
    return _to_conversation_out(db, conv)


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    ctx: AuthContext = Depends(get_chat_context_or_guest),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.organization_id == org_id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if conv.user_id != ctx.user.id:
        raise HTTPException(status_code=403, detail="Cannot delete another user's conversation.")

    db.delete(conv)
    db.commit()
    return {"status": "ok", "message": "Conversation deleted."}


@router.post("/chat", response_model=ChatResponse)
def send_chat_message(
    payload: ChatRequest,
    request: Request,
    ctx: AuthContext = Depends(get_chat_context_or_guest),
    db: Session = Depends(get_db),
):
    enforce_rate_limit(request, scope="chat_query", max_requests=45, window_seconds=60)
    org = ctx.organization
    if not org:
        raise HTTPException(status_code=400, detail="No active organization workspace.")

    conv: Optional[Conversation] = None
    if payload.conversation_id:
        conv = (
            db.query(Conversation)
            .filter(
                Conversation.id == payload.conversation_id,
                Conversation.organization_id == org.id,
            )
            .first()
        )
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        if conv.user_id != ctx.user.id:
            raise HTTPException(
                status_code=403,
                detail="Cannot post messages into another user's conversation.",
            )
    else:
        conv = Conversation(
            organization_id=org.id,
            user_id=ctx.user.id,
            title=_generate_conversation_title(payload.question),
        )
        db.add(conv)
        db.flush()

    if conv.title == "New Conversation":
        conv.title = _generate_conversation_title(payload.question)

    user_msg = Message(
        conversation_id=conv.id,
        organization_id=org.id,
        user_id=ctx.user.id,
        role="user",
        content=payload.question.strip(),
        is_grounded=True,
        confidence_score=1.0,
    )
    db.add(user_msg)
    db.flush()

    prior_msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id, Message.id != user_msg.id)
        .order_by(Message.created_at.desc())
        .limit(6)
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in reversed(prior_msgs)]

    rag_res = execute_rag_pipeline(
        db=db,
        organization=org,
        question=payload.question.strip(),
        category_filter=payload.category_filter,
        top_k_override=payload.top_k,
        history=history,
    )

    assistant_msg = Message(
        conversation_id=conv.id,
        organization_id=org.id,
        user_id=None,
        role="assistant",
        content=rag_res.answer,
        is_grounded=rag_res.is_grounded,
        confidence_score=rag_res.confidence_score,
        llm_provider=rag_res.llm_provider,
        llm_model=rag_res.llm_model,
        latency_ms=rag_res.latency_ms,
        prompt_tokens=rag_res.prompt_tokens,
        completion_tokens=rag_res.completion_tokens,
    )
    db.add(assistant_msg)
    db.flush()

    for rank_idx, src in enumerate(rag_res.sources, start=1):
        ms = MessageSource(
            message_id=assistant_msg.id,
            document_id=src.document_id,
            chunk_id=src.chunk_id,
            document_name=src.document_name,
            category=src.category,
            page_number=src.page_number,
            excerpt=src.content[:650],
            similarity_score=src.similarity_score,
            rank_order=rank_idx,
        )
        db.add(ms)

    conv.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatResponse(
        conversation_id=conv.id,
        conversation_title=conv.title,
        user_message=_to_message_out(db, user_msg, ctx.user.id),
        assistant_message=_to_message_out(db, assistant_msg, ctx.user.id),
    )


@router.post("/chat/stream")
def stream_chat_message(
    payload: ChatRequest,
    request: Request,
    ctx: AuthContext = Depends(get_chat_context_or_guest),
    db: Session = Depends(get_db),
):
    chat_resp = send_chat_message(payload=payload, request=request, ctx=ctx, db=db)

    def event_generator():
        words = chat_resp.assistant_message.content.split(" ")
        chunk_step = 4
        for i in range(0, len(words), chunk_step):
            token_piece = " ".join(words[i : i + chunk_step])
            if i + chunk_step < len(words):
                token_piece += " "
            yield f"data: {json.dumps({'type': 'token', 'content': token_piece})}\n\n"

        final_payload = json.loads(chat_resp.model_dump_json())
        yield f"data: {json.dumps({'type': 'done', 'response': final_payload})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# ==============================================================================
# HUMAN HANDOFF / ESCALATION ENDPOINTS (WHEN CHATBOT DOESN'T KNOW OR IS UNSURE)
# ==============================================================================
@router.post("/escalations", response_model=EscalationOut, status_code=status.HTTP_201_CREATED)
def create_human_escalation(
    payload: EscalationCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(get_chat_context_or_guest),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    recommended_pic = (
        payload.assigned_department
        if payload.assigned_department and payload.assigned_department != "Tim HR & Operasional"
        else _detect_recommended_pic(payload.question)
    )

    ticket = EscalationTicket(
        organization_id=org_id,
        conversation_id=payload.conversation_id,
        message_id=payload.message_id,
        requester_name=payload.requester_name.strip() or "Karyawan",
        requester_contact=payload.requester_contact,
        question=payload.question.strip(),
        ai_answer=payload.ai_answer,
        confidence_score=payload.confidence_score,
        reason=payload.reason,
        status="pending",
        assigned_department=recommended_pic,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/escalations", response_model=List[EscalationOut])
def list_escalations(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    ctx: AuthContext = Depends(get_chat_context_or_guest),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    q = db.query(EscalationTicket).filter(EscalationTicket.organization_id == org_id)
    if status_filter and status_filter != "ALL":
        q = q.filter(EscalationTicket.status == status_filter)
    return q.order_by(EscalationTicket.created_at.desc()).limit(100).all()


@router.patch("/escalations/{ticket_id}/resolve", response_model=EscalationOut)
def resolve_escalation_by_human(
    ticket_id: str,
    payload: EscalationResolveRequest,
    request: Request,
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    ticket = (
        db.query(EscalationTicket)
        .filter(
            EscalationTicket.id == ticket_id,
            EscalationTicket.organization_id == org_id,
        )
        .first()
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Escalation ticket not found.")

    ticket.human_answer = payload.human_answer.strip()
    ticket.answered_by_email = ctx.user.email
    ticket.status = "answered"

    # Also append the official human PIC answer into the user's conversation if linked!
    if ticket.conversation_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == ticket.conversation_id)
            .first()
        )
        if conv:
            human_msg = Message(
                conversation_id=conv.id,
                organization_id=org_id,
                user_id=ctx.user.id,
                role="assistant",
                content=(
                    f"**[Jawaban Resmi Tim PIC / Admin — {ctx.user.full_name}]:**\n\n"
                    f"{ticket.human_answer}"
                ),
                is_grounded=True,
                confidence_score=1.0,
                llm_provider="human-pic-verified",
                llm_model=ctx.user.email,
                latency_ms=0,
            )
            db.add(human_msg)

    # Optionally convert the human answer into an indexed Knowledge Base document
    # so the AI Chatbot automatically knows the answer for future users!
    if payload.add_to_knowledge_base:
        faq_doc = (
            db.query(Document)
            .filter(
                Document.organization_id == org_id,
                Document.filename == "Verified_PIC_Human_Answers_FAQ.md",
            )
            .first()
        )
        qa_entry = (
            f"\n\n## Pertanyaan: {ticket.question}\n"
            f"- **Jawaban Resmi PIC ({ctx.user.full_name}):** {ticket.human_answer}\n"
        )
        if not faq_doc:
            full_md = (
                "# DOKUMEN JAWABAN RESMI PIC & FAQ TAMBAHAN PERUSAHAAN\n"
                + qa_entry
            )
            raw_bytes = full_md.encode("utf-8")
            faq_doc = Document(
                organization_id=org_id,
                uploaded_by_id=ctx.user.id,
                title="Jawaban Resmi PIC & Tambahan Knowledge Base (Human Verified)",
                filename="Verified_PIC_Human_Answers_FAQ.md",
                file_extension=".md",
                mime_type="text/markdown",
                file_size=len(raw_bytes),
                storage_path="",
                category=payload.category or "HR & People",
                status="Pending",
                current_version=1,
            )
            db.add(faq_doc)
            db.flush()

            org_dir = Path(settings.STORAGE_DIR) / org_id / faq_doc.id
            org_dir.mkdir(parents=True, exist_ok=True)
            fpath = org_dir / "v1_Verified_PIC_Human_Answers_FAQ.md"
            fpath.write_bytes(raw_bytes)
            faq_doc.storage_path = str(fpath)

            db.add(
                DocumentVersion(
                    document_id=faq_doc.id,
                    organization_id=org_id,
                    version_number=1,
                    filename=faq_doc.filename,
                    file_size=len(raw_bytes),
                    storage_path=str(fpath),
                    checksum_sha256=compute_sha256(raw_bytes),
                    uploaded_by_id=ctx.user.id,
                    change_notes="Created from Human Escalation resolution",
                )
            )
            db.commit()
            process_document_ingestion_sync(db, faq_doc.id)
        else:
            existing_path = Path(faq_doc.storage_path)
            old_text = (
                existing_path.read_text(encoding="utf-8", errors="replace")
                if existing_path.exists()
                else "# DOKUMEN JAWABAN RESMI PIC\n"
            )
            new_bytes = (old_text + qa_entry).encode("utf-8")
            new_ver = faq_doc.current_version + 1
            org_dir = Path(settings.STORAGE_DIR) / org_id / faq_doc.id
            org_dir.mkdir(parents=True, exist_ok=True)
            fpath = org_dir / f"v{new_ver}_Verified_PIC_Human_Answers_FAQ.md"
            fpath.write_bytes(new_bytes)
            faq_doc.storage_path = str(fpath)
            faq_doc.file_size = len(new_bytes)
            faq_doc.current_version = new_ver
            db.commit()
            process_document_ingestion_sync(db, faq_doc.id)

        ticket.added_to_kb = True

    db.commit()
    db.refresh(ticket)

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="escalation.resolve",
        resource_type="escalation_ticket",
        organization_id=org_id,
        user_id=ctx.user.id,
        resource_id=ticket.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details={"added_to_kb": ticket.added_to_kb},
    )
    return ticket
