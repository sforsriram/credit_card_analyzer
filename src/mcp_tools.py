"""Plain functions behind the local MCP tools.

Kept separate from the Dash app so they can be unit-tested
without a server. Each takes the categorized items list and
returns JSON-friendly dicts/lists. Read-only: nothing here
modifies data.
"""

from __future__ import annotations

from src.analyze import filter_items, spend_by_category, top_merchants
from src.categorize import Categorized

MAX_LIMIT = 100


def _clamp(limit: int, default: int) -> int:
    try:
        value = int(limit)
    except (TypeError, ValueError):
        return default
    return max(1, min(value, MAX_LIMIT))


def spend_by_category_tool(
    items: list[Categorized], month: str = ""
) -> list[dict]:
    """Purchase spend per category, biggest first.

    Optional month filter as YYYY-MM; empty means all months.
    """
    selected = (
        [i for i in items if i.txn.month == month] if month else items
    )
    return spend_by_category(selected)


def top_merchants_tool(
    items: list[Categorized], limit: int = 15, category: str = ""
) -> list[dict]:
    """Top merchants by purchase spend, biggest first.

    Optional exact category filter; empty means all categories.
    """
    selected = (
        [i for i in items if i.category == category]
        if category
        else items
    )
    return top_merchants(selected, limit=_clamp(limit, 15))


def search_transactions_tool(
    items: list[Categorized],
    query: str = "",
    category: str = "",
    month: str = "",
    limit: int = 25,
) -> list[dict]:
    """Search purchases, newest first.

    Query is a partial, case-insensitive match against the
    merchant, category, and description. Optional exact
    category and YYYY-MM month filters combine with AND.
    """
    hits = filter_items(
        items,
        category=category or None,
        month=month or None,
        search=query or None,
    )
    return [
        {
            "date": item.txn.date.isoformat(),
            "merchant": item.txn.merchant,
            "category": item.category,
            "amount": round(item.txn.amount, 2),
            "card": item.txn.card,
        }
        for item in hits[: _clamp(limit, 25)]
    ]
