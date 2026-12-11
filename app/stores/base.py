"""Common asynchronous discovery/details interface for every supported store."""

from abc import ABC, abstractmethod
from typing import ClassVar

from pydantic import Field, HttpUrl, model_validator

from app.models import Offer, SearchRequest, SourceState, SourceStatus, Store
from app.models.shopping import Contract, Text


class ProductCandidate(Contract):
    """Discovered link, not a verified product or recommendation."""

    id: Text
    store: Store
    url: HttpUrl
    title_hint: Text | None = None


class DiscoveryResult(Contract):
    source: SourceStatus
    candidates: list[ProductCandidate] = Field(default_factory=list, max_length=10)
    warnings: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def consistent_candidates(self):
        if self.candidates and self.source.state in (
            SourceState.NOT_CONFIGURED, SourceState.ACCESS_BLOCKED,
        ):
            raise ValueError("Blocked/unconfigured sources cannot return candidates")
        identities = [(candidate.id, str(candidate.url)) for candidate in self.candidates]
        if len({item[0] for item in identities}) != len(identities):
            raise ValueError("Duplicate candidate IDs")
        if len({item[1] for item in identities}) != len(identities):
            raise ValueError("Duplicate candidate URLs")
        if any(candidate.store != self.source.store for candidate in self.candidates):
            raise ValueError("Candidates must belong to the result's source store")
        return self


class AdapterError(Exception):
    """Safe, explicit failure status; never use raw upstream response text here."""

    def __init__(self, source: SourceStatus):
        if source.state == SourceState.AVAILABLE:
            raise ValueError("An adapter failure cannot have available state")
        self.source = source.model_copy(deep=True)
        super().__init__(source.message or source.state.value)


class StoreAdapter(ABC):
    """Implementations normalize data; consumers do not parse store HTML.

    status() is local configuration state, not a network health check. search()
    returns bounded candidates and a per-attempt status. get_product_details()
    verifies one candidate or raises AdapterError. Implementations must enforce
    allowed URLs/redirects, country support, I/O deadlines, and request limits.
    Neither method may silently replace failures with an empty successful result.
    """

    store: Store
    supported_countries: ClassVar[frozenset[str]] = frozenset()

    def supports_country(self, country: str) -> bool:
        return country.upper() in self.supported_countries

    @abstractmethod
    def status(self) -> SourceStatus:
        """Return local state; checked_at stays null unless a check really ran."""

    @abstractmethod
    async def search(self, request: SearchRequest) -> DiscoveryResult:
        """Discover at most ten candidates, retaining any coverage warnings."""

    @abstractmethod
    async def get_product_details(self, candidate: ProductCandidate) -> Offer:
        """Return a source-backed offer; unknown facts remain unknown."""
