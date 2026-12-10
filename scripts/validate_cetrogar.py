"""Bounded, read-only sitemap keyword discovery and product-details validation.

Standard library only. This is a technical feasibility probe, not a production
store search API, exhaustive catalog, or determination of automated-use rights.
"""

import argparse
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import unicodedata
from urllib import error, parse, request, robotparser
import xml.etree.ElementTree as ET

BASE = "https://www.cetrogar.com.ar"
USER_AGENT = "ShoppingAccessValidation/0.1"
MAX_BYTES = 4_000_000


def now():
    return datetime.now(timezone.utc).isoformat()


def allowed_url(url):
    p = parse.urlsplit(url)
    return (
        p.scheme == "https"
        and p.netloc == "www.cetrogar.com.ar"
        and not p.query
        and not p.fragment
        and bool(re.fullmatch(
            r"/(?:robots\.txt|sitemap\.xml|sitemap/product-\d+\.xml|[a-zA-Z0-9%_-]+/p)",
            p.path,
        ))
    )


class SafeRedirect(request.HTTPRedirectHandler):
    def __init__(self, client):
        self.client = client

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.client.check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self):
        self.robots = None
        self.events = []
        self.opener = request.build_opener(SafeRedirect(self))

    def check(self, url):
        if not allowed_url(url):
            raise ValueError("URL outside the probe's narrow public allowlist")
        if self.robots is None and url != BASE + "/robots.txt":
            raise ValueError("robots.txt must be retrieved first")
        if self.robots is not None and not self.robots.can_fetch(USER_AGENT, url):
            raise ValueError("robots.txt disallows this URL")

    def get(self, url):
        self.check(url)
        event = {"url": url, "requested_at": now()}
        self.events.append(event)
        try:
            req = request.Request(url, headers={"User-Agent": USER_AGENT})
            with self.opener.open(req, timeout=15) as response:
                body = response.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise ValueError("Response exceeds probe size limit")
                event.update(status=response.status, bytes=len(body),
                             sha256=hashlib.sha256(body).hexdigest(),
                             content_type=response.headers.get("Content-Type"),
                             retrieved_at=now())
                return body.decode("utf-8", "strict")
        except error.HTTPError as exc:
            event.update(status=exc.code, error=f"HTTP {exc.code}")
            raise
        except Exception as exc:
            event["error"] = str(exc)
            raise

    def load_robots(self):
        text = self.get(BASE + "/robots.txt")
        self.robots = robotparser.RobotFileParser()
        self.robots.parse(text.splitlines())


class StructuredData(HTMLParser):
    def __init__(self):
        super().__init__()
        self.kind = None
        self.parts = []
        self.products = []
        self.page_product = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and (attrs.get("type") == "application/ld+json"
                                 or attrs.get("id") == "__NEXT_DATA__"):
            self.kind = attrs.get("id") == "__NEXT_DATA__"
            self.parts = []

    def handle_data(self, data):
        if self.kind is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag != "script" or self.kind is None:
            return
        try:
            data = json.loads("".join(self.parts), parse_float=Decimal)
            if self.kind:
                # Extract only public product fields later; never persist the full
                # page state, which can contain transient commerce tokens.
                self.page_product = data.get("props", {}).get("pageProps", {}).get("data", {}).get("product")
            else:
                self.collect(data)
        except (ValueError, AttributeError):
            pass
        self.kind = None

    def collect(self, data):
        if isinstance(data, list):
            for item in data:
                self.collect(item)
        elif isinstance(data, dict):
            types = data.get("@type", [])
            if types == "Product" or isinstance(types, list) and "Product" in types:
                self.products.append(data)
            self.collect(data.get("@graph", []))


def money(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value))
        return format(number, "f") if number.is_finite() and number >= 0 else None
    except InvalidOperation:
        return None


def details(html, url, retrieved_at):
    parser = StructuredData()
    parser.feed(html)
    if not parser.products:
        raise ValueError("No Product JSON-LD found")
    product = max(parser.products, key=lambda p: bool(p.get("offers")))
    offer = product.get("offers", {})
    if isinstance(offer, list):
        if len(offer) != 1:
            raise ValueError("Multiple offers require explicit seller/variant handling")
        offer = offer[0]
    if not isinstance(offer, dict) or offer.get("@type") == "AggregateOffer":
        raise ValueError("Missing or aggregate-only offer; no exact price inferred")
    price = money(offer.get("price"))
    currency = offer.get("priceCurrency")
    if not price or not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Exact offer price/currency missing")
    page = parser.page_product or {}
    # Use matching SKU state only, so unrelated variants cannot supply attributes.
    if str(page.get("sku")) != str(product.get("sku")):
        page = {}
    specs = {}
    for group in page.get("specificationGroups", []):
        if group.get("name") in ("Especificaciones técnicas", "Características generales"):
            for spec in group.get("specifications", []):
                specs[spec["name"]] = spec.get("values", [])
    brand = product.get("brand")
    return {
        "store": "cetrogar", "source_url": url, "retrieved_at": retrieved_at,
        "title": page.get("name") or product.get("name"),
        "sku": product.get("sku"), "reference_id": page.get("refId"),
        "brand": brand.get("name") if isinstance(brand, dict) else brand,
        "seller": page.get("sellerInfo", {}).get("name"),
        "category": product.get("category"), "specifications": specs,
        "price": price, "currency": currency,
        "availability": offer.get("availability"),
        "condition": offer.get("itemCondition"),
        "price_valid_until": offer.get("priceValidUntil"),
        "shipping_cost": None, "destination_eligibility": None,
        "evidence_method": "public HTML Product JSON-LD; matching-SKU page state",
        "limitations": ["Store-reported availability; not checkout verification",
                        "Shipping and destination eligibility unknown"],
    }


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))


def matches(query, url):
    tokens = re.findall(r"[a-z0-9]+", fold(query))
    slug = fold(parse.unquote(parse.urlsplit(url).path))
    return bool(tokens) and all(token in slug for token in tokens)


def locations(xml):
    root = ET.fromstring(xml)
    return [node.text for node in root.iter() if node.tag.split("}")[-1] == "loc" and node.text]


def validate(queries, limit, max_candidates, max_sitemaps):
    client = Client()
    report = {"started_at": now(), "method": "sitemap slug-keyword discovery + public HTML details",
              "results": [], "requests": client.events,
              "limitations": ["Keyword substring discovery, not native/semantic search",
                              "Bounded sitemap coverage; stale URLs may return 404",
                              "Technical feasibility only; automated-use terms unresolved"]}
    try:
        client.load_robots()
        index = locations(client.get(BASE + "/sitemap.xml"))
        shards = [u for u in index if re.fullmatch(r"/sitemap/product-\d+\.xml", parse.urlsplit(u).path)]
        shards.sort(key=lambda u: int(re.search(r"product-(\d+)", u).group(1)), reverse=True)
        urls = []
        for shard in shards[:max_sitemaps]:
            urls.extend(u for u in locations(client.get(shard)) if allowed_url(u))
        urls = list(dict.fromkeys(urls))
        report.update(sitemaps_read=min(len(shards), max_sitemaps), discovered_url_count=len(urls))
        for query in queries:
            candidates = [u for u in urls if matches(query, u)]
            result = {"query": query, "candidate_count": len(candidates), "offers": [], "detail_failures": []}
            for url in candidates[:max_candidates]:
                try:
                    html = client.get(url)
                    result["offers"].append(details(html, url, client.events[-1]["retrieved_at"]))
                except (ValueError, error.URLError, TimeoutError) as exc:
                    result["detail_failures"].append({"url": url, "error": str(exc)})
                if len(result["offers"]) >= limit:
                    break
            result["status"] = "validated" if result["offers"] else "no_verified_offers"
            report["results"].append(result)
        report["status"] = "validated" if all(r["offers"] for r in report["results"]) else "incomplete"
    except (ValueError, error.URLError, TimeoutError, ET.ParseError) as exc:
        report.update(status="blocked", error=str(exc))
    report["completed_at"] = now()
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--query", action="append", required=True)
    cli.add_argument("--limit", type=int, default=1)
    cli.add_argument("--max-candidates", type=int, default=5)
    cli.add_argument("--max-sitemaps", type=int, default=7)
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    if not (1 <= len(args.query) <= 5 and all(re.search(r"[a-z0-9]", fold(q)) for q in args.query)
            and 1 <= args.limit <= args.max_candidates <= 10 and 1 <= args.max_sitemaps <= 7):
        cli.error("Use 1-5 nonempty keyword queries, 1 <= limit <= max-candidates <= 10, and 1-7 sitemaps")
    report = validate(args.query, args.limit, args.max_candidates, args.max_sitemaps)
    data = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(data + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "output": str(args.output),
                      "requests": len(report["requests"]),
                      "results": [{"query": r["query"], "offers": len(r["offers"]),
                                   "failed_details": len(r["detail_failures"])} for r in report["results"]]}))
    return 0 if report["status"] == "validated" else 1


if __name__ == "__main__":
    raise SystemExit(main())
