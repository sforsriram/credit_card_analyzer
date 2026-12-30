"""Aggregations: where it went, what's leaking, payoff projection."""

from __future__ import annotations

from collections import defaultdict

from src.categorize import Categorized


def spend_by_category(items: list[Categorized]) -> list[dict]:
    totals: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    for item in items:
        if item.txn.kind == "purchase":
            totals[item.category] += item.txn.amount
            counts[item.category] += 1
    total = sum(totals.values())
    return [
        {
            "category": cat,
            "amount": round(amount, 2),
            "transactions": counts[cat],
            "pct": round(amount / total * 100, 1) if total else 0.0,
        }
        for cat, amount in sorted(
            totals.items(), key=lambda kv: -kv[1]
        )
    ]


def monthly_trend(items: list[Categorized]) -> list[dict]:
    by_month: dict[str, dict] = defaultdict(
        lambda: {"charges": 0.0, "payments": 0.0, "interest": 0.0}
    )
    for item in items:
        bucket = by_month[item.txn.month]
        if item.txn.kind == "purchase":
            bucket["charges"] += item.txn.amount
        elif item.txn.kind == "payment":
            bucket["payments"] += -item.txn.amount
        elif item.txn.kind == "interest":
            bucket["interest"] += item.txn.amount
    return [
        {"month": month, **{k: round(v, 2) for k, v in vals.items()}}
        for month, vals in sorted(by_month.items())
    ]


def top_merchants(items: list[Categorized], limit: int = 15) -> list[dict]:
    totals: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    for item in items:
        if item.txn.kind == "purchase":
            totals[item.txn.merchant] += item.txn.amount
            counts[item.txn.merchant] += 1
    return [
        {
            "merchant": merchant,
            "amount": round(amount, 2),
            "transactions": counts[merchant],
        }
        for merchant, amount in sorted(
            totals.items(), key=lambda kv: -kv[1]
        )[:limit]
    ]


def recurring_charges(items: list[Categorized]) -> list[dict]:
    """Same merchant, similar amount, 3+ months = likely subscription."""
    by_merchant: dict[str, list[Categorized]] = defaultdict(list)
    for item in items:
        if item.txn.kind == "purchase":
            by_merchant[item.txn.merchant].append(item)
    results = []
    for merchant, charges in by_merchant.items():
        months = {c.txn.month for c in charges}
        if len(months) < 3:
            continue
        amounts = [c.txn.amount for c in charges]
        avg = sum(amounts) / len(amounts)
        if avg and max(amounts) / max(min(amounts), 0.01) < 1.5:
            results.append(
                {
                    "merchant": merchant,
                    "avg_amount": round(avg, 2),
                    "months_seen": len(months),
                    "total": round(sum(amounts), 2),
                }
            )
    return sorted(results, key=lambda r: -r["total"])


def review_queue(
    items: list[Categorized], limit: int = 25
) -> list[dict]:
    """Uncategorized purchases grouped by merchant, biggest first.

    This is the to-do list for writing new categorize rules:
    fix the top merchant, re-run, repeat.
    """
    totals: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    last_seen: dict[str, str] = {}
    for item in items:
        if item.txn.kind == "purchase" and (
            item.category == "Uncategorized"
        ):
            merchant = item.txn.merchant
            totals[merchant] += item.txn.amount
            counts[merchant] += 1
            day = item.txn.date.isoformat()
            if day > last_seen.get(merchant, ""):
                last_seen[merchant] = day
    return [
        {
            "merchant": merchant,
            "amount": round(amount, 2),
            "transactions": counts[merchant],
            "last_date": last_seen[merchant],
        }
        for merchant, amount in sorted(
            totals.items(), key=lambda kv: -kv[1]
        )[:limit]
    ]


def filter_items(
    items: list[Categorized],
    category: str | None = None,
    merchant: str | None = None,
    month: str | None = None,
    card: str | None = None,
    search: str | None = None,
) -> list[Categorized]:
    """Purchases matching every given filter (AND), newest first.

    Empty strings mean "no filter" (dropdown "All ..." values).
    ``search`` is a partial, case-insensitive match against the
    merchant, category, and raw description, so typing "dunk"
    finds Dunkin and typing "grocer" finds Groceries.
    """
    needle = (search or "").strip().lower()
    result = [
        item
        for item in items
        if item.txn.kind == "purchase"
        and (not category or item.category == category)
        and (not merchant or item.txn.merchant == merchant)
        and (not month or item.txn.month == month)
        and (not card or item.txn.card == card)
        and (
            not needle
            or needle in item.txn.merchant.lower()
            or needle in item.category.lower()
            or needle in item.txn.description.lower()
        )
    ]
    return sorted(
        result, key=lambda i: i.txn.date, reverse=True
    )


def payoff_projection(
    balance: float, apr_pct: float, monthly_payment: float
) -> dict:
    """Months to debt-free and total interest, assuming no new charges."""
    if monthly_payment <= balance * apr_pct / 100 / 12:
        return {"months": None, "total_interest": None}
    months = 0
    total_interest = 0.0
    remaining = balance
    while remaining > 0 and months < 600:
        interest = remaining * apr_pct / 100 / 12
        total_interest += interest
        remaining += interest - monthly_payment
        months += 1
    return {"months": months, "total_interest": round(total_interest, 2)}


def filtered_summary(
    items: list[Categorized], total_spend: float
) -> dict:
    """KPI numbers for a filtered purchase set.

    ``items`` is the already-filtered list; ``total_spend`` is
    overall purchase spend, for the share-of-total card.
    """
    purchases = [i for i in items if i.txn.kind == "purchase"]
    spend = sum(i.txn.amount for i in purchases)
    merchants = top_merchants(purchases, limit=1)
    categories = spend_by_category(purchases)
    return {
        "spend": round(spend, 2),
        "transactions": len(purchases),
        "avg_transaction": round(
            spend / len(purchases), 2
        ) if purchases else 0.0,
        "pct_of_total": round(
            spend / total_spend * 100, 1
        ) if total_spend else 0.0,
        "top_merchant": (
            merchants[0]["merchant"] if merchants else "—"
        ),
        "top_merchant_amount": (
            merchants[0]["amount"] if merchants else 0.0
        ),
        "top_category": (
            categories[0]["category"] if categories else "—"
        ),
    }
