# Live store access validation

Date: 2026-12-10. Outcome: one reproducible technical discovery/details route validated; blockers recorded for the other stores. Production integration and automated-use eligibility are not established by this experiment.

## Results

| Store | Direct backend observation | Decision / next step |
| --- | --- | --- |
| Cetrogar | Two independent runs succeeded for `auricular jbl`, `heladera`, and `silla`. Each read seven product sitemap shards, discovered 6,161 unique URLs, and extracted one verified structured offer per query. Each run used 12 HTTP requests with no detail failures. The same three product URLs were returned on both runs. | Use public sitemap keyword discovery plus product HTML structured data for the first technical prototype. Native search is not validated. Review usage conditions before sustained operation. |
| Frávega | Direct requests to both homepage and robots.txt returned HTTP 403 with the probe's explicit user agent. | Direct HTTP access is blocked in this environment. Establish supported API/feed or other authorized access with the store/provider. Do not call earlier indexed web results evidence of live backend access. Root cause of the 403 is not proven. |
| Mercado Libre | Official `GET /sites/MLA/search?q=auriculares&limit=1` returned HTTP 403 without credentials. | Validate developer application/token access and listing permissions through the official API. A token may be necessary but is not proven sufficient. No authenticated request was attempted. |

## Cetrogar method

1. Fetch live robots.txt using `ShoppingAccessValidation/0.1`. The observed file allows public pages but restricts `/api/`, `/_next/`, account/checkout/login paths, and `/s?` among others. The probe does not request those routes.
2. Fetch the published sitemap index, then its public product shards (at most seven). Match normalized query keywords against product URL slugs locally, without calling the store's native search or private APIs.
3. Prefer later-numbered shards for this experiment; shard order is not a freshness guarantee. Stop product-detail attempts at the configured candidate limit.
4. Fetch discovered `/.../p` pages. Extract exact offer price/currency, published availability, condition, SKU, and brand from Product JSON-LD. Read only selected matching-SKU product fields from embedded HTML page state for seller, exact name, reference ID, and specifications.
5. Persist sanitized normalized data and request metadata (URL, UTC timestamp, HTTP status, content type, body hash/size). Do not save full HTML/page state or transient commerce tokens.

The machine's restricted shell initially failed DNS resolution. The successful direct probes ran with approved network access. This environment restriction is separate from the store-specific HTTP outcomes.

## Reproduce from the repository root

Python 3.12 was used; no third-party packages or store sign-in are required for this probe. The command requires outbound HTTPS access.

```powershell
python scripts/validate_cetrogar.py --query "auricular jbl" --query heladera --query silla --max-candidates 5 --output docs/evidence/cetrogar-access-local.json
python scripts/check_store_blockers.py --output docs/evidence/other-stores-access-local.json
python -m unittest discover -s tests -v
```

For a different query, change or repeat `--query`. This is slug-keyword discovery: it does not translate English requests into Spanish, resolve synonyms, or rank relevance semantically. The future agent can formulate search terms, while the adapter must still validate actual product type and constraints.

## Saved evidence

- [Cetrogar run 1](evidence/cetrogar-access-2026-12-10-run1.json)
- [Cetrogar run 2](evidence/cetrogar-access-2026-12-10-run2.json)
- [Other-store access outcomes](evidence/other-stores-access-2026-12-10.json)

The reports contain observation times; prices are historical evidence and must be refreshed before recommendations. Run 1 completed in approximately 18 seconds. This does not establish a latency guarantee.

## Validated samples

| Query | Product returned | Category exercised |
| --- | --- | --- |
| auricular jbl | Auricular Vincha JBL Tune 780NC Negro | Audio/electronics |
| heladera | Heladera Side by Side Samsung RF44A5102S9 431L plateada Inverter | Appliances |
| silla | Silla de Oficina Mesh LT-OC001 Moddo | Furniture |

## Important limits

- Sitemaps can contain dead URLs. Three early samples from shard zero returned 404 during exploration; failed product retrieval must never become a recommendation.
- Some upstream category labels are inconsistent: the office chair's JSON-LD category was `Bebés y Niños`. Preserve source evidence but validate product type from its title/specifications before category-based matching.
- Available fields do not prove correct stock, delivery to a specific address, final shipping/tax totals, or purchasability. Availability is store-reported structured data, not checkout verification.
- The first result per query was inspected in each run. This does not verify every discovered URL, every seller, clothing, every category, all pagination, or complete catalog coverage.
- All observed sample offers used ARS. USD conversion and multi-country coverage remain unvalidated.
- This probe rereads bounded sitemaps and makes sequential requests with 15-second per-request timeouts, no retries, and response-size caps. Production needs caching, overall deadlines, measured rate limits, and ongoing change detection.
- Technical access is not a contract/permission determination. Store usage conditions remain a separate operational item.

## Focused verification

Five offline tests cover URL restrictions, decimal/invalid prices, keyword matching, missing-data handling, page-token exclusion, and rejection of aggregate-only or currencyless prices. Live evidence is separate from fixture tests. No WhatsApp, LLM orchestration, or production backend was tested.

## Next implementation step

Wrap the proven Cetrogar method behind a store adapter, add sitemap caching and candidate relevance checks, and expose a local search command/API. Preserve explicit source states for Frávega and Mercado Libre while resolving their access. All three stores and all product categories remain in scope.
