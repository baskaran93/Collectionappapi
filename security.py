import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt

PBKDF2_ITERATIONS = 200_000

JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = "HS256"
CUSTOMER_TOKEN_TTL_MINUTES = 60 * 24 * 7  # 7 days


class AuthError(Exception):
    pass


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ITERATIONS)
    return f"pbkdf2${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if not stored:
        return False
    parts = stored.split("$")
    if len(parts) == 3 and parts[0] == "pbkdf2":
        _, salt, hash_hex = parts
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ITERATIONS)
        return hmac.compare_digest(digest.hex(), hash_hex)
    # Legacy plaintext PasswordHash values (pre-hashing rollout)
    return hmac.compare_digest(stored, password)


def create_customer_token(party_id: int) -> str:
    if not JWT_SECRET:
        raise AuthError("Customer login is not configured on the server (missing JWT_SECRET).")
    payload = {
        "party_id": party_id,
        "scope": "customer",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=CUSTOMER_TOKEN_TTL_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_customer_token(token: str) -> int:
    if not JWT_SECRET:
        raise AuthError("Customer login is not configured on the server (missing JWT_SECRET).")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError as e:
        raise AuthError("Invalid or expired session.") from e
    if payload.get("scope") != "customer":
        raise AuthError("Invalid session.")
    return payload["party_id"]
