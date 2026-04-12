import os
from datetime import datetime, timedelta, timezone

import jwt
from flask import request


def _jwt_secret():
    return os.getenv("JWT_SECRET_KEY") or os.getenv("FLASK_SECRET_KEY") or "dev-jwt-secret-change-me"


def _jwt_algorithm():
    return "HS256"


def generate_access_token(username, expires_minutes=120):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
        "type": "access",
    }
    return jwt.encode(payload, _jwt_secret(), algorithm=_jwt_algorithm())


def verify_access_token(token):
    try:
        payload = jwt.decode(token, _jwt_secret(), algorithms=[_jwt_algorithm()])
    except jwt.PyJWTError:
        return None

    if payload.get("type") != "access":
        return None

    username = payload.get("sub")
    if not isinstance(username, str) or not username.strip():
        return None

    return username.strip().lower()


def get_bearer_token():
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.lower().startswith("bearer "):
        return None
    return auth_header.split(" ", 1)[1].strip() or None


def get_request_identity():
    token = get_bearer_token()
    if token:
        return verify_access_token(token)
    return None