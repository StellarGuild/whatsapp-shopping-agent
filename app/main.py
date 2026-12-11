"""FastAPI entry point: python -m uvicorn app.main:app --reload."""

import logging

from fastapi import FastAPI

from app.core.config import Settings
from app.stores import StoreRegistry, build_store_registry
from app.api.search import router as search_router


def create_app(
    settings: Settings | None = None,
    store_registry: StoreRegistry | None = None,
) -> FastAPI:
    settings = settings if settings is not None else Settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    application = FastAPI(title=settings.app_name, version="0.1.0")
    application.state.settings = settings
    application.state.store_registry = (
        store_registry if store_registry is not None else build_store_registry(settings)
    )
    application.include_router(search_router)

    @application.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        """Process liveness only; store and service readiness is not checked."""
        return {"status": "ok"}

    return application


app = create_app()
