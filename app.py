"""Dash dashboard for the credit card analyzer.

Run locally:
    py app.py
Then open http://127.0.0.1:8050

Reads data/private/card1.csv + card2.csv when present (gitignored),
otherwise the committed sample data. Nothing leaves your machine.
"""

from __future__ import annotations

from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
from dash import (
    Dash,
    Input,
    Output,
    State,
    ctx,
    dcc,
    html,
    no_update,
)

from src.analyze import (
    filter_items,
    filtered_summary,
    monthly_trend,
    recurring_charges,
    review_queue,
    spend_by_category,
    top_merchants,
)
from src.categorize import categorize_all
from src.parser import load_all

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / "data" / "private"
GREEN = "#00e676"
BLUE = "#4da3ff"
BG = "#0a0e14"
PANEL = "#121822"
GREY = "#8b98a9"


def load_items():
    files = {}
    for label, name in [("Card 1", "card1.csv"), ("Card 2", "card2.csv")]:
        private = PRIVATE / name
        files[label] = (
            private if private.exists()
            else ROOT / "data" / f"sample_{name}"
        )
    return categorize_all(load_all(files))


ITEMS = load_items()
CHARGES = [i for i in ITEMS if i.txn.kind == "purchase"]
INTEREST = sum(i.txn.amount for i in ITEMS if i.txn.kind == "interest")
PAYMENTS = sum(-i.txn.amount for i in ITEMS if i.txn.kind == "payment")
TOTAL_SPEND = sum(i.txn.amount for i in CHARGES)
BUSINESS_SPEND = sum(i.txn.amount for i in CHARGES if i.business)


def kpi(label: str, value: str) -> html.Div:
    return html.Div(
        [
            html.Div(label, className="kpi-label"),
            html.Div(value, className="kpi-value"),
        ],
        className="kpi-card",
    )


def panel(title: str, child) -> html.Div:
    return html.Div(
        [html.H3(title), child], className="panel"
    )


def _options(values, all_label):
    return [{"label": all_label, "value": ""}] + [
        {"label": v, "value": v} for v in values
    ]


CATEGORY_OPTIONS = _options(
    [c["category"] for c in spend_by_category(ITEMS)],
    "All categories",
)
MONTH_OPTIONS = _options(
    sorted({i.txn.month for i in CHARGES}, reverse=True),
    "All months",
)
CARD_OPTIONS = _options(
    sorted({i.txn.card for i in CHARGES if i.txn.card}),
    "All cards",
)


def filter_bar() -> html.Div:
    """Dropdowns + search above the transactions table.

    Filters combine (AND). Chart clicks set the matching
    filter, so the bar always shows what is filtering.
    """
    return html.Div(
        [
            dcc.Dropdown(
                id="filter-category",
                options=CATEGORY_OPTIONS,
                value="",
                clearable=False,
                searchable=True,
                placeholder="All categories",
                className="filter-dropdown",
            ),
            dcc.Input(
                id="filter-search",
                type="text",
                value="",
                placeholder="Search merchant or category…",
                debounce=False,
                className="filter-search",
            ),
            dcc.Dropdown(
                id="filter-month",
                options=MONTH_OPTIONS,
                value="",
                clearable=False,
                searchable=True,
                placeholder="All months",
                className="filter-dropdown",
            ),
            dcc.Dropdown(
                id="filter-card",
                options=CARD_OPTIONS,
                value="",
                clearable=False,
                searchable=False,
                placeholder="All cards",
                className="filter-dropdown",
            ),
            html.Button(
                "Clear filters",
                id="filter-clear",
                n_clicks=0,
                className="filter-clear",
            ),
        ],
        className="filter-bar",
    )


def style_fig(fig):
    fig.update_layout(
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font_color=GREY,
        margin=dict(l=40, r=20, t=30, b=40),
        height=320,
    )
    return fig


app = Dash(__name__)
app.title = "Credit Card Analyzer"
app.layout = html.Div(
    [
        html.H1("💳 Credit Card Analyzer"),
        html.Div(
            [
                kpi("Overall total spend", f"${TOTAL_SPEND:,.0f}"),
                kpi("Payments", f"${PAYMENTS:,.0f}"),
                kpi("Interest paid", f"${INTEREST:,.0f}"),
                kpi("Business spend", f"${BUSINESS_SPEND:,.0f}"),
                kpi("Transactions", f"{len(ITEMS)}"),
            ],
            className="kpi-row",
        ),
        html.Div(
            [
                panel(
                    "Spend by category",
                    dcc.Graph(id="category-donut"),
                ),
                panel(
                    "Monthly charges vs payments",
                    dcc.Graph(id="monthly-trend"),
                ),
            ],
            className="grid-2",
        ),
        html.Div(
            [
                panel("Top merchants", dcc.Graph(id="top-merchants")),
                panel(
                    "Recurring / subscriptions",
                    html.Div(id="recurring-table"),
                ),
            ],
            className="grid-2",
        ),
        panel(
            "Transactions (drill-down)",
            html.Div(
                [
                    html.Div(
                        id="filtered-kpis",
                        className="kpi-row filtered-kpis",
                    ),
                    filter_bar(),
                    html.Div(
                        id="drilldown-summary",
                        className="drilldown-summary",
                    ),
                    html.Div(
                        id="drilldown-table",
                        className="table-scroll",
                    ),
                ]
            ),
        ),
        panel(
            "Review queue — uncategorized merchants",
            html.Div(
                [
                    html.Div(
                        "Biggest first. Add a rule for the top "
                        "merchant in src/categorize.py, re-run, "
                        "repeat until this list is small.",
                        className="hint",
                    ),
                    html.Div(
                        id="review-queue-table",
                        className="table-scroll",
                    ),
                ]
            ),
        ),
        html.Div(
            "Use the filter bar above the transactions table "
            "(category, search, month, card — they combine), "
            "or click a donut category, a top-merchant bar, "
            "or a monthly bar and the matching filter is set "
            "for you. Category filter also filters top "
            "merchants.",
            className="hint",
        ),
    ],
    className="page",
)


@app.callback(
    Output("category-donut", "figure"),
    Input("category-donut", "id"),
)
def category_donut(_):
    cats = spend_by_category(ITEMS)
    fig = px.pie(
        names=[c["category"] for c in cats],
        values=[c["amount"] for c in cats],
        hole=0.55,
        color_discrete_sequence=[
            GREEN, BLUE, "#ffd54d", "#ff8a65", "#ba68c8", "#4db6ac",
        ],
    )
    return style_fig(fig)


@app.callback(
    Output("monthly-trend", "figure"),
    Input("monthly-trend", "id"),
)
def monthly_fig(_):
    trend = monthly_trend(ITEMS)
    fig = go.Figure()
    fig.add_bar(
        x=[r["month"] for r in trend],
        y=[r["charges"] for r in trend],
        name="Charges",
        marker_color=GREEN,
    )
    fig.add_bar(
        x=[r["month"] for r in trend],
        y=[r["payments"] for r in trend],
        name="Payments",
        marker_color=BLUE,
    )
    fig.add_bar(
        x=[r["month"] for r in trend],
        y=[r["interest"] for r in trend],
        name="Interest",
        marker_color="#ff8a65",
    )
    fig.update_layout(barmode="group")
    return style_fig(fig)


@app.callback(
    Output("top-merchants", "figure"),
    Input("filter-category", "value"),
)
def merchants_fig(category):
    items = ITEMS
    if category:
        items = [i for i in ITEMS if i.category == category]
    merchants = top_merchants(items, limit=10)
    fig = px.bar(
        x=[m["amount"] for m in merchants],
        y=[m["merchant"] for m in merchants],
        orientation="h",
        color_discrete_sequence=[GREEN],
    )
    fig.update_layout(yaxis=dict(autorange="reversed"))
    return style_fig(fig)


@app.callback(
    Output("recurring-table", "children"),
    Input("recurring-table", "id"),
)
def recurring_table(_):
    rows = recurring_charges(ITEMS)
    if not rows:
        return html.Div("No recurring charges detected.")
    return html.Table(
        [
            html.Thead(
                html.Tr(
                    [
                        html.Th("Merchant"),
                        html.Th("Avg"),
                        html.Th("Months"),
                        html.Th("Total"),
                    ]
                )
            ),
            html.Tbody(
                [
                    html.Tr(
                        [
                            html.Td(r["merchant"]),
                            html.Td(f"${r['avg_amount']:,.2f}"),
                            html.Td(r["months_seen"]),
                            html.Td(f"${r['total']:,.0f}"),
                        ]
                    )
                    for r in rows
                ]
            ),
        ],
        className="data-table",
    )


def _data_table(headers, rows):
    return html.Table(
        [
            html.Thead(
                html.Tr([html.Th(h) for h in headers])
            ),
            html.Tbody(
                [
                    html.Tr([html.Td(cell) for cell in row])
                    for row in rows
                ]
            ),
        ],
        className="data-table",
    )


@app.callback(
    Output("filter-category", "value", allow_duplicate=True),
    Output("filter-search", "value", allow_duplicate=True),
    Output("filter-month", "value", allow_duplicate=True),
    Input("category-donut", "clickData"),
    Input("top-merchants", "clickData"),
    Input("monthly-trend", "clickData"),
    prevent_initial_call=True,
)
def chart_click_sets_filter(donut_click, merchant_click, month_click):
    """Chart clicks set the matching filter-bar control."""
    trigger = ctx.triggered_id
    if trigger == "category-donut" and donut_click:
        return donut_click["points"][0]["label"], no_update, no_update
    if trigger == "top-merchants" and merchant_click:
        return no_update, merchant_click["points"][0]["y"], no_update
    if trigger == "monthly-trend" and month_click:
        month = str(month_click["points"][0]["x"])[:7]
        return no_update, no_update, month
    return no_update, no_update, no_update


@app.callback(
    Output("filter-category", "value", allow_duplicate=True),
    Output("filter-search", "value", allow_duplicate=True),
    Output("filter-month", "value", allow_duplicate=True),
    Output("filter-card", "value", allow_duplicate=True),
    Input("filter-clear", "n_clicks"),
    prevent_initial_call=True,
)
def clear_filters(_clicks):
    return "", "", "", ""


@app.callback(
    Output("filtered-kpis", "children"),
    Output("drilldown-summary", "children"),
    Output("drilldown-table", "children"),
    Input("filter-category", "value"),
    Input("filter-search", "value"),
    Input("filter-month", "value"),
    Input("filter-card", "value"),
)
def drilldown(category, search, month, card):
    """Purchases matching every active filter (AND)."""
    items = filter_items(
        ITEMS,
        category=category or None,
        month=month or None,
        card=card or None,
        search=search or None,
    )
    active = []
    if category:
        active.append(f"Category: {category}")
    if search and search.strip():
        active.append(f'Search: "{search.strip()}"')
    if month:
        active.append(f"Month: {month}")
    if card:
        active.append(f"Card: {card}")
    label = " + ".join(active) if active else "All purchases"
    total = sum(i.txn.amount for i in items)
    stats = filtered_summary(items, TOTAL_SPEND)
    kpis = [
        kpi("Filtered spend", f"${stats['spend']:,.0f}"),
        kpi("Filtered txns", f"{stats['transactions']}"),
        kpi(
            "Avg transaction",
            f"${stats['avg_transaction']:,.2f}",
        ),
        kpi("% of total spend", f"{stats['pct_of_total']:.1f}%"),
        kpi(
            "Top merchant (filtered)",
            stats["top_merchant"],
        ),
    ]
    summary = (
        f"{label} — {len(items)} transactions, "
        f"${total:,.2f} total"
    )
    if not items:
        return kpis, summary, html.Div(
            "No matching purchases. Try clearing a filter."
        )
    rows = [
        [
            i.txn.date.isoformat(),
            i.txn.merchant,
            i.category,
            i.txn.card,
            f"${i.txn.amount:,.2f}",
        ]
        for i in items[:100]
    ]
    table = _data_table(
        ["Date", "Merchant", "Category", "Card", "Amount"],
        rows,
    )
    if len(items) > 100:
        summary += " (showing newest 100)"
    return kpis, summary, table


@app.callback(
    Output("review-queue-table", "children"),
    Input("review-queue-table", "id"),
)
def review_queue_table(_):
    rows = review_queue(ITEMS)
    if not rows:
        return html.Div(
            "Nothing uncategorized. Every purchase has a rule."
        )
    total = sum(r["amount"] for r in rows)
    return html.Div(
        [
            html.Div(
                f"{len(rows)} merchants, ${total:,.2f} "
                "uncategorized spend shown.",
                className="drilldown-summary",
            ),
            _data_table(
                ["Merchant", "Total", "Txns", "Last seen"],
                [
                    [
                        r["merchant"],
                        f"${r['amount']:,.2f}",
                        r["transactions"],
                        r["last_date"],
                    ]
                    for r in rows
                ],
            ),
        ]
    )


if __name__ == "__main__":
    app.run(debug=True)
