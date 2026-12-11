import asyncio
from datetime import datetime, timezone
import json
import unittest

import httpx

from app.core.config import Settings
from app.models import SearchRequest
from app.stores import AdapterError, ProductCandidate
from app.stores.cetrogar import BASE, CetrogarAdapter, allowed_url
from app.stores.cetrogar_data import normalize_offer
from app.stores.request_budget import request_budget

PRODUCT_URL = BASE + "/auricular-jbl-fixture/p"
INDEX = '<sitemapindex><sitemap><loc>' + BASE + '/sitemap/product-0.xml</loc></sitemap></sitemapindex>'
SHARD = '<urlset><url><loc>' + PRODUCT_URL + '</loc></url></urlset>'
ROBOTS = 'User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /s?\n'


def html(*, price="123.45", currency="ARS", sku="123", page_sku="123", availability="InStock"):
    product = {"@type": "Product", "@id": PRODUCT_URL, "sku": sku, "name": "Fixture headphones",
               "brand": {"name": "JBL"}, "offers": {"@type": "Offer", "price": price,
               "priceCurrency": currency, "availability": "https://schema.org/" + availability,
               "itemCondition": "https://schema.org/NewCondition"}}
    page = {"props": {"pageProps": {"data": {"product": {
        "sku": page_sku, "name": "Fixture exact variant", "sellerInfo": {"id": "1", "name": "Fixture seller"},
        "offers": {"priceToken": "NEVER_PERSIST"},
        "specificationGroups": [{"name": "Características generales", "specifications": [
            {"name": "Color", "values": ["Negro"]}, {"name": "Modelo", "values": ["Fixture 1"]}]}],
    }}}}}
    return '<script type="application/ld+json">' + json.dumps(product) + '</script><script id="__NEXT_DATA__">' + json.dumps(page) + '</script>'


def selected(url=PRODUCT_URL, store="cetrogar"):
    return ProductCandidate(id="fixture:link", store=store, url=url)


class CetrogarTests(unittest.IsolatedAsyncioTestCase):
    def adapter(self, routes=None, *, clock=None, **settings):
        calls = []
        responses = {"/robots.txt": ROBOTS, "/sitemap.xml": INDEX,
                     "/sitemap/product-0.xml": SHARD, "/auricular-jbl-fixture/p": html()}
        responses.update(routes or {})
        async def handler(req):
            calls.append(str(req.url))
            value = responses.get(req.url.path, 404)
            if isinstance(value, Exception):
                raise value
            if callable(value):
                value = await value(req)
            if isinstance(value, httpx.Response):
                return value
            return httpx.Response(value) if isinstance(value, int) else httpx.Response(200, text=value)
        kwargs = {"clock": clock} if clock is not None else {}
        return CetrogarAdapter(Settings(_env_file=None, **settings),
                              transport=httpx.MockTransport(handler), **kwargs), calls, responses

    async def test_search_cache_and_expiry_revalidate_robots_and_catalog(self):
        tick = [0]
        adapter, calls, _ = self.adapter(clock=lambda: tick[0], cetrogar_cache_ttl_seconds=10)
        query = SearchRequest(query="auricular jbl", country="AR")
        first = await adapter.search(query)
        self.assertEqual(first.source.state, "available")
        self.assertEqual(len(first.candidates), 1)
        self.assertEqual(len(calls), 3)
        tick[0] = 9
        second = await adapter.search(query)
        self.assertIn("Cached", second.source.message)
        self.assertEqual(len(calls), 3)
        tick[0] = 10
        await adapter.search(query)
        self.assertEqual(len(calls), 6)

    async def test_details_refresh_prices_and_keep_unknowns_and_provenance(self):
        adapter, calls, routes = self.adapter()
        first = await adapter.get_product_details(selected())
        routes["/auricular-jbl-fixture/p"] = html(price="150.01", availability="OutOfStock")
        second = await adapter.get_product_details(selected())
        self.assertEqual(str(first.price.amount), "123.45")
        self.assertEqual(str(second.price.amount), "150.01")
        self.assertEqual(second.availability, "out_of_stock")
        self.assertEqual(second.condition, "new")
        self.assertEqual(second.product.variant, {"Color": "Negro"})
        self.assertFalse(second.evidence.from_cache)
        self.assertIsNone(second.shipping_cost)
        self.assertIsNone(second.destination_eligible)
        self.assertNotIn("NEVER_PERSIST", second.model_dump_json())
        self.assertEqual(len(calls), 3)

    async def test_robots_denial_prevents_product_fetch(self):
        adapter, calls, _ = self.adapter({"/robots.txt": "User-agent: *\nDisallow: /\n"})
        result = await adapter.search(SearchRequest(query="jbl", country="AR"))
        self.assertEqual(result.source.state, "access_blocked")
        self.assertEqual(calls, [BASE + "/robots.txt"])

    async def test_denied_robots_refresh_does_not_use_expired_policy_or_catalog(self):
        tick = [0]
        adapter, calls, routes = self.adapter(clock=lambda: tick[0], cetrogar_cache_ttl_seconds=10)
        await adapter.search(SearchRequest(query="jbl", country="AR"))
        tick[0] = 11
        routes["/robots.txt"] = 403
        result = await adapter.search(SearchRequest(query="jbl", country="AR"))
        self.assertEqual(result.source.state, "access_blocked")
        self.assertEqual(result.candidates, [])
        self.assertEqual(len(calls), 4)

    async def test_country_and_disabled_adapter_make_no_requests(self):
        adapter, calls, _ = self.adapter()
        result = await adapter.search(SearchRequest(query="jbl", country="UY"))
        self.assertEqual(result.source.state, "not_configured")
        self.assertEqual(calls, [])
        adapter, calls, _ = self.adapter(cetrogar_enabled=False)
        result = await adapter.search(SearchRequest(query="jbl", country="AR"))
        self.assertEqual(result.source.state, "not_configured")
        with self.assertRaises(AdapterError):
            await adapter.get_product_details(selected())
        self.assertEqual(calls, [])

    async def test_wrong_store_and_unsafe_urls_rejected_before_io(self):
        adapter, calls, _ = self.adapter()
        for value in (selected(store="fravega"), selected(url="https://evil.example/fixture/p"),
                      selected(url=BASE + "/account/"), selected(url=BASE + "/fixture/p?sc=1")):
            with self.subTest(value=value), self.assertRaises(AdapterError):
                await adapter.get_product_details(value)
        self.assertEqual(calls, [])
        self.assertFalse(allowed_url(BASE + "/%2e%2e/p"))
        self.assertFalse(allowed_url("http://www.cetrogar.com.ar/fixture/p"))

    async def test_redirect_is_checked_before_next_request(self):
        adapter, calls, _ = self.adapter({"/auricular-jbl-fixture/p": httpx.Response(
            302, headers={"Location": "https://evil.example/steal"})})
        with self.assertRaises(AdapterError) as failure:
            await adapter.get_product_details(selected())
        self.assertEqual(failure.exception.source.state, "access_blocked")
        self.assertEqual(len(calls), 2)

    async def test_safe_product_redirect_uses_final_source_url(self):
        adapter, calls, _ = self.adapter({
            "/old/p": httpx.Response(302, headers={"Location": "/auricular-jbl-fixture/p"}),
        })
        offer = await adapter.get_product_details(selected(url=BASE + "/old/p"))
        self.assertEqual(str(offer.evidence.source_url), PRODUCT_URL)
        self.assertEqual(len(calls), 3)

    async def test_access_denial_rate_limits_and_stale_links_are_not_empty_successes(self):
        for code, state in ((403, "access_blocked"), (429, "temporarily_unavailable"), (404, "temporarily_unavailable")):
            adapter, calls, _ = self.adapter({"/auricular-jbl-fixture/p": code})
            with self.subTest(code=code), self.assertRaises(AdapterError) as failure:
                await adapter.get_product_details(selected())
            self.assertEqual(failure.exception.source.state, state)
            self.assertEqual(len(calls), 2)

    async def test_request_count_size_and_overall_deadline_are_bounded(self):
        adapter, calls, _ = self.adapter(cetrogar_max_requests=1)
        result = await adapter.search(SearchRequest(query="jbl", country="AR"))
        self.assertEqual(result.source.state, "temporarily_unavailable")
        self.assertEqual(len(calls), 1)
        adapter, _, _ = self.adapter({"/sitemap.xml": "x" * 1025}, cetrogar_max_response_bytes=1024)
        result = await adapter.search(SearchRequest(query="jbl", country="AR"))
        self.assertEqual(result.source.state, "temporarily_unavailable")
        async def slow(req):
            await asyncio.sleep(0.1)
            return "unused"
        adapter, calls, _ = self.adapter({"/robots.txt": slow}, cetrogar_operation_timeout_seconds=0.01)
        result = await adapter.search(SearchRequest(query="jbl", country="AR"))
        self.assertEqual(result.source.state, "temporarily_unavailable")
        self.assertEqual(len(calls), 1)

    async def test_malformed_xml_missing_products_and_timeouts_are_reported(self):
        for bad in ("<broken", '<!DOCTYPE x><urlset/>', '<html>challenge</html>'):
            adapter, _, _ = self.adapter({"/sitemap.xml": bad})
            result = await adapter.search(SearchRequest(query="jbl", country="AR"))
            self.assertEqual(result.source.state, "temporarily_unavailable")
        for bad in ("<html>No product</html>", httpx.ReadTimeout("sensitive upstream message")):
            adapter, _, _ = self.adapter({"/auricular-jbl-fixture/p": bad})
            with self.assertRaises(AdapterError) as failure:
                await adapter.get_product_details(selected())
            self.assertNotIn("sensitive", str(failure.exception))

    async def test_no_matches_are_available_and_concurrent_searches_share_refresh(self):
        adapter, calls, _ = self.adapter()
        query = SearchRequest(query="not-a-matching-product", country="AR")
        results = await asyncio.gather(adapter.search(query), adapter.search(query))
        self.assertTrue(all(result.source.state == "available" for result in results))
        self.assertTrue(all(not result.candidates for result in results))
        self.assertEqual(len(calls), 3)

    async def test_candidates_and_sitemap_count_are_capped(self):
        shard = '<urlset>' + ''.join('<url><loc>' + BASE + f'/jbl-{n}/p</loc></url>' for n in range(20)) + '</urlset>'
        adapter, calls, _ = self.adapter({"/sitemap/product-0.xml": shard}, cetrogar_max_candidates=2)
        result = await adapter.search(SearchRequest(query="jbl", country="AR"))
        self.assertEqual(len(result.candidates), 2)
        self.assertEqual(len(calls), 3)

    async def test_actual_http_requests_consume_the_outer_search_budget(self):
        adapter, calls, _ = self.adapter()
        with request_budget(1):
            result = await adapter.search(SearchRequest(query="jbl", country="AR"))
        self.assertEqual(len(calls), 1)
        self.assertEqual(result.source.state, "temporarily_unavailable")
        self.assertIn("Overall search HTTP", result.source.message)
        # A later standalone operation is not affected by the previous context.
        result = await adapter.search(SearchRequest(query="jbl", country="AR"))
        self.assertEqual(result.source.state, "available")

    async def test_sitemap_shard_limit_and_untrusted_locations(self):
        index = '<sitemapindex>' + ''.join('<sitemap><loc>' + url + '</loc></sitemap>' for url in (
            BASE + '/sitemap/product-0.xml', BASE + '/sitemap/product-1.xml',
            'https://evil.example/sitemap/product-2.xml')) + '</sitemapindex>'
        shard = '<urlset>' + ''.join('<url><loc>' + url + '</loc></url>' for url in (
            PRODUCT_URL, BASE + '/account/', 'https://evil.example/item/p')) + '</urlset>'
        adapter, calls, _ = self.adapter({"/sitemap.xml": index, "/sitemap/product-1.xml": shard},
                                         cetrogar_max_sitemaps=1)
        result = await adapter.search(SearchRequest(query="jbl", country="AR"))
        self.assertEqual(len(result.candidates), 1)
        self.assertEqual(len(calls), 3)
        self.assertTrue(calls[-1].endswith('/sitemap/product-1.xml'))
        self.assertTrue(all(url.startswith(BASE + '/') for url in calls))

    async def test_redirect_loop_stops_at_cap_and_expired_catalog_is_not_reused(self):
        adapter, calls, _ = self.adapter({"/auricular-jbl-fixture/p": httpx.Response(
            302, headers={"Location": "/auricular-jbl-fixture/p"})})
        with self.assertRaises(AdapterError):
            await adapter.get_product_details(selected())
        self.assertEqual(len(calls), 4)  # robots plus three requests, no retry
        tick = [0]
        adapter, calls, routes = self.adapter(clock=lambda: tick[0], cetrogar_cache_ttl_seconds=10)
        await adapter.search(SearchRequest(query="jbl", country="AR"))
        tick[0] = 11
        routes["/sitemap.xml"] = "<broken"
        result = await adapter.search(SearchRequest(query="jbl", country="AR"))
        self.assertEqual(result.source.state, "temporarily_unavailable")
        self.assertEqual(result.candidates, [])

    def test_mismatched_page_state_and_unknown_price_are_not_invented(self):
        offer = normalize_offer(html(page_sku="other", price=None), PRODUCT_URL, datetime.now(timezone.utc))
        self.assertEqual(offer.product.title, "Fixture headphones")
        self.assertEqual(offer.product.specifications, {})
        self.assertIsNone(offer.seller)
        self.assertIsNone(offer.price)

    def test_unrelated_or_conflicting_structured_product_evidence_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize_offer(html().replace(PRODUCT_URL, BASE + "/unrelated/p"), PRODUCT_URL,
                            datetime.now(timezone.utc))
        second = '<script type="application/ld+json">' + json.dumps({
            "@type": "Product", "@id": PRODUCT_URL, "sku": "123", "offers": {
                "@type": "Offer", "price": "999", "priceCurrency": "ARS"},
        }) + '</script>'
        with self.assertRaises(ValueError):
            normalize_offer(html() + second, PRODUCT_URL, datetime.now(timezone.utc))

    def test_unknown_availability_and_condition_identifiers_remain_unknown(self):
        data = html().replace("https://schema.org/InStock", "https://unrelated.example/InStock")
        data = data.replace("https://schema.org/NewCondition", "https://unrelated.example/NewCondition")
        result = normalize_offer(data, PRODUCT_URL, datetime.now(timezone.utc))
        self.assertIsNone(result.availability)
        self.assertIsNone(result.condition)


if __name__ == "__main__":
    unittest.main()
