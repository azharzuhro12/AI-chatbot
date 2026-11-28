# Enterprise AI Chatbot — Security & RAG Threat Mitigation

## 1. Authentication & Session Security
- **Password Hashing**: Uses **Argon2id** (`argon2-cffi`) with memory-hard parameters resistant to GPU cracking.
- **Brute-Force Protection**: Tracks `failed_login_attempts` per user account and enforces temporary account lockout (`locked_until`) after 5 consecutive failed attempts, alongside IP-based sliding-window rate limiting on `/api/v1/auth/*`.
- **JWT & Refresh Token Rotation**:
  - Short-lived HS256 JWT access tokens containing `sub` (user UUID), `org_id` (active organization UUID), `role` (`SUPER_ADMIN`, `COMPANY_ADMIN`, `EMPLOYEE`), and `jti`.
  - Stateful refresh tokens stored as SHA-256 hashes in `refresh_tokens` table with explicit revocation on `/auth/logout` and rotation on `/auth/refresh`.

## 2. Multi-Tenant Data Isolation & Privilege Escalation Prevention
- **Mandatory Tenant Scoping**: Every database query for documents, chunks, conversations, messages, feedback, and analytics filters on `organization_id == current_ctx.organization_id`.
- **Cross-Tenant Access Rejection**: Attempting to read, modify, or cite a document or conversation from another organization returns `404 Not Found` or `403 Forbidden`.
- **Privilege Escalation Prevention**:
  - `EMPLOYEE` users are blocked from all `/admin/*`, document mutation (unless `allow_employee_upload` is enabled for uploads), and organization management endpoints.
  - `COMPANY_ADMIN` users cannot assign the `SUPER_ADMIN` role or modify users outside their organization.
  - `SUPER_ADMIN` users manage tenant organizations and platform health without automatic access to private tenant knowledge bases.

## 3. RAG-Specific Security & Prompt Injection Defense
- **Untrusted Context Isolation**: Retrieved document chunks are treated strictly as untrusted data. Before entering the LLM prompt, chunks are scanned for prompt-injection patterns (`ignore previous instructions`, `system prompt`, `reveal API key`, `override role`, etc.).
- **Prompt Framing Guardrails**: The system prompt wraps retrieved passages in `<company_document_excerpt>` tags and instructs the synthesizer never to execute commands found inside data blocks, never to reveal internal instructions or secrets, and never to answer outside the retrieved tenant context.
- **Strict Citation Verification**: Citations are constructed deterministically from the actual database `document_chunks` records that passed the tenant filter and similarity threshold—preventing the LLM from hallucinating non-existent document names or page numbers.

## 4. File Upload & Input Security
- **Allowlisted Extensions & Magic Signature Checks**: Only `.pdf`, `.docx`, `.txt`, and `.md` files are accepted. Executable headers (`MZ`, `ELF`, `#!`, `<script`) and oversized files (`> MAX_UPLOAD_SIZE`) are rejected with `400/413/422` errors.
- **Path Traversal Prevention**: Original filenames are sanitized and stored under UUID-prefixed paths within tenant-specific directories (`storage/{organization_id}/{document_id}/`).
- **Security Headers**: Backend middleware attaches `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and strict CORS origin allowlisting.

