from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app import auth

router = APIRouter(prefix="/api/auth", tags=["Acceso"])


class LoginIn(BaseModel):
    password: str = Field(max_length=200)


@router.get("/status")
def status():
    """Dice si el panel pide contraseña (para que la interfaz sepa si mostrar el inicio de sesión)."""
    return {"required": auth.auth_enabled()}


@router.post("/login")
def login(data: LoginIn, request: Request):
    if not auth.auth_enabled():
        return {"token": "", "expiresAt": None}
    ip = request.client.host if request.client else "?"
    if auth.too_many_attempts(ip):
        raise HTTPException(status_code=429, detail="Demasiados intentos. Espera un minuto e inténtalo de nuevo.")
    if not auth.check_password(data.password):
        auth.register_failure(ip)
        raise HTTPException(status_code=401, detail="Contraseña incorrecta")
    token, expires = auth.make_token()
    return {"token": token, "expiresAt": expires}