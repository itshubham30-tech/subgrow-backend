from __future__ import annotations

import datetime as dt

import jwt
from flask import Request

from config import config
from utils.error_handler import APIError


def create_access_token(user_id: int, *, role: str = "user") -> str:
    now = dt.datetime.utcnow()
    exp = now + dt.timedelta(minutes=config.JWT_EXPIRES_MINUTES)
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "iss": config.JWT_ISSUER,
        "aud": config.JWT_AUDIENCE,
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            config.JWT_SECRET,
            algorithms=["HS256"],
            audience=config.JWT_AUDIENCE,
            issuer=config.JWT_ISSUER,
        )
    except jwt.ExpiredSignatureError:
        raise APIError("Token expired", status_code=401)
    except jwt.InvalidTokenError as err:
        if config.ALLOW_LEGACY_TOKENS:
            try:
                return jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
            except Exception:
                raise APIError("Invalid token", status_code=401)
        raise APIError("Invalid token", status_code=401) from err


def get_bearer_token(req: Request) -> str:
    auth = req.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise APIError("Missing Bearer token", status_code=401)
    return auth.split(" ", 1)[1].strip()


def require_auth(req: Request) -> int:
    token = get_bearer_token(req)
    payload = decode_token(token)
    try:
        return int(payload["sub"])
    except Exception:
        raise APIError("Invalid token subject", status_code=401)


def require_admin(req: Request) -> int:
    token = get_bearer_token(req)
    payload = decode_token(token)
    role = (payload.get("role") or "").lower()
    if role != "admin":
        raise APIError("Admin access required", status_code=403)
    try:
        return int(payload["sub"])
    except Exception:
        raise APIError("Invalid token subject", status_code=401)

