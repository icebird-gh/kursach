from fastapi import Request
from fastapi.templating import Jinja2Templates
from starlette.responses import Response

from app.config import BASE_DIR


templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def render_page(
    request: Request,
    template_name: str,
    context: dict,
    status_code: int = 200,
) -> Response:
    page_context = {"request": request, **context}

    return templates.TemplateResponse(
        request=request,
        name=template_name,
        context=page_context,
        status_code=status_code,
    )


def render_error(request: Request, status_code: int, message: str) -> Response:
    return render_page(
        request,
        "error.html",
        {"status_code": status_code, "message": message, "user": None},
        status_code=status_code,
    )
