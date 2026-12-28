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
from dash import Dash, Input, Output, dcc, html

from src.analyze import (
    monthly_trend,
    recurring_charges,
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
GLOW_SPEND = sum(i.txn.amount for i in CHARGES if i.glow)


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
                kpi("Total spend", f"${TOTAL_SPEND:,.0f}"),
                kpi("Payments", f"${PAYMENTS:,.0f}"),
                kpi("Interest paid", f"${INTEREST:,.0f}"),
                kpi("Glow spend", f"${GLOW_SPEND:,.0f}"),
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
        html.Div(
            "Click a category in the donut to filter top merchants.",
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
    Input("category-donut", "clickData"),
)
def merchants_fig(click):
    items = ITEMS
    if click:
        category = click["points"][0]["label"]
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


if __name__ == "__main__":
    app.run(debug=True)
