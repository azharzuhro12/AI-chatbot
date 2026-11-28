from dataclasses import dataclass
from typing import Optional
import jwt
from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.entities import Organization, OrganizationMember, Role, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: User
    organization: Optional[Organization]
    membership: Optional[OrganizationMember]
    role_name: str  # SUPER_ADMIN | COMPANY_ADMIN | EMPLOYEE

    @property
    def organization_id(self) -> str:
        if not self.organization:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No active organization context for this user.",
            )
        return self.organization.id

    @property
    def is_company_admin(self) -> bool:
        return self.role_name in ("COMPANY_ADMIN", "SUPER_ADMIN")

    @property
    def is_super_admin(self) -> bool:
        return self.user.is_super_admin or self.role_name == "SUPER_ADMIN"


def get_current_context(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    access_token_cookie: Optional[str] = Cookie(default=None, alias="access_token"),
    x_org_id: Optional[str] = Header(default=None, alias="X-Organization-Id"),
    db: Session = Depends(get_db),
) -> AuthContext:
    token: Optional[str] = None
    if credentials and credentials.credentials:
        token = credentials.credentials
    elif access_token_cookie:
        token = access_token_cookie

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
        )

    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type.",
        )

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or no longer exists.",
        )

    target_org_id = x_org_id or payload.get("org_id")
    membership: Optional[OrganizationMember] = None
    organization: Optional[Organization] = None

    if target_org_id:
        membership = (
            db.query(OrganizationMember)
            .filter(
                OrganizationMember.user_id == user.id,
                OrganizationMember.organization_id == target_org_id,
                OrganizationMember.is_active.is_(True),
            )
            .first()
        )

    if not membership:
        membership = (
            db.query(OrganizationMember)
            .filter(
                OrganizationMember.user_id == user.id,
                OrganizationMember.is_active.is_(True),
            )
            .first()
        )

    role_name = "SUPER_ADMIN" if user.is_super_admin else "EMPLOYEE"
    if membership:
        organization = (
            db.query(Organization)
            .filter(Organization.id == membership.organization_id)
            .first()
        )
        if organization and not organization.is_active and not user.is_super_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your organization workspace is currently suspended.",
            )
        role = db.query(Role).filter(Role.id == membership.role_id).first()
        if role:
            role_name = role.name
        if user.is_super_admin and role_name == "EMPLOYEE":
            role_name = "SUPER_ADMIN"

    return AuthContext(
        user=user,
        organization=organization,
        membership=membership,
        role_name=role_name,
    )


def require_company_admin(
    ctx: AuthContext = Depends(get_current_context),
) -> AuthContext:
    if not ctx.is_company_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Company Administrator privileges are required for this action.",
        )
    return ctx


def require_super_admin(
    ctx: AuthContext = Depends(get_current_context),
) -> AuthContext:
    if not ctx.is_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super Administrator privileges are required for this action.",
        )
    return ctx


def get_chat_context_or_guest(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    access_token_cookie: Optional[str] = Cookie(default=None, alias="access_token"),
    x_org_id: Optional[str] = Header(default=None, alias="X-Organization-Id"),
    db: Session = Depends(get_db),
) -> AuthContext:
    """
    Allows direct public/employee access to the Chatbot without forcing a login screen first.
    If a valid token is present, uses that authenticated user & organization.
    If no token is present, uses the default company workspace (Nusantara Tech Corp) guest/employee context.
    """
    has_token = bool((credentials and credentials.credentials) or access_token_cookie)
    if has_token:
        return get_current_context(
            request=request,
            credentials=credentials,
            access_token_cookie=access_token_cookie,
            x_org_id=x_org_id,
            db=db,
        )

    org = (
        db.query(Organization)
        .filter(Organization.slug == "nusantara-tech", Organization.is_active.is_(True))
        .first()
    )
    if not org:
        org = db.query(Organization).filter(Organization.is_active.is_(True)).first()

    emp_user = (
        db.query(User)
        .filter(User.email == "budi.santoso@nusantaratech.co.id")
        .first()
    )
    if not emp_user:
        emp_user = db.query(User).filter(User.is_active.is_(True)).first()

    membership = None
    if org and emp_user:
        membership = (
            db.query(OrganizationMember)
            .filter(
                OrganizationMember.organization_id == org.id,
                OrganizationMember.user_id == emp_user.id,
            )
            .first()
        )

    return AuthContext(
        user=emp_user,
        organization=org,
        membership=membership,
        role_name="EMPLOYEE",
    )


