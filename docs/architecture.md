# Enterprise AI Chatbot — System Architecture

## 1. Executive Overview

**Enterprise AI Chatbot** is a production-grade, multi-tenant B2B SaaS platform that empowers organizations to centralize their internal knowledge base (SOPs, HR handbooks, compliance guidelines, technical policies) and allows employees to query company knowledge in natural language (Indonesian & English) with strict **Retrieval-Augmented Generation (RAG)** and **verifiable page-level source citations**.

---

## 2. High-Level Architecture Diagram

```mermaid
flowchart TD
    subgraph ClientTier["Presentation Tier (Next.js 14/15 App Router)"]
        UI_Public["Public Pages (Landing, Login, Register/Invite, Reset)"]
        UI_Emp["Employee Portal (Chat Assistant, Citations, History, Profile)"]
        UI_Admin["Company Admin Console (Overview, Knowledge Base, Users, Feedback, Analytics, Audit)"]
        UI_Super["Super Admin Console (Platform Health, Tenant Management, Global Metrics)"]
    end

    subgraph SecurityLayer["Security & Tenant Isolation Gateway"]
        CORS["Strict CORS & Security Headers"]
        RateLimit["Sliding-Window Rate Limiter (Redis / Memory Fallback)"]
        Auth["Argon2id + JWT Access & Refresh Tokens + Token Revocation"]
        RBAC["Role-Based Access Control (SUPER_ADMIN, COMPANY_ADMIN, EMPLOYEE)"]
        TenantGuard["Strict Tenant Context & Organization Isolation"]
    end

    subgraph BackendTier["Core Application Tier (FastAPI + SQLAlchemy 2.x)"]
        AuthSvc["Auth & Session Service"]
        OrgSvc["Organization & Member Management Service"]
        DocSvc["Knowledge Base & Document Versioning Service"]
        ChatSvc["Conversation & Message Persistence Service"]
        RAGSvc["RAG Orchestrator (Hybrid Retrieval + Prompt Guard + Citation Builder)"]
        FeedSvc["Feedback, Analytics & Audit Logging Service"]
    end

    subgraph AIProviders["Configurable AI & Embedding Abstraction Layer"]
        Embedder["Multilingual Embedding Service (BGE-M3 / Local Deterministic Semantic Vectorizer)"]
        LLMRouter["LLM Provider Abstraction (Gemini API / GLM API / Grounded Extractive Synthesis)"]
    end

    subgraph WorkerTier["Asynchronous Document Ingestion Pipeline (Celery / Async Task Runner)"]
        Parser["Multi-Format Document Parser (PDF with Page Map, DOCX, TXT, Markdown)"]
        Chunker["Page-Aware Semantic Text Chunker (Configurable Size & Overlap)"]
        Indexer["Vector Embedding Generator & Indexer"]
    end

    subgraph DataTier["Persistence & Vector Store Tier"]
        PG[("PostgreSQL 16 + pgvector Compatibility\n(15 Normalized Entities + Tenant Scoped Vectors)")]
        RedisStore[("Redis 7\n(Rate Limits, Task Broker, Session Cache)")]
        FileStore[("Isolated Tenant File Storage\n(/storage/{organization_id}/{document_id})")]
    end

    ClientTier --> SecurityLayer
    SecurityLayer --> BackendTier
    DocSvc --> WorkerTier
    WorkerTier --> Parser --> Chunker --> Indexer
    Indexer --> Embedder
    Indexer --> PG
    DocSvc --> FileStore
    RAGSvc --> Embedder
    RAGSvc --> PG
    RAGSvc --> LLMRouter
    BackendTier --> PG
    BackendTier --> RedisStore
```

---

## 3. Core Architectural Principles

### 3.1 Strict Multi-Tenancy & Data Isolation
- Every tenant-owned table (`documents`, `document_versions`, `document_chunks`, `conversations`, `messages`, `feedback`, `invitations`, `audit_logs`, `organization_members`) includes a mandatory `organization_id` UUID foreign key indexed for performance.
- All repository and service queries enforce `WHERE organization_id = :current_org_id` at the database query layer—never relying on frontend filtering.
- `SUPER_ADMIN` can view platform-level metadata and manage tenant organizations without automatically reading private tenant documents unless explicitly audited.

### 3.2 Verifiable RAG Pipeline & Anti-Hallucination Guardrails
- **Ingestion**: Supports `.pdf` (preserving exact page numbers per chunk), `.docx`, `.txt`, and `.md`. Validates MIME types, magic bytes, and file size limits before storing in tenant-isolated folders.
- **Chunking**: Configurable `chunk_size` (default 600 chars) and `chunk_overlap` (default 100 chars), respecting paragraph boundaries and tracking `page_number` and `chunk_index`.
- **Embedding & Vector Search**: Uses a 384-dimensional normalized vector space compatible with `pgvector` (`vector(384)` with seamless fallback to native PostgreSQL float arrays + in-database/vectorized cosine similarity + lexical BM25/TF-IDF hybrid boost when the `vector` C extension is unavailable on host PostgreSQL).
- **Prompt Injection Defense**: Document chunks are encapsulated inside strict `<untrusted_document_context>` delimiters with system instructions forbidding execution of directives embedded inside user documents.
- **Structured Grounded Output**: Every answer returns structured `answer` text, `grounded` boolean flag, `confidence_score`, and `citations` (`document_id`, `document_name`, `page_number`, `excerpt`, `similarity_score`). If retrieval scores fall below the similarity threshold, the system returns an explicit, safe "Information not found in company knowledge base" response without fabricating policies.

### 3.3 Provider Abstraction Layer
- **`LLMProvider` Interface**:
  - `GeminiProvider`: Connects to Google Gemini API (`gemini-2.0-flash` / configurable `LLM_MODEL`).
  - `GLMProvider`: Connects to ZhipuAI GLM API (`glm-4` / OpenAI-compatible endpoint).
  - `EnterpriseGroundedProvider`: Offline-capable deterministic multilingual (Indonesian & English) RAG synthesizer that synthesizes retrieved company policy chunks into structured answers with accurate citations when external API keys are not provided or during automated testing.
- **`EmbeddingProvider` Interface**:
  - Supports remote/HuggingFace BGE-M3 (`BAAI/bge-m3`), OpenAI-compatible embeddings, or the built-in deterministic multilingual semantic n-gram/hashing embedding engine (`384-dim` L2-normalized vectors) for zero-dependency sub-50ms local indexing and retrieval.

