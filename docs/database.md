# Enterprise AI Chatbot — Database Design Specification

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : "has members"
    ORGANIZATIONS ||--o{ DOCUMENTS : "owns"
    ORGANIZATIONS ||--o{ DOCUMENT_CHUNKS : "scopes"
    ORGANIZATIONS ||--o{ CONVERSATIONS : "scopes"
    ORGANIZATIONS ||--o{ FEEDBACK : "records"
    ORGANIZATIONS ||--o{ INVITATIONS : "issues"
    ORGANIZATIONS ||--o{ AUDIT_LOGS : "tracks"

    USERS ||--o{ ORGANIZATION_MEMBERS : "belongs to"
    USERS ||--o{ REFRESH_TOKENS : "authenticates"
    USERS ||--o{ CONVERSATIONS : "owns"
    USERS ||--o{ FEEDBACK : "submits"
    USERS ||--o{ AUDIT_LOGS : "triggers"

    ROLES ||--o{ ORGANIZATION_MEMBERS : "assigned to"
    ROLES ||--o{ ROLE_PERMISSIONS : "grants"
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : "included in"

    DOCUMENTS ||--o{ DOCUMENT_VERSIONS : "versioned by"
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : "split into"
    DOCUMENT_VERSIONS ||--o{ DOCUMENT_CHUNKS : "indexed in"

    CONVERSATIONS ||--o{ MESSAGES : "contains"
    MESSAGES ||--o{ MESSAGE_SOURCES : "cites"
    MESSAGES ||--o{ FEEDBACK : "evaluated by"
    DOCUMENTS ||--o{ MESSAGE_SOURCES : "referenced in"
    DOCUMENT_CHUNKS ||--o{ MESSAGE_SOURCES : "quoted in"
```

---

## 2. Core Entities (15 Normalized Tables)

All tables use `UUID` primary keys (`id`) and UTC timestamps (`created_at`, `updated_at`).

1. **`organizations`**:
   - `id` (UUID, PK), `name` (VARCHAR, Indexed), `slug` (VARCHAR, Unique), `domain` (VARCHAR), `plan` (VARCHAR: `free`, `pro`, `enterprise`), `is_active` (BOOLEAN), `allow_employee_upload` (BOOLEAN), `chunk_size` (INT, default 600), `chunk_overlap` (INT, default 100), `similarity_threshold` (FLOAT, default 0.18), `top_k` (INT, default 4), `created_at`, `updated_at`.
2. **`users`**:
   - `id` (UUID, PK), `email` (VARCHAR, Unique, Indexed), `full_name` (VARCHAR), `password_hash` (VARCHAR, Argon2id), `is_active` (BOOLEAN), `is_super_admin` (BOOLEAN), `reset_token_hash` (VARCHAR, Nullable), `reset_token_expires_at` (TIMESTAMP, Nullable), `failed_login_attempts` (INT), `locked_until` (TIMESTAMP, Nullable), `last_login_at` (TIMESTAMP), `created_at`, `updated_at`.
3. **`roles`**:
   - `id` (UUID, PK), `name` (VARCHAR, Unique: `SUPER_ADMIN`, `COMPANY_ADMIN`, `EMPLOYEE`), `description` (VARCHAR), `created_at`, `updated_at`.
4. **`permissions`**:
   - `id` (UUID, PK), `code` (VARCHAR, Unique: e.g., `documents:write`, `documents:read`, `chat:use`, `users:manage`, `analytics:view`, `platform:manage`), `description` (VARCHAR), `created_at`.
5. **`organization_members`**:
   - `id` (UUID, PK), `organization_id` (UUID, FK -> `organizations.id` CASCADE), `user_id` (UUID, FK -> `users.id` CASCADE), `role_id` (UUID, FK -> `roles.id`), `department` (VARCHAR), `job_title` (VARCHAR), `is_active` (BOOLEAN), `joined_at`, `updated_at`. Unique constraint on `(organization_id, user_id)`.
6. **`documents`**:
   - `id` (UUID, PK), `organization_id` (UUID, FK -> `organizations.id` CASCADE, Indexed), `Uploaded_by_id` (UUID, FK -> `users.id`), `title` (VARCHAR, Indexed), `filename` (VARCHAR), `file_extension` (VARCHAR), `mime_type` (VARCHAR), `file_size` (BIGINT), `storage_path` (VARCHAR), `category` (VARCHAR, Indexed: `HR & People`, `SOP & Operations`, `Finance & Reimbursement`, `IT & Security`, `Onboarding`, `General`), `status` (VARCHAR, Indexed: `Pending`, `Processing`, `Indexed`, `Failed`, `Disabled`), `error_message` (TEXT, Nullable), `current_version` (INT, default 1), `page_count` (INT), `chunk_count` (INT), `created_at`, `updated_at`.
7. **`document_versions`**:
   - `id` (UUID, PK), `document_id` (UUID, FK -> `documents.id` CASCADE), `organization_id` (UUID, FK -> `organizations.id` CASCADE), `version_number` (INT), `filename` (VARCHAR), `file_size` (BIGINT), `storage_path` (VARCHAR), `checksum_sha256` (VARCHAR), `uploaded_by_id` (UUID, FK -> `users.id`), `change_notes` (VARCHAR), `created_at`.
8. **`document_chunks`**:
   - `id` (UUID, PK), `document_id` (UUID, FK -> `documents.id` CASCADE, Indexed), `document_version_id` (UUID, FK -> `document_versions.id` CASCADE), `organization_id` (UUID, FK -> `organizations.id` CASCADE, Indexed), `chunk_index` (INT), `page_number` (INT, Nullable), `content` (TEXT), `token_count` (INT), `embedding` (Vector(384) / FLOAT8[]), `metadata_json` (JSONB), `created_at`.
9. **`conversations`**:
   - `id` (UUID, PK), `organization_id` (UUID, FK -> `organizations.id` CASCADE, Indexed), `user_id` (UUID, FK -> `users.id` CASCADE, Indexed), `title` (VARCHAR), `is_archived` (BOOLEAN), `created_at`, `updated_at`.
10. **`messages`**:
    - `id` (UUID, PK), `conversation_id` (UUID, FK -> `conversations.id` CASCADE, Indexed), `organization_id` (UUID, FK -> `organizations.id` CASCADE, Indexed), `user_id` (UUID, FK -> `users.id` SET NULL, Nullable), `role` (VARCHAR: `user`, `assistant`, `system`), `content` (TEXT), `is_grounded` (BOOLEAN), `confidence_score` (FLOAT), `llm_provider` (VARCHAR), `llm_model` (VARCHAR), `latency_ms` (INT), `prompt_tokens` (INT), `completion_tokens` (INT), `created_at`.
11. **`message_sources`**:
    - `id` (UUID, PK), `message_id` (UUID, FK -> `messages.id` CASCADE, Indexed), `document_id` (UUID, FK -> `documents.id` CASCADE), `chunk_id` (UUID, FK -> `document_chunks.id` SET NULL, Nullable), `document_name` (VARCHAR), `page_number` (INT, Nullable), `excerpt` (TEXT), `similarity_score` (FLOAT), `rank_order` (INT), `created_at`.
12. **`feedback`**:
    - `id` (UUID, PK), `organization_id` (UUID, FK -> `organizations.id` CASCADE, Indexed), `user_id` (UUID, FK -> `users.id` CASCADE), `conversation_id` (UUID, FK -> `conversations.id` CASCADE), `message_id` (UUID, FK -> `messages.id` CASCADE, Unique per user), `rating` (VARCHAR: `positive`, `negative`), `comment` (TEXT, Nullable), `created_at`, `updated_at`.
13. **`invitations`**:
    - `id` (UUID, PK), `organization_id` (UUID, FK -> `organizations.id` CASCADE, Indexed), `email` (VARCHAR, Indexed), `role_name` (VARCHAR), `department` (VARCHAR, Nullable), `token` (VARCHAR, Unique, Indexed), `invited_by_id` (UUID, FK -> `users.id`), `status` (VARCHAR: `pending`, `accepted`, `revoked`, `expired`), `expires_at` (TIMESTAMP), `created_at`.
14. **`audit_logs`**:
    - `id` (UUID, PK), `organization_id` (UUID, FK -> `organizations.id` CASCADE, Nullable, Indexed), `user_id` (UUID, FK -> `users.id` SET NULL, Nullable), `actor_email` (VARCHAR), `action` (VARCHAR, Indexed: e.g., `auth.login`, `document.upload`, `document.delete`, `member.role_change`, `org.settings_update`), `resource_type` (VARCHAR), `resource_id` (VARCHAR), `ip_address` (VARCHAR), `details_json` (JSONB), `created_at`.
15. **`refresh_tokens`**:
    - `id` (UUID, PK), `user_id` (UUID, FK -> `users.id` CASCADE, Indexed), `token_hash` (VARCHAR, Unique, Indexed), `jti` (VARCHAR, Unique), `user_agent` (VARCHAR, Nullable), `ip_address` (VARCHAR, Nullable), `is_revoked` (BOOLEAN, default False), `expires_at` (TIMESTAMP), `created_at`.

