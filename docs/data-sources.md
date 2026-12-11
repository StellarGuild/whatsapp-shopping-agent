# Store access investigation

Updated: 2026-12-11. A [concrete Cetrogar development adapter](cetrogar-adapter.md) now implements cached sitemap keyword discovery and fresh details, with a successful three-category live check. The [earlier direct validation](store-access-validation.md) recorded Frávega direct access and Mercado Libre unauthenticated search returning HTTP 403; those blockers remain unresolved. Production usage conditions and exhaustive coverage are not established.

## Earlier preliminary research

The findings below are the earlier indexed-web investigation and are retained as history. The live report supersedes its unresolved robots.txt and backend-access observations. Indexed/cached retrieval alone does not establish a working live backend integration or current stock/price.

## Findings

| Store | Observed evidence | Limits and next action | Status |
| --- | --- | --- | --- |
| Mercado Libre Argentina | Official indexed API documentation shows bearer-token search examples. Homepage retrieval failed. | robots.txt disallows ChatGPT-User/GPTBot and other named crawlers. Validate authorized API access, application eligibility, tokens, and third-party listing permissions. Shopper sign-in and developer credentials are separate concerns. | Not validated; anonymous API search is not established. |
| Frávega | Homepage and headphone category returned public catalog text, names, and displayed prices without shopper sign-in. | robots.txt restricts several search/filter paths. Legal page retrieved, but permission for automated access remains unresolved. Need a supported feed/API or permitted method, three product-page checks, currency metadata, and location validation. | Catalog visibility observed; backend discovery/details unvalidated. |
| Cetrogar | Three product pages returned names, SKUs, seller, displayed prices, and selected specifications without shopper sign-in. | Homepage yielded little text; guessed search route and robots.txt retrieval failed. Discovery, access conditions, explicit currency, current stock, and shipping remain unresolved. | Sample details visible; backend search unvalidated. |

All three remain in scope. Validate separately and disclose partial coverage during failures. Do not bypass access controls or infer permission from public visibility alone.

## Sample product pages inspected

Cetrogar samples demonstrate field visibility only. No observed price is saved as a current offer. Search and page versions differed, reinforcing the need to refresh offers.

| Product / source | Observations | Still unknown |
| --- | --- | --- |
| [JBL Tour One 2](https://www.cetrogar.com.ar/auriculares-jbl-tour-one-2-negro-au3249/p) | Title, SKU AU3249, seller, price, Bluetooth/noise-cancellation fields | Current stock, explicit currency metadata, destination eligibility, shipping total |
| [JBL Wave Beam 2](https://www.cetrogar.com.ar/auriculares-jbl-wave-beam-2-blanco-au3533/p) | Title, SKU AU3533, seller, price, selected specifications | Same gaps; retrieved versions displayed different prices |
| [Shokz Open-ear Air](https://www.cetrogar.com.ar/auriculares-open-ear-shokz-t511-st-bk-air-negro-au3381/p) | Title, SKU AU3381, seller, price, selected specifications | Current stock, currency metadata, destination eligibility, shipping total |

These samples do not restrict category scope. Frávega's three product-page checks and Mercado Libre listing inspection remain incomplete. No cross-category coverage has been validated yet.

## Evidence references

- [Mercado Libre Argentina](https://www.mercadolibre.com.ar/): homepage retrieval failed in this environment.
- [Mercado Libre robots.txt](https://www.mercadolibre.com.ar/robots.txt): named-crawler restriction observed.
- [Official Items & Searches](https://developers.mercadolibre.com.ar/en_us/about-our-api/items-and-searches): indexed official text shows bearer-token examples; direct retrieval failed.
- [Official token setup](https://developers.mercadolibre.com.ar/es_ar/direcciones-del-usuario/obtencion-del-access-token): indexed setup reference; credentials not obtained or tested.
- [Frávega homepage](https://www.fravega.com/) and [headphone category](https://www.fravega.com/l/audio/auriculares/): public retrieval succeeded.
- [Frávega robots.txt](https://www.fravega.com/robots.txt): restrictions include several discovery/filter routes; inspect before implementation.
- [Frávega legal information](https://www.fravega.com/e/legales/): retrieved; automated-use eligibility remains unconfirmed.
- [Frávega sitemap](https://www.fravega.com/sitemap/index.xml): retrieval failed; no product list extracted.
- [Cetrogar homepage](https://www.cetrogar.com.ar/): minimal text retrieved.
- [Cetrogar robots.txt](https://www.cetrogar.com.ar/robots.txt): retrieval failed; no allowance inferred.

## Remaining validation per adapter

1. Identify an official API/feed or permitted extraction method and applicable conditions.
2. Reproduce a backend search and inspect at least three products, then sample different categories. Record URLs, timestamps, and regional settings.
3. Verify exact variant, original price/currency, seller, availability, and relevant attributes. Distinguish installments, tax-exclusive prices, and totals.
4. Check destination dependence, shipping costs, pagination, freshness, and rate limits. Keep missing values unknown.
5. Restrict paths and redirects. Do not bypass login/CAPTCHA or collect customer account, invoice, or order pages.
6. Add normalization and failure-handling checks before calling the adapter validated.

## Regional and currency coverage

These Argentine storefronts do not establish coverage throughout Latin America. USD and ARS are supported request currencies, not a claim that each store publishes both. Preserve original currency; follow the MVP's same-currency behavior until an exchange-rate source and method are selected.
