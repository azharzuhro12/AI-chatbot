export interface UserMembership {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  role: "SUPER_ADMIN" | "COMPANY_ADMIN" | "EMPLOYEE";
  department?: string | null;
  job_title?: string | null;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_super_admin: boolean;
  active_organization_id: string | null;
  active_organization_name: string | null;
  active_role: "SUPER_ADMIN" | "COMPANY_ADMIN" | "EMPLOYEE";
  allow_employee_upload: boolean;
  memberships: UserMembership[];
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
}

export interface SourceCitation {
  id?: string;
  document_id?: string | null;
  chunk_id?: string | null;
  document_name: string;
  category?: string | null;
  page_number?: number | null;
  excerpt: string;
  similarity_score: number;
  rank_order: number;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  is_grounded: boolean;
  confidence_score: number;
  needs_human_escalation?: boolean;
  escalation_reason?: string | null;
  llm_provider?: string | null;
  llm_model?: string | null;
  latency_ms: number;
  sources: SourceCitation[];
  user_feedback?: "positive" | "negative" | null;
  created_at: string;
}

export interface EscalationTicketItem {
  id: string;
  organization_id: string;
  conversation_id?: string | null;
  message_id?: string | null;
  requester_name: string;
  requester_contact?: string | null;
  question: string;
  ai_answer?: string | null;
  confidence_score: number;
  reason: string;
  status: "pending" | "answered" | "resolved";
  assigned_department: string;
  human_answer?: string | null;
  answered_by_email?: string | null;
  added_to_kb: boolean;
  created_at: string;
  updated_at: string;
}

export interface ConversationSummary {
  id: string;
  organization_id: string;
  user_id: string;
  title: string;
  is_archived: boolean;
  message_count: number;
  last_message_preview?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ChatMessage[];
}

export interface ChatResponsePayload {
  conversation_id: string;
  conversation_title: string;
  user_message: ChatMessage;
  assistant_message: ChatMessage;
}

export interface DocumentItem {
  id: string;
  organization_id: string;
  title: string;
  filename: string;
  file_extension: string;
  mime_type: string;
  file_size: number;
  category: string;
  status: "Pending" | "Processing" | "Indexed" | "Failed" | "Disabled";
  error_message?: string | null;
  current_version: number;
  page_count: number;
  chunk_count: number;
  uploader_name?: string | null;
  uploader_email?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentChunkItem {
  id: string;
  chunk_index: number;
  page_number?: number | null;
  content: string;
  token_count: number;
}

export interface DocumentVersionItem {
  id: string;
  version_number: number;
  filename: string;
  file_size: number;
  checksum_sha256: string;
  change_notes?: string | null;
  created_at: string;
}

export interface DocumentDetail extends DocumentItem {
  versions: DocumentVersionItem[];
  chunks: DocumentChunkItem[];
}

export interface OrganizationDetail {
  id: string;
  name: string;
  slug: string;
  domain?: string | null;
  industry: string;
  plan: string;
  is_active: boolean;
  allow_employee_upload: boolean;
  chunk_size: number;
  chunk_overlap: number;
  top_k: number;
  similarity_threshold: number;
  created_at: string;
  updated_at: string;
}

export interface OrganizationMemberItem {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  role_name: "COMPANY_ADMIN" | "EMPLOYEE" | "SUPER_ADMIN";
  department?: string | null;
  job_title?: string | null;
  is_active: boolean;
  joined_at: string;
}

export interface InvitationItem {
  id: string;
  organization_id: string;
  email: string;
  role_name: string;
  department?: string | null;
  token: string;
  status: string;
  expires_at: string;
  created_at: string;
}

export interface FeedbackItem {
  id: string;
  organization_id: string;
  user_id: string;
  user_email: string;
  user_name: string;
  conversation_id: string;
  message_id: string;
  question_preview?: string | null;
  answer_preview: string;
  rating: "positive" | "negative";
  comment?: string | null;
  created_at: string;
}

export interface AuditLogItem {
  id: string;
  organization_id?: string | null;
  user_id?: string | null;
  actor_email: string;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  ip_address?: string | null;
  details_json?: Record<string, unknown> | null;
  created_at: string;
}

