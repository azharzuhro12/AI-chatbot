# Enterprise AI Chatbot — Implementation Plan & Development Checklist

## Phase 0 — Project Discovery and Planning
- [x] Inspect workspace, existing Docker containers, Python virtual environments, and Node.js runtime.
- [x] Author system architecture (`docs/architecture.md`).
- [x] Author database schema design (`docs/database.md`).
- [x] Author REST API specification (`docs/api.md`).
- [x] Author security & RAG threat mitigation specification (`docs/security.md`).
- [x] Author deployment & operations guide (`docs/deployment.md`).
- [x] Create `.env.example` and `.gitignore`.

## Phase 1 — Foundation (Database, Auth, RBAC, Multi-Tenancy)
- [x] Configure PostgreSQL database (`enterprise_chatbot_db`) and Alembic migrations.
- [x] Implement all 15 required normalized SQLAlchemy 2.x models with UUID primary keys:
  1. `organizations`
  2. `users`
  3. `roles`
  4. `permissions`
  5. `organization_members`
  6. `documents`
  7. `document_versions`
  8. `document_chunks`
  9. `conversations`
  10. `messages`
  11. `message_sources`
  12. `feedback`
  13. `invitations`
  14. `audit_logs`
  15. `refresh_tokens`
- [x] Implement Argon2id password hashing, JWT access tokens, rotating refresh tokens with revocation, password reset flow, and sliding-window rate limiting.
- [x] Implement RBAC (`SUPER_ADMIN`, `COMPANY_ADMIN`, `EMPLOYEE`) and tenant isolation dependencies.
- [x] Seed initial default roles, permissions, demo organizations, and user accounts.

## Phase 2 — Knowledge Base & Document Processing Pipeline
- [x] Implement file validation (extension, MIME type, size limit, path traversal protection, malicious payload detection).
- [x] Implement tenant-isolated file storage (`storage/{org_id}/{doc_id}/v{version}_{filename}`).
- [x] Implement document parsers for `PDF` (page-preserving via `pypdf`), `DOCX` (`python-docx`), `TXT`, and `Markdown` (`.md`).
- [x] Implement configurable paragraph-aware and page-aware chunker.
- [x] Implement embedding generation and background task worker (Celery + fast async background processor).
- [x] Implement `/api/v1/documents/*` endpoints (upload, list, filter, detail, update metadata/status, version replace, reprocess, delete with cascade cleanup of chunks & vectors).

## Phase 3 — RAG Engine, LLM Abstraction & Source Citations
- [x] Implement `EmbeddingProvider` abstraction (`BGE-M3` / remote API / deterministic 384-D multilingual semantic embeddings).
- [x] Implement `LLMProvider` abstraction (`Gemini`, `GLM`, and `GroundedExtractive` fallback) with SSE streaming support.
- [x] Implement hybrid semantic + keyword retrieval strictly scoped to `organization_id`, with similarity threshold filtering and prompt-injection sanitization.
- [x] Implement structured citation builder linking every answer to `message_sources` (`document_id`, `document_name`, `page_number`, `excerpt`, `similarity_score`).
- [x] Implement safe fallback response when no relevant company documents match the query.

## Phase 4 — Chat Application & Frontend UI/UX
- [x] Implement `/api/v1/chat` and `/api/v1/conversations/*` endpoints (create, list, search, get messages with citations, rename, delete, stream response).
- [x] Build Next.js App Router frontend with TypeScript strict mode and Tailwind CSS enterprise design system (Navy/Indigo palette, light/dark support).
- [x] Build Public Pages: Landing page (`/`), Login (`/login`), Registration & Invitation acceptance (`/register`), Password Reset (`/forgot-password`).
- [x] Build Employee Chat Experience (`/chat`):
  - Sidebar with conversation search, rename, delete, and role navigation.
  - Main chat canvas with Markdown tables/lists, streaming/loading states, stop generation, retry, and thumbs-up/down feedback modal.
  - Interactive Source Citation Inspector drawer showing document title, page badge, similarity score, and exact highlighted excerpt.
  - Profile settings page (`/profile`).

## Phase 5 — Admin Dashboard, User Management, Feedback & Audit Logs
- [x] Implement `/api/v1/organizations/*`, `/api/v1/feedback`, `/api/v1/admin/feedback`, `/api/v1/admin/analytics/*`, `/api/v1/admin/audit-logs`, and `/api/v1/super-admin/*` endpoints.
- [x] Build Company Admin Console:
  - Admin Overview & Real-time Analytics (`/admin`)
  - Knowledge Base Manager with Drag-and-Drop Multi-Upload, Category Filter, Reprocess, and Document Details Modal (`/admin/documents`)
  - Team & Invitation Manager (`/admin/users`)
  - Feedback Review Console (`/admin/feedback`)
  - Organization Settings & Audit Trail (`/admin/settings`, `/admin/audit-logs`)
- [x] Build Super Admin Console (`/super-admin`):
  - Platform Health, Multi-Tenant Organization Provisioning, and Global Metrics.

## Phase 6 — Hardening, Automated Testing, RAG Evaluation & Deployment
- [x] Execute comprehensive `pytest` suite covering Auth, RBAC, Tenant Isolation, Document Upload/Parsing/Chunking, RAG Retrieval, Citations, Conversations, Feedback, Analytics, and Security (Prompt Injection, Cross-Tenant Leakage, Privilege Escalation, Rate Limiting).
- [x] Execute quantitative RAG Evaluation suite on realistic Indonesian & English enterprise SOP/HR questions measuring Retrieval Precision, Answer Faithfulness, Citation Accuracy, No-Answer Handling, and Zero Cross-Tenant Leakage.
- [x] Verify Docker & Docker Compose configuration (`Dockerfile.backend`, `Dockerfile.frontend`, `docker-compose.yml`, `nginx.conf`).
- [x] Start both Backend and Frontend servers and verify live end-to-end user journeys.
