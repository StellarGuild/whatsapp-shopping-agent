# Day 1 status

Date: 2026-12-10.

## Completed

- Confirmed intended region: Latin American countries; currencies: USD and ARS.
- Recorded Mercado Libre Argentina, Frávega, and Cetrogar as the three requested stores.
- Confirmed all categories are in scope; removed the single-category/two-store restriction.
- Set Argentina as the working validation market inferred from the selected storefronts. Other countries need separate validation.
- Documented MVP behavior, generic product/offer data, agent responsibilities, acceptance criteria, and currency rules.
- Wrote 28 evaluation cases covering multiple categories, optional budgets, variants/condition, follow-ups, currency ambiguity, stale data, and failures.
- Investigated all three sources and recorded evidence and limitations. Three Cetrogar details pages were inspected; Frávega details and Mercado Libre listing access remain unvalidated.
- Reviewed official WhatsApp setup references and prepared an account-owner checklist.
- Added README navigation and credential/runtime ignore rules.

## Remaining dependencies

| Item | Why it remains | Next action |
| --- | --- | --- |
| Mercado Libre access | Crawler restrictions; authenticated API examples; credentials not tested | Validate authorized application/API access and listing permissions |
| Frávega access | Catalog visible; supported backend discovery/details method unresolved | Review conditions, select allowed method, inspect three product pages |
| Cetrogar discovery | Product samples visible; search and robots retrieval failed | Identify supported discovery/access method and conditions |
| Multi-category coverage | Product scope is broad; sample inspection is not exhaustive | Add category-diverse adapter checks and flexible attributes |
| Response language(s) | Not specified | Spanish suggested for Argentine pilot; keep configurable |
| WhatsApp owner setup | No account sign-in/verification performed | Follow whatsapp-onboarding.md and record account-specific requirements |
| Platform eligibility | Current AI-provider terms depend on business model and region | Confirm applicability with Meta/provider before production commitment |

## Exit criteria

- [x] Scope and evaluation cases written.
- [x] Region, currencies, all categories, and three stores recorded.
- [x] Preliminary source investigation and limitations documented.
- [x] Concrete access outcomes and next validation actions documented for all three stores; live integration remains unvalidated.
- [ ] A reproducible local search/details proof of concept works for at least one store (next technical milestone).
- [ ] Owner onboarding started and pending requirements recorded.

Documentation and preliminary research are complete. Live source validation and WhatsApp account setup remain incomplete; no application or store integration has been implemented. All three adapters are required for the eventual MVP; their simultaneous completion is not a prerequisite for starting local development.

## Next implementation task

Follow [today's execution plan](today-plan.md): timebox access checks for all three stores, build a minimal local project with generic product/offer models and three adapter interfaces, then prove live search/details on the first accessible source. Keep category attributes extensible and credentials outside Git. Build the FastAPI foundation around the proven retrieval flow. Do not claim live support for unvalidated sources.

## Requirements review additions

Added explicit behavior for optional budgets, variants and condition, source failures versus no results, stale data, proposed language defaults, bounded search execution, unbiased ranking, and reset versus deletion. Execution limits and language defaults are proposals; provider, spending, retention, and conversion decisions remain open. No fresh store-access checks or application tests were run as part of this documentation review.
