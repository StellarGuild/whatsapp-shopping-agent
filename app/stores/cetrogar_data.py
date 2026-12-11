"""Pure parsing/normalization of public Cetrogar product HTML."""

from decimal import Decimal
from html.parser import HTMLParser
import json
import re
import unicodedata
from urllib.parse import unquote, urlsplit

from app.models import Availability, Currency, Evidence, Money, Offer, Product, ProductCondition, Store


def fold(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                   if not unicodedata.combining(c))


def matches(query, url):
    tokens = re.findall(r"[a-z0-9]+", fold(query))
    slug = fold(unquote(urlsplit(url).path))
    return bool(tokens) and all(token in slug for token in tokens)


class ProductHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = None
        self.parts = []
        self.products = []
        self.page_product = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and (attrs.get("type") == "application/ld+json"
                                 or attrs.get("id") == "__NEXT_DATA__"):
            self.active = attrs.get("id") == "__NEXT_DATA__"
            self.parts = []

    def handle_data(self, value):
        if self.active is not None:
            self.parts.append(value)

    def handle_endtag(self, tag):
        if tag != "script" or self.active is None:
            return
        try:
            data = json.loads("".join(self.parts), parse_float=Decimal)
            if self.active:
                page = data.get("props", {}).get("pageProps", {}).get("data", {}).get("product")
                self.page_product = page if isinstance(page, dict) else {}
            else:
                self.collect(data)
        except (ValueError, AttributeError, TypeError):
            pass
        self.active = None

    def collect(self, data, depth=0):
        if depth > 10:
            return
        if isinstance(data, list):
            for value in data:
                self.collect(value, depth + 1)
        elif isinstance(data, dict):
            types = data.get("@type")
            if types == "Product" or isinstance(types, list) and "Product" in types:
                self.products.append(data)
            self.collect(data.get("@graph", []), depth + 1)


def text(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def normalize_offer(html, url, observed_at):
    parser = ProductHTML()
    parser.feed(html)
    products = parser.products
    if not products:
        raise ValueError("No Product structured data")
    # Prefer the Product explicitly identifying this page; never silently select
    # one unrelated item from a multi-product response.
    matching = [p for p in products if url in (p.get("@id"), p.get("url"), p.get("mainEntityOfPage"))]
    if matching:
        products = matching
    elif any(p.get("@id") or p.get("url") or p.get("mainEntityOfPage") for p in products):
        raise ValueError("Structured product identity does not match the fetched page")
    if len({str(p.get("sku")) for p in products}) != 1:
        raise ValueError("Ambiguous product variants")
    product = max(products, key=lambda p: bool(p.get("offers")))
    exact_offers = [p.get("offers") for p in products if isinstance(p.get("offers"), dict)
                    and p["offers"].get("@type") != "AggregateOffer"]
    signatures = {(str(o.get("price")), o.get("priceCurrency"), o.get("availability")) for o in exact_offers}
    if len(signatures) > 1:
        raise ValueError("Conflicting product offer evidence")
    sku = str(product.get("sku") or "").strip()
    if not sku:
        raise ValueError("Product SKU missing")
    page = parser.page_product
    if str(page.get("sku")) != sku:
        page = {}
    raw_offer = product.get("offers") or {}
    if isinstance(raw_offer, list):
        if len(raw_offer) != 1:
            raise ValueError("Multiple seller offers need explicit selection")
        raw_offer = raw_offer[0]
    if not isinstance(raw_offer, dict):
        raise ValueError("Invalid offer data")
    limitations = ["Availability is store-reported, not checkout verification.",
                   "Shipping cost and destination eligibility are unknown."]
    price = None
    if raw_offer.get("@type") != "AggregateOffer" and raw_offer.get("price") is not None:
        if raw_offer.get("priceCurrency") in Currency:
            price = Money(amount=raw_offer["price"], currency=raw_offer["priceCurrency"])
    if price is None:
        limitations.append("No exact supported-currency offer price was verified.")
    specs = {}
    for group in page.get("specificationGroups") or []:
        if isinstance(group, dict) and group.get("name") in (
            "Especificaciones técnicas", "Características generales",
        ):
            for spec in group.get("specifications") or []:
                if isinstance(spec, dict) and text(spec.get("name")):
                    values = spec.get("values")
                    if isinstance(values, list):
                        specs[spec["name"]] = [v for v in values if text(v)]
    variant = {key: values[0] for key, values in specs.items()
               if key.casefold() in ("color", "talle", "capacidad", "almacenamiento") and values}
    brand = product.get("brand")
    seller = page.get("sellerInfo") or {}
    if not isinstance(seller, dict):
        seller = {}
    availability = {"InStock": Availability.IN_STOCK, "OutOfStock": Availability.OUT_OF_STOCK,
                    "PreOrder": Availability.PREORDER, "BackOrder": Availability.BACKORDER}
    conditions = {"NewCondition": ProductCondition.NEW, "UsedCondition": ProductCondition.USED,
                  "RefurbishedCondition": ProductCondition.REFURBISHED}
    def schema_name(value):
        match = re.fullmatch(r"https?://schema\.org/([A-Za-z]+)", value) if isinstance(value, str) else None
        return match.group(1) if match else None
    return Offer(
        id=f"cetrogar:{sku}:{seller.get('id', 'unknown')}", store=Store.CETROGAR,
        product=Product(id=f"cetrogar:{sku}", sku=sku,
                        title=text(page.get("name")) or product.get("name"),
                        brand=text(brand.get("name")) if isinstance(brand, dict) else text(brand),
                        model=(specs.get("Modelo") or [None])[0],
                        category=text(product.get("category")), variant=variant, specifications=specs),
        seller=text(seller.get("name")) if isinstance(seller, dict) else None,
        evidence=Evidence(source_url=url, retrieved_at=observed_at, method="product_html", from_cache=False),
        price=price, availability=availability.get(schema_name(raw_offer.get("availability"))),
        condition=conditions.get(schema_name(raw_offer.get("itemCondition"))),
        price_valid_until=raw_offer.get("priceValidUntil"), limitations=limitations,
    )
