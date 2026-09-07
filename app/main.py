from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from starlette.responses import JSONResponse

from app.api import auth, dashboard, public, widgets
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    )

    @app.middleware("http")
    async def submission_body_limit(request: Request, call_next):
        if request.url.path.endswith("/submissions"):
            body = await request.body()
            if len(body) > settings.max_submission_bytes:
                return JSONResponse({"detail": "Payload too large"}, status_code=413)
            async def receive():
                return {"type": "http.request", "body": body, "more_body": False}
            request = Request(request.scope, receive)
        return await call_next(request)

    @app.get("/health", tags=["health"])
    def health() -> dict:
        return {"ok": True}

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse(url="/docs")

    app.include_router(auth.router)
    app.include_router(widgets.router)
    app.include_router(public.router)
    app.include_router(dashboard.router)
    return app


app = create_app()
