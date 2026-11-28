# Enterprise AI Chatbot — REST API Specification

Base URL: `/api/v1`

All protected endpoints require `Authorization: Bearer <access_token>` (or `access_token` HTTP-only cookie). All responses use consistent JSON envelopes and standard HTTP status codes.

---

## 1. Authentication & Current User

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Register a new organization + Company Admin, or accept an employee invitation token |
| `POST` | `/api/v1/auth/login` | Public | Authenticate with email & password; returns JWT access token, refresh token, user profile, active organization, and role |
| `POST` | `/api/v1/auth/logout` | Authenticated | Revoke active refresh token and record audit event |
| `POST` | `/api/v1/auth/refresh` | Public (Refresh Token) | Rotate refresh token and issue a fresh JWT access token |
| `POST` | `/api/v1/auth/forgot-password` | Public | Generate a time-limited password reset token |
| `POST` | `/api/v1/auth/reset-password` | Public | Reset password using a valid reset token |
| `GET` | `/api/v1/users/me` | Authenticated | Return current user profile, organization memberships, active organization, and permissions |
| `PATCH` | `/api/v1/users/me` | Authenticated | Update current user's full name or password |

---

## 2. Chat & Conversations

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/chat` | Employee / Admin | Send a question to the RAG engine; retrieves tenant-scoped chunks, generates a grounded answer with verifiable source citations, and persists user & assistant messages |
| `POST` | `/api/v1/chat/stream` | Employee / Admin | Server-Sent Events (SSE) streaming endpoint returning token chunks followed by structured citation payload |
| `GET` | `/api/v1/conversations` | Employee / Admin | List current user's conversations within their active organization (supports `search`, `skip`, `limit`) |
| `POST` | `/api/v1/conversations` | Employee / Admin | Start a new empty conversation |
| `GET` | `/api/v1/conversations/{id}` | Owner Only | Retrieve conversation metadata and ordered messages with full `sources` citations |
| `PATCH` | `/api/v1/conversations/{id}` | Owner Only | Rename or archive a conversation |
| `DELETE` | `/api/v1/conversations/{id}` | Owner Only | Permanently delete a conversation and its messages |

---

## 3. Knowledge Base & Documents

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/documents/upload` | Company Admin (or Employee if permitted by org policy) | Upload single or multiple documents (`PDF`, `DOCX`, `TXT`, `MD`), store version, and trigger indexing pipeline |
| `GET` | `/api/v1/documents` | Employee / Admin | List tenant documents with pagination, `search`, `category`, and `status` filters |
| `GET` | `/api/v1/documents/{id}` | Employee / Admin | View document metadata, version history, and indexed chunks with page numbers |
| `PATCH` | `/api/v1/documents/{id}` | Company Admin | Update document title, category, or status (`Indexed`, `Disabled`) |
| `DELETE` | `/api/v1/documents/{id}` | Company Admin | Delete document, stored files, versions, chunks, and vector embeddings |
| `POST` | `/api/v1/documents/{id}/reprocess` | Company Admin | Re-extract, re-chunk, and re-embed document with latest organization chunking settings |
| `POST` | `/api/v1/documents/{id}/replace` | Company Admin | Upload a new file version, invalidate old embeddings, and index new version |

---

## 4. Organization & Member Management

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/organizations/current` | Employee / Admin | Get active organization profile and RAG settings |
| `PATCH` | `/api/v1/organizations/current` | Company Admin | Update organization profile, RAG parameters (`chunk_size`, `chunk_overlap`, `top_k`, `similarity_threshold`), and upload policies |
| `GET` | `/api/v1/organizations/members` | Company Admin | List all members in the current organization with roles and status |
| `POST` | `/api/v1/organizations/members` | Company Admin | Directly create and add a new member account to the organization |
| `POST` | `/api/v1/organizations/invitations` | Company Admin | Create an invitation token for a prospective team member |
| `GET` | `/api/v1/organizations/invitations` | Company Admin | List pending and historical invitations |
| `PATCH` | `/api/v1/organizations/members/{id}` | Company Admin | Update a member's role, department, or active status (prevents self-demotion or privilege escalation to `SUPER_ADMIN`) |
| `DELETE` | `/api/v1/organizations/members/{id}` | Company Admin | Remove a member from the organization |

---

## 5. Feedback, Admin Analytics, Audit Logs & Super Admin

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/feedback` | Employee / Admin | Submit `positive` or `negative` rating and optional comment on an assistant message |
| `GET` | `/api/v1/admin/feedback` | Company Admin | List all employee feedback with conversation context, message content, and filter by rating |
| `GET` | `/api/v1/admin/analytics/overview` | Company Admin | Real-time counts: total employees, total documents, indexed documents, failed jobs, total conversations, total questions, grounded rate, positive feedback rate |
| `GET` | `/api/v1/admin/analytics/usage` | Company Admin | Daily chat usage time-series, top frequently asked questions, user activity leaderboard, and feedback distribution |
| `GET` | `/api/v1/admin/analytics/documents` | Company Admin | Most cited documents, category distribution, and storage consumption |
| `GET` | `/api/v1/admin/audit-logs` | Company Admin | Paginated tenant security and administrative audit logs |
| `GET` | `/api/v1/super-admin/overview` | Super Admin | Platform-wide tenant count, active users, total queries, system health, and organization directory (without exposing private tenant document contents) |
| `POST` | `/api/v1/super-admin/organizations` | Super Admin | Provision a new tenant organization and assign its initial Company Admin |
| `PATCH` | `/api/v1/super-admin/organizations/{id}` | Super Admin | Suspend/activate an organization or update subscription tier |

