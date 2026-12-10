# WhatsApp onboarding

Prepared: 2026-12-10. Status: official public documentation reviewed; no account has been signed into, app created, number registered, or message sent.

## Integration baseline

Use direct conversations with a WhatsApp business number. Meta's developer hub provides direct setup and links to test numbers and webhook documentation. Dashboard steps and available resources can vary by account; follow the live setup rather than assuming a fixed sequence.

## Account-owner setup checklist

- [ ] Sign in through Meta's official developer setup using the owner's account.
- [ ] Establish or select the business/app resources required by the current onboarding flow.
- [ ] Select WhatsApp messaging setup and identify available test resources.
- [ ] Record non-secret app/account/phone-number IDs privately as appropriate; keep access tokens and app secrets outside Git and chat.
- [ ] Configure an authorized test recipient where required and send a test message using the official setup.
- [ ] Record pending verification, permission, number, or account requirements from the dashboard.
- [ ] On the webhook implementation day, configure a public HTTPS callback, verification token, signature checking, and subscriptions; verify inbound messages.

The account owner must complete sign-in and any required verification. The local project can proceed while those steps are pending. Do not register a paid resource or migrate a production number without an explicit decision.

## Platform eligibility to resolve

The current WhatsApp Business Solution Terms include an AI Providers provision distinguishing primary AI functionality from incidental/ancillary uses and describing regional exceptions. Do not assume a multi-store shopping agent is automatically eligible or prohibited. Check the exact business model, destination coverage, and applicable terms with Meta or the chosen provider before committing to production onboarding. This is an unresolved platform dependency, not a completed eligibility review.

## Sources

Public references reviewed on 2026-12-10:

- [WhatsApp Developer Hub](https://whatsappbusiness.com/developers/developer-hub/): direct setup, test resources, and documentation entry points.
- [Meta WhatsApp Business Platform overview](https://developers.facebook.com/documentation/business-messaging/whatsapp/overview): messaging, webhooks, permissions, and onboarding documentation.
- [WhatsApp Business Solution Terms](https://www.whatsapp.com/legal/business-solution-terms/): AI Providers provision found in indexed official text; direct retrieval failed during this review, so recheck the live full terms during onboarding.

## Setup record

| Item | Status |
| --- | --- |
| Owner sign-in | Not started in this session |
| Business/app resources | Unknown |
| Test number and recipient | Not configured in this session |
| Test message | Not sent |
| Webhook | Scheduled for implementation day |
| Platform eligibility | Pending business-model review |
