from fastapi import APIRouter
from sqlalchemy import text

from app.common.responses import ok_response
from app.core.database import ping_database
from app.core.redis import ping_redis

router = APIRouter()


@router.get("/health")
async def health():
    return ok_response(
        {
            "status": "ok",
            "service": "api",
        }
    )


@router.get("/ready")
async def readiness():
    db_ok = await ping_database(text("SELECT 1"))
    redis_ok = await ping_redis()
    status = "ready" if db_ok and redis_ok else "degraded"
    return ok_response(
        {
            "status": status,
            "dependencies": {"database": db_ok, "redis": redis_ok},
        }
    )
