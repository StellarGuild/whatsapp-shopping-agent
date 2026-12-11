# Store adapter interface

Implemented: 2026-12-11, Day 2 step 3. Updated in step 4: a concrete Cetrogar adapter is configured by default; see [Cetrogar behavior and limits](cetrogar-adapter.md).

## Shared contract

Every adapter subclasses `StoreAdapter` from `app.stores` and implements:

| Member | Contract |
| --- | --- |
| `store` | One supported Store identifier |
| `supported_countries` | Explicit country-code set; empty by default |
| `status()` | Local configuration state; no network request |
| `async search(request)` | Return DiscoveryResult with up to ten candidate links, an attempt-specific SourceStatus, and warnings |
| `async get_product_details(candidate)` | Return a normalized Offer or raise AdapterError with a safe SourceStatus |

ProductCandidate has source-scoped ID, store, URL, and optional title hint. It is not a verified product or recommendation. Discovery may yield more candidates than the final response limit so later retrieval can reject dead or unsuitable links.

DiscoveryResult rejects duplicate IDs/URLs, mixed-store candidates, and candidates from a blocked/unconfigured source. An available result with an empty list means no candidates were found within that search's coverage; it is distinct from an unavailable source. Partial discovery can use `temporarily_unavailable` plus candidates and warnings.

AdapterError preserves a copied source failure status. Its message must be written for users rather than copied from upstream bodies, tokens, or exception text. Raw timeout/HTTP/parser failures need translation inside each live adapter; a timeout must not become a successful zero-match result.

## Registry and application integration

`StoreRegistry` accepts an iterable of adapters and fills missing stores with UnconfiguredAdapter. It rejects duplicate registrations and mismatched store/status identities. `get(store)` resolves an adapter; `statuses()` returns independent validated local status snapshots in Store enum order.

`build_store_registry(settings)` configures Cetrogar unless disabled in settings and supplies unconfigured placeholders for the other stores. Earlier HTTP 403 observations are historical evidence, not current runtime checks. Configuration itself performs no I/O. Use `StoreRegistry()` directly to obtain three unconfigured placeholders.

```python
import asyncio
from app.models import SearchRequest
from app.stores import StoreRegistry

registry = StoreRegistry()
request = SearchRequest(query="mesa", country="AR")
result = asyncio.run(registry.get("cetrogar").search(request))
print(result.model_dump_json(indent=2))
# source.state is not_configured, checked_at is null, candidates is empty.
```

FastAPI stores the registry at `application.state.store_registry`. Tests or startup configuration can inject one through `create_app(settings=..., store_registry=...)`. POST /search now uses it and reports request-specific statuses. No separate status endpoint is added; `/health` continues to mean process liveness only.

## Responsibilities of the next live adapter

- Enforce country coverage before I/O, and validate candidate ownership, allowed domains/paths, redirects, and robots/access restrictions before fetching.
- Bound deadlines, request counts, response sizes, caching, and retry behavior. The abstract interface does not itself enforce these limits.
- Translate source failures into honest attempt-specific status/errors, retaining partial coverage warnings.
- Normalize Product/Offer/Evidence without inventing unknown facts or losing variants or decimal precision.
- Keep fixture results explicitly identified. No fake adapter is registered in the production application.

The registry only configures dependencies. The [search service](search-api.md) implements bounded orchestration, aggregation, and conservative filtering/ranking in step 5. The concrete Cetrogar adapter was implemented in step 4.

## Verification

Eight offline tests cover default unavailable behavior, safe typed failures, a fake discovery/details implementation, country support, abstract-method enforcement, invalid registry configuration, candidate consistency, status snapshot isolation, and FastAPI injection. All 26 existing and new tests passed; no live network request was performed for this step.
