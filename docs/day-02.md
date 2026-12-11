# Day 2 progress

Date: 2026-12-11.

| Step | Scope | Status |
| --- | --- | --- |
| 1 | Python/FastAPI application, dependency configuration, environment settings, health endpoint | Implemented; see README for setup and run instructions |
| 2 | Shared product, offer, search, evidence, and source-status models | Implemented; see data-models.md |
| 3 | Store adapter interface, source states, and registry | Implemented; see store-adapters.md |
| 4 | Cetrogar adapter integration, caching, and bounded execution | Implemented and live-checked; see cetrogar-adapter.md |
| 5 | POST /search endpoint and bounded orchestration/filtering | Implemented and live-checked; see search-api.md |
| 6 | Full backend verification and documentation | Complete; see backend-verification.md |

The access probes remain standalone tools. Step one performs no store, WhatsApp, LLM, database, or queue operations. The health endpoint establishes process liveness, not integration readiness.

## Step-one verification

- Installed the project and development dependencies in the repository-local `.venv` using Python 3.12.10.
- All eight offline tests passed: three application/configuration checks and five existing access-probe checks.
- `pip check` reported no broken requirements.
- A real temporary Uvicorn process served HTTP 200 for `/health` with `{"status":"ok"}` and HTTP 200 for `/docs`; the process was stopped afterward.
- `.env`, `.venv`, bytecode, and package build metadata are ignored by Git. `.env.example` contains no credentials.

## Step-two verification

- Added store-independent contracts for request/response, product variants, seller offers, money, evidence, and source states.
- Decimal strings preserve money precision in JSON; unsupported currencies and ambiguous budget amounts are rejected.
- Unknown product/offer facts remain absent or null; no stock, shipping, condition, or currency conversion is invented.
- All three store statuses must appear in responses; unavailable sources remain distinct from zero-match searches.
- Ten new model tests passed; the complete offline suite now has 18 passing tests.
- At the end of step two, these models were not yet connected to an adapter/API route; steps four and five subsequently connected them.

## Step-three verification

- Added the async StoreAdapter contract, discovered-candidate/result types, and safe AdapterError status handling.
- Added a registry covering all three stores, with explicit unconfigured placeholders and injectable FastAPI application state.
- No placeholder claims live availability or turns missing access into a successful zero-match search. No live store calls occur at app startup.
- Eight new adapter/registry tests passed; the complete offline suite now has 26 passing tests.
- At the end of step three, live Cetrogar behavior, retrieval deadlines/caching, and orchestration were still pending; subsequent steps implemented them.

## Step-four verification

- Registered a concrete Cetrogar adapter using public sitemap keyword discovery and fresh product HTML details.
- Added in-memory catalog/robots caching, concurrent-refresh protection, explicit country/disable behavior, safe URL/redirect policy, and request/deadline/response-size limits.
- Mapped detail evidence into the shared models; unknown shipping/destination data remains null and prices preserve original currency/precision.
- The live three-query check returned one priced offer each for headphones, refrigerators, and chairs. The second and third queries reused discovery cache; details stayed fresh. Evidence is saved in evidence/cetrogar-adapter-2026-12-11.json.
- Adapter and regression checks run offline; Frávega/Mercado Libre access and the API search endpoint remain pending. See cetrogar-adapter.md for configurable limits and reproduction.
- All 44 offline tests passed, including adapter bounds/cache/error checks; dependency consistency and saved-evidence sanitization checks passed.

## Step-five verification

- Added POST /search with validated request/response contracts and source-aware, store-interleaved detail retrieval.
- Enforced original-currency/item-budget checks, stock/condition/mandatory-attribute rules, fresh evidence, deduplication, and conservative keyword relevance.
- Added overall request deadlines, a shared outbound HTTP cap, and a shared detail-attempt limit; concurrent requests have isolated budgets.
- Total-budget certainty is explicitly unsupported until complete checkout costs can be verified. Mixed currencies are never sorted by raw amounts; unknown delivery remains disclosed.
- All 63 offline tests passed. A real local Uvicorn POST returned two fresh Cetrogar offers within 300,000 ARS and explicit unconfigured statuses for the other stores; evidence is saved in evidence/search-endpoint-2026-12-11.json.
- The temporary test server was stopped. This is still keyword search, without LLM/WhatsApp or conversation persistence.

## Step-six verification

- Reviewed the implementation against the six Day 2 tasks and corrected setup/status documentation.
- Fixed discovery time allocation so a stalled source cannot use the entire request window before healthy sources' details are checked.
- Fixed mandatory identity/variant precedence so contradictory generic specs cannot override known brand or exact variant values.
- Tightened structured availability/condition parsing to recognized schema.org identifiers; unknown identifiers remain null.
- All 67 tests passed in both the working environment and a fresh isolated environment. Clean non-editable installation with requirements.lock and pip dependency checks passed; the installed wheel imported without the source tree on Python's import path.
- A real installed-package Uvicorn process passed health/docs/OpenAPI checks, invalid-input HTTP 422, unsupported-destination handling, and a live ARS-budget search returning two offers. The temporary server was stopped.
- Environment examples, local documentation links, response-evidence schemas, token exclusion, and Git whitespace checks passed. See backend-verification.md for commands and remaining limitations.

All six Day 2 steps are complete for the local keyword-search backend. This does not complete the full shopping-chatbot MVP. LLM conversation, WhatsApp onboarding/eligibility, other live stores, persistence, and deployment remain future work.
