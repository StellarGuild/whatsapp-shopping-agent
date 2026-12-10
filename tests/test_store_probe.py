import unittest

from scripts.validate_cetrogar import allowed_url, details, matches, money


class ProbeTests(unittest.TestCase):
    def test_blocks_private_paths_query_routes_and_foreign_hosts(self):
        for url in ("https://www.cetrogar.com.ar/account/", "https://www.cetrogar.com.ar/s?q=tv",
                    "https://evil.example/item/p", "https://www.cetrogar.com.ar:443/item/p"):
            self.assertFalse(allowed_url(url))
        self.assertTrue(allowed_url("https://www.cetrogar.com.ar/item-au3249/p"))

    def test_decimal_prices_preserve_precision_and_reject_invalid_values(self):
        self.assertEqual(money("123.45"), "123.45")
        for value in (None, True, "NaN", "Infinity", "-1", "bad"):
            self.assertIsNone(money(value))

    def test_query_requires_all_normalized_keywords(self):
        self.assertTrue(matches("Aurículares JBL", "https://www.cetrogar.com.ar/auriculares-jbl-negro/p"))
        self.assertFalse(matches("auricular sony", "https://www.cetrogar.com.ar/auricular-jbl/p"))
        self.assertFalse(matches("", "https://www.cetrogar.com.ar/item/p"))

    def test_details_keep_unknowns_and_do_not_collect_page_tokens(self):
        html = '''<script type="application/ld+json">{"@type":"Product","name":"Fixture",
        "sku":"1","offers":{"@type":"Offer","price":123.45,"priceCurrency":"ARS"}}</script>
        <script id="__NEXT_DATA__">{"props":{"pageProps":{"data":{"product":{
        "sku":"1","name":"Fixture exact variant","offers":{"priceToken":"DO_NOT_SAVE"}}}}}}</script>'''
        result = details(html, "https://www.cetrogar.com.ar/item/p", "2026-12-10T00:00:00Z")
        self.assertEqual(result["price"], "123.45")
        self.assertEqual(result["title"], "Fixture exact variant")
        self.assertIsNone(result["availability"])
        self.assertIsNone(result["shipping_cost"])
        self.assertNotIn("DO_NOT_SAVE", str(result))

    def test_missing_currency_and_aggregate_prices_are_not_exact_offers(self):
        for offer in ('{"price":100}',
                      '{"@type":"AggregateOffer","price":100,"priceCurrency":"ARS"}'):
            with self.assertRaises(ValueError):
                details('<script type="application/ld+json">{"@type":"Product","offers":'
                        + offer + '}</script>', "https://www.cetrogar.com.ar/item/p", "now")


if __name__ == "__main__":
    unittest.main()
