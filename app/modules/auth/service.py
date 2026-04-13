from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppException
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.audit.service import create_audit_log
from app.modules.auth.models import RefreshToken
from app.modules.tenancy.models import Tenant, TenantSettings
from app.modules.users.models import Permission, Role, RolePermission, User, UserMembership


async def login_user(db: AsyncSession, email: str, password: str) -> dict:
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user or not verify_password(password, user.password_hash):
        await create_audit_log(
            db,
            action="auth.login_failed",
            entity_type="user",
            entity_id=email,
            metadata={"reason": "invalid_credentials"},
        )
        raise AppException("INVALID_CREDENTIALS", "Invalid email or password", status_code=401)

    access_token = create_access_token(str(user.id))
    refresh_token = create_refresh_token(str(user.id))
    refresh_expiry = datetime.now(UTC) + timedelta(
        minutes=settings.jwt_refresh_token_expire_minutes
    )

    db_refresh = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(refresh_token),
        expires_at=refresh_expiry,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    db.add(db_refresh)
    await create_audit_log(
        db,
        action="auth.login_success",
        entity_type="user",
        entity_id=str(user.id),
        metadata={},
    )
    await db.commit()
    return {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer"}


async def refresh_user_token(db: AsyncSession, refresh_token: str) -> dict:
    payload = decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh" or not payload.get("sub"):
        raise AppException("INVALID_REFRESH_TOKEN", "Invalid refresh token", status_code=401)

    token_hash = hash_token(refresh_token)
    token_row = (
        await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    ).scalar_one_or_none()
    if not token_row or token_row.revoked_at is not None or token_row.expires_at < datetime.now(UTC):
        raise AppException("REFRESH_TOKEN_REVOKED", "Refresh token is revoked or expired", status_code=401)

    token_row.revoked_at = datetime.now(UTC)
    new_access = create_access_token(payload["sub"])
    new_refresh = create_refresh_token(payload["sub"])
    new_expiry = datetime.now(UTC) + timedelta(minutes=settings.jwt_refresh_token_expire_minutes)
    db.add(
        RefreshToken(
            user_id=token_row.user_id,
            token_hash=hash_token(new_refresh),
            expires_at=new_expiry,
            created_by=payload["sub"],
            updated_by=payload["sub"],
        )
    )
    await create_audit_log(
        db,
        action="auth.refresh",
        entity_type="user",
        entity_id=payload["sub"],
        metadata={},
    )
    await db.commit()
    return {"access_token": new_access, "refresh_token": new_refresh, "token_type": "bearer"}


async def logout_user(db: AsyncSession, refresh_token: str) -> None:
    token_hash = hash_token(refresh_token)
    token_row = (
        await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    ).scalar_one_or_none()
    if token_row and token_row.revoked_at is None:
        token_row.revoked_at = datetime.now(UTC)
        await create_audit_log(
            db,
            action="auth.logout",
            entity_type="user",
            entity_id=str(token_row.user_id),
            metadata={},
        )
        await db.commit()


async def bootstrap_super_admin(
    db: AsyncSession, tenant_name: str, full_name: str, email: str, password: str
) -> dict:
    existing_user = (await db.execute(select(User.id).limit(1))).scalar_one_or_none()
    if existing_user:
        raise AppException("BOOTSTRAP_NOT_ALLOWED", "Bootstrap is already completed", status_code=409)

    tenant = Tenant(name=tenant_name, created_by="system", updated_by="system")
    db.add(tenant)
    await db.flush()
    db.add(TenantSettings(tenant_id=tenant.id, created_by="system", updated_by="system"))

    permission_keys = [
        "patient.manage",
        "appointment.manage",
        "encounter.manage",
        "admission.manage",
        "billing.manage",
        "pharmacy.manage",
        "lab.manage",
        "user.role.manage",
        "report.view",
        "settings.config.manage",
        "audit.view",
    ]
    permissions: list[Permission] = []
    for key in permission_keys:
        permission = Permission(key=key, description=key, created_by="system", updated_by="system")
        db.add(permission)
        permissions.append(permission)

    role = Role(
        name="tenant_admin",
        description="Initial tenant admin role",
        created_by="system",
        updated_by="system",
    )
    db.add(role)
    await db.flush()
    for permission in permissions:
        db.add(
            RolePermission(
                role_id=role.id,
                permission_id=permission.id,
                created_by="system",
                updated_by="system",
            )
        )

    user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        created_by="system",
        updated_by="system",
    )
    db.add(user)
    await db.flush()
    db.add(
        UserMembership(
            user_id=user.id,
            tenant_id=tenant.id,
            role_id=role.id,
            is_active=True,
            created_by="system",
            updated_by="system",
        )
    )

    await create_audit_log(
        db,
        action="auth.bootstrap_completed",
        entity_type="tenant",
        entity_id=str(tenant.id),
        metadata={"email": email},
        tenant_id=tenant.id,
        actor_user_id=user.id,
    )
    await db.commit()
    return {"tenant_id": str(tenant.id), "admin_user_id": str(user.id)}
