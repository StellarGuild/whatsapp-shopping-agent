from datetime import datetime, timezone
import unittest

from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app
from app.models import Evidence, Offer, Product, SearchRequest, SourceStatus, Store
from app.stores import (
    AdapterError, DiscoveryResult, ProductCandidate, StoreAdapter,
    StoreRegistry, build_store_registry,
)


def candidate(store=Store.CETROGAR, **changes):
    return ProductCandidate.model_validate({
        "id": "fixture:1", "store": store,
        "url": "https://www.cetrogar.com.ar/fixture/p",
    } | changes)


class FakeAdapter(StoreAdapter):
    store = Store.CETROGAR
    supported_countries = frozenset({"AR"})

    def status(self):
        return SourceStatus(store=self.store, state="available", message="Offline test adapter")

    async def search(self, request):
        if not self.supports_country(request.country):
            return DiscoveryResult(source=SourceStatus(
                store=self.store, state="not_configured", message="Country not supported by this fixture",
            ))
        return DiscoveryResult(source=self.status(), candidates=[candidate()])

    async def get_product_details(self, selected):
        return Offer(
            id=selected.id, store=self.store,
            product=Product(id="fixture:product:1", title="Offline fixture"),
            evidence=Evidence(
                source_url=selected.url, retrieved_at=datetime.now(timezone.utc),
                method="fixture", from_cache=False,
            ),
        )


class StoreContractTests(unittest.IsolatedAsyncioTestCase):
    async def test_defaults_report_all_stores_unconfigured_not_zero_matches(self):
        registry = StoreRegistry()
        self.assertEqual({source.store for source in registry.statuses()}, set(Store))
        request = SearchRequest(query="mesa", country="AR")
        for store in Store:
            adapter = registry.get(store)
            result = await adapter.search(request)
            self.assertEqual(result.source.state, "not_configured")
            self.assertIsNone(result.source.checked_at)
            self.assertEqual(result.candidates, [])
            with self.assertRaises(AdapterError) as failure:
                await adapter.get_product_details(candidate(store))
            self.assertEqual(failure.exception.source.store, store)
            self.assertEqual(failure.exception.source.state, "not_configured")

    async def test_fake_adapter_supplies_candidates_and_explicit_fixture_details(self):
        registry = StoreRegistry([FakeAdapter()])
        adapter = registry.get("cetrogar")
        result = await adapter.search(SearchRequest(query="mesa", country="AR"))
        self.assertEqual(result.source.state, "available")
        offer = await adapter.get_product_details(result.candidates[0])
        self.assertEqual(offer.evidence.method, "fixture")
        self.assertIsNone(offer.price)
        self.assertEqual(registry.get("fravega").status().state, "not_configured")

    async def test_country_support_is_explicit_and_not_assumed_for_latin_america(self):
        adapter = FakeAdapter()
        self.assertTrue(adapter.supports_country("ar"))
        self.assertFalse(adapter.supports_country("UY"))
        result = await adapter.search(SearchRequest(query="mesa", country="UY"))
        self.assertEqual(result.source.state, "not_configured")
        self.assertEqual(result.candidates, [])

    def test_incomplete_adapter_cannot_be_instantiated(self):
        class IncompleteAdapter(StoreAdapter):
            store = Store.CETROGAR
        with self.assertRaises(TypeError):
            IncompleteAdapter()

    def test_registry_rejects_duplicate_wrong_store_and_unknown_adapters(self):
        with self.assertRaises(ValueError):
            StoreRegistry([FakeAdapter(), FakeAdapter()])
        class WrongStoreAdapter(FakeAdapter):
            def status(self):
                return SourceStatus(store="fravega", state="available")
        with self.assertRaises(ValueError):
            StoreRegistry([WrongStoreAdapter()])
        with self.assertRaises(TypeError):
            StoreRegistry([object()])
        with self.assertRaises(ValueError):
            build_store_registry().get("unknown")

    def test_discovery_rejects_mixed_stores_duplicates_and_blocked_candidates(self):
        source = SourceStatus(store="cetrogar", state="available")
        for candidates in ([candidate("fravega")], [candidate(), candidate()],
                           [candidate(), candidate(id="different-id")]):
            with self.subTest(candidates=candidates), self.assertRaises(ValidationError):
                DiscoveryResult(source=source, candidates=candidates)
        with self.assertRaises(ValidationError):
            DiscoveryResult(source=SourceStatus(store="cetrogar", state="access_blocked"),
                            candidates=[candidate()])
        empty_success = DiscoveryResult(source=source)
        self.assertEqual(empty_success.source.state, "available")
        self.assertEqual(empty_success.candidates, [])

    def test_failure_retains_safe_status_without_claiming_availability(self):
        for state in ("temporarily_unavailable", "access_blocked", "not_configured"):
            source = SourceStatus(store="cetrogar", state=state, message="Safe failure description")
            failure = AdapterError(source)
            source.message = "Changed later"
            self.assertEqual(str(failure), "Safe failure description")
            self.assertEqual(failure.source.message, "Safe failure description")
        with self.assertRaises(ValueError):
            AdapterError(SourceStatus(store="cetrogar", state="available"))

    def test_application_accepts_injected_registry_without_network_access(self):
        registry = StoreRegistry([FakeAdapter()])
        application = create_app(Settings(_env_file=None, environment="test"), registry)
        self.assertIs(application.state.store_registry, registry)
        first = registry.statuses()
        first[0].message = "External mutation"
        self.assertNotEqual(registry.statuses()[0].message, "External mutation")

    def test_default_registry_configures_cetrogar_without_claiming_live_check(self):
        registry = build_store_registry(Settings(_env_file=None))
        self.assertEqual(registry.get("cetrogar").status().state, "available")
        self.assertIsNone(registry.get("cetrogar").status().checked_at)
        self.assertEqual(registry.get("fravega").status().state, "not_configured")
        disabled = build_store_registry(Settings(_env_file=None, cetrogar_enabled=False))
        self.assertEqual(disabled.get("cetrogar").status().state, "not_configured")


if __name__ == "__main__":
    unittest.main()
