import asyncpg
from fastapi import APIRouter, Depends, Query, Request
from starlette.responses import RedirectResponse

from app.config import SESSION_COOKIE_NAME
from app.security import (
    check_password,
    clear_session_cookie,
    create_session,
    get_current_user,
    hash_password,
    hash_session_token,
    safe_next_url,
    set_session_cookie,
    valid_email,
    valid_password,
)
from app.templates import render_page

router = APIRouter()


@router.get("/login")
async def login_page(
    request: Request,
    next_url: str | None = Query(default=None, alias="next"),
    user: dict | None = Depends(get_current_user),
):
    if user:
        return RedirectResponse("/", status_code=303)

    return render_page(
        request,
        "login.html",
        {
            "user": None,
            "email_value": "",
            "error": None,
            "next_url": safe_next_url(next_url),
        },
    )


@router.post("/login")
async def login(
    request: Request,
):
    form = await request.form()

    email = str(form.get("email", "")).strip().lower()
    password = str(form.get("password", ""))
    next_url = safe_next_url(str(form.get("next", "/")))

    if not valid_email(email):
        return render_page(
            request,
            "login.html",
            {
                "user": None,
                "email_value": email,
                "error": "Введите корректную почту.",
                "next_url": next_url,
            },
            status_code=400,
        )

    pool = request.app.state.pool
    async with pool.acquire() as connection:
        user = await connection.fetchrow(
            "SELECT id, email, password_hash FROM users WHERE email = $1",
            email,
        )

        password_is_correct = False
        if user and len(password.encode("utf-8")) <= 72:
            password_is_correct = await check_password(password, user["password_hash"])

        if not user or not password_is_correct:
            return render_page(
                request,
                "login.html",
                {
                    "user": None,
                    "email_value": email,
                    "error": "Почта или пароль указаны неправильно.",
                    "next_url": next_url,
                },
                status_code=400,
            )

        token = await create_session(connection, user["id"])

    response = RedirectResponse(next_url, status_code=303)
    set_session_cookie(response, token)
    return response


@router.get("/register")
async def register_page(
    request: Request,
    user: dict | None = Depends(get_current_user),
):
    if user:
        return RedirectResponse("/", status_code=303)

    return render_page(
        request,
        "register.html",
        {"user": None, "email_value": "", "error": None},
    )


@router.post("/register")
async def register(
    request: Request,
):
    form = await request.form()

    email = str(form.get("email", "")).strip().lower()
    password = str(form.get("password", ""))
    password_repeat = str(form.get("password_repeat", ""))

    error = None
    if not valid_email(email):
        error = "Введите почту в формате name@example.com."
    elif password != password_repeat:
        error = "Введённые пароли не совпадают."
    else:
        error = valid_password(password)

    if error:
        return render_page(
            request,
            "register.html",
            {"user": None, "email_value": email, "error": error},
            status_code=400,
        )

    pool = request.app.state.pool

    async with pool.acquire() as connection:
        existing_user = await connection.fetchval(
            "SELECT id FROM users WHERE email = $1",
            email,
        )
        if existing_user:
            return render_page(
                request,
                "register.html",
                {
                    "user": None,
                    "email_value": email,
                    "error": "Пользователь с такой почтой уже зарегистрирован.",
                },
                status_code=400,
            )

        password_hash = await hash_password(password)
        try:
            async with connection.transaction():
                user_id = await connection.fetchval(
                    """
                    INSERT INTO users (email, password_hash)
                    VALUES ($1, $2)
                    RETURNING id
                    """,
                    email,
                    password_hash,
                )
                token = await create_session(connection, user_id)
        except asyncpg.UniqueViolationError:
            return render_page(
                request,
                "register.html",
                {
                    "user": None,
                    "email_value": email,
                    "error": "Пользователь с такой почтой уже зарегистрирован.",
                },
                status_code=400,
            )

    response = RedirectResponse("/", status_code=303)
    set_session_cookie(response, token)
    return response


@router.post("/logout")
async def logout(
    request: Request,
):

    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        token_hash = hash_session_token(token)
        pool = request.app.state.pool
        async with pool.acquire() as connection:
            await connection.execute(
                "DELETE FROM sessions WHERE token = $1",
                token_hash,
            )

    response = RedirectResponse("/", status_code=303)
    clear_session_cookie(response)
    return response