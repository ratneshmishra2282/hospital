from fastapi import APIRouter

from app.api.v1.endpoints.health import router as health_router
from app.modules.admissions.router import router as admissions_router
from app.modules.appointments.router import router as appointments_router
from app.modules.auth.router import router as auth_router
from app.modules.billing.router import router as billing_router
from app.modules.encounters.router import router as encounters_router
from app.modules.lab.router import router as lab_router
from app.modules.notifications.router import router as notifications_router
from app.modules.patients.router import router as patients_router
from app.modules.pharmacy.router import router as pharmacy_router
from app.modules.reports.router import router as reports_router
from app.modules.tenancy.router import router as tenancy_router
from app.modules.users.router import router as users_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(auth_router, tags=["auth"])
api_router.include_router(tenancy_router, tags=["tenancy"])
api_router.include_router(users_router, tags=["users"])
api_router.include_router(admissions_router, tags=["masters-admissions"])
api_router.include_router(billing_router, tags=["masters-billing"])
api_router.include_router(pharmacy_router, tags=["masters-pharmacy"])
api_router.include_router(lab_router, tags=["masters-lab"])
api_router.include_router(appointments_router, tags=["masters-appointments"])
api_router.include_router(patients_router, tags=["patients"])
api_router.include_router(encounters_router, tags=["encounters"])
api_router.include_router(notifications_router, tags=["notifications"])
api_router.include_router(reports_router, tags=["reports"])
