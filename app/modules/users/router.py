import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_tenant_scope, require_permissions
from app.common.responses import ok_response
from app.core.database import get_db_session
from app.core.exceptions import AppException
from app.core.security import hash_password
from app.modules.users.models import Permission, Role, RolePermission, User, UserMembership
from app.modules.users.schemas import RoleCreateRequest, UserCreateRequest

router = APIRouter()


@router.get("/users/me")
async def me(current_user: User = Depends(get_current_user)):
    return ok_response(
        {"id": str(current_user.id), "email": current_user.email, "full_name": current_user.full_name}
    )


@router.post("/roles", dependencies=[Depends(require_permissions("user.role.manage"))])
async def create_role(
    payload: RoleCreateRequest,
    db: AsyncSession = Depends(get_db_session),
):
    role = Role(name=payload.name, description=payload.description)
    db.add(role)
    await db.flush()
    if payload.permission_keys:
        permissions = (
            await db.execute(select(Permission).where(Permission.key.in_(payload.permission_keys)))
        ).scalars()
        for permission in permissions:
            db.add(RolePermission(role_id=role.id, permission_id=permission.id))
    await db.commit()
    return ok_response({"role_id": str(role.id), "name": role.name})


@router.post("/users", dependencies=[Depends(require_permissions("user.role.manage"))])
async def create_staff_user(
    payload: UserCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    existing = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if existing:
        raise AppException("USER_ALREADY_EXISTS", "User already exists", status_code=409)

    role = (await db.execute(select(Role).where(Role.name == payload.role_name))).scalar_one_or_none()
    if not role:
        raise AppException("ROLE_NOT_FOUND", "Specified role does not exist", status_code=404)

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    await db.flush()
    db.add(
        UserMembership(
            user_id=user.id,
            tenant_id=membership.tenant_id,
            facility_id=uuid.UUID(payload.facility_id) if payload.facility_id else None,
            department_id=uuid.UUID(payload.department_id) if payload.department_id else None,
            role_id=role.id,
            created_by=str(membership.user_id),
            updated_by=str(membership.user_id),
        )
    )
    await db.commit()
    return ok_response({"user_id": str(user.id), "email": user.email})
