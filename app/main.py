"""FastAPI entry point: python -m uvicorn app.main:app --reload."""

import logging

from fastapi import FastAPI

from app.core.config import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    application = FastAPI(title=settings.app_name, version="0.1.0")
    application.state.settings = settings

    @application.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        """Process liveness only; store and service readiness is not checked."""
        return {"status": "ok"}

    return application


app = create_app()
