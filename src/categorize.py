"""Categorize transactions with merchant rules.

Rules are keyword -> (category, owner, glow) tuples checked against
the cleaned merchant name and raw description. Owner is
'sriram' / 'sangeetha' / 'shared'; glow flags business charges.
Personal rules live in data/private/rules.yaml (gitignored) and
override these defaults. Unknown merchants land in 'Uncategorized'
for the review queue.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.parser import Transaction

# (keyword, category, owner, glow)
DEFAULT_RULES: list[tuple[str, str, str, bool]] = [
    # Glow business suppliers/services (examples; extend in private rules)
    ("IS CLINICAL", "Glow Supplies", "shared", True),
    ("BOOKER", "Glow Software", "shared", True),
    ("MINDBODY", "Glow Software", "shared", True),
    # Groceries
    ("PRODUCE JUNCTION", "Groceries", "shared", False),
    ("BJ'S", "Groceries", "shared", False),
    ("COSTCO", "Groceries", "shared", False),
    ("WEGMANS", "Groceries", "shared", False),
    ("GIANT", "Groceries", "shared", False),
    # Dining
    ("DOORDASH", "Dining", "shared", False),
    ("UBER EATS", "Dining", "shared", False),
    ("STARBUCKS", "Dining", "shared", False),
    # Shopping
    ("AMAZON", "Shopping", "shared", False),
    ("WALMART", "Shopping", "shared", False),
    ("TARGET", "Shopping", "shared", False),
    ("BEST BUY", "Shopping", "shared", False),
    # Travel / transport
    ("LYFT", "Transport", "shared", False),
    ("UBER", "Transport", "shared", False),
    ("NORWEGIAN", "Travel", "shared", False),
    ("TESLA", "Vehicle", "sriram", False),
    # Subscriptions
    ("NETFLIX", "Subscriptions", "shared", False),
    ("SPOTIFY", "Subscriptions", "shared", False),
    ("AMAZON PRIME", "Subscriptions", "shared", False),
    # Health
    ("CVS", "Health", "shared", False),
    ("WALGREENS", "Health", "shared", False),
]


@dataclass
class Categorized:
    txn: Transaction
    category: str
    owner: str
    glow: bool


def categorize(
    txn: Transaction,
    rules: list[tuple[str, str, str, bool]] | None = None,
) -> Categorized:
    if txn.kind == "interest":
        return Categorized(txn, "Interest", "shared", False)
    if txn.kind == "fee":
        return Categorized(txn, "Fees", "shared", False)
    if txn.kind in ("payment", "refund"):
        return Categorized(txn, txn.kind.title(), "shared", False)
    haystack = f"{txn.merchant} {txn.description}".upper()
    for keyword, category, owner, glow in (rules or DEFAULT_RULES):
        if keyword.upper() in haystack:
            return Categorized(txn, category, owner, glow)
    return Categorized(txn, "Uncategorized", "shared", False)


def categorize_all(
    transactions: list[Transaction],
    rules: list[tuple[str, str, str, bool]] | None = None,
) -> list[Categorized]:
    return [categorize(t, rules) for t in transactions]
