# Credit Card Analyzer

Analyze Citi statement CSV exports: where the money went, what's
leaking (subscriptions, interest), and payoff projection. Built to
untangle two household cards with commingled business charges.

## Run
    py -m pip install -r requirements.txt
    py app.py
Open http://127.0.0.1:8050

## Your data
Export CSVs from Citi (Status, Date, Description, Debit, Credit)
and save as data/private/card1.csv and data/private/card2.csv.
That folder is gitignored — real transactions never enter the repo.
Without private files, invented sample data is used.

## Tests
    py -m pytest tests/ -q

## Private merchant rules
Generic merchant rules ship in src/categorize.py. Personal,
local, or business-specific merchants go in
data/private/rules.py (gitignored) — copy
data/private/rules.example.py to rules.py and edit.
Private rules are checked before the defaults, so the
dashboard categorizes your real merchants without any of
them entering the public repo.
