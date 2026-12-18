from contextlib import asynccontextmanager

import asyncpg
from fastapi import FastAPI, Request
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR, DATABASE_URL, SECRET_KEY
from app.database import create_pool
from app.routes import account, auth, pages, tasks
from app.templates import render_error


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is not set. Create a .env file from .env.example."
        )
    if not SECRET_KEY or len(SECRET_KEY) < 32:
        raise RuntimeError("SECRET_KEY must contain at least 32 characters.")

    try:
        app.state.pool = await create_pool(DATABASE_URL)
    except Exception as error:
        raise RuntimeError("Unable to connect to PostgreSQL.") from error

    yield
    await app.state.pool.close()


app = FastAPI(
    title="Газява заметки",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.mount(
    "/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static"
)

app.include_router(pages.router)
app.include_router(tasks.router)
app.include_router(auth.router)
app.include_router(account.router)


@app.exception_handler(asyncpg.InterfaceError)
@app.exception_handler(asyncpg.PostgresError)
async def database_error_handler(request: Request, error: Exception):
    return render_error(
        request,
        503,
        "База данных временно недоступна. Подождите немного и повторите попытку.",
    )


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, error: StarletteHTTPException):
    if error.status_code == 404:
        message = "Страница не найдена."
    else:
        message = f"Ошибка {error.status_code}. Попробуйте ещё раз."
    return render_error(request, error.status_code, message)


@app.exception_handler(Exception)
async def other_error_handler(request: Request, error: Exception):
    return render_error(
        request,
        500,
        "Что-то пошло не так. Попробуйте обновить страницу.",
    )
