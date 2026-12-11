# WhatsApp Shopping Assistant

An AI-assisted product discovery service for shoppers in Latin America. Users describe what they need through a direct WhatsApp conversation and receive recommendations backed by store data.

Status: FastAPI search API, shared models, store registry, and a live-checked Cetrogar adapter with bounded caching/retrieval are implemented. Other live store adapters, WhatsApp integration, and LLM agent remain pending.

## Run the backend locally

From the repository root in PowerShell, with Python 3.12 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements.lock -e ".[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The setup preserves an existing `.env`. Virtual environment activation is not required with these commands. `requirements.lock` records the runtime versions verified on Windows with Python 3.12; `pyproject.toml` defines the package and supported dependency ranges.

- Health: http://127.0.0.1:8000/health returns `{"status":"ok"}`.
- Interactive API documentation: http://127.0.0.1:8000/docs.
- Product search: `POST http://127.0.0.1:8000/search`; see the request example and limits in [search-api.md](docs/search-api.md).
- Stop the development server with Ctrl+C.

Configuration reads `SHOPPING_APP_NAME`, `SHOPPING_ENVIRONMENT` (`development`, `test`, or `production`), `SHOPPING_LOG_LEVEL`, and the documented adapter/search limits in `.env.example`. Actual environment variables override the optional `.env` file, which is read from the working directory. Run from the repository root. Health and offline tests require no external services; live searches require outbound HTTPS and store access. Health checks process liveness only, not store availability.

Run offline checks:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The supported framework patterns follow the [FastAPI first-steps guide](https://fastapi.tiangolo.com/tutorial/first-steps/) and [Pydantic settings documentation](https://docs.pydantic.dev/latest/concepts/pydantic_settings/).

## Product decisions

- Target region: Latin American countries (confirmed by the project owner).
- Currencies: USD and ARS (confirmed). Preserve each offer's original currency; never compare raw amounts across currencies.
- Product coverage: all categories across Mercado Libre Argentina, Frávega, and Cetrogar, confirmed by the owner. Search on demand with flexible category attributes.
- Initial validation market: Argentina, inferred from the three selected Argentine storefronts. Latin America remains the broader target; other countries require separate validation.
- Store access: public product information without shoppers signing into stores, subject to source access conditions.
- Interaction: direct messages to a WhatsApp business number; an actual WhatsApp Channel is outside this proposed MVP.

## Project documentation

- [MVP scope and acceptance criteria](docs/mvp.md)
- [28 evaluation conversations](docs/example-conversations.md)
- [Store access investigation](docs/data-sources.md)
- [Live access validation and reproduction commands](docs/store-access-validation.md)
- [WhatsApp onboarding checklist](docs/whatsapp-onboarding.md)
- [Day-one status and remaining decisions](docs/day-01.md)
- [Day-one execution plan](docs/today-plan.md)
- [Day-two progress and verification](docs/day-02.md)
- [Shared data models and validation rules](docs/data-models.md)
- [Store adapter contract and registry](docs/store-adapters.md)
- [Cetrogar adapter, configuration, and live check](docs/cetrogar-adapter.md)
- [Search endpoint, matching rules, and request-wide limits](docs/search-api.md)
- [Day-two backend verification and remaining limitations](docs/backend-verification.md)

## First release milestone

A user describes a purchase in any category, the assistant resolves missing details, searches all three integrated stores, returns up to three evidenced matches, and answers a follow-up comparison. Cetrogar's technical retrieval path is validated; other store integrations, conversational behavior, and exhaustive catalog coverage remain incomplete.

No checkout, payments, shopper account access, scheduled alerts, or autonomous purchases are planned for the first release.

## Run the access probe

Requires Python 3.12 and outbound HTTPS. Standard library only; no store sign-in required for this Cetrogar experiment.

```powershell
python scripts/validate_cetrogar.py --query "auricular jbl" --query heladera --query silla --output docs/evidence/cetrogar-access-local.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

This searches public sitemap URL keywords and reads product HTML structured data. It is not native store search or exhaustive category coverage. See the validation report for limitations and the other stores' HTTP 403 blockers.
