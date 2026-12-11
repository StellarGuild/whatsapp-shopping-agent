"""Task-local shared HTTP budget for one orchestrated search request."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass
class RequestBudget:
    remaining: int


_current: ContextVar[RequestBudget | None] = ContextVar("search_http_budget", default=None)


@contextmanager
def request_budget(limit):
    budget = RequestBudget(limit)
    token = _current.set(budget)
    try:
        yield budget
    finally:
        _current.reset(token)


def consume_request():
    budget = _current.get()
    if budget is None:
        return True  # Standalone adapters retain their own per-operation cap.
    if budget.remaining <= 0:
        return False
    budget.remaining -= 1
    return True
