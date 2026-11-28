import re
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_context
from app.core.rate_limit import enforce_rate_limit
from app.core.security import (
    create_access_token,
    create_refresh_token_payload,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.entities import (
    Invitation,
    Organization,
    OrganizationMember,
    RefreshToken,
    Role,
    User,
)
from app.schemas.api_schemas import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    UserMembershipOut,
    UserOut,
)
from app.services.audit_service import record_audit_log

router = APIRouter(tags=["Authentication & Users"])


def slugify_org(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "organization"
    return base[:90]


def build_user_out(db: Session, user: User, active_org_id: Optional[str] = None) -> UserOut:
    memberships = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.user_id == user.id,
            OrganizationMember.is_active.is_(True),
        )
        .all()
    )
    mem_list = []
    active_org_name = None
    active_role = "SUPER_ADMIN" if user.is_super_admin else "EMPLOYEE"
    allow_emp_upload = False
    chosen_org_id = active_org_id

    for m in memberships:
        org = db.query(Organization).filter(Organization.id == m.organization_id).first()
        role = db.query(Role).filter(Role.id == m.role_id).first()
        if not org:
            continue
        r_name = role.name if role else "EMPLOYEE"
        mem_list.append(
            UserMembershipOut(
                organization_id=org.id,
                organization_name=org.name,
                organization_slug=org.slug,
                role=r_name,
                department=m.department,
                job_title=m.job_title,
            )
        )
        if not chosen_org_id or chosen_org_id == org.id:
            chosen_org_id = org.id
            active_org_name = org.name
            active_role = "SUPER_ADMIN" if user.is_super_admin and r_name == "SUPER_ADMIN" else r_name
            allow_emp_upload = org.allow_employee_upload

    if user.is_super_admin and active_role == "EMPLOYEE":
        active_role = "SUPER_ADMIN"

    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_super_admin=user.is_super_admin,
        active_organization_id=chosen_org_id,
        active_organization_name=active_org_name,
        active_role=active_role,
        allow_employee_upload=allow_emp_upload,
        memberships=mem_list,
        created_at=user.created_at,
    )


def ensure_default_roles(db: Session) -> dict[str, Role]:
    defaults = {
        "SUPER_ADMIN": "Platform Super Administrator",
        "COMPANY_ADMIN": "Organization Workspace Administrator",
        "EMPLOYEE": "Organization Employee & Chatbot User",
    }
    roles_map: dict[str, Role] = {}
    for name, desc in defaults.items():
        r = db.query(Role).filter(Role.name == name).first()
        if not r:
            r = Role(name=name, description=desc)
            db.add(r)
            db.flush()
        roles_map[name] = r
    db.commit()
    return roles_map


@router.post("/auth/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    enforce_rate_limit(request, scope="auth_register", max_requests=25, window_seconds=60)
    roles_map = ensure_default_roles(db)

    email_norm = payload.email.strip().lower()
    existing_user = db.query(User).filter(User.email == email_norm).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    org: Optional[Organization] = None
    assigned_role_name = "COMPANY_ADMIN"
    department = payload.department or "General"

    if payload.invitation_token:
        invite = (
            db.query(Invitation)
            .filter(
                Invitation.token == payload.invitation_token,
                Invitation.status == "pending",
            )
            .first()
        )
        if not invite:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or already used invitation token.",
            )
        now = datetime.now(timezone.utc)
        exp = invite.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now:
            invite.status = "expired"
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This invitation token has expired.",
            )
        org = db.query(Organization).filter(Organization.id == invite.organization_id).first()
        if not org or not org.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Target organization is unavailable.",
            )
        assigned_role_name = invite.role_name if invite.role_name in ("COMPANY_ADMIN", "EMPLOYEE") else "EMPLOYEE"
        department = invite.department or department
        invite.status = "accepted"
    else:
        if not payload.organization_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Either organization_name or invitation_token is required.",
            )
        base_slug = slugify_org(payload.organization_name)
        slug = base_slug
        idx = 1
        while db.query(Organization).filter(Organization.slug == slug).first():
            idx += 1
            slug = f"{base_slug}-{idx}"
        org = Organization(
            name=payload.organization_name.strip(),
            slug=slug,
            domain=email_norm.split("@")[-1] if "@" in email_norm else None,
            plan="enterprise",
            is_active=True,
        )
        db.add(org)
        db.flush()

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        is_super_admin=False,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    role_obj = roles_map[assigned_role_name]
    member = OrganizationMember(
        organization_id=org.id,
        user_id=user.id,
        role_id=role_obj.id,
        department=department,
        job_title=payload.job_title or ("Administrator" if assigned_role_name == "COMPANY_ADMIN" else "Employee"),
        is_active=True,
    )
    db.add(member)

    rt_data = create_refresh_token_payload(user.id)
    rt = RefreshToken(
        user_id=user.id,
        token_hash=rt_data["token_hash"],
        jti=rt_data["jti"],
        user_agent=request.headers.get("user-agent", "")[:250],
        ip_address=request.client.host if request.client else "127.0.0.1",
        expires_at=rt_data["expires_at"],
    )
    db.add(rt)
    db.commit()
    db.refresh(user)

    record_audit_log(
        db=db,
        actor_email=user.email,
        action="auth.register",
        resource_type="user",
        organization_id=org.id,
        user_id=user.id,
        resource_id=user.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details={"role": assigned_role_name, "organization": org.name},
    )

    access_token = create_access_token(
        user_id=user.id,
        organization_id=org.id,
        role=assigned_role_name,
        is_super_admin=user.is_super_admin,
    )
    user_out = build_user_out(db, user, active_org_id=org.id)
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        max_age=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=rt_data["raw_token"],
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user_out,
    )


@router.post("/auth/login", response_model=AuthTokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    enforce_rate_limit(request, scope="auth_login", max_requests=30, window_seconds=60)
    email_norm = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    now = datetime.now(timezone.utc)
    if user.locked_until:
        locked_until = user.locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Account is temporarily locked due to repeated failed login attempts. Please try again later.",
            )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 5:
            user.locked_until = now + timedelta(minutes=15)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated by an administrator.",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now

    user_out = build_user_out(db, user, active_org_id=payload.organization_id)
    if not user_out.active_organization_id and not user.is_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User does not belong to any active organization.",
        )

    rt_data = create_refresh_token_payload(user.id)
    rt = RefreshToken(
        user_id=user.id,
        token_hash=rt_data["token_hash"],
        jti=rt_data["jti"],
        user_agent=request.headers.get("user-agent", "")[:250],
        ip_address=request.client.host if request.client else "127.0.0.1",
        expires_at=rt_data["expires_at"],
    )
    db.add(rt)
    db.commit()

    record_audit_log(
        db=db,
        actor_email=user.email,
        action="auth.login",
        resource_type="session",
        organization_id=user_out.active_organization_id,
        user_id=user.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
        details={"role": user_out.active_role},
    )

    access_token = create_access_token(
        user_id=user.id,
        organization_id=user_out.active_organization_id,
        role=user_out.active_role,
        is_super_admin=user.is_super_admin,
    )
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        max_age=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=rt_data["raw_token"],
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user_out,
    )


@router.post("/auth/logout")
def logout(
    request: Request,
    response: Response,
    payload: Optional[RefreshTokenRequest] = None,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    if payload and payload.refresh_token:
        th = hash_token(payload.refresh_token)
        rt = db.query(RefreshToken).filter(RefreshToken.token_hash == th).first()
        if rt:
            rt.is_revoked = True
            db.commit()
    else:
        db.query(RefreshToken).filter(
            RefreshToken.user_id == ctx.user.id,
            RefreshToken.is_revoked.is_(False),
        ).update({"is_revoked": True})
        db.commit()

    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="auth.logout",
        resource_type="session",
        organization_id=ctx.organization.id if ctx.organization else None,
        user_id=ctx.user.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
    )
    response.delete_cookie("access_token")
    return {"status": "ok", "message": "Successfully logged out."}


@router.post("/auth/refresh", response_model=AuthTokenResponse)
def refresh_access_token(
    payload: RefreshTokenRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    enforce_rate_limit(request, scope="auth_refresh", max_requests=30, window_seconds=60)
    th = hash_token(payload.refresh_token)
    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == th).first()
    now = datetime.now(timezone.utc)

    if not rt or rt.is_revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked refresh token.",
        )

    exp = rt.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        rt.is_revoked = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
        )

    user = db.query(User).filter(User.id == rt.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive.",
        )

    # Rotate refresh token
    rt.is_revoked = True
    new_rt_data = create_refresh_token_payload(user.id)
    new_rt = RefreshToken(
        user_id=user.id,
        token_hash=new_rt_data["token_hash"],
        jti=new_rt_data["jti"],
        user_agent=request.headers.get("user-agent", "")[:250],
        ip_address=request.client.host if request.client else "127.0.0.1",
        expires_at=new_rt_data["expires_at"],
    )
    db.add(new_rt)
    db.commit()

    user_out = build_user_out(db, user)
    access_token = create_access_token(
        user_id=user.id,
        organization_id=user_out.active_organization_id,
        role=user_out.active_role,
        is_super_admin=user.is_super_admin,
    )
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        max_age=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=new_rt_data["raw_token"],
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user_out,
    )


@router.post("/auth/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    enforce_rate_limit(request, scope="auth_forgot", max_requests=10, window_seconds=60)
    email_norm = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()
    raw_reset_token: Optional[str] = None

    if user and user.is_active:
        raw_reset_token = generate_secure_token(24)
        user.reset_token_hash = hash_token(raw_reset_token)
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
        db.commit()
        record_audit_log(
            db=db,
            actor_email=user.email,
            action="auth.forgot_password",
            resource_type="user",
            user_id=user.id,
            resource_id=user.id,
            ip_address=request.client.host if request.client else "127.0.0.1",
        )

    res = {
        "status": "ok",
        "message": "If an account matches that email, a password reset token has been generated.",
    }
    if settings.APP_ENV in ("development", "test") and raw_reset_token:
        res["reset_token"] = raw_reset_token
    return res


@router.post("/auth/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    enforce_rate_limit(request, scope="auth_reset", max_requests=10, window_seconds=60)
    th = hash_token(payload.reset_token)
    user = db.query(User).filter(User.reset_token_hash == th).first()
    now = datetime.now(timezone.utc)

    if not user or not user.reset_token_expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token has expired.",
        )

    user.password_hash = hash_password(payload.new_password)
    user.reset_token_hash = None
    user.reset_token_expires_at = None
    user.failed_login_attempts = 0
    user.locked_until = None
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({"is_revoked": True})
    db.commit()

    record_audit_log(
        db=db,
        actor_email=user.email,
        action="auth.reset_password",
        resource_type="user",
        user_id=user.id,
        resource_id=user.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
    )
    return {"status": "ok", "message": "Password has been reset successfully."}


@router.get("/users/me", response_model=UserOut)
def get_me(
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    return build_user_out(
        db,
        ctx.user,
        active_org_id=ctx.organization.id if ctx.organization else None,
    )


@router.patch("/users/me", response_model=UserOut)
def update_me(
    payload: UpdateProfileRequest,
    request: Request,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    if payload.full_name:
        ctx.user.full_name = payload.full_name.strip()

    if payload.new_password:
        if not payload.current_password or not verify_password(
            payload.current_password, ctx.user.password_hash
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )
        ctx.user.password_hash = hash_password(payload.new_password)

    db.commit()
    db.refresh(ctx.user)
    record_audit_log(
        db=db,
        actor_email=ctx.user.email,
        action="user.profile_update",
        resource_type="user",
        organization_id=ctx.organization.id if ctx.organization else None,
        user_id=ctx.user.id,
        resource_id=ctx.user.id,
        ip_address=request.client.host if request.client else "127.0.0.1",
    )
    return build_user_out(
        db,
        ctx.user,
        active_org_id=ctx.organization.id if ctx.organization else None,
    )

