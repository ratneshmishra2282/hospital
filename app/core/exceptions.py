from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.common.error_codes import ErrorCodes
from app.common.responses import error_response


class AppException(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400, details: dict | None = None):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppException)
    async def handle_app_exception(_: Request, exc: AppException):
        return JSONResponse(
            status_code=exc.status_code,
            content=error_response(code=exc.code, message=exc.message, details=exc.details),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(_: Request, __: Exception):
        return JSONResponse(
            status_code=500,
            content=error_response(
                code=ErrorCodes.INTERNAL_SERVER_ERROR,
                message="Unexpected server error",
                details={},
            ),
        )
