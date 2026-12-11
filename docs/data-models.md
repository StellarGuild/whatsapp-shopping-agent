# Shared shopping data models

Implemented: 2026-12-11, Day 2 step 2. Source: `app/models/shopping.py`; import the public types from `app.models`.

These are validated in-memory/API contracts, not database tables or retrieval algorithms. The POST /search endpoint now uses them; see [API behavior](search-api.md).

## Types

| Model | Responsibility |
| --- | --- |
| SearchRequest | Query, destination country/location, optional currency/budget, condition, must-haves/preferences, conversation ID, and result limit |
| Money | Nonnegative finite Decimal amount paired with USD or ARS; serializes amount as a JSON string |
| Product | Source/variant-scoped ID, title, optional brand/model/category/SKU/image, flexible variant attributes and specifications |
| Evidence | Source HTTP(S) URL, timezone-aware observation time, method, and an explicitly supplied cache flag |
| Offer | Unique source offer ID, store, nested product and evidence, optional seller/price/availability/condition/shipping/destination/price-validity, and limitations |
| SourceStatus | Store, state, optional observation time and explanation |
| SearchResponse | Request ID, generation time, up to three offers, exactly one status for each store, and warnings |

Offer embeds its Product, keeping seller price and availability separate from product attributes. The adapter will supply source/variant-scoped identifiers. Cross-store identity matching is not implemented.

## Request example

```python
from app.models import SearchRequest

request = SearchRequest.model_validate({
    "query": "auricular jbl",
    "country": "AR",
    "currency": "ARS",
    "max_price": "250000.00",
    "budget_scope": "item",
    "limit": 3,
    "must_haves": {"Bluetooth": "Sí"},
    "preferences": {"color": "negro"},
})
print(request.model_dump_json(indent=2))
```

Budget and currency are optional when there is no monetary constraint. `max_price` requires explicit currency, including a zero budget. Query text is trimmed and cannot be blank. Country is normalized to two uppercase letters; this checks format, not a country registry or actual shipping coverage. Result limits are integers from one to three.

## Money and unknown fields

Use decimal strings, integers, or Python Decimal values for money. Float/bool inputs, negative/nonfinite amounts, and unsupported currencies are rejected. JSON decimal strings preserve precision across clients. Unknown complete prices are `null`; a known Money value requires both amount and currency. The same applies to shipping: unknown is not zero/free. Item and shipping money must use the same original currency when both are supplied; mixed-currency totals require a future explicit design.

Missing stock, condition, seller, shipping, destination eligibility, and validity times remain `null`. No state is inferred from missing data. Product specifications accept arbitrary category-specific names with lists of source-observed text values; absent attributes remain unknown. Variants remain explicit, such as storage, size, and color.

## Evidence and coverage

Evidence methods are `product_html`, `official_api`, `search_snippet`, and `fixture`. Cache provenance must be supplied, not guessed. Evidence does not automatically make a recommendation verified: future retrieval/ranking must check freshness, mandatory attributes, and source reliability. Fixture or snippet evidence must not be passed off as a verified live offer.

Timestamp fields require a timezone. No source requests occur during model validation. Source URLs are syntactically checked HTTP(S) URLs, not a fetch authorization: adapters must separately enforce supported domains, safe redirects, and allowed paths.

Each response must report `mercadolibre`, `fravega`, and `cetrogar` exactly once. States are `not_configured`, `available`, `temporarily_unavailable`, and `access_blocked`. An available store with zero offers differs from an unavailable store. Partial results may accompany a temporarily unavailable source. Blocked/unconfigured stores cannot supply offers. Duplicate offer IDs within one store are rejected.

Unexpected fields are rejected to surface typos rather than silently drop constraints. These contracts do not perform currency conversion, budget filtering, product matching, ranking, retention, or data fetching; those behaviors belong to subsequent steps.

## Verification

Ten model tests cover precision and JSON round-trips, optional budgets, invalid amounts/currency, request validation, multiple product categories and variants, honest unknowns, evidence provenance/timezones, shipping-currency consistency, and response source consistency. Run the full suite from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
