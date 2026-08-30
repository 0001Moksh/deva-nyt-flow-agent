import re
from typing import Any, Optional
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, Security, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, APIKeyHeader
from jose import JWTError, jwt
from app.config import settings

REDACTION_PATTERNS = [
    re.compile(r"(password[_\s]*hash\s*[:=]\s*['\"])[^'\"]+(['\"])", re.IGNORECASE),
    re.compile(r"(encrypted_app_password\s*[:=]\s*['\"])[^'\"]+(['\"])", re.IGNORECASE),
    re.compile(r"(api[_\s]*key\s*[:=]\s*['\"])[^'\"]+(['\"])", re.IGNORECASE),
    re.compile(r"(secret\s*[:=]\s*['\"])[^'\"]+(['\"])", re.IGNORECASE),
    re.compile(r"(bearer\s+)[a-zA-Z0-9_\-\.]+", re.IGNORECASE),
    re.compile(r"(gsk_[a-zA-Z0-9]{30,})", re.IGNORECASE),
    re.compile(r"(AQ\.[a-zA-Z0-9_\-]{40,})", re.IGNORECASE),
]

SENSITIVE_KEYS = {
    "password", "password_hash", "encrypted_app_password",
    "secret", "api_key", "groq_key", "gemini_key", "auth_token"
}

def redact(value: Any) -> Any:
    """Recursively redacts passwords, tokens, and secret credentials from dictionaries, lists, and strings."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if str(k).lower() in SENSITIVE_KEYS:
                out[k] = "[REDACTED]"
            else:
                out[k] = redact(v)
        return out
    elif isinstance(value, list):
        return [redact(x) for x in value]
    elif isinstance(value, str):
        result = value
        for pat in REDACTION_PATTERNS:
            result = pat.sub(r"\1[REDACTED]\2" if r"\2" in pat.pattern else "[REDACTED]", result)
        return result
    return value

def safe_str(obj: Any, max_len: int = 500) -> str:
    """Safe string representation capped and sanitized."""
    try:
        s = str(redact(obj))
        return s[:max_len] + ("..." if len(s) > max_len else "")
    except Exception:
        return "<unprintable>"

# Authentication Dependencies
bearer_scheme = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed JWT token."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

async def get_current_user(
    auth: Optional[HTTPAuthorizationCredentials] = Security(bearer_scheme),
    api_key: Optional[str] = Security(api_key_header),
) -> dict:
    """
    Validates either Bearer JWT or X-API-Key.
    Returns user payload dictionary: {"user_id": ..., "role": ..., "auth_method": ...}
    """
    # 1. Check API Key
    if api_key and api_key == settings.API_KEY:
        return {
            "user_id": settings.DEFAULT_ADMIN_ID,
            "role": "ADMIN",
            "auth_method": "api_key"
        }

    # 2. Check Bearer Token
    if auth and auth.credentials:
        try:
            payload = jwt.decode(
                auth.credentials,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM]
            )
            user_id: str = payload.get("sub") or payload.get("user_id") or settings.DEFAULT_ADMIN_ID
            role: str = payload.get("role", "ADMIN")
            if user_id is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials token",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            return {
                "user_id": user_id,
                "role": role.upper(),
                "auth_method": "jwt"
            }
        except JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )

    # In development/trusted mode, default to DEFAULT_ADMIN_ID if no auth configured
    if settings.DEBUG:
        return {
            "user_id": settings.DEFAULT_ADMIN_ID,
            "role": "ADMIN",
            "auth_method": "debug_default"
        }

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Provide a valid Bearer token or X-API-Key header.",
        headers={"WWW-Authenticate": "Bearer"},
    )

def require_admin(user: dict = Depends(get_current_user)):
    """Enforce ADMIN role."""
    if user.get("role") != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required for this endpoint."
        )
    return user
