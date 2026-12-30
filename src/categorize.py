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
# Order matters: specific keywords before generic ones
# (e.g. AMAZON PRIME before AMAZON, UBER EATS before UBER,
# salon wholesalers before personal-care salon/nail rules).
DEFAULT_RULES: list[tuple[str, str, str, bool]] = [
    # Glow business suppliers/services (clearly business only;
    # personal nails/lashes below are NOT Glow)
    ("IS CLINICAL", "Glow Spa", "shared", True),
    ("SP SALON WHOLESALER", "Glow Spa", "shared", True),
    ("SALON WHOLESALER", "Glow Spa", "shared", True),
    ("GLOWNAR", "Glow Spa", "shared", True),
    ("BOOKER", "Glow Spa", "shared", True),
    ("MINDBODY", "Glow Spa", "shared", True),
    # Confirmed Glow merchants from review queue (Dec 30, 2026)
    ("GOTYOURBACK", "Glow Spa", "shared", True),
    ("HYDRADERM", "Glow Spa", "shared", True),
    ("DLX FOR SMALLBUSINESS", "Glow Spa", "shared", True),
    ("PDO MAX", "Glow Spa", "shared", True),
    ("PIVYT", "Glow Spa", "shared", True),  # website redesign
    # Insurance
    ("TRAVELERS", "Insurance", "shared", False),
    ("GEICO", "Insurance", "shared", False),
    ("PROGRESSIVE", "Insurance", "shared", False),
    ("STATE FARM", "Insurance", "shared", False),
    ("ALLSTATE", "Insurance", "shared", False),
    # Phone / internet
    ("AT&T", "Phone/Internet", "shared", False),
    ("ATT*", "Phone/Internet", "shared", False),
    ("ATT BILL", "Phone/Internet", "shared", False),
    ("T-MOBILE", "Phone/Internet", "shared", False),
    ("VERIZON", "Phone/Internet", "shared", False),
    ("COMCAST", "Phone/Internet", "shared", False),
    ("XFINITY", "Phone/Internet", "shared", False),
    # Utilities
    ("CASELLA WASTE", "Utilities", "shared", False),
    ("WHITETAIL DISPOSAL", "Utilities", "shared", False),
    ("PECO", "Utilities", "shared", False),
    ("AQUA PA", "Utilities", "shared", False),
    # Kids / school
    ("SCHLPAY", "Kids/School", "shared", False),
    ("SCHOOLPAY", "Kids/School", "shared", False),
    ("INTO PREP", "Kids/School", "shared", False),
    # Work / training
    ("SCALED AGILE", "Work/Training", "sriram", False),
    ("OPENROUTER", "Work/Training", "sriram", False),
    ("UDEMY", "Work/Training", "sriram", False),
    ("COURSERA", "Work/Training", "sriram", False),
    # Taxes / government fees
    ("BERKHEIMER", "Taxes/Fees", "shared", False),
    ("OPC OF PA", "Taxes/Fees", "shared", False),
    ("BOROUGH OF", "Taxes/Fees", "shared", False),
    ("PA DRIVER", "Taxes/Fees", "shared", False),
    ("USPS", "Taxes/Fees", "shared", False),
    # Groceries (incl. South Asian markets)
    ("PRODUCE JUNCTION", "Groceries", "shared", False),
    ("APKA BAZAR", "Groceries", "shared", False),
    ("APNA BAZAR", "Groceries", "shared", False),
    ("STAR BAZAAR", "Groceries", "shared", False),
    ("BHAVANI", "Groceries", "shared", False),
    ("PATIDAR", "Groceries", "shared", False),
    ("ASIAN HALAL", "Groceries", "shared", False),
    ("KIMBERTON WHOLE", "Groceries", "shared", False),
    ("TRADER JOE", "Groceries", "shared", False),
    ("WHOLE FOODS", "Groceries", "shared", False),
    ("BJS WHOLESALE", "Groceries", "shared", False),
    ("BJ'S", "Groceries", "shared", False),
    ("COSTCO", "Groceries", "shared", False),
    ("WEGMANS", "Groceries", "shared", False),
    ("ACME", "Groceries", "shared", False),
    ("ALDI", "Groceries", "shared", False),
    ("GIANT", "Groceries", "shared", False),
    ("WM SUPERCENTER", "Groceries", "shared", False),
    ("THE FOODERY", "Groceries", "shared", False),
    # Alcohol
    ("WINE AND SPIRITS", "Alcohol", "shared", False),
    ("NAKEDWINES", "Alcohol", "shared", False),
    ("WINE GALLERY", "Alcohol", "shared", False),
    # Dining (delivery apps / specific before generic)
    ("UBER EATS", "Dining", "shared", False),
    ("DOORDASH", "Dining", "shared", False),
    ("GRUBHUB", "Dining", "shared", False),
    ("DUNKIN", "Dining", "shared", False),
    ("TACO BELL", "Dining", "shared", False),
    ("STARBUCKS", "Dining", "shared", False),
    ("PANERA", "Dining", "shared", False),
    ("CHIPOTLE", "Dining", "shared", False),
    ("SUBWAY", "Dining", "shared", False),
    ("MCDONALD", "Dining", "shared", False),
    ("DOMINO", "Dining", "shared", False),
    ("CRUMBL", "Dining", "shared", False),
    ("HONEST KITCHEN", "Dining", "shared", False),
    ("TAPHOUSE", "Dining", "shared", False),
    ("MADNESS OF", "Dining", "shared", False),
    ("BIRYANI", "Dining", "shared", False),
    ("RESTAURANT", "Dining", "shared", False),
    ("TAQUERIA", "Dining", "shared", False),
    ("TRATTORIA", "Dining", "shared", False),
    ("PIZZA", "Dining", "shared", False),
    ("PLAZA AZTECA", "Dining", "shared", False),
    ("SOUTH AVENUE INDIAN", "Dining", "shared", False),
    ("HAUS INDIAN", "Dining", "shared", False),
    ("BUBBLE TEA", "Dining", "shared", False),
    ("BUBBLETEA", "Dining", "shared", False),
    ("TST*", "Dining", "shared", False),
    ("TST ", "Dining", "shared", False),
    # Travel (booking/airlines/hotels before generic transport)
    ("EXPEDIA", "Travel", "shared", False),
    ("EMIRATES", "Travel", "shared", False),
    ("NORWEGIAN", "Travel", "shared", False),
    ("DOUBLETREE", "Travel", "shared", False),
    ("HILTON", "Travel", "shared", False),
    ("MARRIOTT", "Travel", "shared", False),
    ("KAYAK", "Travel", "shared", False),
    ("DUTY FREE", "Travel", "shared", False),
    ("AIRPORT TERMINAL", "Travel", "shared", False),
    ("UNITED AIR", "Travel", "shared", False),
    ("AMERICAN AIR", "Travel", "shared", False),
    ("DELTA AIR", "Travel", "shared", False),
    # Transport / tolls / transit
    ("EZPASS", "Transport/Tolls", "shared", False),
    ("EZ PASS", "Transport/Tolls", "shared", False),
    ("ROAD USER CHARGE", "Transport/Tolls", "shared", False),
    ("SEPTA", "Transport/Tolls", "shared", False),
    ("PATH TAPP", "Transport/Tolls", "shared", False),
    ("LYFT", "Transport/Tolls", "shared", False),
    ("UBER", "Transport/Tolls", "shared", False),
    # Vehicle (service, fuel)
    ("MAVIS", "Vehicle", "shared", False),
    ("PEP BOYS", "Vehicle", "shared", False),
    ("PIAZZA HONDA", "Vehicle", "shared", False),
    ("TESLA", "Vehicle", "sriram", False),
    ("SUNOCO", "Vehicle", "shared", False),
    ("CITGO", "Vehicle", "shared", False),
    ("GULF OIL", "Vehicle", "shared", False),
    ("SHELL OIL", "Vehicle", "shared", False),
    ("WAWA", "Vehicle", "shared", False),
    # Health
    ("ORTHODONTIC", "Health", "shared", False),
    ("VILLAGE OPTICAL", "Health", "shared", False),
    ("OPTICAL", "Health", "shared", False),
    ("HIMS AND HERS", "Health", "sriram", False),
    ("OPTIONS MEDICAL", "Health", "sriram", False),
    ("MINUTECLINIC", "Health", "shared", False),
    ("DENTAL", "Health", "shared", False),
    ("MED HOSPITAL", "Health", "shared", False),
    ("MED ORTHO", "Health", "shared", False),
    ("CVS", "Health", "shared", False),
    ("WALGREENS", "Health", "shared", False),
    ("VALLEYFORGEWMC", "Health", "shared", False),
    ("VALLEY FORGE WMC", "Health", "shared", False),
    # Personal care (personal, not Glow)
    ("AMAZING LASH", "Personal Care", "sangeetha", False),
    ("NAIL", "Personal Care", "sangeetha", False),
    ("LASH", "Personal Care", "sangeetha", False),
    ("BARBER", "Personal Care", "shared", False),
    ("GREAT CLIPS", "Personal Care", "shared", False),
    # Home
    ("LOWES", "Home", "shared", False),
    ("HOME DEPOT", "Home", "shared", False),
    ("ACE OF", "Home", "shared", False),
    # Tiny review-queue leftovers moved to Home per Sriram (Dec 30, 2026)
    ("PP*APPLE.COM", "Home", "shared", False),
    ("METAPAY", "Home", "shared", False),
    ("MEMBERSHIP FEE", "Home", "shared", False),
    # Donations
    ("TEMPLE", "Donations", "shared", False),
    # Entertainment
    ("MAJESTIC MIDWAYS", "Entertainment", "shared", False),
    ("REG KING", "Entertainment", "shared", False),
    ("REG DOWNINGTOWN", "Entertainment", "shared", False),
    ("REGAL", "Entertainment", "shared", False),
    # Confirmed personal family/leisure from review queue (Dec 30, 2026)
    ("RAZ AMETHYST", "Entertainment", "shared", False),
    ("SQ LLC KING", "Entertainment", "shared", False),
    ("SQ AVENUE PA", "Entertainment", "shared", False),
    ("GARAGE KING", "Entertainment", "shared", False),
    ("SP KS OUTLET", "Entertainment", "shared", False),
    ("FH* CAPITOL RIVER", "Entertainment", "shared", False),
    ("FH CAPITOL RIVER", "Entertainment", "shared", False),
    ("SQ HUT", "Entertainment", "shared", False),
    ("SP HOLLANDRIDGEFARMS", "Entertainment", "shared", False),
    ("HOLLANDRIDGE FARMS", "Entertainment", "shared", False),
    ("SULEKHA", "Entertainment", "shared", False),
    ("SQ GARDEN", "Entertainment", "shared", False),
    ("JERSEY RESERVE", "Entertainment", "shared", False),
    ("TREEHOUSE", "Entertainment", "shared", False),
    ("HAMILTON STN", "Entertainment", "shared", False),
    ("QLT FOR HUMANI", "Entertainment", "shared", False),
    ("NYX CART", "Entertainment", "shared", False),
    # Subscriptions (specific before generic shopping)
    ("AMAZON PRIME", "Subscriptions", "shared", False),
    ("NETFLIX", "Subscriptions", "shared", False),
    ("SPOTIFY", "Subscriptions", "shared", False),
    ("PEACOCK", "Subscriptions", "shared", False),
    ("PARAMOUNT+", "Subscriptions", "shared", False),
    ("RING MULTI", "Subscriptions", "shared", False),
    ("HULU", "Subscriptions", "shared", False),
    # Shopping
    ("DICKS SPORTING", "Shopping", "shared", False),
    ("AEROPOSTALE", "Shopping", "shared", False),
    ("ASICS", "Shopping", "shared", False),
    ("OLD NAVY", "Shopping", "shared", False),
    ("ROSS STORE", "Shopping", "shared", False),
    ("ROSS-SIMONS", "Shopping", "shared", False),
    ("TALBOTS", "Shopping", "shared", False),
    ("LULUS", "Shopping", "shared", False),
    ("MICHAELS", "Shopping", "shared", False),
    ("STAPLES", "Shopping", "shared", False),
    ("TEMU", "Shopping", "shared", False),
    ("SHAPERMINT", "Shopping", "shared", False),
    ("AMAZON", "Shopping", "shared", False),
    ("WALMART", "Shopping", "shared", False),
    ("TARGET", "Shopping", "shared", False),
    ("BEST BUY", "Shopping", "shared", False),
    ("PAYPAL", "Shopping", "shared", False),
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
