from fastapi import APIRouter, Request

from app.models import SearchRequest, SearchResponse
from app.services.search import SearchService

router = APIRouter()


@router.post("/search", response_model=SearchResponse, tags=["search"])
async def search_products(payload: SearchRequest, request: Request) -> SearchResponse:
    """Return verified keyword matches and per-store coverage; no currency conversion."""
    service = SearchService(request.app.state.store_registry, request.app.state.settings)
    return await service.search(payload)
