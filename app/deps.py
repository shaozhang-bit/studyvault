"""Shared FastAPI dependencies (dependency injection)."""
import sqlite3
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from .database import get_db
from .security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

DB = Annotated[sqlite3.Connection, Depends(get_db)]


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], conn: DB) -> sqlite3.Row:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        username = decode_access_token(token)
    except jwt.InvalidTokenError:  # covers expired, tampered and malformed tokens
        raise unauthorized from None
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if user is None:
        raise unauthorized
    return user


CurrentUser = Annotated[sqlite3.Row, Depends(get_current_user)]