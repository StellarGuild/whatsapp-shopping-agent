"""Store contracts and configuration; importing this package performs no I/O."""

from app.stores.base import AdapterError, DiscoveryResult, ProductCandidate, StoreAdapter
from app.stores.registry import StoreRegistry, UnconfiguredAdapter, build_store_registry

__all__ = [
    "AdapterError", "DiscoveryResult", "ProductCandidate", "StoreAdapter",
    "StoreRegistry", "UnconfiguredAdapter", "build_store_registry",
]
