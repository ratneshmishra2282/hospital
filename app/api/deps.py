import uuid

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.exceptions import AppException
from app.core.security import decode_token
from app.modules.users.models import Permission, RolePermission, User, UserMembership

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db_session),
) -> User:
    if not credentials:
        raise AppException("AUTH_REQUIRED", "Authentication required", status_code=401)
    payload = decode_token(credentials.credentials)
    if not payload or not payload.get("sub"):
        raise AppException("INVALID_TOKEN", "Token is invalid or expired", status_code=401)

    user_id = uuid.UUID(payload["sub"])
    user = await db.get(User, user_id)
    if not user or not user.is_active:
        raise AppException("USER_NOT_ACTIVE", "User is not active", status_code=401)
    return user


async def get_tenant_scope(
    current_user: User = Depends(get_current_user),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-Id"),
    db: AsyncSession = Depends(get_db_session),
) -> UserMembership:
    membership_query = select(UserMembership).where(
        UserMembership.user_id == current_user.id,
        UserMembership.is_active.is_(True),
    )

    if x_tenant_id:
        membership_query = membership_query.where(UserMembership.tenant_id == uuid.UUID(x_tenant_id))

    membership = (await db.execute(membership_query.limit(1))).scalar_one_or_none()
    if not membership:
        raise AppException("TENANT_SCOPE_REQUIRED", "No active membership in requested tenant", 403)
    return membership


def require_permissions(*required_keys: str):
    async def _checker(
        membership: UserMembership = Depends(get_tenant_scope),
        db: AsyncSession = Depends(get_db_session),
    ) -> UserMembership:
        permission_query = (
            select(Permission.key)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == membership.role_id)
        )
        permission_keys = {row[0] for row in (await db.execute(permission_query)).all()}
        if not set(required_keys).issubset(permission_keys):
            raise AppException(
                "INSUFFICIENT_PERMISSIONS",
                "User does not have required permissions",
                status_code=403,
            )
        return membership

    return _checker
