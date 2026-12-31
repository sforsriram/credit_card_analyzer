from pathlib import Path

from src.analyze import (
    filter_items,
    filtered_summary,
    monthly_trend,
    payoff_projection,
    recurring_charges,
    review_queue,
    spend_by_category,
)
from src.categorize import categorize_all
from src.parser import clean_merchant, dedupe, load_all, load_citi_csv

ROOT = Path(__file__).resolve().parent.parent
SAMPLE1 = ROOT / "data" / "sample_card1.csv"
SAMPLE2 = ROOT / "data" / "sample_card2.csv"


def test_clean_merchant():
    assert clean_merchant(
        "AMAZON PRIME*BF5CS67L3 8882804331 WA null XXXXXXXXXXXX1234"
    ) == "Amazon Prime"
    assert clean_merchant(
        "LYFT *1 RIDE 12-23 SAN FRANCISCO CA null XXXXXXXXXXXX1234"
    ) == "Lyft"


def test_load_and_classify():
    txns = load_citi_csv(SAMPLE1, card="card1")
    kinds = {t.kind for t in txns}
    assert {"purchase", "payment", "interest"} <= kinds
    payment = [t for t in txns if t.kind == "payment"][0]
    assert payment.amount == -2000.00


def test_dedupe():
    txns = load_citi_csv(SAMPLE1, card="card1")
    assert len(dedupe(txns + txns)) == len(txns)


def test_load_all_sorted():
    txns = load_all({"card1": SAMPLE1, "card2": SAMPLE2})
    assert txns == sorted(txns, key=lambda t: t.date)
    assert {t.card for t in txns} == {"card1", "card2"}


def test_categorize_interest():
    items = categorize_all(load_citi_csv(SAMPLE1, card="card1"))
    interest = [i for i in items if i.category == "Interest"]
    assert len(interest) == 2


def test_spend_and_trend():
    items = categorize_all(
        load_all({"card1": SAMPLE1, "card2": SAMPLE2})
    )
    cats = spend_by_category(items)
    assert cats[0]["amount"] >= cats[-1]["amount"]
    trend = monthly_trend(items)
    assert [row["month"] for row in trend] == [
        "2026-01", "2026-02", "2026-03",
    ]


def test_recurring():
    items = categorize_all(load_citi_csv(SAMPLE1, card="card1"))
    recurring = recurring_charges(items)
    assert any(r["merchant"] == "Netflix.Com" for r in recurring)


def test_review_queue_groups_uncategorized():
    items = categorize_all(
        load_all({"card1": SAMPLE1, "card2": SAMPLE2})
    )
    queue = review_queue(items)
    # Sample data: every merchant matches a default rule
    # except none should be uncategorized... verify shape
    # either way, and sorted biggest-first.
    amounts = [r["amount"] for r in queue]
    assert amounts == sorted(amounts, reverse=True)
    for row in queue:
        assert row["transactions"] >= 1
        assert row["last_date"]


def test_review_queue_finds_unknown_merchant():
    from datetime import date

    from src.categorize import categorize
    from src.parser import Transaction

    unknown = categorize(
        Transaction(
            date=date(2026, 1, 10),
            description="MYSTERY SHOP 123",
            merchant="Mystery Shop",
            amount=50.0,
            card="card1",
            kind="purchase",
        )
    )
    queue = review_queue([unknown, unknown])
    assert queue == [
        {
            "merchant": "Mystery Shop",
            "amount": 100.0,
            "transactions": 2,
            "last_date": "2026-01-10",
        }
    ]


def test_filter_items_by_category_merchant_month():
    items = categorize_all(
        load_all({"card1": SAMPLE1, "card2": SAMPLE2})
    )
    groceries = filter_items(items, category="Groceries")
    assert groceries
    assert all(i.category == "Groceries" for i in groceries)
    # newest first
    dates = [i.txn.date for i in groceries]
    assert dates == sorted(dates, reverse=True)

    netflix = filter_items(items, merchant="Netflix.Com")
    assert len(netflix) == 3

    january = filter_items(items, month="2026-01")
    assert january
    assert all(i.txn.month == "2026-01" for i in january)
    assert all(i.txn.kind == "purchase" for i in january)


def test_payoff():
    result = payoff_projection(10000, 20.0, 500)
    assert result["months"] is not None and result["months"] < 30
    assert payoff_projection(10000, 20.0, 100)["months"] is None


def _cat(merchant):
    from datetime import date

    from src.categorize import categorize
    from src.parser import Transaction

    return categorize(
        Transaction(
            date=date(2026, 1, 10),
            description=merchant.upper(),
            merchant=merchant,
            amount=10.0,
            card="card1",
            kind="purchase",
        )
    )


def test_proper_categories():
    cases = {
        "Geico": "Insurance",
        
        "Safeway": "Groceries",
        "Aldi": "Groceries",
        "Dunkin": "Dining",
        "Taco Bell": "Dining",
        "Expedia": "Travel",
        "Lyft": "Transport/Tolls",
        "Orthodontic Associates": "Health",
        "Shell Oil": "Vehicle",
        "Lowes": "Home",
        "Best Buy": "Shopping",
    }
    for merchant, expected in cases.items():
        assert _cat(merchant).category == expected, merchant


def test_rule_ordering_specific_before_generic():
    # Amazon Prime is a subscription, plain Amazon is shopping
    assert _cat("Amazon Prime").category == "Subscriptions"
    assert _cat("Amazon Mktpl").category == "Shopping"
    # Uber Eats is dining, plain Uber is transport
    assert _cat("Uber Eats").category == "Dining"
    assert _cat("Uber Trip").category == "Transport/Tolls"
    # Personal-care keywords are not business charges
    nails = _cat("Example Barber")
    assert nails.category == "Personal Care" and not nails.business


def test_private_rules_load_and_win(tmp_path=None):
    import tempfile
    from pathlib import Path as _P

    from src.categorize import categorize, load_private_rules
    from datetime import date
    from src.parser import Transaction

    with tempfile.TemporaryDirectory() as tmp:
        rules_file = _P(tmp) / "rules.py"
        rules_file.write_text(
            "PRIVATE_RULES = ["
            "('EXAMPLE WHOLESALER', 'Business', 'shared', True)]\n"
        )
        private = load_private_rules(rules_file)
    assert private == [
        ("EXAMPLE WHOLESALER", "Business", "shared", True)
    ]
    item = categorize(
        Transaction(
            date=date(2026, 1, 10),
            description="EXAMPLE WHOLESALER",
            merchant="Example Wholesaler",
            amount=10.0,
            card="card1",
            kind="purchase",
        ),
        rules=private,
    )
    assert item.category == "Business" and item.business
    # Missing private file -> no private rules, defaults only
    assert load_private_rules(_P("/nonexistent/rules.py")) == []


def test_filter_search_partial_and_category():
    items = categorize_all(
        load_all({"Card 1": SAMPLE1, "Card 2": SAMPLE2})
    )
    # Partial, case-insensitive merchant match
    hits = filter_items(items, search="netfl")
    assert hits and all(
        "netflix" in i.txn.merchant.lower() for i in hits
    )
    # Search also matches category names
    hits = filter_items(items, search="GROCER")
    assert hits and all(i.category == "Groceries" for i in hits)
    # No match -> empty, not an error
    assert filter_items(items, search="zzzznope") == []


def test_filter_combines_and_card():
    items = categorize_all(
        load_all({"Card 1": SAMPLE1, "Card 2": SAMPLE2})
    )
    all_purchases = filter_items(items)
    card1 = filter_items(items, card="Card 1")
    assert 0 < len(card1) < len(all_purchases)
    assert all(i.txn.card == "Card 1" for i in card1)
    # AND: category + card is a subset of category alone
    groceries = filter_items(items, category="Groceries")
    groceries_c1 = filter_items(
        items, category="Groceries", card="Card 1"
    )
    assert len(groceries_c1) <= len(groceries)
    assert all(
        i.category == "Groceries" and i.txn.card == "Card 1"
        for i in groceries_c1
    )
    # Empty-string dropdown values mean "All" (no filtering)
    assert len(
        filter_items(items, category="", month="", card="")
    ) == len(all_purchases)


def test_filtered_summary():
    items = categorize_all(
        load_all({"Card 1": SAMPLE1, "Card 2": SAMPLE2})
    )
    total = sum(
        i.txn.amount for i in items if i.txn.kind == "purchase"
    )
    everything = filtered_summary(filter_items(items), total)
    assert everything["pct_of_total"] == 100.0
    assert everything["transactions"] > 0
    assert everything["avg_transaction"] > 0
    assert everything["top_merchant"] != "—"
    groceries = filtered_summary(
        filter_items(items, category="Groceries"), total
    )
    assert 0 < groceries["pct_of_total"] < 100.0
    assert groceries["top_category"] == "Groceries"
    empty = filtered_summary([], total)
    assert empty["spend"] == 0.0
    assert empty["transactions"] == 0
    assert empty["top_merchant"] == "—"


def test_mcp_tools():
    from src.mcp_tools import (
        search_transactions_tool,
        spend_by_category_tool,
        top_merchants_tool,
    )

    items = categorize_all(
        load_all({"Card 1": SAMPLE1, "Card 2": SAMPLE2})
    )
    cats = spend_by_category_tool(items)
    assert cats and cats[0]["amount"] >= cats[-1]["amount"]
    assert sum(c["pct"] for c in cats) > 99.0
    january = spend_by_category_tool(items, month="2026-01")
    assert january
    assert sum(c["amount"] for c in january) < sum(
        c["amount"] for c in cats
    )
    assert spend_by_category_tool(items, month="1999-01") == []

    merchants = top_merchants_tool(items, limit=3)
    assert len(merchants) == 3
    amounts = [m["amount"] for m in merchants]
    assert amounts == sorted(amounts, reverse=True)
    groceries = top_merchants_tool(items, category="Groceries")
    assert groceries
    # Limit is clamped, never an error
    assert len(top_merchants_tool(items, limit=0)) == 1
    assert len(top_merchants_tool(items, limit=9999)) <= 100

    hits = search_transactions_tool(items, query="netfl")
    assert hits and all(
        "netflix" in h["merchant"].lower() for h in hits
    )
    assert set(hits[0]) == {
        "date", "merchant", "category", "amount", "card",
    }
    dates = [h["date"] for h in hits]
    assert dates == sorted(dates, reverse=True)
    assert search_transactions_tool(items, query="zzzznope") == []
    capped = search_transactions_tool(items, limit=2)
    assert len(capped) == 2
