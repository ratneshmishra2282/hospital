from app.core.security import create_access_token, create_refresh_token, decode_token


def test_access_token_roundtrip() -> None:
    token = create_access_token("user-1")
    payload = decode_token(token)
    assert payload is not None
    assert payload["sub"] == "user-1"


def test_refresh_token_contains_type() -> None:
    token = create_refresh_token("user-1")
    payload = decode_token(token)
    assert payload is not None
    assert payload["type"] == "refresh"
