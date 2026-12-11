"""Bounded sitemap-keyword discovery and fresh HTML details; no private APIs."""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import re
import time
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
import xml.etree.ElementTree as ET

import httpx

from app.core.config import Settings
from app.models import SourceState, SourceStatus, Store
from app.stores.base import AdapterError, DiscoveryResult, ProductCandidate, StoreAdapter
from app.stores.cetrogar_data import matches, normalize_offer
from app.stores.request_budget import consume_request

BASE = "https://www.cetrogar.com.ar"
USER_AGENT = "ShoppingAssistant/0.1"


def now():
    return datetime.now(timezone.utc)


def allowed_url(url, *, product_only=False):
    parsed = urlsplit(url)
    pattern = r"/[a-zA-Z0-9_-]+/p" if product_only else (
        r"/(?:robots\.txt|sitemap\.xml|sitemap/product-\d+\.xml|[a-zA-Z0-9_-]+/p)"
    )
    return (parsed.scheme == "https" and parsed.netloc == "www.cetrogar.com.ar"
            and not parsed.query and not parsed.fragment and bool(re.fullmatch(pattern, parsed.path)))


@dataclass
class Budget:
    remaining: int


class CetrogarAdapter(StoreAdapter):
    store = Store.CETROGAR
    supported_countries = frozenset({"AR"})

    def __init__(self, settings: Settings | None = None, *, transport=None, clock=time.monotonic):
        self.settings = settings if settings is not None else Settings()
        self.transport = transport
        self.clock = clock
        self._robots = None
        self._robots_until = 0.0
        self._catalog = None
        self._catalog_until = 0.0
        self._robots_lock = asyncio.Lock()
        self._catalog_lock = asyncio.Lock()

    def status(self):
        return SourceStatus(
            store=self.store,
            state=SourceState.AVAILABLE if self.settings.cetrogar_enabled else SourceState.NOT_CONFIGURED,
            message="Cetrogar adapter configured; local status is not a live health check."
                    if self.settings.cetrogar_enabled else "Cetrogar adapter is disabled.",
        )

    def failure(self, message, state=SourceState.TEMPORARILY_UNAVAILABLE):
        return AdapterError(SourceStatus(store=self.store, state=state, checked_at=now(), message=message))

    def client(self):
        return httpx.AsyncClient(
            transport=self.transport, timeout=self.settings.cetrogar_request_timeout_seconds,
            follow_redirects=False, trust_env=False, headers={"User-Agent": USER_AGENT},
        )

    async def fetch(self, client, url, budget, *, robots_request=False, product_only=False):
        for redirect in range(3):
            if not allowed_url(url, product_only=product_only):
                raise self.failure("URL or redirect is outside allowed public paths.", SourceState.ACCESS_BLOCKED)
            if robots_request and url != BASE + "/robots.txt":
                raise self.failure("Redirected robots.txt is not accepted.", SourceState.ACCESS_BLOCKED)
            if not robots_request and (self._robots is None or not self._robots.can_fetch(USER_AGENT, url)):
                raise self.failure("robots.txt does not allow this request.", SourceState.ACCESS_BLOCKED)
            if budget.remaining <= 0:
                raise self.failure("Store operation request limit reached.")
            if not consume_request():
                raise self.failure("Overall search HTTP request limit reached.")
            budget.remaining -= 1
            async with client.stream("GET", url) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location or redirect == 2:
                        raise self.failure("Invalid redirect or redirect limit reached.")
                    url = urljoin(url, location)
                    continue
                if response.status_code in (401, 403):
                    raise self.failure("Store access was denied.", SourceState.ACCESS_BLOCKED)
                if response.status_code == 429:
                    raise self.failure("Store rate limit reached; no retry attempted.")
                if response.status_code != 200:
                    raise self.failure(f"Store returned HTTP {response.status_code}.")
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > self.settings.cetrogar_max_response_bytes:
                        raise self.failure("Store response exceeded the size limit.")
                return data.decode("utf-8", "strict"), url, now()

    async def ensure_robots(self, client, budget):
        async with self._robots_lock:
            if self._robots is not None and self.clock() < self._robots_until:
                return
            # An expired policy must not authorize requests if refreshing fails.
            self._robots = None
            body, _, _ = await self.fetch(client, BASE + "/robots.txt", budget, robots_request=True)
            if not re.search(r"(?im)^\s*user-agent\s*:", body):
                raise self.failure("robots.txt did not contain a readable policy.")
            policy = RobotFileParser()
            policy.parse(body.splitlines())
            self._robots = policy
            self._robots_until = self.clock() + self.settings.cetrogar_cache_ttl_seconds

    def locations(self, xml):
        # Reject DTDs/entities rather than accepting untrusted XML expansion.
        if "<!DOCTYPE" in xml.upper() or "<!ENTITY" in xml.upper():
            raise ValueError("XML entities are not accepted")
        root = ET.fromstring(xml)
        if root.tag.split("}")[-1] not in ("sitemapindex", "urlset"):
            raise ValueError("Unexpected sitemap structure")
        return [node.text for node in root.iter() if node.tag.split("}")[-1] == "loc" and node.text]

    async def catalog(self, client, budget):
        async with self._catalog_lock:
            if self._catalog is not None and self.clock() < self._catalog_until:
                return self._catalog, True
            xml, _, _ = await self.fetch(client, BASE + "/sitemap.xml", budget)
            index = self.locations(xml)
            shards = [u for u in index if allowed_url(u) and re.fullmatch(
                r"/sitemap/product-\d+\.xml", urlsplit(u).path)]
            shards = list(dict.fromkeys(shards))
            shards.sort(key=lambda u: int(re.search(r"product-(\d+)", u).group(1)), reverse=True)
            if not shards:
                raise self.failure("No readable product sitemaps were found.")
            urls = {}
            for shard in shards[:self.settings.cetrogar_max_sitemaps]:
                body, _, _ = await self.fetch(client, shard, budget)
                for url in self.locations(body):
                    if allowed_url(url, product_only=True):
                        urls[url] = None
                    if len(urls) >= 10000:
                        break
                if len(urls) >= 10000:
                    break
            self._catalog = tuple(urls)
            self._catalog_until = self.clock() + self.settings.cetrogar_cache_ttl_seconds
            return self._catalog, False

    async def search(self, request):
        if not self.settings.cetrogar_enabled:
            return DiscoveryResult(source=self.status())
        if not self.supports_country(request.country):
            return DiscoveryResult(source=SourceStatus(
                store=self.store, state=SourceState.NOT_CONFIGURED,
                message="This Cetrogar adapter supports Argentina only.",
            ))
        try:
            async with asyncio.timeout(self.settings.cetrogar_operation_timeout_seconds):
                budget = Budget(self.settings.cetrogar_max_requests)
                async with self.client() as client:
                    await self.ensure_robots(client, budget)
                    urls, cached = await self.catalog(client, budget)
                candidates = [ProductCandidate(
                    id="cetrogar:url:" + hashlib.sha256(url.encode()).hexdigest()[:24],
                    store=self.store, url=url,
                ) for url in urls if matches(request.query, url)][:self.settings.cetrogar_max_candidates]
                return DiscoveryResult(
                    source=SourceStatus(store=self.store, state=SourceState.AVAILABLE, checked_at=now(),
                                        message="Cached sitemap discovery." if cached else "Sitemap discovery completed."),
                    candidates=candidates,
                    warnings=["Keyword matching over bounded sitemap coverage; results are not exhaustive.",
                              "Candidates are not budget/feature-filtered or verified offers.",
                              "Sitemap URLs may be stale; product details require fresh retrieval."],
                )
        except AdapterError as exc:
            return DiscoveryResult(source=exc.source)
        except (httpx.HTTPError, TimeoutError, ValueError, ET.ParseError, RecursionError):
            return DiscoveryResult(source=self.failure("Store discovery failed or exceeded its deadline.").source)

    async def get_product_details(self, candidate):
        if not self.settings.cetrogar_enabled:
            raise AdapterError(self.status())
        url = str(candidate.url)
        if candidate.store != self.store or not allowed_url(url, product_only=True):
            raise self.failure("Candidate does not identify an allowed Cetrogar product.", SourceState.ACCESS_BLOCKED)
        try:
            async with asyncio.timeout(self.settings.cetrogar_operation_timeout_seconds):
                budget = Budget(self.settings.cetrogar_max_requests)
                async with self.client() as client:
                    await self.ensure_robots(client, budget)
                    html, final_url, observed_at = await self.fetch(client, url, budget, product_only=True)
                return normalize_offer(html, final_url, observed_at)
        except AdapterError:
            raise
        except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
            raise self.failure("Product details could not be verified or exceeded their deadline.") from None
