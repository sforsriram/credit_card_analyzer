"""Example private rules — copy this file to rules.py in this
folder and edit. rules.py is gitignored: personal, local, and
business merchants live there, never in the public repo.

Each rule: (keyword, category, owner, business)
  keyword  matched case-insensitively in merchant/description
  owner    'primary', 'partner', or 'shared'
  business True flags household-business charges
Private rules are checked before the generic defaults, so
specific keywords should come before generic ones.
"""

PRIVATE_RULES = [
    ("EXAMPLE WHOLESALER", "Business", "shared", True),
    ("EXAMPLE LOCAL MARKET", "Groceries", "shared", False),
    ("EXAMPLE CLINIC", "Health", "primary", False),
]
