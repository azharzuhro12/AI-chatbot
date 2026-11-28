from datetime import datetime, timedelta, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from app.api.auth import ensure_default_roles
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_context, require_company_admin
from app.core.security import generate_secure_token, hash_password
from app.models.entities import Invitation, Organization, OrganizationMember, Role, User
from app.schemas.api_schemas import (
    InvitationCreateRequest,
    InvitationOut,
    MemberCreateRequest,
    MemberOut,
    MemberUpdateRequest,
    OrganizationOut,
    OrganizationUpdateRequest,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/organizations", tags=["Organizations & Members"])


def _to_member_out(db: Session, m: OrganizationMember) -> MemberOut:
    u = db.query(User).filter(User.id == m.user_id).first()
    r = db.query(Role).filter(Role.id == m.role_id).first()
    return MemberOut(
        id=m.id,
        user_id=m.user_id,
        email=u.email if u else "unknown@company.com",
        full_name=u.full_name if u else "Unknown User",
        role_name=r.name if r else "EMPLOYEE",
        department=m.department,
        job_title=m.job_title,
        is_active=m.is_active and (u.is_active if u else False),
        joined_at=m.joined_at,
    )


@router.get("/current", response_model=OrganizationOut)
def get_current_organization(
    ctx: AuthContext = Depends(get_current_context),
):
    if not ctx.organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active organization found for current user.",
        )
    return ctx.organization


@router.patch("/current", response_model=OrganizationOut)
def update_current_organization(
    payload: OrganizationUpdateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org = ctx.organization
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found.")

    changes = {}
    for field in (
        "name",
        "domain",
        "industry",
        "allow_employee_upload",
        "chunk_size",
        "chunk_overlap",
        "top_k",
        "similarity_threshold",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(org, field, val)
            changes[field] = val

    if org.chunk_overlap >= org.chunk_size:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="chunk_overlap must be smaller than chunk_size.",
        )

    db.commit()
    db.refresh(org)

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="organization.settings_update",
        resource_type="organization",
        organization_id=org.id,
        user_id=ctx.user.id,
        resource_id=org.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details=changes,
    )
    return org


@router.get("/members", response_model=List[MemberOut])
def list_organization_members(
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    members = (
        db.query(OrganizationMember)
        .filter(OrganizationMember.organization_id == org_id)
        .order_by(OrganizationMember.joined_at.asc())
        .all()
    )
    return [_to_member_out(db, m) for m in members]


@router.post("/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def add_organization_member(
    payload: MemberCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    roles_map = ensure_default_roles(db)
    email_norm = payload.email.strip().lower()

    if payload.role_name not in ("COMPANY_ADMIN", "EMPLOYEE"):
        raise HTTPException(status_code=403, detail="Cannot assign privileged platform roles.")

    user = db.query(User).filter(User.email == email_norm).first()
    if not user:
        user = User(
            email=email_norm,
            full_name=payload.full_name.strip(),
            password_hash=hash_password(payload.password),
            is_active=True,
            is_super_admin=False,
        )
        db.add(user)
        db.flush()

    existing_mem = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == user.id,
        )
        .first()
    )
    if existing_mem:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a member of this organization.",
        )

    role_obj = roles_map[payload.role_name]
    mem = OrganizationMember(
        organization_id=org_id,
        user_id=user.id,
        role_id=role_obj.id,
        department=payload.department or "General",
        job_title=payload.job_title or "Employee",
        is_active=True,
    )
    db.add(mem)
    db.commit()
    db.refresh(mem)

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="member.create",
        resource_type="organization_member",
        organization_id=org_id,
        user_id=ctx.user.id,
        resource_id=mem.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details={"member_email": user.email, "role": payload.role_name},
    )
    return _to_member_out(db, mem)


@router.get("/invitations", response_model=List[InvitationOut])
def list_invitations(
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    return (
        db.query(Invitation)
        .filter(Invitation.organization_id == org_id)
        .order_by(Invitation.created_at.desc())
        .all()
    )


@router.post("/invitations", response_model=InvitationOut, status_code=status.HTTP_201_CREATED)
def create_invitation(
    payload: InvitationCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    if payload.role_name not in ("COMPANY_ADMIN", "EMPLOYEE"):
        raise HTTPException(status_code=403, detail="Invalid role for invitation.")

    token = generate_secure_token(24)
    invite = Invitation(
        organization_id=org_id,
        email=payload.email.strip().lower(),
        role_name=payload.role_name,
        department=payload.department or "General",
        token=token,
        invited_by_id=ctx.user.id,
        status="pending",
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="member.invite",
        resource_type="invitation",
        organization_id=org_id,
        user_id=ctx.user.id,
        resource_id=invite.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details={"invited_email": invite.email, "role": invite.role_name},
    )
    return invite


@router.patch("/members/{member_id}", response_model=MemberOut)
def update_organization_member(
    member_id: str,
    payload: MemberUpdateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    roles_map = ensure_default_roles(db)

    mem = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == org_id,
        )
        .first()
    )
    if not mem:
        raise HTTPException(status_code=404, detail="Organization member not found.")

    user = db.query(User).filter(User.id == mem.user_id).first()
    changes = {}

    if payload.role_name is not None:
        if payload.role_name not in ("COMPANY_ADMIN", "EMPLOYEE"):
            raise HTTPException(status_code=403, detail="Privilege escalation is forbidden.")
        if mem.user_id == ctx.user.id and payload.role_name != "COMPANY_ADMIN" and not ctx.is_super_admin:
            raise HTTPException(
                status_code=400,
                detail="You cannot demote your own administrator role.",
            )
        mem.role_id = roles_map[payload.role_name].id
        changes["role"] = payload.role_name

    if payload.department is not None:
        mem.department = payload.department
        changes["department"] = payload.department

    if payload.job_title is not None:
        mem.job_title = payload.job_title
        changes["job_title"] = payload.job_title

    if payload.is_active is not None:
        if mem.user_id == ctx.user.id and not payload.is_active:
            raise HTTPException(status_code=400, detail="You cannot deactivate your own account.")
        mem.is_active = payload.is_active
        if user:
            user.is_active = payload.is_active
        changes["is_active"] = payload.is_active

    db.commit()
    db.refresh(mem)

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="member.update",
        resource_type="organization_member",
        organization_id=org_id,
        user_id=ctx.user.id,
        resource_id=mem.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details=changes,
    )
    return _to_member_out(db, mem)


@router.delete("/members/{member_id}")
def remove_organization_member(
    member_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_company_admin),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    mem = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == org_id,
        )
        .first()
    )
    if not mem:
        raise HTTPException(status_code=404, detail="Organization member not found.")
    if mem.user_id == ctx.user.id:
        raise HTTPException(status_code=400, detail="You cannot remove yourself from the organization.")

    target_user = db.query(User).filter(User.id == mem.user_id).first()
    target_email = target_user.email if target_user else mem.user_id
    db.delete(mem)
    db.commit()

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="member.remove",
        resource_type="organization_member",
        organization_id=org_id,
        user_id=ctx.user.id,
        resource_id=member_id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details={"removed_email": target_email},
    )
    return {"status": "ok", "message": "Member removed from organization."}

