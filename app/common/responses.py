from uuid import uuid4


def ok_response(data: dict, pagination: dict | None = None) -> dict:
    return {
        "data": data,
        "meta": {"request_id": str(uuid4()), "pagination": pagination},
        "error": None,
    }


def list_response(items: list[dict], pagination: dict) -> dict:
    return ok_response({"items": items}, pagination=pagination)


def error_response(code: str, message: str, details: dict) -> dict:
    return {
        "data": None,
        "meta": {"request_id": str(uuid4())},
        "error": {"code": code, "message": message, "details": details},
    }
