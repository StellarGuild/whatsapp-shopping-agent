"""Registry of explicit adapters, with honest placeholders for missing ones."""

from collections.abc import Iterable

from app.models import Offer, SearchRequest, SourceState, SourceStatus, Store
from app.stores.base import AdapterError, DiscoveryResult, ProductCandidate, StoreAdapter
from app.core.config import Settings
from app.stores.cetrogar import CetrogarAdapter


class UnconfiguredAdapter(StoreAdapter):
    def __init__(self, store: Store):
        self.store = Store(store)

    def status(self) -> SourceStatus:
        return SourceStatus(
            store=self.store,
            state=SourceState.NOT_CONFIGURED,
            message="Live store adapter is not configured; no network check was performed.",
        )

    async def search(self, request: SearchRequest) -> DiscoveryResult:
        return DiscoveryResult(source=self.status())

    async def get_product_details(self, candidate: ProductCandidate) -> Offer:
        raise AdapterError(self.status())


class StoreRegistry:
    """Exactly one adapter per store; missing adapters never imply zero matches.

    This registry configures dependencies, not search orchestration. Consumers
    must inspect per-attempt DiscoveryResult/AdapterError statuses rather than
    treating local status() as proof that a live search succeeded.
    """

    def __init__(self, adapters: Iterable[StoreAdapter] = ()):
        configured: dict[Store, StoreAdapter] = {}
        for adapter in adapters:
            if not isinstance(adapter, StoreAdapter):
                raise TypeError("Adapters must implement StoreAdapter")
            store = Store(adapter.store)
            if store in configured:
                raise ValueError(f"Duplicate adapter for {store.value}")
            if adapter.status().store != store:
                raise ValueError("Adapter status must identify its registered store")
            configured[store] = adapter
        self._adapters = {
            store: configured[store] if store in configured else UnconfiguredAdapter(store)
            for store in Store
        }

    def get(self, store: Store | str) -> StoreAdapter:
        return self._adapters[Store(store)]

    def statuses(self) -> list[SourceStatus]:
        # Return fresh validated copies; callers cannot mutate registry state.
        statuses = []
        for store, adapter in self._adapters.items():
            status = SourceStatus.model_validate(adapter.status().model_dump())
            if status.store != store:
                raise ValueError("Adapter status no longer matches its registered store")
            statuses.append(status)
        return statuses


def build_store_registry(settings: Settings | None = None) -> StoreRegistry:
    # Configuration performs no network check. Other stores remain placeholders.
    return StoreRegistry([CetrogarAdapter(settings)])
