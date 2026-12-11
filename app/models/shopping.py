"""Data contracts; retrieval, ranking, and currency conversion live elsewhere."""

from datetime import datetime, timezone
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import (
    AfterValidator, AwareDatetime, BaseModel, BeforeValidator, ConfigDict,
    Field, HttpUrl, StringConstraints, model_validator,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


def decimal_input(value):
    # Floats can already contain rounding error before Decimal sees them.
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("Money must be a decimal string, integer, or Decimal; floats are not accepted")
    return value


def normalize_country(value: str) -> str:
    return value.upper()


Amount = Annotated[
    Decimal, BeforeValidator(decimal_input), Field(ge=0, allow_inf_nan=False),
]
Country = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=2),
    AfterValidator(normalize_country), Field(pattern=r"^[A-Z]{2}$"),
]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class Currency(StrEnum):
    ARS = "ARS"
    USD = "USD"


class Store(StrEnum):
    MERCADO_LIBRE = "mercadolibre"
    FRAVEGA = "fravega"
    CETROGAR = "cetrogar"


class Availability(StrEnum):
    IN_STOCK = "in_stock"
    OUT_OF_STOCK = "out_of_stock"
    PREORDER = "preorder"
    BACKORDER = "backorder"


class ProductCondition(StrEnum):
    NEW = "new"
    USED = "used"
    REFURBISHED = "refurbished"


class SourceState(StrEnum):
    NOT_CONFIGURED = "not_configured"
    AVAILABLE = "available"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"
    ACCESS_BLOCKED = "access_blocked"


class Money(Contract):
    """Original-currency amount; JSON encodes Decimal as a string."""

    amount: Amount
    currency: Currency


class SearchRequest(Contract):
    query: Text
    country: Country
    currency: Currency | None = None
    max_price: Amount | None = None
    budget_scope: Literal["item", "total"] = "item"
    limit: int = Field(default=3, ge=1, le=3, strict=True)
    location: Text | None = None
    conversation_id: Text | None = None
    must_haves: dict[Text, Text] = Field(default_factory=dict)
    preferences: dict[Text, Text] = Field(default_factory=dict)
    condition: ProductCondition | None = None

    @model_validator(mode="after")
    def require_budget_currency(self):
        if self.max_price is not None and self.currency is None:
            raise ValueError("An explicit currency is required with max_price")
        return self


class Product(Contract):
    # IDs must be scoped by source/variant until cross-store matching is proven.
    id: Text
    title: Text
    brand: Text | None = None
    model: Text | None = None
    category: Text | None = None
    sku: Text | None = None
    variant: dict[Text, Text] = Field(default_factory=dict)
    specifications: dict[Text, list[Text]] = Field(default_factory=dict)
    image_url: HttpUrl | None = None


class Evidence(Contract):
    source_url: HttpUrl
    retrieved_at: AwareDatetime
    method: Literal["product_html", "official_api", "search_snippet", "fixture"]
    from_cache: bool = Field(strict=True)


class Offer(Contract):
    id: Text
    store: Store
    product: Product
    evidence: Evidence
    seller: Text | None = None
    price: Money | None = None
    availability: Availability | None = None
    condition: ProductCondition | None = None
    shipping_cost: Money | None = None
    destination_eligible: bool | None = Field(default=None, strict=True)
    price_valid_until: AwareDatetime | None = None
    limitations: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def consistent_shipping_currency(self):
        if self.price is not None and self.shipping_cost is not None:
            if self.price.currency != self.shipping_cost.currency:
                raise ValueError("Item price and shipping must use the same original currency")
        return self


class SourceStatus(Contract):
    store: Store
    state: SourceState
    checked_at: AwareDatetime | None = None
    message: Text | None = None


class SearchResponse(Contract):
    request_id: UUID = Field(default_factory=uuid4)
    generated_at: AwareDatetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    offers: list[Offer] = Field(default_factory=list, max_length=3)
    sources: list[SourceStatus]
    warnings: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_source_coverage(self):
        stores = [source.store for source in self.sources]
        if len(stores) != len(set(stores)) or set(stores) != set(Store):
            raise ValueError("Report exactly one source status for each of the three stores")
        states = {source.store: source.state for source in self.sources}
        ids = [(offer.store, offer.id) for offer in self.offers]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate offer IDs within a store")
        for offer in self.offers:
            if states[offer.store] in (SourceState.NOT_CONFIGURED, SourceState.ACCESS_BLOCKED):
                raise ValueError("Blocked or unconfigured sources cannot supply offers")
        return self
