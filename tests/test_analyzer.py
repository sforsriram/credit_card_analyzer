from pathlib import Path

from src.analyze import (
    monthly_trend,
    payoff_projection,
    recurring_charges,
    spend_by_category,
)
from src.categorize import categorize_all
from src.parser import clean_merchant, dedupe, load_all, load_citi_csv

ROOT = Path(__file__).resolve().parent.parent
SAMPLE1 = ROOT / "data" / "sample_card1.csv"
SAMPLE2 = ROOT / "data" / "sample_card2.csv"


def test_clean_merchant():
    assert clean_merchant(
        "AMAZON PRIME*BF5CS67L3 8882804331 WA null XXXXXXXXXXXX7092"
    ) == "Amazon Prime"
    assert clean_merchant(
        "LYFT *1 RIDE 12-23 SAN FRANCISCO CA null XXXXXXXXXXXX5295"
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


def test_categorize_glow_and_interest():
    items = categorize_all(load_citi_csv(SAMPLE1, card="card1"))
    glow = [i for i in items if i.glow]
    assert glow and glow[0].category == "Glow Supplies"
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


def test_payoff():
    result = payoff_projection(10000, 20.0, 500)
    assert result["months"] is not None and result["months"] < 30
    assert payoff_projection(10000, 20.0, 100)["months"] is None
