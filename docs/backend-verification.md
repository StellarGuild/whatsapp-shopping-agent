# Day 2 backend verification

Verified: 2026-12-11. Result: all six Day 2 steps are complete for the local keyword-search backend.

## Evidence and checks

| Check | Result |
| --- | --- |
| Full offline suite | 67 tests passed in the working environment and a fresh Python 3.12.10 environment |
| Clean installation | Non-editable project wheel built and installed with the runtime version constraints in requirements.lock |
| Dependency consistency | pip check found no broken requirements in both environments |
| Installed package isolation | Import succeeded with Python isolated mode; app module resolved inside the clean environment's site-packages |
| Real installed HTTP server | Health, interactive docs, and OpenAPI returned HTTP 200 |
| Invalid budget input | Missing budget currency returned HTTP 422 |
| Unsupported destination | Uruguay request returned HTTP 200, no offers, and explicit unconfigured statuses |
| Live product request | Keyword request with a 300,000 ARS item budget returned HTTP 200 and two fresh Cetrogar offers satisfying currency, budget, and stock checks |
| Evidence hygiene | Saved response models validate; no page/access tokens persisted |
| Documentation/config | Local Markdown links resolve; every Settings field has an example environment key |
| Source hygiene | Git whitespace checks passed; credentials, virtual environments, build metadata, and verification files are ignored |

[Saved installed-server HTTP evidence](evidence/day2-verification-2026-12-11.json) contains the actual requests/checks and live response observations. Historical prices need refreshing before use. The temporary server was stopped after verification.

## Issues fixed during review

1. **Slow-source discovery:** previously, waiting for all discovery tasks could consume the entire search deadline and prevent detail verification for a healthy source. Each source now has a discovery timeout capped at half the request window, leaving time for completed sources. A regression test verifies healthy results survive a slow source.
2. **Conflicting attributes:** generic specification labels could satisfy a required brand/color despite contradicting the canonical identity or exact variant. Canonical fields and variant values now take precedence. Regression tests verify conflicts cannot turn into confirmed matches.
3. **Structured stock/condition identifiers:** parsing previously recognized only the final URI segment. It now requires recognized schema.org URIs; unrelated identifiers remain unknown.
4. **Setup reproducibility and accuracy:** added a pinned runtime version snapshot; preserved existing .env during setup; corrected the test interpreter, current integration status, and network requirements in README.

## Repeat the offline checks

From the repository root after installing the application:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m compileall -q app scripts tests
```

The suite covers money/currency validation, generic product categories/variants, optional budgets, unknown facts, evidence provenance, source states, adapter configuration, caching/expiry, URL/redirect/robots restrictions, malformed source data, request/size/deadline limits, partial failures, source fairness, ranking constraints, HTTP validation, and concurrency budget isolation.

For live HTTP reproduction, use the commands in [search-api.md](search-api.md). Live checks are separate from offline tests and require outbound network access. No store, WhatsApp, or LLM credentials were required for the Cetrogar development check.

## Current acceptance boundary

- The backend starts locally and supports `/health`, `/docs`, `/openapi.json`, and `POST /search`.
- Cetrogar provides live keyword discovery and details. Frávega and Mercado Libre remain explicit unconfigured sources; their access work is not complete.
- All product categories can use the generic schema, but live catalog/category completeness is not established by a handful of samples.
- Only item budgets are confirmed. USD/ARS conversion, complete shipping/tax totals, and address-level delivery verification are not implemented.
- Natural-language interpretation, subjective quality judgments, numeric/unit comparisons, and synonyms are not implemented.
- Conversation persistence, WhatsApp messaging/onboarding/eligibility, LLM orchestration, real-user pilot, production load verification, and deployment remain pending.
- The 28 planned chatbot evaluation conversations have not all been executed end to end; the conversation components do not yet exist.

Day 2 completion is a verified local backend milestone, not a production-ready chatbot or completed three-store MVP.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Missing FastAPI/httpx module | Use the repository's .venv Python and install with the README command |
| Package installation cannot resolve domains | Restore package-index network access; this differs from a store HTTP 403 |
| Port 8000 already in use | Run Uvicorn with `--port 8001` and update the request URL |
| Health is OK but search returns no offers | Inspect sources and warnings; liveness does not test stores, and currency/constraints may exclude all checked offers |
| USD search returns no matches | No conversion is performed; an ARS-only source cannot satisfy a USD budget automatically |
| API returns HTTP 422 | Check query/country, supported currency codes, decimal strings, result limits, and budget currency |
