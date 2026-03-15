import secrets
import string
from datetime import datetime, timezone


ALPHABET = string.ascii_letters + string.digits  # 62 chars, 62^8 ≈ 218T combos


def generate_short_code(length: int = 8) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def is_expired(link) -> bool:
    if link.expires_at is None:
        return False
    expires_at = link.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) >= expires_at
