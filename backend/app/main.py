import logging

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import settings
from .database import get_db
from .errors import register_error_handlers
from .observability import RequestContextMiddleware, SecurityHeadersMiddleware
from .routers import audit, auth, categories, events

logging.basicConfig(level=settings.log_level.upper(), format="%(message)s")


class SPAStaticFiles(StaticFiles):
    """Serve static files, falling back to index.html for client-side routes."""

    async def get_response(self, path: str, scope):
        try:
            response = await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code == 404 and not path.startswith("api/"):
                return await super().get_response("index.html", scope)
            raise
        if response.status_code == 404 and not path.startswith("api/"):
            return await super().get_response("index.html", scope)
        return response


app = FastAPI(
    title="Campus Events Pro Plus API",
    version="2.0.0",
    description=(
        "Campus events with JWT auth, rotating refresh tokens, organizer "
        "ownership, RSVPs, categories, and an audit log."
    ),
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestContextMiddleware)

if not settings.is_production:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )

register_error_handlers(app)


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/ready", tags=["health"])
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Database is not ready."
        ) from None
    return {"status": "ready"}


app.include_router(auth.router)
app.include_router(events.router)
app.include_router(categories.router)
app.include_router(audit.router)

dist = settings.frontend_dist
if dist.is_dir():
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")
    app.mount("/", SPAStaticFiles(directory=dist, html=True), name="spa")
