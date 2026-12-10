# Today's execution plan

Date: 2026-12-10. Planned effort: approximately 5 focused hours. These tasks remain planned unless explicitly marked complete. This is the next work block within the existing 20-working-day plan, not additional days.

## Goal

Resolve the biggest uncertainty: can the backend discover real products and obtain trustworthy details? Deliver a reproducible local product-search proof of concept for one store and documented access outcomes for all three. All categories and all three stores remain in the MVP scope.

## Time blocks and outputs

| Order | Budget | Work | Output / completion check |
| --- | --- | --- | --- |
| 1 | 30 min | Review proposed language/defaults and same-currency limitation; list unresolved provider, retention, and cost choices. | Decision list distinguishing confirmed requirements from proposed defaults. Do not delay the data-access experiment for unrelated choices. |
| 2 | 90 min | Timebox source-access validation across the three stores. Start with Cetrogar's previously readable details, verify its discovery method, check Frávega's supported access, and record Mercado Libre API prerequisites. | Per-store method, evidence URL/time, access outcome, missing fields, and exact blocker if unavailable. No bypasses or invented success claims. |
| 3 | 60 min | Create a minimal local Python project, generic product/offer models, and adapter interfaces. Use decimal prices, explicit currency, nullable unknown fields, flexible attributes, condition/variant, source time, and per-store status. | A locally runnable search command with configuration outside source control. Add FastAPI only after the retrieval path works; database and queues can follow. |
| 4 | 90 min | Implement the first validated discovery/details path. Query three different product types where sold, inspect multiple offers, and handle timeout/missing data. | Repeatable query-to-normalized-JSON result backed by current source retrieval. If no source is accessible, deliver an explicit blocker report and clearly labelled fixture harness instead; live milestone remains incomplete. |
| 5 | 30 min | Verify currency, variant, missing-field, and failure handling; update access evidence and implementation status. | Focused checks pass; README shows exact run instructions and distinguishes live support, fixtures, and pending adapters. |

## Owner setup alongside implementation

Start the account-specific WhatsApp checklist in whatsapp-onboarding.md when ready. Record setup status without sharing tokens. No paid subscription or production-number migration is assumed. Source experiments and local development do not require a completed WhatsApp integration.

## Acceptance for today's live milestone

- [x] A real query discovers product URLs through a technically validated method for one store (Cetrogar sitemap keywords; two independent runs).
- [x] Product details yield original price/currency, title/SKU, published condition, source URL, retrieval time, and honest unknown values in the probe.
- [x] Audio, appliances, and furniture exercise the probe; no single-category allowlist is introduced. All-category coverage is not yet proven.
- [ ] Failures, source-not-configured, no matches, and stale data are distinct.
- [x] Access findings are recorded for all three stores, even when some are blocked.
- [x] Five offline checks, live reports, and local run instructions are recorded in store-access-validation.md.

## Decisions still open

| Decision | Working proposal / impact |
| --- | --- |
| Pilot geography | Argentina inferred from selected storefronts; Latin American expansion requires further validation. |
| Language | Spanish for Argentine pilot; English on request. Proposed, not owner-confirmed. |
| USD versus ARS | Preserve original currencies; no conversion until a rate source/method is agreed. This limits matching USD budgets to ARS offers. |
| Model/provider and spending | Choose before live LLM integration; not needed to prove store retrieval. |
| Retention and deletion | Choose before real-user pilot; shopping reset and data deletion must be distinct. |
| Search versus full catalog | On-demand queries are the working approach. A complete catalog copy is a separate future decision. |

Do not mark all Day 1 dependencies resolved merely because the documents exist. Platform eligibility and account-specific onboarding remain separate from local code completion.
