from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


# ==============================================================================
# AUTHENTICATION & USER SCHEMAS
# ==============================================================================
class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    organization_name: Optional[str] = Field(None, min_length=2, max_length=200)
    invitation_token: Optional[str] = None
    department: Optional[str] = "General"
    job_title: Optional[str] = "Employee"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)
    organization_id: Optional[str] = None


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    reset_token: str
    new_password: str = Field(..., min_length=8, max_length=128)


class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=200)
    current_password: Optional[str] = None
    new_password: Optional[str] = Field(None, min_length=8, max_length=128)


class UserMembershipOut(BaseModel):
    organization_id: str
    organization_name: str
    organization_slug: str
    role: str
    department: Optional[str] = None
    job_title: Optional[str] = None


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    is_active: bool
    is_super_admin: bool
    active_organization_id: Optional[str] = None
    active_organization_name: Optional[str] = None
    active_role: str = "EMPLOYEE"
    allow_employee_upload: bool = False
    memberships: List[UserMembershipOut] = []
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


# ==============================================================================
# ORGANIZATION & MEMBER SCHEMAS
# ==============================================================================
class OrganizationOut(BaseModel):
    id: str
    name: str
    slug: str
    domain: Optional[str] = None
    industry: str
    plan: str
    is_active: bool
    allow_employee_upload: bool
    chunk_size: int
    chunk_overlap: int
    top_k: int
    similarity_threshold: float
    created_at: datetime
    updated_at: datetime


class OrganizationUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=200)
    domain: Optional[str] = None
    industry: Optional[str] = None
    allow_employee_upload: Optional[bool] = None
    chunk_size: Optional[int] = Field(None, ge=150, le=2500)
    chunk_overlap: Optional[int] = Field(None, ge=0, le=600)
    top_k: Optional[int] = Field(None, ge=1, le=12)
    similarity_threshold: Optional[float] = Field(None, ge=0.05, le=0.95)


class MemberCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=200)
    password: str = Field(default="Employee@2026!", min_length=8)
    role_name: str = Field(default="EMPLOYEE", pattern="^(COMPANY_ADMIN|EMPLOYEE)$")
    department: Optional[str] = "General"
    job_title: Optional[str] = "Specialist"


class MemberUpdateRequest(BaseModel):
    role_name: Optional[str] = Field(None, pattern="^(COMPANY_ADMIN|EMPLOYEE)$")
    department: Optional[str] = None
    job_title: Optional[str] = None
    is_active: Optional[bool] = None


class MemberOut(BaseModel):
    id: str
    user_id: str
    email: str
    full_name: str
    role_name: str
    department: Optional[str] = None
    job_title: Optional[str] = None
    is_active: bool
    joined_at: datetime


class InvitationCreateRequest(BaseModel):
    email: EmailStr
    role_name: str = Field(default="EMPLOYEE", pattern="^(COMPANY_ADMIN|EMPLOYEE)$")
    department: Optional[str] = "General"


class InvitationOut(BaseModel):
    id: str
    organization_id: str
    email: str
    role_name: str
    department: Optional[str] = None
    token: str
    status: str
    expires_at: datetime
    created_at: datetime


# ==============================================================================
# DOCUMENT & KNOWLEDGE BASE SCHEMAS
# ==============================================================================
class DocumentUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    category: Optional[str] = Field(None, min_length=1, max_length=100)
    status: Optional[str] = Field(None, pattern="^(Indexed|Disabled)$")


class DocumentChunkOut(BaseModel):
    id: str
    chunk_index: int
    page_number: Optional[int] = None
    content: str
    token_count: int


class DocumentVersionOut(BaseModel):
    id: str
    version_number: int
    filename: str
    file_size: int
    checksum_sha256: str
    change_notes: Optional[str] = None
    created_at: datetime


class DocumentOut(BaseModel):
    id: str
    organization_id: str
    title: str
    filename: str
    file_extension: str
    mime_type: str
    file_size: int
    category: str
    status: str
    error_message: Optional[str] = None
    current_version: int
    page_count: int
    chunk_count: int
    uploader_name: Optional[str] = None
    uploader_email: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DocumentDetailOut(DocumentOut):
    versions: List[DocumentVersionOut] = []
    chunks: List[DocumentChunkOut] = []


# ==============================================================================
# CHAT, CONVERSATION & CITATION SCHEMAS
# ==============================================================================
class SourceCitationOut(BaseModel):
    id: Optional[str] = None
    document_id: Optional[str] = None
    chunk_id: Optional[str] = None
    document_name: str
    category: Optional[str] = None
    page_number: Optional[int] = None
    excerpt: str
    similarity_score: float
    rank_order: int = 1


class MessageOut(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    is_grounded: bool
    confidence_score: float
    needs_human_escalation: bool = False
    escalation_reason: Optional[str] = None
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    latency_ms: int
    sources: List[SourceCitationOut] = []
    user_feedback: Optional[str] = None
    created_at: datetime


class ConversationCreateRequest(BaseModel):
    title: Optional[str] = Field(default="New Conversation", max_length=255)


class ConversationUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    is_archived: Optional[bool] = None


class ConversationOut(BaseModel):
    id: str
    organization_id: str
    user_id: str
    title: str
    is_archived: bool
    message_count: int = 0
    last_message_preview: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ConversationDetailOut(ConversationOut):
    messages: List[MessageOut] = []


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=4000)
    conversation_id: Optional[str] = None
    category_filter: Optional[str] = None
    top_k: Optional[int] = Field(None, ge=1, le=10)


class ChatResponse(BaseModel):
    conversation_id: str
    conversation_title: str
    user_message: MessageOut
    assistant_message: MessageOut


# ==============================================================================
# FEEDBACK, ANALYTICS & AUDIT SCHEMAS
# ==============================================================================
class FeedbackCreateRequest(BaseModel):
    message_id: str
    rating: str = Field(..., pattern="^(positive|negative)$")
    comment: Optional[str] = Field(None, max_length=1000)


class FeedbackOut(BaseModel):
    id: str
    organization_id: str
    user_id: str
    user_email: str
    user_name: str
    conversation_id: str
    message_id: str
    question_preview: Optional[str] = None
    answer_preview: str
    rating: str
    comment: Optional[str] = None
    created_at: datetime


class AuditLogOut(BaseModel):
    id: str
    organization_id: Optional[str] = None
    user_id: Optional[str] = None
    actor_email: str
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    ip_address: Optional[str] = None
    details_json: Optional[Dict[str, Any]] = None
    created_at: datetime


class SuperAdminOrgCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    domain: Optional[str] = None
    industry: str = "Enterprise"
    plan: str = Field(default="enterprise", pattern="^(free|pro|enterprise)$")
    admin_email: EmailStr
    admin_name: str = Field(..., min_length=2, max_length=200)
    admin_password: str = Field(default="Admin@2026!", min_length=8)


class SuperAdminOrgUpdateRequest(BaseModel):
    is_active: Optional[bool] = None
    plan: Optional[str] = Field(None, pattern="^(free|pro|enterprise)$")


class EscalationCreateRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=4000)
    ai_answer: Optional[str] = None
    confidence_score: float = 0.0
    conversation_id: Optional[str] = None
    message_id: Optional[str] = None
    requester_name: str = Field(default="Karyawan", max_length=200)
    requester_contact: Optional[str] = Field(default=None, max_length=200)
    assigned_department: str = Field(default="Tim HR & Operasional", max_length=120)
    reason: str = Field(default="Chatbot tidak menemukan jawaban / ragu")


class EscalationResolveRequest(BaseModel):
    human_answer: str = Field(..., min_length=2, max_length=5000)
    add_to_knowledge_base: bool = True
    category: str = "HR & People"


class EscalationOut(BaseModel):
    id: str
    organization_id: str
    conversation_id: Optional[str] = None
    message_id: Optional[str] = None
    requester_name: str
    requester_contact: Optional[str] = None
    question: str
    ai_answer: Optional[str] = None
    confidence_score: float
    reason: str
    status: str
    assigned_department: str
    human_answer: Optional[str] = None
    answered_by_email: Optional[str] = None
    added_to_kb: bool
    created_at: datetime
    updated_at: datetime


