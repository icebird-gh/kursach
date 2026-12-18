import asyncio
import bcrypt
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit, quote

from fastapi import Request
from starlette.responses import Response

from app.config import (
    COOKIE_SECURE,
    SESSION_COOKIE_NAME,
    SESSION_LIFETIME_DAYS,
    SESSION_MAX_AGE,
)

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def valid_email(email: str) -> bool:
    if len(email) > 150:
        return False

    local_part, separator, _domain = email.partition("@")
    if not separator or len(local_part) > 64:
        return False

    return bool(EMAIL_PATTERN.fullmatch(email))


def valid_password(password: str) -> str | None:
    if len(password) < 8:
        return "Пароль должен содержать не менее 8 символов."
    if len(password.encode("utf-8")) > 72:
        return "Слишком длинный пароль. Используйте более короткий пароль."
    return None


# encode() — строка в байты | decode() — байты обратно в строку


async def hash_password(password: str) -> str:
    password_bytes = password.encode("utf-8")
    password_hash = await asyncio.to_thread(
        bcrypt.hashpw,
        password_bytes,
        bcrypt.gensalt(rounds=12),
    )
    return password_hash.decode("utf-8")


async def check_password(password: str, password_hash: str) -> bool:
    return await asyncio.to_thread(
        bcrypt.checkpw,
        password.encode("utf-8"),
        password_hash.encode("utf-8"),
    )


def hash_session_token(token: str) -> str:
    """Хэшируем токен сессии и отдаем его в hex формате"""
    return hashlib.sha256(token.encode("utf-8")).hexdigest() 


async def create_session(connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    token_hash = hash_session_token(token)
    expires_at = datetime.now(timezone.utc) + timedelta(days=SESSION_LIFETIME_DAYS)

    await connection.execute(
        """
        INSERT INTO sessions (token, user_id, expires_at)
        VALUES ($1, $2, $3)
        """,
        token_hash,
        user_id,
        expires_at,
    )
    return token


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


async def get_current_user(request: Request) -> dict | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None

    token_hash = hash_session_token(token)
    pool = request.app.state.pool

    async with pool.acquire() as connection:
        user = await connection.fetchrow(
            """
            SELECT users.id, users.email
            FROM sessions
            JOIN users ON users.id = sessions.user_id
            WHERE sessions.token = $1 AND sessions.expires_at > NOW()
            """,
            token_hash,
        )

        if user:
            return dict(user)

        # Удаляем просроченную сессию, чтобы она не оставалась в таблице.
        await connection.execute(
            "DELETE FROM sessions WHERE token = $1 AND expires_at <= NOW()",
            token_hash,
        )

    return None


def safe_next_url(next_url: str | None) -> str:
    if not next_url:
        return "/"

    if not next_url.startswith("/") or next_url.startswith("//") or "\\" in next_url:
        return "/"

    try:
        parsed_url = urlsplit(next_url)
    except ValueError:
        return "/"

    if parsed_url.scheme or parsed_url.netloc:
        return "/"

    return next_url


def login_redirect_path(path: str) -> str:
    return "/login?next=" + quote(path, safe="/")
