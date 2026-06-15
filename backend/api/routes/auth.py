# backend/api/routes/auth.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.api.security import create_access_token
from config.settings import settings
import hashlib

router = APIRouter()


class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type:   str = "bearer"
    expires_in:   int


@router.post("/v1/auth/token", response_model=TokenResponse)
async def get_token(req: TokenRequest):
    """
    Issue JWT token for valid credentials.
    In production this connects to your identity provider.
    For dev/demo: accepts any username with password 'fraudshield'.
    """
    # Dev-mode simple auth — replace with real identity provider in prod
    if req.password != "fraudshield":
        raise HTTPException(status_code=401, detail="Invalid credentials")

    role = "admin" if req.username == "admin" else "user"
    token = create_access_token(subject=req.username, role=role)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.jwt_expire_minutes * 60,
    )