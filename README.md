# WhatsApp Shopping Assistant

An AI-assisted product discovery service for shoppers in Latin America. Users describe what they need through a direct WhatsApp conversation and receive recommendations backed by store data.

Status: day-one product planning. No application or live integrations have been implemented.

## Product decisions

- Target region: Latin American countries (confirmed by the project owner).
- Currencies: USD and ARS (confirmed). Preserve each offer's original currency; never compare raw amounts across currencies.
- Product coverage: all categories across Mercado Libre Argentina, Frávega, and Cetrogar, confirmed by the owner. Search on demand with flexible category attributes.
- Initial validation market: Argentina, inferred from the three selected Argentine storefronts. Latin America remains the broader target; other countries require separate validation.
- Store access: public product information without shoppers signing into stores, subject to source access conditions.
- Interaction: direct messages to a WhatsApp business number; an actual WhatsApp Channel is outside this proposed MVP.

## Day-one documents

- [MVP scope and acceptance criteria](docs/mvp.md)
- [28 evaluation conversations](docs/example-conversations.md)
- [Store access investigation](docs/data-sources.md)
- [WhatsApp onboarding checklist](docs/whatsapp-onboarding.md)
- [Day-one status and remaining decisions](docs/day-01.md)
- [Today's execution plan](docs/today-plan.md)

## First release milestone

A user describes a purchase in any category, the assistant resolves missing details, searches all three integrated stores, returns up to three evidenced matches, and answers a follow-up comparison. Integrations remain unvalidated; exhaustive catalog coverage is not yet established.

No checkout, payments, shopper account access, scheduled alerts, or autonomous purchases are planned for the first release.
