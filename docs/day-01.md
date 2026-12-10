# Day 1 status

Date: 2026-12-10.

## Completed

- Confirmed intended region: Latin American countries; currencies: USD and ARS.
- Recorded Mercado Libre Argentina, Frávega, and Cetrogar as the three requested stores.
- Confirmed all categories are in scope; removed the single-category/two-store restriction.
- Set Argentina as the working validation market inferred from the selected storefronts. Other countries need separate validation.
- Documented MVP behavior, generic product/offer data, agent responsibilities, acceptance criteria, and currency rules.
- Wrote 28 evaluation cases covering multiple categories, optional budgets, variants/condition, follow-ups, currency ambiguity, stale data, and failures.
- Investigated all three sources. Direct Cetrogar sitemap keyword discovery/details succeeded in two independent runs across audio, appliances, and furniture. Frávega direct requests and Mercado Libre unauthenticated API search returned HTTP 403; access blockers are recorded in store-access-validation.md.
- Reviewed official WhatsApp setup references and prepared an account-owner checklist.
- Added README navigation and credential/runtime ignore rules.

## Remaining dependencies

| Item | Why it remains | Next action |
| --- | --- | --- |
| Mercado Libre access | Direct official search returned HTTP 403 without credentials; authenticated access untested | Validate authorized application/API access and listing permissions |
| Frávega access | Direct homepage and robots requests returned HTTP 403 despite earlier indexed visibility | Establish supported/authorized feed, API, or access method |
| Cetrogar production adapter | Reproducible public sitemap discovery/details proven, not native search | Review usage conditions, add caching/deadlines and relevance handling |
| Multi-category coverage | Product scope is broad; sample inspection is not exhaustive | Add category-diverse adapter checks and flexible attributes |
| Response language(s) | Not specified | Spanish suggested for Argentine pilot; keep configurable |
| WhatsApp owner setup | No account sign-in/verification performed | Follow whatsapp-onboarding.md and record account-specific requirements |
| Platform eligibility | Current AI-provider terms depend on business model and region | Confirm applicability with Meta/provider before production commitment |

## Exit criteria

- [x] Scope and evaluation cases written.
- [x] Region, currencies, all categories, and three stores recorded.
- [x] Preliminary source investigation and limitations documented.
- [x] Concrete access outcomes and next validation actions documented for all three stores; live integration remains unvalidated.
- [x] A reproducible local keyword-discovery/details proof of concept works for at least one store: Cetrogar, two runs, three product types.
- [ ] Owner onboarding started and pending requirements recorded.

Documentation, preliminary research, and the first technical access milestone are complete. A local probe and five offline tests now exist. Full store integrations, automated-use eligibility, and WhatsApp account setup remain incomplete. All three adapters are required for the eventual MVP; their simultaneous completion is not a prerequisite for starting local development.

## Next implementation task

Build the Python/FastAPI foundation around the proven Cetrogar retrieval flow, with generic product/offer models and three adapter interfaces. Add caching, candidate relevance checks, and explicit blocked/not-configured source states. Keep category attributes extensible and credentials outside Git. Do not claim live support for unvalidated sources.

## Requirements review additions

Added explicit behavior for optional budgets, variants and condition, source failures versus no results, stale data, proposed language defaults, bounded search execution, unbiased ranking, and reset versus deletion. Execution limits and language defaults are proposals; provider, spending, retention, and conversion decisions remain open. The later access-validation task ran live checks and five offline probe tests; the 28 full chatbot scenarios remain unexecuted.
