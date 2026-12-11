"""Bounded keyword search, conservative matching, and original-currency ranking."""

import asyncio
from datetime import datetime, timedelta, timezone
import re
import unicodedata

from app.core.config import Settings
from app.models import (
    Availability, Offer, SearchRequest, SearchResponse, SourceState, SourceStatus, Store,
)
from app.stores import AdapterError, DiscoveryResult, StoreRegistry
from app.stores.request_budget import request_budget


def now():
    return datetime.now(timezone.utc)


def normalized(value):
    value = "".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                    if not unicodedata.combining(c))
    return " ".join(value.split())


def feature_matches(offer, key, expected):
    fields = {
        "brand": offer.product.brand, "marca": offer.product.brand,
        "model": offer.product.model, "modelo": offer.product.model,
        "sku": offer.product.sku, "category": offer.product.category,
        "categoria": offer.product.category, "seller": offer.seller, "vendedor": offer.seller,
    }
    key = normalized(key)
    # A generic spec must not contradict a known identity field or exact variant.
    if key in fields:
        value = fields[key]
        return value is not None and normalized(value) == normalized(expected)
    values = []
    for label, value in offer.product.variant.items():
        if normalized(label) == key:
            values.append(value)
    if values:
        return any(normalized(value) == normalized(expected) for value in values)
    for label, entries in offer.product.specifications.items():
        if normalized(label) == key:
            values.extend(entries)
    return any(value is not None and normalized(value) == normalized(expected) for value in values)


class SearchService:
    def __init__(self, registry: StoreRegistry, settings: Settings):
        self.registry = registry
        self.settings = settings

    def matches(self, offer: Offer, request: SearchRequest):
        """Return a rejection reason, or None. Unknown hard requirements fail."""
        observed = now()
        if offer.evidence.method not in ("product_html", "official_api") or offer.evidence.from_cache:
            return "Unverified or cached product evidence was excluded."
        age = observed - offer.evidence.retrieved_at
        if age > timedelta(seconds=self.settings.search_offer_max_age_seconds) or age < -timedelta(seconds=5):
            return "Stale or future-dated product evidence was excluded."
        if offer.price_valid_until is not None and offer.price_valid_until <= observed:
            return "Expired offer prices were excluded."
        if offer.price is None:
            return "Products without verified prices were excluded."
        if offer.availability != Availability.IN_STOCK:
            return "Products without store-reported in-stock availability were excluded."
        if offer.destination_eligible is False:
            return "Products explicitly unavailable for the destination were excluded."
        tokens = re.findall(r"[a-z0-9]+", normalized(request.query))
        title = normalized(offer.product.title)
        if not tokens or not all(token in title for token in tokens):
            return "Products whose titles did not match all query keywords were excluded."
        if request.currency is not None and offer.price.currency != request.currency:
            return "Other-currency offers were excluded; no USD/ARS conversion was performed."
        if request.max_price is not None:
            if request.budget_scope == "total":
                return "Total-budget matches cannot be confirmed without verified shipping, tax, and fee totals."
            if offer.price.amount > request.max_price:
                return "Offers above the item-price budget were excluded."
        if request.condition is not None and offer.condition != request.condition:
            return "Offers without the requested verified condition were excluded."
        if not all(feature_matches(offer, key, value) for key, value in request.must_haves.items()):
            return "Offers with missing or different mandatory attributes were excluded."
        return None

    async def search(self, request: SearchRequest) -> SearchResponse:
        outcomes = {}
        source_updates = {}
        offers = []
        warnings = ["Keyword search over limited source coverage; not a market-wide best-price guarantee.",
                    "Attribute constraints use exact normalized text; numeric ranges and synonyms are not interpreted."]
        active_store = None

        def failure(store, message):
            return SourceStatus(store=store, state=SourceState.TEMPORARILY_UNAVAILABLE,
                                checked_at=now(), message=message)

        async def discover(store):
            adapter = self.registry.get(store)
            try:
                if not adapter.supports_country(request.country):
                    local = adapter.status()
                    status = local if local.state != SourceState.AVAILABLE else SourceStatus(
                        store=store, state=SourceState.NOT_CONFIGURED,
                        message="The adapter is not configured for the requested country.",
                    )
                    result = DiscoveryResult(source=status)
                else:
                    # Reserve at least half the request window for details from
                    # completed sources rather than waiting on a stalled store.
                    discovery_timeout = min(
                        self.settings.search_discovery_timeout_seconds,
                        self.settings.search_timeout_seconds / 2,
                    )
                    async with asyncio.timeout(discovery_timeout):
                        result = await adapter.search(request.model_copy(deep=True))
                result = DiscoveryResult.model_validate(result.model_dump())
                if result.source.store != store:
                    raise ValueError("Mismatched discovery source")
                outcomes[store] = result
            except AdapterError as exc:
                status = exc.source if exc.source.store == store else failure(store, "Adapter returned a mismatched failure.")
                outcomes[store] = DiscoveryResult(source=status)
            except TimeoutError:
                outcomes[store] = DiscoveryResult(source=failure(store, "Store discovery exceeded its time limit."))
            except Exception:
                # Do not expose raw upstream exceptions, URLs with tokens, or request data.
                outcomes[store] = DiscoveryResult(source=failure(store, "Store discovery failed."))

        try:
            with request_budget(self.settings.search_max_http_requests) as budget:
                async with asyncio.timeout(self.settings.search_timeout_seconds):
                    await asyncio.gather(*(discover(store) for store in Store))
                    for result in outcomes.values():
                        warnings.extend(result.warnings)
                    # Interleave stores, avoiding giving the first store every detail slot.
                    queues = {store: list(outcomes[store].candidates) for store in Store}
                    stopped = set()
                    lookups = 0
                    while any(queues.values()):
                        if lookups >= self.settings.search_max_detail_lookups or budget.remaining <= 0:
                            warnings.append("Search request limits reached; additional candidates were not checked.")
                            break
                        for store in Store:
                            if not queues[store] or store in stopped:
                                queues[store].clear()
                                continue
                            if lookups >= self.settings.search_max_detail_lookups or budget.remaining <= 0:
                                break
                            selected = queues[store].pop(0)
                            lookups += 1
                            active_store = store
                            try:
                                offer = await self.registry.get(store).get_product_details(selected)
                                offer = Offer.model_validate(offer.model_dump())
                                if offer.store != store:
                                    raise ValueError("Mismatched offer store")
                                rejection = self.matches(offer, request)
                                if rejection:
                                    warnings.append(rejection)
                                elif (offer.store, offer.id) not in {(o.store, o.id) for o in offers}:
                                    offers.append(offer)
                            except AdapterError as exc:
                                status = exc.source if exc.source.store == store else failure(store, "Adapter returned a mismatched failure.")
                                if status.state in (SourceState.ACCESS_BLOCKED, SourceState.NOT_CONFIGURED):
                                    stopped.add(store)
                                if any(o.store == store for o in offers) and status.state in (
                                    SourceState.ACCESS_BLOCKED, SourceState.NOT_CONFIGURED,
                                ):
                                    status = failure(store, "Partial results; later detail access failed.")
                                source_updates[store] = status
                                warnings.append("Some product details failed; coverage is incomplete.")
                            except Exception:
                                source_updates[store] = failure(store, "Some product details could not be verified.")
                                warnings.append("Some product details failed; coverage is incomplete.")
                            active_store = None
        except TimeoutError:
            warnings.append("Overall search deadline reached; results may be incomplete.")
            if active_store is not None:
                source_updates[active_store] = failure(active_store, "Product verification exceeded the search deadline.")

        statuses = []
        for store in Store:
            if store not in outcomes:
                statuses.append(failure(store, "Store search did not complete before the deadline."))
            else:
                statuses.append(source_updates.get(store, outcomes[store].source))
        if any(source.state != SourceState.AVAILABLE for source in statuses):
            warnings.append("Some stores are unavailable or not configured; results cover only completed sources.")
        if any(offer.destination_eligible is None for offer in offers):
            warnings.append("Delivery eligibility is unverified; destination availability is not guaranteed.")
        if request.budget_scope == "item" and request.max_price is not None:
            warnings.append("Budget applies to item prices only; additional shipping, taxes, and fees may apply.")
        # Price sorting is safe only when every remaining offer shares a currency.
        comparable = len({offer.price.currency for offer in offers}) <= 1
        if not comparable:
            warnings.append("Mixed-currency offers are not ordered by raw price; no conversion was performed.")
        def ranking(offer):
            preference_score = sum(feature_matches(offer, key, value) for key, value in request.preferences.items())
            return (-preference_score, offer.price.amount if comparable else 0)
        offers.sort(key=ranking)
        return SearchResponse(offers=offers[:request.limit], sources=statuses,
                              warnings=list(dict.fromkeys(warnings)))
