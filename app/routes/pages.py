from fastapi import APIRouter, Depends, Request

from app.security import get_current_user
from app.templates import render_page

router = APIRouter()


@router.get("/")
async def home(
    request: Request,
    user: dict | None = Depends(get_current_user),
):
    tasks = []

    if user:
        pool = request.app.state.pool
        async with pool.acquire() as connection:
            tasks = await connection.fetch(
                """
                SELECT id, title, description, is_done, updated_at
                FROM tasks
                WHERE user_id = $1
                ORDER BY is_done ASC, updated_at DESC, id DESC
                """,
                user["id"],
            )

    return render_page(
        request,
        "index.html",
        {"user": user, "tasks": tasks},
    )


@router.get("/about")
async def about(
    request: Request,
    user: dict | None = Depends(get_current_user),
):
    return render_page(request, "about.html", {"user": user})
