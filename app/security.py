"""Authentication helpers: password hashing and JSON Web Tokens (JWT).

Passwords are hashed with PBKDF2-HMAC-SHA256 from the standard library
(hashlib), so no extra dependency is needed. Tokens are signed with PyJWT.
"""
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt

from . import config

PBKDF2_ITERATIONS = 200_000


def hash_password(password: str, *, salt: bytes | None = None) -> str:
    """Return 'salt$hash' in hex. The keyword-only `salt` exists for tests."""
    salt = salt if salt is not None else os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Constant-time comparison to avoid timing attacks."""
    try:
        salt_hex, digest_hex = stored.split("$", 1)
    except ValueError:  # malformed hash in the database
        return False
    candidate = hash_password(password, salt=bytes.fromhex(salt_hex)).split("$", 1)[1]
    return hmac.compare_digest(candidate, digest_hex)


def create_access_token(subject: str, expires_minutes: int = config.ACCESS_TOKEN_MINUTES) -> str:
    """Subprograms demo (Topic 2.4).

    - `subject` is a positional parameter, `expires_minutes` has a default value.
    - Python passes arguments by *object reference* (pass-by-assignment):
      the function receives a reference to the caller's str/int objects; since
      both are immutable, the caller can never see them change.
    - Pitfall: the default value is evaluated ONCE, when `def` runs (import
      time), not on every call. Changing config.ACCESS_TOKEN_MINUTES later has
      no effect on this default.
    """
    expire = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    payload = {"sub": subject, "exp": expire}
    return jwt.encode(payload, config.SECRET_KEY, algorithm=config.JWT_ALGORITHM)


def decode_access_token(token: str) -> str:
    """Return the username stored in the token, or raise jwt.InvalidTokenError."""
    payload = jwt.decode(token, config.SECRET_KEY, algorithms=[config.JWT_ALGORITHM])
    subject = payload.get("sub")
    if not subject:
        raise jwt.InvalidTokenError("token has no subject")
    return subject