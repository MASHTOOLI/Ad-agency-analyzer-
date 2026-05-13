from datetime import datetime, timedelta, timezone
import jwt
from pwdlib import PasswordHash

from fastapi.security import OAuth2PasswordBearer
from app.core.config import settings


password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/users/login")

def hash_password(password: str):
    return password_hash.hash(password)

def verify_password(plain_password: str, hashed_password: str):
    return password_hash.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)

    # These lines must be OUTSIDE the if/else — always run
    to_encode.update({"exp": expire})

    # secret_key is a SecretStr — extract the raw string value
    secret = settings.secret_key.get_secret_value() if hasattr(settings.secret_key, "get_secret_value") else settings.secret_key

    encoded_jwt = jwt.encode(
        to_encode,
        secret,
        algorithm=settings.algorithm
    )
    return encoded_jwt
