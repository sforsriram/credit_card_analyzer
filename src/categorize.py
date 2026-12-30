"""Categorize transactions with merchant rules.

Rules are (keyword, category, owner, business) tuples checked
against the cleaned merchant name and raw description, first
match wins. Owner is 'primary' / 'partner' / 'shared'; the
business flag marks charges for a household business.

DEFAULT_RULES below are generic merchants only. Personal,
local, or business-specific rules belong in
data/private/rules.py (gitignored, never committed) defining
PRIVATE_RULES in the same tuple format; see
data/private/rules.example.py. Private rules are checked first.
Unknown merchants land in 'Uncategorized' for the review queue.
"""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from pathlib import Path

from src.parser import Transaction

# (keyword, category, owner, business)
# Order matters: specific keywords before generic ones
# (e.g. AMAZON PRIME before AMAZON, UBER EATS before UBER).
DEFAULT_RULES: list[tuple[str, str, str, bool]] = [
    ('TRAVELERS', 'Insurance', 'shared', False),
    ('GEICO', 'Insurance', 'shared', False),
    ('PROGRESSIVE', 'Insurance', 'shared', False),
    ('STATE FARM', 'Insurance', 'shared', False),
    ('ALLSTATE', 'Insurance', 'shared', False),
    ('AT&T', 'Phone/Internet', 'shared', False),
    ('ATT*', 'Phone/Internet', 'shared', False),
    ('ATT BILL', 'Phone/Internet', 'shared', False),
    ('T-MOBILE', 'Phone/Internet', 'shared', False),
    ('VERIZON', 'Phone/Internet', 'shared', False),
    ('COMCAST', 'Phone/Internet', 'shared', False),
    ('XFINITY', 'Phone/Internet', 'shared', False),
    ('UDEMY', 'Work/Training', 'primary', False),
    ('COURSERA', 'Work/Training', 'primary', False),
    ('USPS', 'Taxes/Fees', 'shared', False),
    ('TRADER JOE', 'Groceries', 'shared', False),
    ('WHOLE FOODS', 'Groceries', 'shared', False),
    ('BJS WHOLESALE', 'Groceries', 'shared', False),
    ("BJ'S", 'Groceries', 'shared', False),
    ('SAFEWAY', 'Groceries', 'shared', False),
    ('COSTCO', 'Groceries', 'shared', False),
    ('WEGMANS', 'Groceries', 'shared', False),
    ('ACME', 'Groceries', 'shared', False),
    ('ALDI', 'Groceries', 'shared', False),
    ('GIANT', 'Groceries', 'shared', False),
    ('WM SUPERCENTER', 'Groceries', 'shared', False),
    ('UBER EATS', 'Dining', 'shared', False),
    ('DOORDASH', 'Dining', 'shared', False),
    ('GRUBHUB', 'Dining', 'shared', False),
    ('DUNKIN', 'Dining', 'shared', False),
    ('TACO BELL', 'Dining', 'shared', False),
    ('STARBUCKS', 'Dining', 'shared', False),
    ('PANERA', 'Dining', 'shared', False),
    ('CHIPOTLE', 'Dining', 'shared', False),
    ('SUBWAY', 'Dining', 'shared', False),
    ('MCDONALD', 'Dining', 'shared', False),
    ('DOMINO', 'Dining', 'shared', False),
    ('CRUMBL', 'Dining', 'shared', False),
    ('RESTAURANT', 'Dining', 'shared', False),
    ('TAQUERIA', 'Dining', 'shared', False),
    ('TRATTORIA', 'Dining', 'shared', False),
    ('PIZZA', 'Dining', 'shared', False),
    ('BUBBLE TEA', 'Dining', 'shared', False),
    ('BUBBLETEA', 'Dining', 'shared', False),
    ('TST*', 'Dining', 'shared', False),
    ('TST ', 'Dining', 'shared', False),
    ('EXPEDIA', 'Travel', 'shared', False),
    ('EMIRATES', 'Travel', 'shared', False),
    ('NORWEGIAN', 'Travel', 'shared', False),
    ('DOUBLETREE', 'Travel', 'shared', False),
    ('HILTON', 'Travel', 'shared', False),
    ('MARRIOTT', 'Travel', 'shared', False),
    ('KAYAK', 'Travel', 'shared', False),
    ('DUTY FREE', 'Travel', 'shared', False),
    ('UNITED AIR', 'Travel', 'shared', False),
    ('AMERICAN AIR', 'Travel', 'shared', False),
    ('DELTA AIR', 'Travel', 'shared', False),
    ('EZPASS', 'Transport/Tolls', 'shared', False),
    ('EZ PASS', 'Transport/Tolls', 'shared', False),
    ('LYFT', 'Transport/Tolls', 'shared', False),
    ('UBER', 'Transport/Tolls', 'shared', False),
    ('MAVIS', 'Vehicle', 'shared', False),
    ('PEP BOYS', 'Vehicle', 'shared', False),
    ('TESLA', 'Vehicle', 'primary', False),
    ('SUNOCO', 'Vehicle', 'shared', False),
    ('CITGO', 'Vehicle', 'shared', False),
    ('GULF OIL', 'Vehicle', 'shared', False),
    ('SHELL OIL', 'Vehicle', 'shared', False),
    ('ORTHODONTIC', 'Health', 'shared', False),
    ('OPTICAL', 'Health', 'shared', False),
    ('MINUTECLINIC', 'Health', 'shared', False),
    ('DENTAL', 'Health', 'shared', False),
    ('MED HOSPITAL', 'Health', 'shared', False),
    ('MED ORTHO', 'Health', 'shared', False),
    ('CVS', 'Health', 'shared', False),
    ('WALGREENS', 'Health', 'shared', False),
    ('NAIL', 'Personal Care', 'partner', False),
    ('LASH', 'Personal Care', 'partner', False),
    ('BARBER', 'Personal Care', 'shared', False),
    ('GREAT CLIPS', 'Personal Care', 'shared', False),
    ('LOWES', 'Home', 'shared', False),
    ('HOME DEPOT', 'Home', 'shared', False),
    ('REGAL', 'Entertainment', 'shared', False),
    ('AMAZON PRIME', 'Subscriptions', 'shared', False),
    ('NETFLIX', 'Subscriptions', 'shared', False),
    ('SPOTIFY', 'Subscriptions', 'shared', False),
    ('PEACOCK', 'Subscriptions', 'shared', False),
    ('PARAMOUNT+', 'Subscriptions', 'shared', False),
    ('RING MULTI', 'Subscriptions', 'shared', False),
    ('HULU', 'Subscriptions', 'shared', False),
    ('DICKS SPORTING', 'Shopping', 'shared', False),
    ('AEROPOSTALE', 'Shopping', 'shared', False),
    ('ASICS', 'Shopping', 'shared', False),
    ('OLD NAVY', 'Shopping', 'shared', False),
    ('ROSS STORE', 'Shopping', 'shared', False),
    ('ROSS-SIMONS', 'Shopping', 'shared', False),
    ('TALBOTS', 'Shopping', 'shared', False),
    ('LULUS', 'Shopping', 'shared', False),
    ('MICHAELS', 'Shopping', 'shared', False),
    ('OFFICE SUPPLY', 'Shopping', 'shared', False),
    ('STAPLES', 'Shopping', 'shared', False),
    ('TEMU', 'Shopping', 'shared', False),
    ('SHAPERMINT', 'Shopping', 'shared', False),
    ('AMAZON', 'Shopping', 'shared', False),
    ('WALMART', 'Shopping', 'shared', False),
    ('TARGET', 'Shopping', 'shared', False),
    ('BEST BUY', 'Shopping', 'shared', False),
    ('PAYPAL', 'Shopping', 'shared', False),
]

PRIVATE_RULES_PATH = (
    Path(__file__).resolve().parent.parent
    / "data" / "private" / "rules.py"
)


def load_private_rules(path: Path | None = None):
    """Load PRIVATE_RULES from the gitignored private file, if any."""
    path = path or PRIVATE_RULES_PATH
    if not path.exists():
        return []
    spec = importlib.util.spec_from_file_location(
        "private_rules", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return list(getattr(module, "PRIVATE_RULES", []))


def load_rules():
    """Private rules first (they win), then generic defaults."""
    return load_private_rules() + DEFAULT_RULES


@dataclass
class Categorized:
    txn: Transaction
    category: str
    owner: str
    business: bool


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
    for keyword, category, owner, business in (
        rules if rules is not None else load_rules()
    ):
        if keyword.upper() in haystack:
            return Categorized(txn, category, owner, business)
    return Categorized(txn, "Uncategorized", "shared", False)


def categorize_all(
    transactions: list[Transaction],
    rules: list[tuple[str, str, str, bool]] | None = None,
) -> list[Categorized]:
    if rules is None:
        rules = load_rules()
    return [categorize(t, rules) for t in transactions]
