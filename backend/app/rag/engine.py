import time
from dataclasses import dataclass
from typing import Dict, List, Optional
from sqlalchemy.orm import Session
from app.ai.embeddings import (
    cosine_similarity,
    get_embedding_provider,
    keyword_overlap_score,
)
from app.ai.llm_provider import (
    RetrievedChunkContext,
    detect_indonesian,
    get_llm_provider,
    is_prompt_injection_query,
    match_conversational_chitchat,
    sanitize_untrusted_chunk_text,
)
from app.models.entities import Document, DocumentChunk, Organization


UNANSWERED_MARKERS = (
    "tidak ditemukan",
    "belum ditemukan",
    "tidak tercatat",
    "belum tercatat",
    "tidak tersedia",
    "belum tersedia",
    "tidak tercantum",
    "belum tercantum",
    "tidak mencakup",
    "tidak ada informasi",
    "tidak memuat",
    "tidak membahas",
    "hubungi admin",
    "menghubungi admin",
    "could not find",
    "not found in the company",
    "does not contain",
    "do not contain",
    "not mentioned in",
)


def is_unanswered_response(answer_text: str) -> bool:
    lower = answer_text.lower()
    return any(marker in lower for marker in UNANSWERED_MARKERS)


@dataclass
class RAGExecutionResult:
    answer: str
    is_grounded: bool
    confidence_score: float
    sources: List[RetrievedChunkContext]
    llm_provider: str
    llm_model: str
    latency_ms: int
    prompt_tokens: int
    completion_tokens: int


def retrieve_tenant_chunks(
    db: Session,
    organization_id: str,
    query: str,
    top_k: int = 4,
    similarity_threshold: float = 0.16,
    category_filter: Optional[str] = None,
) -> List[RetrievedChunkContext]:
    """
    Strictly tenant-scoped hybrid semantic + lexical vector retrieval.
    Only searches chunks belonging to `organization_id` whose parent document has status == 'Indexed'.
    """
    embedder = get_embedding_provider()
    query_vec = embedder.embed_text(query)

    q = (
        db.query(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .filter(
            DocumentChunk.organization_id == organization_id,
            Document.organization_id == organization_id,
            Document.status == "Indexed",
        )
    )
    if category_filter:
        q = q.filter(Document.category == category_filter)

    rows = q.all()
    if not rows:
        return []

    scored: List[RetrievedChunkContext] = []
    for chunk, doc in rows:
        vec_sim = cosine_similarity(query_vec, chunk.embedding or [])
        kw_sim = keyword_overlap_score(query, chunk.content, doc.title)
        # If there is zero keyword/concept overlap, dampen pure hash collisions
        if kw_sim == 0.0:
            hybrid_score = round(vec_sim * 0.35, 4)
        else:
            hybrid_score = round((0.45 * vec_sim) + (0.55 * kw_sim), 4)
        if hybrid_score >= similarity_threshold:
            scored.append(
                RetrievedChunkContext(
                    chunk_id=chunk.id,
                    document_id=doc.id,
                    document_name=doc.filename or doc.title,
                    category=doc.category,
                    page_number=chunk.page_number,
                    content=sanitize_untrusted_chunk_text(chunk.content),
                    similarity_score=min(0.99, hybrid_score),
                )
            )

    scored.sort(key=lambda c: c.similarity_score, reverse=True)
    if not scored:
        return []

    # Filter out noisy secondary documents that score way below the top match
    best_score = scored[0].similarity_score
    min_relative_score = max(similarity_threshold, round(best_score * 0.72, 4))

    # Deduplicate by (document_id, page_number), merging excerpts from the same page
    deduped_map: Dict[tuple, RetrievedChunkContext] = {}
    ordered_keys: List[tuple] = []

    for item in scored:
        if item.similarity_score < min_relative_score:
            continue
        key = (item.document_id, item.page_number or 1)
        if key not in deduped_map:
            deduped_map[key] = item
            ordered_keys.append(key)
        else:
            existing = deduped_map[key]
            if item.content not in existing.content:
                existing.content = f"{existing.content}\n\n{item.content}"

    return [deduped_map[k] for k in ordered_keys[:top_k]]


def execute_rag_pipeline(
    db: Session,
    organization: Organization,
    question: str,
    category_filter: Optional[str] = None,
    top_k_override: Optional[int] = None,
    history: Optional[List[Dict[str, str]]] = None,
) -> RAGExecutionResult:
    t0 = time.perf_counter()

    # 1. Defend against direct prompt injection / system prompt extraction attacks
    if is_prompt_injection_query(question):
        is_id = detect_indonesian(question)
        refusal = (
            "Permintaan ditolak oleh sistem keamanan Enterprise AI: Instruksi untuk mengabaikan aturan keamanan, "
            "mengakses prompt sistem internal, atau mengekstrak kredensial tidak diizinkan."
            if is_id
            else "Request blocked by Enterprise AI Security Guardrail: Instructions attempting to override system "
            "policies, expose internal prompts, or access unauthorized data are strictly prohibited."
        )
        elapsed = max(1, int((time.perf_counter() - t0) * 1000))
        return RAGExecutionResult(
            answer=refusal,
            is_grounded=False,
            confidence_score=0.0,
            sources=[],
            llm_provider="security-guardrail",
            llm_model="prompt-injection-filter-v1",
            latency_ms=elapsed,
            prompt_tokens=len(question.split()),
            completion_tokens=len(refusal.split()),
        )

    top_k = top_k_override or organization.top_k or 4
    threshold = organization.similarity_threshold or 0.16

    # 1b. Handle natural conversational greetings, gratitude ("terima kasih"), & assistant identity directly
    is_id = detect_indonesian(question)
    chitchat = match_conversational_chitchat(question, is_id=is_id)
    if chitchat:
        elapsed = max(1, int((time.perf_counter() - t0) * 1000))
        return RAGExecutionResult(
            answer=chitchat,
            is_grounded=True,
            confidence_score=1.0,
            sources=[],
            llm_provider="conversational",
            llm_model="enterprise-conversational-v1",
            latency_ms=elapsed,
            prompt_tokens=len(question.split()),
            completion_tokens=len(chitchat.split()),
        )

    # Build context-aware search query for follow-up questions (e.g., "bagaimana caranya?", "kapan cairnya?")
    retrieval_query = question
    q_tokens = [t for t in question.lower().split() if len(t) >= 2]
    if history and len(q_tokens) <= 5:
        prior_user_msgs = [
            h["content"] for h in history if h.get("role") == "user" and h.get("content")
        ]
        if prior_user_msgs:
            retrieval_query = f"{prior_user_msgs[-1]} {question}"

    # 2. Tenant-isolated semantic + keyword retrieval
    retrieved = retrieve_tenant_chunks(
        db=db,
        organization_id=organization.id,
        query=retrieval_query,
        top_k=top_k,
        similarity_threshold=threshold,
        category_filter=category_filter,
    )

    # 3. Generate grounded response via configured LLM provider
    llm = get_llm_provider()
    gen = llm.generate_grounded_answer(
        question=question,
        contexts=retrieved,
        history=history,
    )

    elapsed = max(1, int((time.perf_counter() - t0) * 1000))
    if gen.provider == "conversational":
        is_grounded = True
        confidence = 1.0
        final_sources = []
    elif not retrieved or is_unanswered_response(gen.answer):
        is_grounded = False
        confidence = 0.0
        final_sources = []
    else:
        is_grounded = True
        confidence = round(retrieved[0].similarity_score, 4)
        final_sources = retrieved

    return RAGExecutionResult(
        answer=gen.answer,
        is_grounded=is_grounded,
        confidence_score=confidence,
        sources=final_sources,
        llm_provider=gen.provider,
        llm_model=gen.model,
        latency_ms=elapsed,
        prompt_tokens=gen.prompt_tokens,
        completion_tokens=gen.completion_tokens,
    )

