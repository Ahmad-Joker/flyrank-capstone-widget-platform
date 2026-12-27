import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from starlette.responses import JSONResponse

from app.api import auth, dashboard, public, widgets
from app.core.config import get_settings
from app.db.connection import get_connection

logger = logging.getLogger(__name__)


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
            limit = settings.max_submission_bytes
            declared = request.headers.get("content-length")
            if declared is not None and (not declared.isdigit() or int(declared) > limit):
                return JSONResponse({"detail": "Payload too large"}, status_code=413)
            # Count while streaming so a chunked body without Content-Length cannot be
            # buffered without bound before the size check.
            chunks, size = [], 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:
                    return JSONResponse({"detail": "Payload too large"}, status_code=413)
                chunks.append(chunk)
            body = b"".join(chunks)
            request._body = body  # Starlette replays a cached body to the route handler
        return await call_next(request)

    @app.get("/health", tags=["health"])
    def health() -> JSONResponse:
        """Liveness plus a database round-trip, so the container healthcheck catches a dead DB."""
        try:
            with get_connection() as conn:
                conn.execute("SELECT 1")
        except Exception as exc:  # noqa: BLE001 - any DB failure means not ready
            logger.warning("health check failed: %s", type(exc).__name__)
            return JSONResponse({"ok": False, "database": "unavailable"}, status_code=503)
        return JSONResponse({"ok": True, "database": "ok"})

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse(url="/docs")

    app.include_router(auth.router)
    app.include_router(widgets.router)
    app.include_router(public.router)
    app.include_router(dashboard.router)
    return app


app = create_app()
