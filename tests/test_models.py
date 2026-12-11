from datetime import datetime, timezone
from decimal import Decimal
import json
import unittest

from pydantic import ValidationError

from app.models import (
    Evidence, Money, Offer, Product, SearchRequest, SearchResponse,
    SourceStatus, Store,
)


def sample_offer(**changes):
    fields = dict(
        id="cetrogar:fixture:offer", store="cetrogar",
        product=Product(id="cetrogar:fixture:256gb", title="Fixture laptop", variant={"storage": "256 GB"}),
        evidence=Evidence(source_url="https://www.cetrogar.com.ar/fixture/p",
                          retrieved_at=datetime(2026, 12, 11, tzinfo=timezone.utc),
                          method="fixture", from_cache=False),
        price=Money(amount="123.45", currency="ARS"),
    )
    return Offer(**(fields | changes))


def sources(state="available"):
    return [SourceStatus(store=store, state=state) for store in Store]


class ShoppingModelTests(unittest.TestCase):
    def test_money_preserves_decimal_precision_in_json_roundtrip(self):
        amount = "123456789012345.67"
        money = Money(amount=amount, currency="ARS")
        self.assertEqual(money.amount, Decimal(amount))
        self.assertEqual(json.loads(money.model_dump_json())["amount"], amount)
        self.assertEqual(Money.model_validate_json(money.model_dump_json()), money)

    def test_invalid_money_and_unsupported_currency_are_rejected(self):
        for value in (True, 123.45, "-1", "NaN", "Infinity", "bad"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                Money(amount=value, currency="ARS")
        with self.assertRaises(ValidationError):
            Money(amount="10", currency="EUR")
        self.assertEqual(Money(amount="0", currency="USD").amount, Decimal("0"))

    def test_optional_budget_and_explicit_currency(self):
        request = SearchRequest(query="  una mesa  ", country="ar")
        self.assertEqual(request.query, "una mesa")
        self.assertEqual(request.country, "AR")
        self.assertIsNone(request.max_price)
        self.assertIsNone(request.currency)
        with self.assertRaises(ValidationError):
            SearchRequest(query="mesa", country="AR", max_price="100")
        request = SearchRequest(query="mesa", country="AR", currency="USD", max_price="100.01")
        self.assertEqual(request.max_price, Decimal("100.01"))

    def test_request_rejects_empty_queries_invalid_countries_limits_and_typos(self):
        for changes in ({"query": "  "}, {"country": "ARG"}, {"country": "1A"},
                        {"limit": 0}, {"limit": 4}, {"limit": True}, {"max_prce": "100"}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                SearchRequest.model_validate({"query": "mesa", "country": "AR"} | changes)

    def test_product_attributes_support_unrelated_categories_and_variants(self):
        for attributes in ({"RAM": ["16 GB"]}, {"width": ["60 cm"]}, {"material": ["cotton"]}):
            product = Product(id="source:variant", title="Fixture", specifications=attributes)
            self.assertEqual(product.specifications, attributes)
        self.assertNotEqual(Product(id="a:128", title="Phone", variant={"storage": "128 GB"}),
                            Product(id="a:256", title="Phone", variant={"storage": "256 GB"}))

    def test_unknown_values_are_not_guessed(self):
        offer = sample_offer(price=None)
        payload = json.loads(offer.model_dump_json())
        for key in ("price", "shipping_cost", "availability", "condition", "destination_eligible", "seller"):
            self.assertIsNone(payload[key])
        self.assertEqual(payload["evidence"]["method"], "fixture")

    def test_evidence_requires_timezone_and_explicit_cache_provenance(self):
        base = dict(source_url="https://www.cetrogar.com.ar/fixture/p", method="product_html")
        with self.assertRaises(ValidationError):
            Evidence(**base, retrieved_at="2026-12-11T00:00:00", from_cache=False)
        with self.assertRaises(ValidationError):
            Evidence(**base, retrieved_at="2026-12-11T00:00:00Z")
        with self.assertRaises(ValidationError):
            Evidence(**base, retrieved_at="2026-12-11T00:00:00Z", from_cache="false")

    def test_shipping_cannot_mix_currencies(self):
        with self.assertRaises(ValidationError):
            sample_offer(shipping_cost=Money(amount="5", currency="USD"))
        offer = sample_offer(shipping_cost=Money(amount="0", currency="ARS"))
        self.assertEqual(offer.shipping_cost.amount, Decimal("0"))

    def test_response_reports_unavailable_sources_separately_from_no_matches(self):
        available = SearchResponse(sources=sources())
        blocked = SearchResponse(sources=sources("access_blocked"))
        self.assertEqual(available.offers, [])
        self.assertEqual(blocked.offers, [])
        self.assertNotEqual(available.sources, blocked.sources)
        with self.assertRaises(ValidationError):
            SearchResponse(sources=sources()[:2])
        with self.assertRaises(ValidationError):
            SearchResponse(sources=sources() + [sources()[0]])

    def test_response_rejects_duplicate_and_blocked_source_offers(self):
        offer = sample_offer()
        with self.assertRaises(ValidationError):
            SearchResponse(offers=[offer, offer], sources=sources())
        with self.assertRaises(ValidationError):
            SearchResponse(offers=[offer], sources=sources("not_configured"))
        response = SearchResponse(offers=[offer], sources=sources())
        self.assertEqual(SearchResponse.model_validate_json(response.model_dump_json()), response)
        self.assertIsNotNone(response.generated_at.tzinfo)


if __name__ == "__main__":
    unittest.main()
