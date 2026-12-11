# Product search API

Implemented: 2026-12-11, Day 2 step 5. This is a local keyword-search backend, not yet an LLM conversation or WhatsApp integration.

## Call the endpoint

Start the application from the repository root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In another PowerShell terminal:

```powershell
$body = @{
    query = "auricular jbl"
    country = "AR"
    currency = "ARS"
    max_price = "300000"
    limit = 3
} | ConvertTo-Json

Invoke-RestMethod -Uri http://127.0.0.1:8000/search -Method Post -ContentType "application/json" -Body $body |
    ConvertTo-Json -Depth 15
```

Or use the interactive `/docs` page. Monetary amounts with fractions must be decimal strings, not binary floats. Budget is optional; omit `max_price` to search without it. Supply currency when setting a budget. Limit is one to three.

## Response and status codes

HTTP 200 returns SearchResponse with request ID, generation time, normalized offers, one source status per store, and deduplicated warnings. An empty offers list does not alone imply no products exist: inspect source states and warnings for configuration, failures, truncated coverage, and filtering reasons.

All three stores are represented. Currently Cetrogar is live-enabled; Frávega and Mercado Libre remain `not_configured`. Source state is attempt-specific, not copied from the registry's configuration snapshot. Partial store/detail failures can coexist with offers from completed checks. Later access denial after earlier valid offers is reported as partial/temporarily unavailable, retaining the already verified offers.

Invalid inputs return HTTP 422 before discovery. Store failures are represented inside a successful HTTP response, including when every source is unavailable. Raw upstream exception text is not returned. `/health` remains liveness only.

## Matching rules

1. Discover each configured source once, concurrently, with explicit destination-country support. A per-store discovery time limit reserves at least half the overall deadline for completed sources' detail checks. Then inspect bounded candidates in store-interleaved order.
2. Require fresh non-cached product HTML or official API evidence and store-reported in-stock availability. Exclude fixture/snippet evidence, expired prices, future/stale observations, missing prices, explicit destination denial, and mismatched source identities.
3. Require all normalized query keywords to appear as substrings in the final product title. This is a conservative keyword check, not semantic product classification or natural-language parsing.
4. If currency is requested, retain only offers in that original currency. Never convert USD/ARS or compare their raw numeric amounts. Without a requested currency, mixed-currency ties retain discovery order rather than price ordering.
5. Apply item-price budget without silently increasing it. Requested condition and mandatory attributes must be known and match. Unknown mandatory values do not pass.
6. Rank passing offers by exact preference-match count, then price only when all passing offers share a currency. Return up to the requested limit, deduplicating IDs within each store.

Attribute labels/values are compared case-insensitively with accents and whitespace normalized. Named fields include brand/marca, model/modelo, SKU, category/categoria, and seller/vendedor; other keys match exact variant/specification labels. Canonical identity fields take precedence over generic specifications, and exact variant values take precedence over conflicting generic labels. Numeric ranges, unit conversions, synonyms, and subjective terms are not interpreted. For example, `{"must_haves":{"Bluetooth":"Sí"}}` can match an observed `Bluetooth: Sí`, but `RAM >= 16 GB` is not evaluated numerically.

`budget_scope: "total"` with a maximum price currently produces no confirmed matches because the backend has no verified complete shipping/tax/fee quote. It explicitly explains this instead of treating item price or item-plus-shipping as a confirmed checkout total. Item-budget results disclose that extra costs may apply.

An unknown delivery destination remains disclosed, not asserted as eligible. The optional location field is accepted as context but the current Cetrogar adapter does not validate address/postcode delivery. Conversation IDs are accepted for future integration; this endpoint does not store conversation memory.

## Request-wide bounds

| Environment setting | Default | Meaning |
| --- | --- | --- |
| SHOPPING_SEARCH_TIMEOUT_SECONDS | 60 | Overall discovery-plus-detail deadline |
| SHOPPING_SEARCH_DISCOVERY_TIMEOUT_SECONDS | 30 | Per-source discovery cap; additionally limited to half the overall deadline |
| SHOPPING_SEARCH_MAX_HTTP_REQUESTS | 18 | Shared outbound HTTP cap, including Cetrogar robots/sitemaps/redirects/details |
| SHOPPING_SEARCH_MAX_DETAIL_LOOKUPS | 6 | Shared detail attempt count across all stores |
| SHOPPING_SEARCH_OFFER_MAX_AGE_SECONDS | 300 | Maximum evidence age for returned offers |

Each request gets an isolated task-local HTTP budget shared by its discovery tasks and details. Cetrogar also retains its smaller per-operation bounds. Future adapters must call the same budget hook for every outbound request. Limits are not a latency or exhaustive-coverage promise. Deadline/request-limit exits return honest incomplete-coverage warnings; caller cancellation propagates normally.

These results are selected from a bounded candidate sample, not the entire market. Price ordering is not proof of the lowest available price. Expensive or irrelevant early candidates may consume the detail budget before later matches are examined.

## Verification

- All 67 offline tests passed during step 6 in both working and clean environments, including HTTP 422/200/405 behavior, OpenAPI/health regression, decimal output, budgets/currency, required conditions/features, freshness and fixture rejection, source failures, partial results, candidate limits, discovery/overall deadlines, and independent concurrent-request budgets.
- A real temporary Uvicorn server handled a live `POST /search` with the example request. It returned HTTP 200 and two fresh, in-stock Cetrogar offers priced in ARS at or below 300,000; other stores were explicitly unconfigured. The server was stopped afterward.
- [Saved live request/response evidence](evidence/search-endpoint-2026-12-11.json) contains historical observations. Re-run to refresh prices; these are not guaranteed current offers.

Day 2 verification is complete; see [the final report](backend-verification.md). LLM interpretation, WhatsApp messaging, and the other store integrations remain separate work.
