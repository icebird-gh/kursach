from fastapi import APIRouter, Depends, Request
from starlette.responses import RedirectResponse

from app.security import get_current_user, login_redirect_path
from app.templates import render_error, render_page

router = APIRouter(prefix="/tasks")


@router.get("/new")
async def new_task(
    request: Request,
    user: dict | None = Depends(get_current_user),
):
    if not user:
        return RedirectResponse(login_redirect_path("/tasks/new"), status_code=303)

    return render_page(
        request,
        "task_form.html",
        {
            "user": user,
            "task": None,
            "form_title": "Новая задача",
            "submit_url": "/tasks/new",
            "error": None,
            "title_value": "",
            "description_value": "",
        },
    )


@router.post("/new")
async def create_task(
    request: Request,
    user: dict | None = Depends(get_current_user),
):
    form = await request.form()

    if not user:
        return RedirectResponse(login_redirect_path("/tasks/new"), status_code=303)

    title = str(form.get("title", "")).strip()
    description = str(form.get("description", ""))

    error = None
    if not title:
        error = "Введите название задачи."
    elif len(title) > 255:
        error = "Название задачи не должно превышать 255 символов."
    elif len(description) > 10000:
        error = "Описание не должно превышать 10 000 символов."

    if error:
        return render_page(
            request,
            "task_form.html",
            {
                "user": user,
                "task": None,
                "form_title": "Новая задача",
                "submit_url": "/tasks/new",
                "error": error,
                "title_value": title,
                "description_value": description,
            },
            status_code=400,
        )

    pool = request.app.state.pool
    async with pool.acquire() as connection:
        await connection.execute(
            """
            INSERT INTO tasks (user_id, title, description)
            VALUES ($1, $2, $3)
            """,
            user["id"],
            title,
            description,
        )

    return RedirectResponse("/", status_code=303)


@router.get("/{task_id}/edit")
async def edit_task(
    task_id: int,
    request: Request,
    user: dict | None = Depends(get_current_user),
):
    if not user:
        return RedirectResponse(
            login_redirect_path(f"/tasks/{task_id}/edit"),
            status_code=303,
        )

    pool = request.app.state.pool
    async with pool.acquire() as connection:
        task = await connection.fetchrow(
            """
            SELECT id, title, description, is_done
            FROM tasks
            WHERE id = $1 AND user_id = $2
            """,
            task_id,
            user["id"],
        )

    if not task:
        return render_error(request, 404, "Задача не найдена или недоступна.")

    return render_page(
        request,
        "task_form.html",
        {
            "user": user,
            "task": task,
            "form_title": "Редактирование задачи",
            "submit_url": f"/tasks/{task_id}/edit",
            "error": None,
            "title_value": task["title"],
            "description_value": task["description"],
        },
    )


@router.post("/{task_id}/edit")
async def update_task(
    task_id: int,
    request: Request,
    user: dict | None = Depends(get_current_user),
):
    form = await request.form()

    if not user:
        return RedirectResponse(
            login_redirect_path(f"/tasks/{task_id}/edit"),
            status_code=303,
        )

    pool = request.app.state.pool
    async with pool.acquire() as connection:
        task = await connection.fetchrow(
            "SELECT id FROM tasks WHERE id = $1 AND user_id = $2",
            task_id,
            user["id"],
        )

        if not task:
            return render_error(request, 404, "Задача не найдена или недоступна.")

        title = str(form.get("title", "")).strip()
        description = str(form.get("description", ""))

        error = None
        if not title:
            error = "Введите название задачи."
        elif len(title) > 255:
            error = "Название задачи не должно превышать 255 символов."
        elif len(description) > 10000:
            error = "Описание не должно превышать 10 000 символов."

        if error:
            return render_page(
                request,
                "task_form.html",
                {
                    "user": user,
                    "task": {"id": task_id},
                    "form_title": "Редактирование задачи",
                    "submit_url": f"/tasks/{task_id}/edit",
                    "error": error,
                    "title_value": title,
                    "description_value": description,
                },
                status_code=400,
            )

        await connection.execute(
            """
            UPDATE tasks
            SET title = $1, description = $2, updated_at = NOW()
            WHERE id = $3 AND user_id = $4
            """,
            title,
            description,
            task_id,
            user["id"],
        )

    return RedirectResponse("/", status_code=303)


@router.post("/{task_id}/toggle")
async def toggle_task(
    task_id: int,
    request: Request,
    user: dict | None = Depends(get_current_user),
):

    if not user:
        return RedirectResponse("/login", status_code=303)

    pool = request.app.state.pool
    async with pool.acquire() as connection:
        updated_id = await connection.fetchval(
            """
            UPDATE tasks
            SET is_done = NOT is_done, updated_at = NOW()
            WHERE id = $1 AND user_id = $2
            RETURNING id
            """,
            task_id,
            user["id"],
        )

    if not updated_id:
        return render_error(request, 404, "Задача не найдена или недоступна.")

    return RedirectResponse("/", status_code=303)


@router.post("/{task_id}/delete")
async def delete_task(
    task_id: int,
    request: Request,
    user: dict | None = Depends(get_current_user),
):

    if not user:
        return RedirectResponse("/login", status_code=303)

    pool = request.app.state.pool
    async with pool.acquire() as connection:
        deleted_id = await connection.fetchval(
            "DELETE FROM tasks WHERE id = $1 AND user_id = $2 RETURNING id",
            task_id,
            user["id"],
        )

    if not deleted_id:
        return render_error(request, 404, "Задача не найдена или недоступна.")

    return RedirectResponse("/", status_code=303)
