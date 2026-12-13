"""Authentication: register, log in (OAuth2 password flow), who am I."""
import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from ..deps import DB, CurrentUser
from ..schemas import Token, UserCreate, UserOut
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(user: UserCreate, conn: DB) -> dict:
    try:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (user.username, hash_password(user.password)),
        )
        conn.commit()
    except sqlite3.IntegrityError:  # UNIQUE constraint on username
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already taken") from None
    return {"id": cur.lastrowid, "username": user.username}


@router.post("/token", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], conn: DB) -> dict:
    row = conn.execute("SELECT * FROM users WHERE username = ?", (form.username,)).fetchone()
    if row is None or not verify_password(form.password, row["password_hash"]):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"access_token": create_access_token(row["username"]), "token_type": "bearer"}


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> dict:
    return {"id": user["id"], "username": user["username"]}