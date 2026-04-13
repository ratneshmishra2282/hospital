from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.responses import ok_response
from app.core.database import get_db_session
from app.modules.auth.schemas import BootstrapAdminRequest, LoginRequest, LogoutRequest, RefreshRequest
from app.modules.auth.service import bootstrap_super_admin, login_user, logout_user, refresh_user_token

router = APIRouter(prefix="/auth")


@router.post("/login")
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db_session)):
    token_data = await login_user(db, payload.email, payload.password)
    return ok_response(token_data)


@router.post("/refresh")
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db_session)):
    token_data = await refresh_user_token(db, payload.refresh_token)
    return ok_response(token_data)


@router.post("/logout")
async def logout(payload: LogoutRequest, db: AsyncSession = Depends(get_db_session)):
    await logout_user(db, payload.refresh_token)
    return ok_response({"success": True})


@router.post("/bootstrap")
async def bootstrap(payload: BootstrapAdminRequest, db: AsyncSession = Depends(get_db_session)):
    result = await bootstrap_super_admin(
        db=db,
        tenant_name=payload.tenant_name,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
    )
    return ok_response(result)
