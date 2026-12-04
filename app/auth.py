"""Acceso al panel con una contraseña única (sin usuarios). Sesión = token firmado con vencimiento."""
import hashlib
import hmac
import time
from collections import defaultdict, deque

from fastapi import Header, HTTPException, Request

from app.config import get_settings

MAX_FAILS = 5  # intentos fallidos por IP...
WINDOW_SECONDS = 60  # ...dentro de esta ventana
_fails: dict[str, deque] = defaultdict(deque)


def auth_enabled() -> bool:
    return bool(get_settings().admin_password)


def _secret() -> bytes:
    settings = get_settings()
    return (settings.auth_secret or hashlib.sha256(f"cms|{settings.admin_password}".encode()).hexdigest()).encode()


def _sign(expires: int) -> str:
    return hmac.new(_secret(), str(expires).encode(), hashlib.sha256).hexdigest()


def make_token() -> tuple[str, int]:
    expires = int(time.time()) + get_settings().auth_session_hours * 3600
    return f"{expires}.{_sign(expires)}", expires


def valid_token(token: str) -> bool:
    expires_text, _, signature = token.partition(".")
    if not expires_text.isdigit() or not signature:
        return False
    return hmac.compare_digest(signature, _sign(int(expires_text))) and int(expires_text) > time.time()


def check_password(password: str) -> bool:
    return hmac.compare_digest(password.encode(), get_settings().admin_password.encode())


def too_many_attempts(ip: str) -> bool:
    now = time.time()
    attempts = _fails[ip]
    while attempts and now - attempts[0] > WINDOW_SECONDS:
        attempts.popleft()
    return len(attempts) >= MAX_FAILS


def register_failure(ip: str) -> None:
    _fails[ip].append(time.time())


def clear_failures() -> None:
    _fails.clear()


def require_auth(request: Request, authorization: str | None = Header(default=None)) -> None:
    """Dependencia de todas las rutas del CMS salvo el inicio de sesión."""
    if not auth_enabled():
        return
    token = authorization[7:] if authorization and authorization.lower().startswith("bearer ") else ""
    if not token or not valid_token(token):
        raise HTTPException(status_code=401, detail="Inicia sesión para usar el panel")