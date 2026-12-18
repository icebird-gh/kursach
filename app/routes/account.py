import asyncpg
from fastapi import APIRouter, Depends, Request
from starlette.responses import RedirectResponse

from app.security import (
    check_password,
    clear_session_cookie,
    get_current_user,
    hash_password,
    login_redirect_path,
    valid_email,
    valid_password,
)
from app.templates import render_page

router = APIRouter(prefix="/account")


def account_page(
    request: Request,
    user: dict,
    message: str | None = None,
    message_type: str = "danger",
    new_email: str = "",
    status_code: int = 200,
):
    return render_page(
        request,
        "account.html",
        {
            "user": user,
            "message": message,
            "message_type": message_type,
            "new_email": new_email,
        },
        status_code=status_code,
    )


@router.get("")
async def account(
    request: Request,
    message: str | None = None,
    user: dict | None = Depends(get_current_user),
):
    if not user: # Срабатывает если user не авторизован
        return RedirectResponse(login_redirect_path("/account"), status_code=303)

    messages = {
        "email_updated": "Почта успешно изменена.",
        "password_updated": "Пароль успешно изменён.",
        "account_deleted": "Аккаунт удалён.",
    }
    page_message = messages.get(message) if message else None
    return account_page(
        request,
        user,
        message=page_message,
        message_type="success",
    )


@router.post("/email")
async def change_email(
    request: Request,
    user: dict | None = Depends(get_current_user),
):
    form = await request.form()

    if not user:
        return RedirectResponse(login_redirect_path("/account"), status_code=303)

    new_email = str(form.get("email", "")).strip().lower()
    current_password = str(form.get("current_password", ""))

    if not valid_email(new_email):
        return account_page(
            request,
            user,
            "Введите корректную почту (не более 150 символов).",
            new_email=new_email,
            status_code=400,
        )

    pool = request.app.state.pool
    async with pool.acquire() as connection:
        password_hash = await connection.fetchval(
            "SELECT password_hash FROM users WHERE id = $1",
            user["id"],
        )

        if not password_hash or len(current_password.encode("utf-8")) > 72:
            return account_page(
                request,
                user,
                "Текущий пароль указан неправильно.",
                new_email=new_email,
                status_code=400,
            )

        if not await check_password(current_password, password_hash):
            return account_page(
                request,
                user,
                "Текущий пароль указан неправильно.",
                new_email=new_email,
                status_code=400,
            )

        existing_user = await connection.fetchval(
            "SELECT id FROM users WHERE email = $1 AND id <> $2",
            new_email,
            user["id"],
        )
        
        if existing_user:
            return account_page(
                request,
                user,
                "Пользователь с такой почтой уже зарегистрирован.",
                new_email=new_email,
                status_code=400,
            )

        try:
            await connection.execute(
                "UPDATE users SET email = $1 WHERE id = $2",
                new_email,
                user["id"],
            )
        except asyncpg.UniqueViolationError:
            return account_page(
                request,
                user,
                "Пользователь с такой почтой уже зарегистрирован.",
                new_email=new_email,
                status_code=400,
            )

    return RedirectResponse("/account?message=email_updated", status_code=303)


@router.post("/password")
async def change_password(
    request: Request,
    user: dict | None = Depends(get_current_user),
):
    form = await request.form()

    if not user:
        return RedirectResponse(login_redirect_path("/account"), status_code=303)

    current_password = str(form.get("current_password", ""))
    new_password = str(form.get("new_password", ""))
    password_repeat = str(form.get("password_repeat", ""))

    pool = request.app.state.pool
    async with pool.acquire() as connection:
        password_hash = await connection.fetchval(
            "SELECT password_hash FROM users WHERE id = $1",
            user["id"],
        )

        if (
            not password_hash
            or len(current_password.encode("utf-8")) > 72
            or not await check_password(current_password, password_hash)
        ):
            return account_page(
                request,
                user,
                "Текущий пароль указан неправильно.",
                status_code=400,
            )

        if new_password != password_repeat:
            return account_page(
                request,
                user,
                "Новые пароли не совпадают.",
                status_code=400,
            )

        password_error = valid_password(new_password)
        if password_error:
            return account_page(
                request,
                user,
                password_error,
                status_code=400,
            )

        new_password_hash = await hash_password(new_password)
        await connection.execute(
            "UPDATE users SET password_hash = $1 WHERE id = $2",
            new_password_hash,
            user["id"],
        )

    return RedirectResponse("/account?message=password_updated", status_code=303)


@router.post("/delete")
async def delete_account(
    request: Request,
    user: dict | None = Depends(get_current_user),
):

    if not user:
        return RedirectResponse("/login", status_code=303)

    pool = request.app.state.pool
    async with pool.acquire() as connection:
        await connection.execute(
            "DELETE FROM users WHERE id = $1",
            user["id"],
        )

    response = RedirectResponse("/", status_code=303)
    clear_session_cookie(response)
    return response
