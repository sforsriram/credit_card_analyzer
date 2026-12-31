"""Dash dashboard for the credit card analyzer.

Run locally:
    py app.py
Then open http://127.0.0.1:8050

Reads data/private/card1.csv + card2.csv when present (gitignored),
otherwise the committed sample data. Nothing leaves your machine.
"""

from __future__ import annotations

from pathlib import Path

import plotly.graph_objects as go
from dash import (
    ALL,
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
from src.mcp_tools import (
    search_transactions_tool,
    spend_by_category_tool,
    top_merchants_tool,
)
from src.parser import load_all

try:  # Dash 4.3+; older versions run without MCP tools.
    from dash.mcp import mcp_enabled
except ImportError:  # pragma: no cover
    def mcp_enabled(*_args, **_kwargs):
        def wrap(func):
            return func

        return wrap

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / "data" / "private"
GREEN = "#2ee6a8"
TEAL = "#14b8a6"
BLUE = "#38bdf8"
BG = "#041a17"
PANEL = "#0b2e2a"
GREY = "#8fb8ad"
PALETTE = [
    "#2ee6a8", "#14b8a6", "#38bdf8", "#a3e635",
    "#facc15", "#fb923c", "#f472b6", "#a78bfa",
    "#34d399", "#22d3ee", "#f87171", "#e879f9",
]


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


MONTHS = sorted({i.txn.month for i in ITEMS})


# Local MCP tools (read-only). Served at /_mcp when the app
# runs; see README. Local only: Dash provides no auth here,
# so never expose this server beyond your own machine.
@mcp_enabled(name="spend_by_category", expose_docstring=True)
def mcp_spend_by_category(month: str = "") -> list:
    """Purchase spend per category, biggest first.

    Optional month as YYYY-MM; empty means all months.
    Returns category, amount, transactions, and pct.
    """
    return spend_by_category_tool(ITEMS, month=month)


@mcp_enabled(name="top_merchants", expose_docstring=True)
def mcp_top_merchants(limit: int = 15, category: str = "") -> list:
    """Top merchants by purchase spend, biggest first.

    Optional exact category filter; empty means all.
    Returns merchant, amount, and transactions.
    """
    return top_merchants_tool(ITEMS, limit=limit, category=category)


@mcp_enabled(name="search_transactions", expose_docstring=True)
def mcp_search_transactions(
    query: str = "",
    category: str = "",
    month: str = "",
    limit: int = 25,
) -> list:
    """Search purchases, newest first.

    Query partially matches merchant, category, or
    description, case-insensitive. Optional exact category
    and YYYY-MM month filters combine with AND.
    Returns date, merchant, category, amount, and card.
    """
    return search_transactions_tool(
        ITEMS,
        query=query,
        category=category,
        month=month,
        limit=limit,
    )


def monthly_series(kind=None, business_only=False, count=False):
    """One value per month, for KPI sparklines."""
    values = []
    for month in MONTHS:
        rows = [
            i for i in ITEMS
            if i.txn.month == month
            and (kind is None or i.txn.kind == kind)
            and (not business_only or i.business)
        ]
        if count:
            values.append(len(rows))
        elif kind == "payment":
            values.append(sum(-i.txn.amount for i in rows))
        else:
            values.append(sum(i.txn.amount for i in rows))
    return values


def sparkline(values, color=GREEN):
    fig = go.Figure(
        go.Scatter(
            x=MONTHS[: len(values)],
            y=values,
            mode="lines",
            line=dict(color=color, width=2, shape="spline"),
            fill="tozeroy",
            fillcolor="rgba(46, 230, 168, 0.18)",
            hoverinfo="skip",
        )
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=0, r=0, t=2, b=0),
        height=36,
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        showlegend=False,
    )
    return dcc.Graph(
        figure=fig,
        config={"displayModeBar": False, "staticPlot": True},
        className="sparkline",
    )


def kpi(label: str, value: str, series=None, color=GREEN) -> html.Div:
    children = [
        html.Div(label, className="kpi-label"),
        html.Div(value, className="kpi-value"),
    ]
    if series:
        children.append(sparkline(series, color))
    return html.Div(children, className="kpi-card")


def panel(title: str, child, section_id=None) -> html.Div:
    props = {"className": "panel"}
    if section_id:
        props["id"] = section_id
    return html.Div([html.H3(title), child], **props)


def sidebar() -> html.Div:
    links = [
        ("Overview", "#overview"),
        ("Categories", "#categories"),
        ("Merchants", "#merchants"),
        ("Transactions", "#transactions"),
        ("Review queue", "#review-queue"),
    ]
    return html.Div(
        [
            html.Div("◈", className="brand-mark"),
            html.Div("Card Analyzer", className="brand-name"),
            html.Div(
                "Spend, at a glance",
                className="brand-sub",
            ),
            html.Nav(
                [
                    html.A(label, href=href, className="nav-link")
                    for label, href in links
                ],
                className="nav",
            ),
            html.Div(
                "Local data only — nothing leaves "
                "this machine.",
                className="sidebar-foot",
            ),
        ],
        className="sidebar",
    )


def category_colors(cats):
    """Stable color per category, shared by both panels."""
    return {
        cat["category"]: PALETTE[idx % len(PALETTE)]
        for idx, cat in enumerate(cats)
    }


def grouped_categories(limit=10):
    """Top categories plus one grouped remainder row."""
    cats = spend_by_category(ITEMS)
    if len(cats) <= limit:
        return cats
    rest = cats[limit:]
    amount = sum(c["amount"] for c in rest)
    total = sum(c["amount"] for c in cats)
    return cats[:limit] + [{
        "category": f"Other ({len(rest)})",
        "amount": round(amount, 2),
        "transactions": sum(c["transactions"] for c in rest),
        "pct": round(amount / total * 100, 1) if total else 0.0,
    }]


def category_share_panel():
    """Ranked share list: every category, exact $ and %.

    Rows are buttons, so small categories stay readable and
    still set the category filter when clicked.
    """
    cats = spend_by_category(ITEMS)
    colors = category_colors(cats)
    largest = max((c["pct"] for c in cats), default=0) or 1
    # Inline styles, not only stylesheet classes: a cached
    # stylesheet must not collapse rows into default buttons.
    row_style = {
        "display": "grid",
        "gridTemplateColumns":
            "10px minmax(110px, 1fr) 1.2fr 76px 52px",
        "alignItems": "center",
        "gap": "10px",
        "width": "100%",
        "padding": "6px 8px",
        "background": "transparent",
        "border": "0",
        "borderRadius": "10px",
        "color": "#e6fff5",
        "font": "inherit",
        "fontSize": "0.92rem",
        "textAlign": "left",
        "cursor": "pointer",
        "appearance": "none",
    }
    rows = []
    for cat in cats:
        color = colors[cat["category"]]
        rows.append(html.Button(
            [
                html.Span(
                    className="share-dot",
                    style={
                        "backgroundColor": color,
                        "width": "10px",
                        "height": "10px",
                        "borderRadius": "50%",
                        "display": "block",
                    },
                ),
                html.Span(
                    cat["category"],
                    className="share-name",
                    style={
                        "whiteSpace": "nowrap",
                        "overflow": "hidden",
                        "textOverflow": "ellipsis",
                    },
                ),
                html.Span(
                    html.Span(
                        className="share-fill",
                        style={
                            "width":
                                f"{cat['pct'] / largest * 100:.1f}%",
                            "backgroundColor": color,
                            "display": "block",
                            "height": "100%",
                            "borderRadius": "999px",
                            "minWidth": "3px",
                        },
                    ),
                    className="share-track",
                    style={
                        "display": "block",
                        "height": "8px",
                        "borderRadius": "999px",
                        "background":
                            "rgba(143, 184, 173, 0.16)",
                        "overflow": "hidden",
                    },
                ),
                html.Span(
                    f"${cat['amount']:,.0f}",
                    className="share-amount",
                    style={"textAlign": "right"},
                ),
                html.Span(
                    f"{cat['pct']:.1f}%",
                    className="share-pct",
                    style={
                        "textAlign": "right",
                        "color": "#8fb8ad",
                    },
                ),
            ],
            id={"type": "category-share-row",
                "index": cat["category"]},
            n_clicks=0,
            className="share-row",
            style=row_style,
            title=f"Filter to {cat['category']}",
        ))
    return html.Div(
        rows,
        className="share-grid",
        style={
            "display": "grid",
            "gridTemplateColumns":
                "repeat(auto-fit, minmax(340px, 1fr))",
            "gap": "2px 28px",
        },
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


def style_fig(fig, height=320):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color=GREY,
        font_family="system-ui, sans-serif",
        margin=dict(l=48, r=16, t=24, b=36),
        height=height,
        legend=dict(orientation="h", y=1.12),
        xaxis=dict(gridcolor="rgba(143,184,173,0.12)"),
        yaxis=dict(gridcolor="rgba(143,184,173,0.12)"),
    )
    return fig


try:  # enable_mcp needs Dash 4.3+.
    app = Dash(__name__, enable_mcp=True)
except TypeError:  # pragma: no cover
    app = Dash(__name__)
app.title = "Credit Card Analyzer"
app.layout = html.Div(
    [
        sidebar(),
        html.Main(
            [
                html.Div(
                    [
                        html.H1("Overview"),
                        html.Div(
                            "Where the money went, "
                            "what is recurring, and "
                            "what still needs a rule.",
                            className="subtitle",
                        ),
                    ],
                    className="page-head",
                    id="overview",
                ),
                html.Div(
                    [
                        kpi(
                            "Overall total spend",
                            f"${TOTAL_SPEND:,.0f}",
                            monthly_series("purchase"),
                        ),
                        kpi(
                            "Payments",
                            f"${PAYMENTS:,.0f}",
                            monthly_series("payment"),
                            BLUE,
                        ),
                        kpi(
                            "Interest paid",
                            f"${INTEREST:,.0f}",
                            monthly_series("interest"),
                            "#fb923c",
                        ),
                        kpi(
                            "Business spend",
                            f"${BUSINESS_SPEND:,.0f}",
                            monthly_series(
                                "purchase", business_only=True
                            ),
                            TEAL,
                        ),
                        kpi(
                            "Transactions",
                            f"{len(ITEMS)}",
                            monthly_series(count=True),
                            "#a3e635",
                        ),
                    ],
                    className="kpi-row",
                ),
                html.Div(
                    [
                        panel(
                            "Monthly trend",
                            dcc.Graph(
                                id="monthly-trend",
                                config={
                                    "displayModeBar": False
                                },
                            ),
                        ),
                        panel(
                            "Spend by category",
                            dcc.Graph(
                                id="category-bars",
                                config={
                                    "displayModeBar": False
                                },
                            ),
                            section_id="categories",
                        ),
                    ],
                    className="grid-hero",
                ),
                panel(
                    "Category share of spend"
                    " \u2014 click a row to filter",
                    category_share_panel(),
                ),
                html.Div(
                    [
                        panel(
                            "Top merchants",
                            dcc.Graph(
                                id="top-merchants",
                                config={
                                    "displayModeBar": False
                                },
                            ),
                            section_id="merchants",
                        ),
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
                                className=(
                                    "kpi-row filtered-kpis"
                                ),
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
                    section_id="transactions",
                ),
                panel(
                    "Review queue — uncategorized merchants",
                    html.Div(
                        [
                            html.Div(
                                "Biggest first. Add a rule "
                                "for the top merchant in "
                                "src/categorize.py, re-run, "
                                "repeat until this list "
                                "is small.",
                                className="hint",
                            ),
                            html.Div(
                                id="review-queue-table",
                                className="table-scroll",
                            ),
                        ]
                    ),
                    section_id="review-queue",
                ),
                html.Div(
                    "Use the filter bar above the "
                    "transactions table (category, search, "
                    "month, card — they combine), or click "
                    "a category, a top-merchant bar, or a "
                    "month on the trend and the matching "
                    "filter is set for you. Category filter "
                    "also filters top merchants.",
                    className="hint",
                ),
            ],
            className="page",
        ),
    ],
    className="shell",
)


@app.callback(
    Output("category-bars", "figure"),
    Input("category-bars", "id"),
)
def category_bars(_):
    """Horizontal bars: top 10 categories plus grouped rest."""
    cats = grouped_categories(limit=10)
    colors = category_colors(spend_by_category(ITEMS))
    fig = go.Figure(go.Bar(
        x=[c["amount"] for c in cats],
        y=[c["category"] for c in cats],
        orientation="h",
        marker=dict(
            color=[colors.get(c["category"], "#64748b")
                   for c in cats],
        ),
        text=[f"${c['amount']:,.0f} \u00b7 {c['pct']:.1f}%"
              for c in cats],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}<br>$%{x:,.0f}<extra></extra>",
    ))
    fig.update_layout(
        yaxis=dict(autorange="reversed", automargin=True),
        xaxis=dict(visible=False),
        showlegend=False,
    )
    fig = style_fig(fig, height=340)
    fig.update_layout(margin=dict(l=8, r=104, t=8, b=8))
    return fig


@app.callback(
    Output("monthly-trend", "figure"),
    Input("monthly-trend", "id"),
)
def monthly_fig(_):
    trend = monthly_trend(ITEMS)
    months = [r["month"] for r in trend]
    fig = go.Figure()
    fig.add_scatter(
        x=months,
        y=[r["charges"] for r in trend],
        name="Charges",
        mode="lines+markers",
        line=dict(color=GREEN, width=3, shape="spline"),
        fill="tozeroy",
        fillcolor="rgba(46, 230, 168, 0.20)",
    )
    fig.add_scatter(
        x=months,
        y=[r["payments"] for r in trend],
        name="Payments",
        mode="lines+markers",
        line=dict(color=BLUE, width=2, shape="spline"),
        fill="tozeroy",
        fillcolor="rgba(56, 189, 248, 0.12)",
    )
    fig.add_bar(
        x=months,
        y=[r["interest"] for r in trend],
        name="Interest",
        marker_color="#fb923c",
        opacity=0.85,
    )
    fig.update_layout(hovermode="x unified")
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
    # go.Bar (not px.bar) so an empty filtered list renders an
    # empty chart instead of raising in plotly.express.
    fig = go.Figure(go.Bar(
        x=[m["amount"] for m in merchants],
        y=[m["merchant"] for m in merchants],
        orientation="h",
        marker=dict(color=TEAL),
        text=[f"${m['amount']:,.0f}" for m in merchants],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}<br>$%{x:,.0f}<extra></extra>",
    ))
    if not merchants:
        fig.add_annotation(
            text="No merchants for this category",
            xref="paper", yref="paper", x=0.5, y=0.5,
            showarrow=False, font=dict(color=GREY),
        )
    fig.update_layout(
        yaxis=dict(autorange="reversed", automargin=True),
        xaxis=dict(visible=False),
        showlegend=False,
        bargap=0.32,
    )
    fig = style_fig(fig, height=430)
    fig.update_layout(margin=dict(l=8, r=76, t=8, b=8))
    return fig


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
                        html.Th("Trend"),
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
                            html.Td(
                                sparkline(
                                    [
                                        sum(
                                            i.txn.amount
                                            for i in CHARGES
                                            if i.txn.merchant
                                            == r["merchant"]
                                            and i.txn.month
                                            == month
                                        )
                                        for month in MONTHS
                                    ],
                                    TEAL,
                                ),
                                className="spark-cell",
                            ),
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
    Input("category-bars", "clickData"),
    Input("top-merchants", "clickData"),
    Input("monthly-trend", "clickData"),
    prevent_initial_call=True,
)
def chart_click_sets_filter(
    bars_click, merchant_click, month_click
):
    """Chart clicks set the matching filter-bar control."""
    trigger = ctx.triggered_id
    if trigger == "category-bars" and bars_click:
        category = bars_click["points"][0]["y"]
        if category.startswith("Other ("):
            return no_update, no_update, no_update
        return category, no_update, no_update
    if trigger == "top-merchants" and merchant_click:
        return no_update, merchant_click["points"][0]["y"], no_update
    if trigger == "monthly-trend" and month_click:
        month = str(month_click["points"][0]["x"])[:7]
        return no_update, no_update, month
    return no_update, no_update, no_update


@app.callback(
    Output("filter-category", "value", allow_duplicate=True),
    Input({"type": "category-share-row", "index": ALL},
          "n_clicks"),
    prevent_initial_call=True,
)
def share_row_sets_filter(clicks):
    if not any(clicks or []):
        return no_update
    return ctx.triggered_id["index"]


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
    # Local only: the MCP endpoint has no auth.
    app.run(debug=True, host="127.0.0.1", port=8050)
