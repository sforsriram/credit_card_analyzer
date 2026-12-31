# Credit Card Analyzer

Analyze credit-card statement CSV exports: where the money
went, what's leaking (subscriptions, interest), and payoff
projection across one or more cards.

## Run
    py -m pip install -r requirements.txt
    py app.py
Open http://127.0.0.1:8050

## Your data
Export statement CSVs (Status, Date, Description, Debit, Credit)
and save as data/private/card1.csv and data/private/card2.csv.
That folder is gitignored — real transactions never enter the repo.
Without private files, invented sample data is used.

## Tests
    py -m pytest tests/ -q

## Private merchant rules
Only widely-known generic merchant rules ship in
src/categorize.py. Any other merchants go in
data/private/rules.py (gitignored) — copy
data/private/rules.example.py to rules.py and edit.
Private rules are checked before the defaults, so the
dashboard categorizes your real merchants without any of
them entering the public repo.

## Local MCP tools (Dash 4.3+)
Running the app also serves read-only MCP tools at
http://127.0.0.1:8050/_mcp for a local AI client:
spend_by_category, top_merchants, search_transactions.
Point your client's MCP config at that URL while the
app is running.

Warning: Dash provides the MCP server, not auth.
Keep it local only — the app binds to 127.0.0.1.
Never expose this port beyond your own machine,
or anyone who can reach it can query your data.
