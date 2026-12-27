import base64
import hashlib
import hmac
import json
import secrets
import time
from fastapi import HTTPException, Request
from app.core.config import settings

VALID_ROLES = {"admin", "evaluator", "researcher", "demo"}


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt.encode("utf-8"), n=2**14, r=8, p=1)
    return f"scrypt${salt}${base64.urlsafe_b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, salt, digest = stored.split("$", 2)
        if algo != "scrypt":
            return False
        dk = hashlib.scrypt(password.encode("utf-8"), salt=salt.encode("utf-8"), n=2**14, r=8, p=1)
        expected = base64.urlsafe_b64encode(dk).decode()
        return hmac.compare_digest(expected, digest)
    except Exception:
        return False


def _role(key: str | None):
    if key and settings.ADMIN_API_KEY and hmac.compare_digest(key, settings.ADMIN_API_KEY):
        return "admin"
    if key and settings.EVALUATOR_API_KEY and hmac.compare_digest(key, settings.EVALUATOR_API_KEY):
        return "evaluator"
    return None


def make_session(
    role: str,
    user_id: str | None = None,
    name: str | None = None,
    email: str | None = None,
    demo: bool = False,
) -> str:
    data = {
        "role": role,
        "ts": int(time.time()),
        "uid": user_id,
        "name": name,
        "email": email,
        "demo": bool(demo),
    }
    payload = base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).decode()
    sig = hmac.new(settings.AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"v2.{payload}.{sig}"


def session_info(token: str | None) -> dict | None:
    if not token:
        return None
    try:
        if token.startswith("v2."):
            _, payload, sig = token.split(".", 2)
            expected = hmac.new(settings.AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, expected):
                return None
            data = json.loads(base64.urlsafe_b64decode(payload.encode()).decode())
            if time.time() - int(data.get("ts", 0)) > settings.AUTH_SESSION_TTL_SECONDS:
                return None
            role = data.get("role")
            if role not in VALID_ROLES:
                return None
            return {
                "role": role,
                "user_id": data.get("uid"),
                "name": data.get("name"),
                "email": data.get("email"),
                "demo": bool(data.get("demo")),
            }
        # Legacy v1 cookie support
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        role, ts, sig = raw.split(":", 2)
        payload = f"{role}:{ts}"
        if time.time() - int(ts) > settings.AUTH_SESSION_TTL_SECONDS:
            return None
        expected = hmac.new(settings.AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if hmac.compare_digest(sig, expected) and role in {"admin", "evaluator"}:
            return {"role": role, "user_id": None, "name": role.title(), "email": None, "demo": False}
        return None
    except Exception:
        return None


def session_role(token: str | None):
    info = session_info(token)
    return info["role"] if info else None


def require_role(*roles):
    def dependency(request: Request):
        role = _role(request.headers.get("X-API-Key")) or session_role(request.cookies.get("legalmind_session"))
        if role not in roles:
            raise HTTPException(
                status_code=401,
                detail={"error": "unauthorized", "message": "Valid authentication is required."},
            )
        return role
    return dependency
