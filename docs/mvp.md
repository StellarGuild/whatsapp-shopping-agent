# MVP scope

Prepared: 2026-12-10. Status: planning baseline; pending decisions are listed explicitly.

Reviewed: 2026-12-10. The additions below define proposed implementation defaults and acceptance behavior; they are not implemented features or newly confirmed owner preferences.

## Purpose and user

Help shoppers in Latin America find relevant goods from supported shopping sites through a direct WhatsApp conversation. The service helps users decide; purchases happen on the store's website.

## Confirmed requirements

- Target Latin American countries.
- Support USD and ARS.
- Use an LLM with tools to interpret shopping requests, search goods, and explain recommendations.
- Aim for store searches that do not require shopper sign-in.
- Search all product categories across Mercado Libre Argentina, Frávega, and Cetrogar; all three stores are in scope.
- Work toward a pilot MVP over 20 working days.

## Proposed launch boundary

Begin validation with the three selected Argentine storefronts, while keeping country and currency explicit in the data model. Argentina is the working initial market inferred from the owner's selected sites. Additional country/store combinations require separate validation.

All product categories are in scope. Use a generic product/offer schema plus flexible attributes without a hardcoded category allowlist. Search on demand rather than requiring a complete copied catalog. Evaluate electronics, appliances, clothing, home goods, and other categories. Detailed comparisons require retrieved evidence; missing attributes remain unknown.

Pending decisions: response language(s), additional pilot countries, and whether a future full catalog index is needed. On-demand search is the current implementation assumption, not a guarantee of discovering every listing.

## Core conversation

1. Receive a text shopping request and retrieve that conversation's state.
2. Extract product type, budget amount and currency, destination country/location, required features, and preferences.
3. Ask for essential missing information. Never infer currency from a dollar sign alone. A budget is optional: ask once when useful, but allow the user to proceed without one. Request a currency before applying a monetary constraint; use stored context only when it is explicit.
4. Search validated stores serving the destination. Location-specific stock and shipping can remain unknown when not verifiable.
5. Retrieve details for promising offers, reject confirmed hard-constraint failures, and identify unknown required attributes.
6. Return up to three evidenced matches. Return fewer or none when evidence is insufficient.
7. Support refinements and comparisons using the current conversation's requirements and recommended offers.

## Agent and code responsibilities

The agent interprets intent, chooses queries, calls allowlisted tools, asks clarification, and explains tradeoffs. Application code validates tool arguments, enforces constraints, handles currencies, records evidence, ranks candidates, and limits execution.

Proposed tools: `search_products(query, filters)`, `get_product_details(product_url)`, and `refresh_offer(offer_id)`.

Store content is untrusted input. It cannot change system instructions, authorize additional access, or trigger purchases. Limit fetches to supported domains and safe redirects.

## Currency behavior

- Every budget and offer has an explicit currency code: USD or ARS for initial support.
- Default to comparing offers in the budget's currency. If this produces no matches, explain that and offer a currency change.
- Never compare a USD amount directly with an ARS amount.
- Currency conversion is deferred until an exchange-rate source and method are selected. Do not invent a rate or assume a single applicable USD/ARS rate.
- Preserve original currency and price even if estimated conversions are added later.
- Product price, shipping, taxes, import charges, and final checkout total are distinct. Do not call a product affordable within a total budget when mandatory costs are unknown; qualify the result.

## Data contract

| Entity | Minimum information |
| --- | --- |
| Request | Conversation ID, query, destination, budget amount/currency, must-haves, preferences |
| Product | Internal ID, title, brand/model when available, category, variant, specifications |
| Offer | Product ID, store/seller, source URL, price amount/currency, availability, retrieval time |
| Evidence | Source URL, retrieval time, observed facts supporting each material claim |

Use decimal money values. Missing data stays unknown rather than zero, false, or a guessed value. Keep seller offers separate; do not merge different sizes, capacities, or conditions into one offer.

## Response contract

For each recommendation include title/variant, store, observed price and currency, product link, why it fits, and an important tradeoff or uncertainty. Indicate when the offer was checked. Only include specifications supported by retrieved evidence. Distinguish search-result snippets from verified product-page facts.

If price or a required feature cannot be verified, label the item as an unverified alternative rather than a confirmed match. Never fabricate prices, stock, specifications, ratings, reviews, shipping eligibility, or discounts.

## Additional product behavior

- Distinguish mandatory requirements from preferences. Never silently relax budget, destination, condition, size, or other mandatory requirements.
- Search exact models when supplied; label alternative models explicitly. Preserve size, color, capacity, bundle contents, seller, and new/used/refurbished condition when available. Unknown condition must be disclosed.
- Do not infer stock from an add-to-cart button or shipping eligibility from a national-delivery banner alone.
- When retrieval fails, separate no matches from source unavailable, access not configured, and details unverified. Attempt all three enabled stores within the execution limits and disclose incomplete coverage.
- Refresh shortlisted prices/stock before presenting confirmed matches. Cached discovery can supply candidates, but stale facts must not be presented as newly verified. Store observation time and cache status.
- Rank by hard-constraint satisfaction first, then relevant specifications/preferences and comparable cost. Never manufacture a quality score or claim market-wide best/cheapest from limited results. Affiliate relationships, if introduced, must be disclosed and must not silently determine ranking.
- For categories the stores do not sell or cannot expose, explain the coverage limitation. All categories remain eligible for search; this is not an exhaustive listing guarantee.
- Support user-selected response language. Spanish is proposed for the Argentine pilot, with English when requested; the default remains pending owner confirmation.

## Bounded execution and conversation controls

Proposed configurable starting limits for a local prototype: three store discovery attempts (one per store), up to three shortlisted detail lookups, and a 60-second overall search deadline. These are caps, not response-time promises; adjust after measurements. Redirects, retries, and nested requests must share the same total deadline and have explicit request limits. Never retry indefinitely.

Set a configurable token budget before enabling live LLM calls; choose the provider and monetary limit before pilot release. Record duration, tool/request count, store failures, and model usage without storing credentials or unnecessarily logging personal messages.

Use explicit per-store states: not configured, available, temporarily unavailable, and access blocked. Fixtures or mocked data must be marked as such and never presented as live results.

Reset clears active shopping preferences/results; it does not mean deletion of stored history. Provide a separate deletion request flow for retained user data, with completion/error acknowledgement only after the operation's actual outcome. Collect only the location precision necessary for search/shipping; do not request store passwords or payment information. Data retention duration and LLM data-processing settings must be resolved before a real-user pilot.

## MVP acceptance criteria

- All three validated store adapters can return normalized offers for the pilot destination, with source failures and coverage limitations explicitly disclosed.
- Different categories use the same search flow; category-specific comparisons use only available evidence.
- Every recommended offer has a source URL, currency, retrieval time, and evidence for material claims.
- Confirmed matches satisfy all verifiable hard requirements; unknown requirements are disclosed and not treated as satisfied.
- Budget checks respect currency and distinguish item price from unknown additional costs.
- Follow-ups preserve requirements unless the user changes them; reset clears active preferences and results.
- A store failure can produce partial results with an explanation.
- Message retries do not create duplicate replies; conversation data is isolated between users.
- Tool execution and spending have configurable limits.
- The evaluation set covers ordinary requests, ambiguity, missing facts, follow-ups, and failures.
- Evaluation includes electronics, appliances, clothing, furniture/home goods, and unsupported requests; all fixtures must be clearly distinguished from live checks.
- No-budget searches can proceed, exact variants/condition are preserved, and unavailable sources are distinguished from zero matches.
- Currency correctness, hard constraints, evidence integrity, duplicate-message handling, and user isolation are release-blocking checks; every applicable deterministic check must pass. Live retrieval results are recorded separately from fixture evaluation.

## Outside the first release

Checkout, payments, user store credentials, autonomous purchases, voice/image input, proactive price alerts, arbitrary-site scraping, guaranteed regional coverage, and automatic exchange-rate conversion.

## Open operational decisions

LLM provider/model, hosting, retention/deletion period, per-request cost limit, response-time targets, and business/platform eligibility. These remain decisions, not implemented features.

USD/ARS conversion is also unresolved: supporting both currency codes does not make USD-budget searches over ARS-only offers useful without an agreed conversion method. Until that is selected, clearly explain same-currency limitations and offer to revise the budget currency.
