"""Parse Citi statement CSV exports into normalized transactions.

Citi CSV format (verified against real exports, Dec 2026):
    Status, Date, Description, Debit, Credit
    Cleared, 12/24/2026, PRODUCE JUNCTION PHOEN MONT CLARE PA, 22.00,
    Cleared, 12/20/2026, PAYMENT THANK YOU,, -4000.00

Debit = charge (positive), Credit = payment/refund (negative).
Real files live in data/private/ and are gitignored; only invented
sample data is committed.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path


@dataclass
class Transaction:
    date: date
    description: str
    merchant: str
    amount: float  # positive = charge, negative = payment/refund
    card: str = ""
    kind: str = "purchase"  # purchase / payment / interest / fee / refund

    @property
    def month(self) -> str:
        return self.date.strftime("%Y-%m")

    @property
    def is_charge(self) -> bool:
        return self.kind in ("purchase", "interest", "fee")


def clean_merchant(description: str) -> str:
    """Normalize an ugly statement description to a readable merchant.

    'AMAZON PRIME*BF5CS67L3 8882804331 WA null XXXXXXXXXXXX7092'
        -> 'AMAZON PRIME'
    'LYFT *1 RIDE 12-23 SAN FRANCISCO CA null XXXXXXXXXXXX5295'
        -> 'LYFT'
    """
    text = description.upper().strip()
    text = re.sub(r"X{6,}\d*", "", text)          # masked card numbers
    text = re.sub(r"\bNULL\b", "", text)
    text = re.sub(r"\*\S+", "", text)             # *CODE suffixes
    text = re.sub(r"\b\d{7,}\b", "", text)        # phone/reference numbers
    text = re.sub(r"\b\d{2}-\d{2}\b", "", text)   # embedded dates
    text = re.sub(r"\s+", " ", text).strip(" -")
    # Drop trailing city/state noise: keep first 3 words max for known
    # long descriptions, but never truncate short names.
    words = text.split()
    # Drop trailing state code and filler words
    if words and len(words[-1]) == 2 and words[-1].isalpha():
        words = words[:-1]
    words = [w for w in words if w not in ("RIDE",)]
    for city in ("SAN FRANCISCO", "PHOENIXVILLE", "MONT CLARE"):
        if city in " ".join(words):
            words = " ".join(words).split(city)[0].split()
    if len(words) > 3:
        words = words[:3]
    text = " ".join(words)
    return text.title() if text else description.title()


def classify(description: str, amount: float) -> str:
    upper = description.upper()
    if "INTEREST CHARGED" in upper:
        return "interest"
    if "FEE" in upper and amount > 0:
        return "fee"
    if amount < 0:
        if "PAYMENT" in upper or "AUTOPAY" in upper:
            return "payment"
        return "refund"
    return "purchase"


def load_citi_csv(path: str | Path, card: str = "") -> list[Transaction]:
    transactions: list[Transaction] = []
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            if not row.get("Date") or not row.get("Description"):
                continue
            debit = float(row["Debit"]) if row.get("Debit") else 0.0
            credit = float(row["Credit"]) if row.get("Credit") else 0.0
            amount = debit + credit
            description = row["Description"].strip()
            transactions.append(
                Transaction(
                    date=datetime.strptime(
                        row["Date"].strip(), "%m/%d/%Y"
                    ).date(),
                    description=description,
                    merchant=clean_merchant(description),
                    amount=amount,
                    card=card,
                    kind=classify(description, amount),
                )
            )
    return transactions


def dedupe(transactions: list[Transaction]) -> list[Transaction]:
    """Drop exact duplicates so overlapping imports are safe."""
    seen: set[tuple] = set()
    result: list[Transaction] = []
    for txn in transactions:
        key = (txn.date, txn.description, txn.amount, txn.card)
        if key not in seen:
            seen.add(key)
            result.append(txn)
    return result


def load_all(files: dict[str, str | Path]) -> list[Transaction]:
    """Load {card_label: csv_path} and return deduped, date-sorted."""
    all_txns: list[Transaction] = []
    for card, path in files.items():
        all_txns.extend(load_citi_csv(path, card=card))
    return sorted(dedupe(all_txns), key=lambda t: t.date)
