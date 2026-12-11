import asyncio
from datetime import datetime, timedelta, timezone
import unittest

from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app
from app.models import Evidence, Money, Offer, Product, SearchRequest, SourceStatus, Store
from app.services.search import SearchService
from app.stores import AdapterError, DiscoveryResult, ProductCandidate, StoreAdapter, StoreRegistry
from app.stores.request_budget import consume_request


def offer(id="one", *, store=Store.CETROGAR, amount="100", currency="ARS", **changes):
    values = dict(
        id=id, store=store, product=Product(id=id, title="Auricular JBL " + id, brand="JBL",
                                          specifications={"Bluetooth": ["Sí"], "Color": ["Negro"]}),
        evidence=Evidence(source_url="https://www.cetrogar.com.ar/fixture-" + id + "/p",
                          retrieved_at=datetime.now(timezone.utc), method="official_api", from_cache=False),
        price=Money(amount=amount, currency=currency), availability="in_stock", condition="new",
    )
    return Offer(**(values | changes))


class TestAdapter(StoreAdapter):
    supported_countries = frozenset({"AR"})

    def __init__(self, offers=(), store=Store.CETROGAR, *, search_error=None, delay=0, detail_delay=0):
        self.store = store
        self.items = list(offers)
        self.search_error = search_error
        self.delay = delay
        self.detail_delay = detail_delay
        self.detail_calls = 0
        self.discovery_calls = 0

    def status(self):
        return SourceStatus(store=self.store, state="available")

    async def search(self, request):
        self.discovery_calls += 1
        await asyncio.sleep(self.delay)
        if self.search_error:
            raise self.search_error
        return DiscoveryResult(source=self.status(), candidates=[ProductCandidate(
            id=str(index), store=self.store, url=f"https://www.cetrogar.com.ar/fixture-{index}/p",
        ) for index in range(len(self.items))])

    async def get_product_details(self, candidate):
        self.detail_calls += 1
        await asyncio.sleep(self.detail_delay)
        value = self.items[int(candidate.id)]
        if isinstance(value, Exception):
            raise value
        return value


def settings(**overrides):
    return Settings(_env_file=None, environment="test", **overrides)


class SearchTests(unittest.IsolatedAsyncioTestCase):
    async def run_search(self, adapter, payload=None, **options):
        request = SearchRequest.model_validate({"query": "auricular jbl", "country": "AR"} | (payload or {}))
        return await SearchService(StoreRegistry([adapter]), settings(**options)).search(request)

    async def test_currency_budget_and_price_ordering(self):
        adapter = TestAdapter([offer("over", amount="201"), offer("usd", currency="USD", amount="1"),
                               offer("higher", amount="200"), offer("lower", amount="100.01")])
        response = await self.run_search(adapter, {"currency": "ARS", "max_price": "200"})
        self.assertEqual([o.id for o in response.offers], ["lower", "higher"])
        self.assertTrue(any("no USD/ARS conversion" in warning for warning in response.warnings))
        self.assertEqual(len(response.sources), 3)

    async def test_zero_budget_and_unknown_prices_do_not_slip_through(self):
        result = await self.run_search(TestAdapter([offer(price=None), offer("paid", amount="1"),
                                                   offer("free", amount="0")]),
                                       {"currency": "ARS", "max_price": "0"})
        self.assertEqual([o.id for o in result.offers], ["free"])

    async def test_stock_condition_destination_and_exact_must_haves(self):
        adapter = TestAdapter([offer("out", availability="out_of_stock"), offer("unknown", availability=None),
                               offer("used", condition="used"), offer("away", destination_eligible=False),
                               offer("good")])
        result = await self.run_search(adapter, {"condition": "new", "must_haves": {"Bluetooth": "si", "marca": "jbl"}})
        self.assertEqual([o.id for o in result.offers], ["good"])
        missing = await self.run_search(TestAdapter([offer()]), {"must_haves": {"RAM": "16 GB"}})
        self.assertEqual(missing.offers, [])

    async def test_total_budget_is_not_claimed_from_unknown_checkout_totals(self):
        result = await self.run_search(TestAdapter([offer(shipping_cost=Money(amount="0", currency="ARS"))]),
                                       {"currency": "ARS", "max_price": "200", "budget_scope": "total"})
        self.assertEqual(result.offers, [])
        self.assertTrue(any("Total-budget" in warning for warning in result.warnings))

    async def test_stale_expired_cached_fixture_and_snippet_evidence_are_excluded(self):
        items = []
        for id, changes in (
            ("old", {"retrieved_at": datetime.now(timezone.utc) - timedelta(hours=1)}),
            ("cached", {"from_cache": True}), ("fixture", {"method": "fixture"}),
            ("snippet", {"method": "search_snippet"}),
        ):
            base = offer(id)
            items.append(base.model_copy(update={"evidence": base.evidence.model_copy(update=changes)}))
        items.append(offer("expired", price_valid_until=datetime.now(timezone.utc) - timedelta(seconds=1)))
        items.append(offer("fresh"))
        result = await self.run_search(TestAdapter(items))
        self.assertEqual([o.id for o in result.offers], ["fresh"])

    async def test_mixed_currency_results_do_not_sort_by_raw_price(self):
        result = await self.run_search(TestAdapter([offer("ars", amount="100000"),
                                                   offer("usd", amount="1", currency="USD")]))
        self.assertEqual([o.id for o in result.offers], ["ars", "usd"])

    async def test_preferences_rank_without_relaxing_required_features(self):
        black = offer("black", amount="200")
        white = offer("white", amount="100", product=Product(id="white", title="Auricular JBL white",
                                                               specifications={"Color": ["Blanco"]}))
        result = await self.run_search(TestAdapter([white, black]), {"preferences": {"color": "negro"}})
        self.assertEqual([o.id for o in result.offers], ["black", "white"])

    async def test_title_relevance_duplicates_and_result_limit(self):
        unrelated = offer("desk", product=Product(id="desk", title="Mesa para auriculares"))
        result = await self.run_search(TestAdapter([unrelated, offer("same"), offer("same"), offer("other")]), {"limit": 1})
        self.assertEqual([o.id for o in result.offers], ["same"])

    async def test_discovery_errors_are_safe_and_preserve_other_sources(self):
        bad = TestAdapter(store=Store.FRAVEGA, search_error=RuntimeError("SECRET upstream text"))
        good = TestAdapter([offer()])
        service = SearchService(StoreRegistry([bad, good]), settings())
        result = await service.search(SearchRequest(query="auricular jbl", country="AR"))
        self.assertEqual(len(result.offers), 1)
        states = {s.store: s.state for s in result.sources}
        self.assertEqual(states[Store.FRAVEGA], "temporarily_unavailable")
        self.assertNotIn("SECRET", result.model_dump_json())

    async def test_detail_errors_and_later_denial_preserve_partial_results(self):
        blocked = AdapterError(SourceStatus(store="cetrogar", state="access_blocked", message="Denied"))
        adapter = TestAdapter([offer(), blocked, offer("not-fetched")])
        result = await self.run_search(adapter)
        self.assertEqual(len(result.offers), 1)
        self.assertEqual(adapter.detail_calls, 2)
        self.assertEqual(next(s for s in result.sources if s.store == Store.CETROGAR).state, "temporarily_unavailable")
        result = await self.run_search(TestAdapter([blocked]))
        self.assertEqual(result.offers, [])
        self.assertEqual(next(s for s in result.sources if s.store == Store.CETROGAR).state, "access_blocked")

    async def test_unavailable_stores_and_no_matches_have_distinct_statuses(self):
        result = await self.run_search(TestAdapter())
        states = {s.store: s.state for s in result.sources}
        self.assertEqual(states[Store.CETROGAR], "available")
        self.assertEqual(states[Store.FRAVEGA], "not_configured")
        self.assertEqual(result.offers, [])

    async def test_detail_lookup_limit_is_shared_across_stores_and_interleaved(self):
        a = TestAdapter([offer("a"), offer("b")])
        b = TestAdapter([offer("f", store=Store.FRAVEGA)], store=Store.FRAVEGA)
        result = await SearchService(StoreRegistry([a, b]), settings(search_max_detail_lookups=2)).search(
            SearchRequest(query="auricular jbl", country="AR"))
        self.assertEqual((a.detail_calls, b.detail_calls), (1, 1))
        self.assertEqual(len(result.offers), 2)

    async def test_discovery_timeout_preserves_completed_statuses(self):
        result = await self.run_search(TestAdapter(delay=1), search_timeout_seconds=0.2)
        self.assertEqual(result.offers, [])
        self.assertIn("time limit", next(s for s in result.sources if s.store == Store.CETROGAR).message)
        self.assertEqual(next(s for s in result.sources if s.store == Store.FRAVEGA).state, "not_configured")

    async def test_slow_discovery_does_not_prevent_healthy_source_offers(self):
        slow = TestAdapter(store=Store.FRAVEGA, delay=1)
        healthy = TestAdapter([offer()])
        result = await SearchService(StoreRegistry([slow, healthy]), settings(search_timeout_seconds=0.2)).search(
            SearchRequest(query="auricular jbl", country="AR"))
        self.assertEqual(len(result.offers), 1)
        self.assertEqual(next(s for s in result.sources if s.store == Store.FRAVEGA).state, "temporarily_unavailable")
        self.assertEqual(healthy.detail_calls, 1)

    async def test_conflicting_specs_do_not_override_brand_or_exact_variant(self):
        product = Product(id="conflict", title="Auricular JBL", brand="JBL",
                          variant={"Color": "Negro"},
                          specifications={"brand": ["Sony"], "Color": ["Blanco"]})
        selected = offer(product=product)
        result = await self.run_search(TestAdapter([selected]), {"must_haves": {"brand": "Sony"}})
        self.assertEqual(result.offers, [])
        result = await self.run_search(TestAdapter([selected]), {"must_haves": {"Color": "Blanco"}})
        self.assertEqual(result.offers, [])
        result = await self.run_search(TestAdapter([selected]), {"must_haves": {"brand": "JBL", "Color": "Negro"}})
        self.assertEqual(len(result.offers), 1)

    async def test_overall_deadline_covers_detail_fetching(self):
        result = await self.run_search(TestAdapter([offer()], detail_delay=0.1), search_timeout_seconds=0.01)
        self.assertEqual(result.offers, [])
        self.assertEqual(next(s for s in result.sources if s.store == Store.CETROGAR).state, "temporarily_unavailable")

    async def test_unsupported_country_skips_discovery(self):
        adapter = TestAdapter([offer()])
        result = await self.run_search(adapter, {"country": "UY"})
        self.assertEqual(adapter.discovery_calls, 0)
        self.assertTrue(all(source.state == "not_configured" for source in result.sources))

    async def test_concurrent_requests_have_independent_http_budgets(self):
        class CountingAdapter(TestAdapter):
            async def search(self, request):
                first = consume_request()
                await asyncio.sleep(0)
                second = consume_request()
                if not (first and second):
                    raise RuntimeError("Budget unexpectedly shared across requests")
                return await super().search(request)
        adapter = CountingAdapter([offer()])
        service = SearchService(StoreRegistry([adapter]), settings(search_max_http_requests=3))
        results = await asyncio.gather(*(service.search(SearchRequest(query="jbl", country="AR")) for _ in range(2)))
        self.assertTrue(all(len(result.offers) == 1 for result in results))
        self.assertTrue(consume_request())  # Context is reset outside a search.


class SearchEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_disabled_stores_unsupported_country_and_invalid_http_are_explicit(self):
        application = create_app(settings(cetrogar_enabled=False))
        async with AsyncClient(transport=ASGITransport(app=application), base_url="http://testserver") as client:
            for country in ("AR", "UY"):
                response = await client.post("/search", json={"query": "mesa", "country": country})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["offers"], [])
                self.assertTrue(all(source["state"] == "not_configured" for source in response.json()["sources"]))
            self.assertEqual((await client.get("/search")).status_code, 405)
            malformed = await client.post("/search", content="{broken", headers={"Content-Type": "application/json"})
            self.assertEqual(malformed.status_code, 422)

    async def test_post_search_and_openapi_response_contract(self):
        application = create_app(settings(), StoreRegistry([TestAdapter([offer()])]))
        async with AsyncClient(transport=ASGITransport(app=application), base_url="http://testserver") as client:
            response = await client.post("/search", json={"query": "auricular jbl", "country": "AR", "currency": "ARS"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["offers"][0]["price"]["amount"], "100")
            self.assertEqual(len(response.json()["sources"]), 3)
            schema = (await client.get("/openapi.json")).json()
            self.assertIn("/search", schema["paths"])
            self.assertEqual((await client.get("/health")).json(), {"status": "ok"})

    async def test_invalid_requests_return_422_without_store_io(self):
        adapter = TestAdapter([offer()])
        application = create_app(settings(), StoreRegistry([adapter]))
        async with AsyncClient(transport=ASGITransport(app=application), base_url="http://testserver") as client:
            for changes in ({"query": " "}, {"max_price": "100"}, {"limit": 4}, {"currency": "EUR"}, {"max_price": 1.1, "currency": "ARS"}):
                response = await client.post("/search", json={"query": "jbl", "country": "AR"} | changes)
                self.assertEqual(response.status_code, 422)
            self.assertEqual(adapter.discovery_calls, 0)


if __name__ == "__main__":
    unittest.main()
