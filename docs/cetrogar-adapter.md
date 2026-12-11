# Cetrogar development adapter

Implemented: 2026-12-11, Day 2 step 4. Code: `app/stores/cetrogar.py` and `app/stores/cetrogar_data.py`.

## Behavior

- Implements the shared async discovery/details contract and is registered by default. Configuration/import/startup performs no network request.
- Supports the Argentine storefront (`AR`). Unsupported-country searches return a request-specific `not_configured` result without I/O.
- Fetches robots.txt, the published sitemap index, and bounded product shards. Matches normalized keywords against URL slugs locally; it does not call private APIs or the native store search route.
- Caches the parsed robots policy and a bounded tuple of product URLs in memory per adapter instance. Concurrent searches share a locked catalog refresh. No raw HTML, page-state tokens, or user requests are cached.
- Refreshes every selected product's HTML. Reads matching Product JSON-LD and matching-SKU public page state, then returns shared Product/Offer/Evidence models.
- Preserves original supported currency and decimal price, exact SKU, selected variant/specification fields, seller, published condition/availability, source URL, and timezone-aware observation time. Unknown shipping and delivery eligibility remain null.
- Rejects unrelated/conflicting product identities and offer evidence. Missing or unsupported-currency exact prices remain null with a limitation; they are not invented or converted.
- Frávega and Mercado Libre remain unconfigured placeholders. Their earlier access blockers are still unresolved.

## Run a live adapter check

From the repository root, using the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe scripts/check_cetrogar_adapter.py --query "auricular jbl" --query heladera --query silla --output docs/evidence/cetrogar-adapter-local.json
```

The command runs at most three queries, shares the cache in one adapter instance, and attempts up to three candidate details per query until one priced offer is found. It writes historical observations, not recommendations. A later API service must apply budget, currency, feature, and relevance filtering.

To inspect configuration without network access:

```powershell
.\.venv\Scripts\python.exe -c "from app.stores import build_store_registry; print([s.model_dump(mode='json') for s in build_store_registry().statuses()])"
```

`available` in this local registry snapshot means configured, not verified live availability. Discovery returns a separate attempt-specific status. `/health` remains process liveness only; [POST /search](search-api.md) now uses the adapter in step 5.

## Configurable bounds

Environment variables use the `SHOPPING_` prefix; defaults are in `.env.example`.

| Setting suffix | Default | Scope |
| --- | --- | --- |
| CETROGAR_ENABLED | true | Set false to disable the adapter without network I/O |
| CETROGAR_CACHE_TTL_SECONDS | 3600 | In-memory robots/catalog lifetime; zero forces refresh between operations |
| CETROGAR_REQUEST_TIMEOUT_SECONDS | 15 | HTTPX request inactivity timeout |
| CETROGAR_OPERATION_TIMEOUT_SECONDS | 60 | Async deadline for one search or one details call, including waiting for refresh locks |
| CETROGAR_MAX_REQUESTS | 12 | Maximum HTTP requests per operation, counting redirects and robots |
| CETROGAR_MAX_SITEMAPS | 7 | Maximum product sitemap shards per catalog refresh |
| CETROGAR_MAX_CANDIDATES | 10 | Maximum returned discovery candidates |
| CETROGAR_MAX_RESPONSE_BYTES | 4000000 | Maximum decompressed bytes per response |

Catalog storage is capped at 10,000 unique allowed product URLs. Only HTTPS on the exact Cetrogar hostname and narrowly allowed public paths is fetched. Up to two redirects are followed after policy validation; credentials, other hosts, query strings, percent-encoded paths, and private routes are excluded. XML DTD/entity declarations are rejected. There are no automatic retries or browser/authentication bypasses.

These are per-operation limits. POST /search adds a combined discovery-plus-details deadline and task-local shared HTTP budget, described in search-api.md. Standalone adapter calls retain only the per-operation limits. Cache is process-local, not shared across workers or persisted across restarts. Shard numbering determines discovery order, not relevance or a freshness guarantee.

## Failure behavior

Access denial or robots exclusion maps to `access_blocked`. Network failures, timeouts, rate limits, malformed/missing structured data, stale 404 links, and exhausted bounds map to `temporarily_unavailable`. Discovery returns its source failure; details raises AdapterError. Raw upstream exception bodies are not exposed. A failed refresh never falls back to expired policy/catalog data. Callers must inspect source state rather than treating an empty failure as zero matches.

Missing price, availability, shipping, or condition must not be interpreted as a verified requirement match. A freshly retrieved page can still publish incorrect or expired facts; the service must check price validity and other recommendation constraints before presenting a confirmed match. Store-reported stock does not establish checkout availability or delivery coverage.

## Verification

- [Live adapter evidence](evidence/cetrogar-adapter-2026-12-11.json): one priced offer obtained for each of audio, appliances, and furniture. The first query loaded discovery data; the next two reported cached discovery. Every offer had freshly retrieved HTML evidence (`from_cache: false`) and ARS pricing.
- Offline tests cover TTL expiry/concurrent refresh, fresh detail updates, unknown fields, country/disable behavior, blocked paths/redirects, robots refresh failures, 403/429/404 responses, count/size/deadline caps, malformed XML/HTML, conflicting evidence, and safe failure messages.
- The complete offline suite passed all 44 tests; `pip check` found no broken requirements in the existing environment.
- No WhatsApp or LLM integration was exercised. Technical access does not establish production usage rights or exhaustive catalog/category coverage.

The implementation uses scoped asynchronous HTTP clients and streaming response limits, following [HTTPX async guidance](https://www.python-httpx.org/async/) and [timeout documentation](https://www.python-httpx.org/advanced/timeouts/).
