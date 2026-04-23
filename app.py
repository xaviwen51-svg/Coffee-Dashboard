
from __future__ import annotations

import math
from pathlib import Path

import dash
from dash import Dash, Input, Output, dcc, html
import dash_bootstrap_components as dbc
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import country_converter as coco


APP_DIR = Path(__file__).resolve().parent
DATA_PATH = APP_DIR / "data" / "clean_coffee.csv"

BROWN = "#5B3A29"
ESPRESSO = "#3A2418"
LATTE = "#F2E6D8"
CARAMEL = "#B07A45"
MOCHA = "#7A4E2E"
CREAM = "#FBF7F2"
OLIVE = "#6C7A50"
ACCENT = "#D9B38C"

external_stylesheets = [
    dbc.themes.BOOTSTRAP,
    "https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css",
]

app = Dash(__name__, external_stylesheets=external_stylesheets, title="Coffee Supply Chain Dashboard")
server = app.server


def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH)
    df = df[df["Partner Country"] != "World"].copy()

    numeric_cols = ["Quantity", "Net Weight", "Trade Value", "Trade value (CIF)"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["Trade Value", "Net Weight"])
    df = df[df["Net Weight"] > 0].copy()

    df["price_per_kg"] = df["Trade Value"] / df["Net Weight"]
    df["share_pct"] = 100 * df["Trade Value"] / df["Trade Value"].sum()

    # Country name cleanup for continent matching
    continent_name_map = {
        "Bolivia (Plurinational State of)": "Bolivia",
        "Venezuela (Bolivarian Republic of)": "Venezuela",
        "Iran (Islamic Republic of)": "Iran",
        "United Republic of Tanzania": "Tanzania",
        "Viet Nam": "Vietnam",
        "Cabo Verde": "Cape Verde",
        "Czechia": "Czech Republic",
        "Türkiye": "Turkey",
        "Syrian Arab Republic": "Syria",
        "Lao People's Democratic Republic": "Laos",
        "Republic of Korea": "South Korea",
        "Democratic People's Republic of Korea": "North Korea",
        "Russian Federation": "Russia",
        "Eswatini": "Swaziland",
        "Côte d'Ivoire": "Ivory Coast",
        "Curaçao": "Curacao",
        "Réunion": "Reunion",
        "Taipei, Chinese": "Taiwan",
        "China, Hong Kong SAR": "Hong Kong",
        "China, Macao SAR": "Macao",
        "Palestine, State of": "Palestine",
        "Micronesia (Federated States of)": "Micronesia",
        "Moldova, Republic of": "Moldova",
        "North Macedonia": "Macedonia",
        "Bonaire, Sint Eustatius and Saba": "Bonaire",
    }

    def get_continent(country_name: str) -> str:
        lookup = continent_name_map.get(country_name, country_name)
        try:
            continent = coco.convert(names=lookup, to="continent")
        except Exception:
            continent = "not found"
        if continent in {"not found", ""}:
            return "Other / Unmapped"
        return continent

    df["Continent"] = df["Partner Country"].apply(get_continent)

    continent_short = {
        "Africa": "Africa",
        "Asia": "Asia",
        "Europe": "Europe",
        "North America": "North America",
        "South America": "South America",
        "Oceania": "Oceania",
        "Other / Unmapped": "Other / Unmapped",
    }
    df["Region"] = df["Continent"].map(continent_short).fillna("Other / Unmapped")

    weight_median = df["Net Weight"].median()
    price_median = df["price_per_kg"].median()
    complex_cut = df["price_per_kg"].quantile(0.90)

    def route_type(row) -> str:
        if row["price_per_kg"] >= complex_cut:
            return "Complex Route"
        if row["Net Weight"] >= weight_median and row["price_per_kg"] < price_median:
            return "Bulk Route"
        if row["Net Weight"] < weight_median and row["price_per_kg"] >= price_median:
            return "Specialty Route"
        return "Efficient Route"

    df["Route Type"] = df.apply(route_type, axis=1)

    for col in ["Trade Value", "Net Weight", "price_per_kg"]:
        cmin, cmax = df[col].min(), df[col].max()
        denom = (cmax - cmin) if cmax != cmin else 1
        df[f"{col}_norm"] = (df[col] - cmin) / denom

    df["Supplier Behavior Score"] = (
        0.40 * df["Trade Value_norm"]
        + 0.30 * df["Net Weight_norm"]
        + 0.30 * df["price_per_kg_norm"]
    )

    q25 = df["Supplier Behavior Score"].quantile(0.25)
    q75 = df["Supplier Behavior Score"].quantile(0.75)

    def behavior_tier(score: float) -> str:
        if score >= q75:
            return "High-Influence Suppliers"
        if score <= q25:
            return "Niche Suppliers"
        return "Mid-Tier Suppliers"

    df["Behavior Tier"] = df["Supplier Behavior Score"].apply(behavior_tier)
    return df


df = load_data()


def money(x: float) -> str:
    if x >= 1e9:
        return f"${x/1e9:.2f}B"
    if x >= 1e6:
        return f"${x/1e6:.1f}M"
    if x >= 1e3:
        return f"${x/1e3:.1f}K"
    return f"${x:,.0f}"


def weight_fmt(x: float) -> str:
    if x >= 1e9:
        return f"{x/1e9:.2f}B kg"
    if x >= 1e6:
        return f"{x/1e6:.1f}M kg"
    if x >= 1e3:
        return f"{x/1e3:.1f}K kg"
    return f"{x:,.0f} kg"


def hhi_score(frame: pd.DataFrame) -> float:
    shares = frame["Trade Value"] / frame["Trade Value"].sum()
    return float((shares.pow(2).sum()) * 10000)


def concentration_label(hhi: float) -> str:
    if hhi < 1000:
        return "Low concentration"
    if hhi < 1800:
        return "Moderate concentration"
    return "High concentration"


def top_share(frame: pd.DataFrame, n: int) -> float:
    total = frame["Trade Value"].sum()
    return float(100 * frame.nlargest(n, "Trade Value")["Trade Value"].sum() / total)


def common_layout(fig, title: str):
    fig.update_layout(
        title=title,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=ESPRESSO, family="Inter, Segoe UI, Arial"),
        margin=dict(l=35, r=20, t=60, b=35),
        hoverlabel=dict(bgcolor=CREAM, font_color=ESPRESSO),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            bgcolor="rgba(0,0,0,0)"
        ),
    )
    return fig


def filter_frame(region_values, price_range, min_trade):
    frame = df.copy()
    if region_values:
        frame = frame[frame["Region"].isin(region_values)]
    frame = frame[
        (frame["price_per_kg"] >= price_range[0]) &
        (frame["price_per_kg"] <= price_range[1]) &
        (frame["Trade Value"] >= min_trade)
    ].copy()
    return frame


def kpi_card(icon: str, title: str, value: str, subtitle: str):
    return dbc.Card(
        dbc.CardBody(
            [
                html.Div(
                    [
                        html.I(className=f"bi {icon} kpi-icon"),
                        html.Div(
                            [
                                html.Div(title, className="kpi-label"),
                                html.Div(value, className="kpi-value"),
                                html.Div(subtitle, className="kpi-subtitle"),
                            ],
                            className="kpi-text",
                        ),
                    ],
                    className="kpi-wrap",
                )
            ]
        ),
        className="glass-card kpi-card",
    )


def insight_card(title: str, bullets: list[str]):
    return dbc.Card(
        dbc.CardBody(
            [
                html.H5(title, className="insight-title"),
                html.Ul([html.Li(b) for b in bullets], className="insight-list"),
            ]
        ),
        className="glass-card insight-card",
    )


def story_header(title: str, subtitle: str, icon: str):
    return html.Div(
        [
            html.Div(
                [
                    html.I(className=f"bi {icon} story-icon"),
                    html.Div(
                        [
                            html.H3(title, className="story-title"),
                            html.P(subtitle, className="story-subtitle"),
                        ]
                    ),
                ],
                className="story-header-inner",
            )
        ],
        className="story-header glass-card",
    )


def fig_top_suppliers(frame: pd.DataFrame, n: int = 10):
    topn = frame.nlargest(n, "Trade Value").sort_values("Trade Value")
    fig = px.bar(
        topn,
        x="Trade Value",
        y="Partner Country",
        orientation="h",
        color="Trade Value",
        color_continuous_scale=["#C7A27C", "#7A4E2E", "#3A2418"],
        text=topn["share_pct"].map(lambda x: f"{x:.1f}%"),
    )
    fig.update_traces(textposition="outside", hovertemplate="<b>%{y}</b><br>Trade value: %{x:$,.0f}<extra></extra>")
    fig.update_xaxes(title="Trade Value (USD)", tickprefix="$", separatethousands=True, gridcolor="rgba(91,58,41,0.12)")
    fig.update_yaxes(title="")
    return common_layout(fig, f"Top {min(n, len(topn))} Coffee Suppliers by Trade Value")


def fig_concentration(frame: pd.DataFrame):
    top10 = frame.nlargest(10, "Trade Value").copy()
    other_value = frame["Trade Value"].sum() - top10["Trade Value"].sum()
    pie_df = pd.concat(
        [
            top10[["Partner Country", "Trade Value"]],
            pd.DataFrame({"Partner Country": ["All other suppliers"], "Trade Value": [other_value]})
        ],
        ignore_index=True,
    )
    fig = px.treemap(
        pie_df,
        path=["Partner Country"],
        values="Trade Value",
        color="Trade Value",
        color_continuous_scale=["#F1E3D3", "#B07A45", "#5B3A29"],
    )
    fig.update_traces(
        texttemplate="%{label}<br>%{percentRoot:.1%}",
        hovertemplate="<b>%{label}</b><br>Trade value: %{value:$,.0f}<extra></extra>",
        root_color="rgba(0,0,0,0)",
    )
    return common_layout(fig, "Supplier Concentration Tree Map")


def fig_world_map(frame: pd.DataFrame):
    fig = px.choropleth(
        frame,
        locations="Partner Code",
        color="Trade Value",
        hover_name="Partner Country",
        hover_data={"Trade Value": ":$,.0f", "Net Weight": ":,.0f", "Partner Code": False},
        color_continuous_scale=["#F2E6D8", "#B07A45", "#5B3A29"],
        projection="natural earth",
    )
    fig.update_geos(
        showframe=False,
        showcoastlines=False,
        bgcolor="rgba(0,0,0,0)",
        showcountries=True,
        countrycolor="rgba(91,58,41,0.25)",
    )
    return common_layout(fig, "Global Map of U.S. Coffee Import Value")


def fig_region_bar(frame: pd.DataFrame):
    reg = frame.groupby("Region", as_index=False).agg(Trade_Value=("Trade Value", "sum"))
    reg["share_pct"] = 100 * reg["Trade_Value"] / reg["Trade_Value"].sum()
    reg = reg.sort_values("Trade_Value", ascending=True)
    fig = px.bar(
        reg,
        x="Trade_Value",
        y="Region",
        orientation="h",
        text=reg["share_pct"].map(lambda x: f"{x:.1f}%"),
        color="Region",
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig.update_traces(hovertemplate="<b>%{y}</b><br>Trade value: %{x:$,.0f}<extra></extra>")
    fig.update_xaxes(title="Trade Value (USD)", tickprefix="$", separatethousands=True, gridcolor="rgba(91,58,41,0.12)")
    fig.update_yaxes(title="")
    return common_layout(fig, "Where Imports Come From by Region")


def fig_price_volume(frame: pd.DataFrame):
    fig = px.scatter(
        frame,
        x="Net Weight",
        y="Trade Value",
        color="Route Type",
        size="price_per_kg",
        hover_name="Partner Country",
        size_max=26,
        color_discrete_map={
            "Bulk Route": "#7A4E2E",
            "Specialty Route": "#D9B38C",
            "Complex Route": "#6C7A50",
            "Efficient Route": "#5B3A29",
        },
        log_x=True,
        log_y=True,
    )
    fig.update_traces(
        marker=dict(line=dict(width=1, color="rgba(58,36,24,0.4)")),
        hovertemplate="<b>%{hovertext}</b><br>Net weight: %{x:,.0f} kg<br>Trade value: %{y:$,.0f}<br>Price/kg bubble size<extra></extra>"
    )
    fig.update_xaxes(title="Net Weight (kg, log scale)", gridcolor="rgba(91,58,41,0.12)")
    fig.update_yaxes(title="Trade Value (USD, log scale)", gridcolor="rgba(91,58,41,0.12)")
    return common_layout(fig, "Value vs. Volume Positioning")


def fig_route_mix(frame: pd.DataFrame):
    route = frame.groupby("Route Type", as_index=False).agg(Trade_Value=("Trade Value", "sum"))
    fig = px.pie(
        route,
        values="Trade_Value",
        names="Route Type",
        hole=0.55,
        color="Route Type",
        color_discrete_map={
            "Bulk Route": "#7A4E2E",
            "Specialty Route": "#D9B38C",
            "Complex Route": "#6C7A50",
            "Efficient Route": "#5B3A29",
        },
    )
    fig.update_traces(textposition="inside", textinfo="percent+label", hovertemplate="<b>%{label}</b><br>%{value:$,.0f}<extra></extra>")
    return common_layout(fig, "Import Mix by Route Type")


def fig_behavior(frame: pd.DataFrame):
    fig = px.scatter(
        frame,
        x="Net Weight_norm",
        y="price_per_kg_norm",
        color="Behavior Tier",
        size="Trade Value",
        hover_name="Partner Country",
        size_max=30,
        color_discrete_map={
            "High-Influence Suppliers": "#5B3A29",
            "Mid-Tier Suppliers": "#B07A45",
            "Niche Suppliers": "#D9B38C",
        },
    )
    fig.update_traces(
        marker=dict(line=dict(width=1, color="rgba(58,36,24,0.35)")),
        hovertemplate="<b>%{hovertext}</b><br>Normalized volume: %{x:.2f}<br>Normalized price: %{y:.2f}<extra></extra>",
    )
    fig.update_xaxes(title="Normalized Shipment Volume", gridcolor="rgba(91,58,41,0.12)")
    fig.update_yaxes(title="Normalized Price per kg", gridcolor="rgba(91,58,41,0.12)")
    return common_layout(fig, "Supplier Behavioral Clusters")


def fig_behavior_rank(frame: pd.DataFrame, n=12):
    rank = frame.nlargest(n, "Supplier Behavior Score").sort_values("Supplier Behavior Score")
    fig = px.bar(
        rank,
        x="Supplier Behavior Score",
        y="Partner Country",
        orientation="h",
        color="Behavior Tier",
        color_discrete_map={
            "High-Influence Suppliers": "#5B3A29",
            "Mid-Tier Suppliers": "#B07A45",
            "Niche Suppliers": "#D9B38C",
        },
    )
    fig.update_traces(hovertemplate="<b>%{y}</b><br>Score: %{x:.3f}<extra></extra>")
    fig.update_xaxes(title="Supplier Behavior Score", gridcolor="rgba(91,58,41,0.12)")
    fig.update_yaxes(title="")
    return common_layout(fig, f"Top {min(n, len(rank))} Suppliers by Behavior Score")


def summary_cards(frame: pd.DataFrame):
    total_trade = frame["Trade Value"].sum()
    total_weight = frame["Net Weight"].sum()
    hhi = hhi_score(frame)
    top3 = top_share(frame, 3)
    return dbc.Row(
        [
            dbc.Col(kpi_card("bi-cup-hot-fill", "Trade value", money(total_trade), "Total filtered U.S. imports"), md=3),
            dbc.Col(kpi_card("bi-globe-americas", "Supplier count", f"{frame['Partner Country'].nunique()}", "Countries in current view"), md=3),
            dbc.Col(kpi_card("bi-box-seam", "Net weight", weight_fmt(total_weight), "Total shipment weight"), md=3),
            dbc.Col(kpi_card("bi-graph-up-arrow", "HHI", f"{hhi:,.0f}", concentration_label(hhi)), md=3),
        ],
        className="g-3 mb-4",
    )


def story_one(frame: pd.DataFrame):
    top_supplier = frame.nlargest(1, "Trade Value").iloc[0]
    insights = [
        f"{top_supplier['Partner Country']} is the leading supplier in the current selection at {top_supplier['share_pct']:.1f}% of trade value.",
        f"The top 3 suppliers account for {top_share(frame, 3):.1f}% of value, showing how quickly the market concentrates.",
        f"HHI is {hhi_score(frame):,.0f}, which signals {concentration_label(hhi_score(frame)).lower()} in the current filtered view.",
    ]
    return html.Div(
        [
            story_header(
                "Story 1: Supplier concentration",
                "This view answers the core question from the interim report: who drives most of the U.S. coffee import value, and how concentrated is that dependence?",
                "bi-pie-chart-fill",
            ),
            summary_cards(frame),
            dbc.Row(
                [
                    dbc.Col(dcc.Graph(figure=fig_top_suppliers(frame, 10), config={"displayModeBar": False}), lg=7),
                    dbc.Col(insight_card("What this story suggests", insights), lg=5),
                ],
                className="g-3 mb-3",
            ),
            dbc.Row(
                [
                    dbc.Col(dcc.Graph(figure=fig_concentration(frame), config={"displayModeBar": False}), lg=7),
                    dbc.Col(
                        insight_card(
                            "Managerial readout",
                            [
                                "A few suppliers control a very large share of spend.",
                                "That concentration can be efficient, but it also raises exposure to climate, logistics, and geopolitical shocks.",
                                "The tree map makes it easier to compare the top countries against the long tail of smaller partners.",
                            ],
                        ),
                        lg=5,
                    ),
                ],
                className="g-3",
            ),
        ]
    )


def story_two(frame: pd.DataFrame):
    region_summary = frame.groupby("Region", as_index=False)["Trade Value"].sum().sort_values("Trade Value", ascending=False)
    lead_region = region_summary.iloc[0]
    insights = [
        f"{lead_region['Region']} contributes the highest import value in the filtered view.",
        "The filled map makes concentration visible geographically, not just numerically.",
        "Regional clustering helps frame sourcing resilience and diversification opportunities.",
    ]
    return html.Div(
        [
            story_header(
                "Story 2: Geographic sourcing footprint",
                "A filled map and regional comparison show where the U.S. coffee network is anchored and where dependence is most visible across the globe.",
                "bi-geo-alt-fill",
            ),
            summary_cards(frame),
            dbc.Row(
                [
                    dbc.Col(dcc.Graph(figure=fig_world_map(frame), config={"displayModeBar": False}), lg=8),
                    dbc.Col(insight_card("What this story suggests", insights), lg=4),
                ],
                className="g-3 mb-3",
            ),
            dbc.Row(
                [
                    dbc.Col(dcc.Graph(figure=fig_region_bar(frame), config={"displayModeBar": False}), lg=8),
                    dbc.Col(
                        insight_card(
                            "Why this matters",
                            [
                                "A geographically concentrated footprint can amplify disruption risk across nearby suppliers.",
                                "Viewing trade by region helps separate local clusters from isolated specialty markets.",
                                "This story complements the country ranking by showing the network at a broader spatial level.",
                            ],
                        ),
                        lg=4,
                    ),
                ],
                className="g-3",
            ),
        ]
    )


def story_three(frame: pd.DataFrame):
    most_expensive = frame.nlargest(1, "price_per_kg").iloc[0]
    heaviest = frame.nlargest(1, "Net Weight").iloc[0]
    insights = [
        f"{heaviest['Partner Country']} stands out on shipment volume, while {most_expensive['Partner Country']} leads on price per kg.",
        "The log-log scatter makes both giants and specialty outliers visible in one view.",
        "Route types help tell a richer story than rank alone by showing whether suppliers behave like bulk, specialty, complex, or efficient trade lanes.",
    ]
    return html.Div(
        [
            story_header(
                "Story 3: Price, volume, and route behavior",
                "This tab explains how suppliers differ operationally: some move big volumes at lower prices, others ship smaller but higher-value coffee.",
                "bi-scatter-chart",
            ),
            summary_cards(frame),
            dbc.Row(
                [
                    dbc.Col(dcc.Graph(figure=fig_price_volume(frame), config={"displayModeBar": False}), lg=8),
                    dbc.Col(insight_card("What this story suggests", insights), lg=4),
                ],
                className="g-3 mb-3",
            ),
            dbc.Row(
                [
                    dbc.Col(dcc.Graph(figure=fig_route_mix(frame), config={"displayModeBar": False}), lg=6),
                    dbc.Col(
                        insight_card(
                            "How to use it",
                            [
                                "Bulk routes are useful for scale and cost efficiency.",
                                "Specialty and complex routes can signal premium positioning, re-exports, or unusual pricing dynamics.",
                                "Efficient routes sit closer to the typical value-to-volume relationship and can act as a baseline.",
                            ],
                        ),
                        lg=6,
                    ),
                ],
                className="g-3",
            ),
        ]
    )


def story_four(frame: pd.DataFrame):
    high_count = (frame["Behavior Tier"] == "High-Influence Suppliers").sum()
    niche_count = (frame["Behavior Tier"] == "Niche Suppliers").sum()
    insights = [
        f"{high_count} suppliers currently fall into the high-influence tier, while {niche_count} are classified as niche.",
        "The behavioral score combines value, volume, and price to reveal supplier roles that one metric alone can miss.",
        "This view is especially useful for identifying which partners matter strategically versus which ones play smaller or more specialized roles.",
    ]
    return html.Div(
        [
            story_header(
                "Story 4: Behavioral supplier segmentation",
                "The clustering view translates raw trade metrics into tiers, helping users compare strategic importance, niche participation, and mid-tier stability.",
                "bi-diagram-3-fill",
            ),
            summary_cards(frame),
            dbc.Row(
                [
                    dbc.Col(dcc.Graph(figure=fig_behavior(frame), config={"displayModeBar": False}), lg=8),
                    dbc.Col(insight_card("What this story suggests", insights), lg=4),
                ],
                className="g-3 mb-3",
            ),
            dbc.Row(
                [
                    dbc.Col(dcc.Graph(figure=fig_behavior_rank(frame), config={"displayModeBar": False}), lg=7),
                    dbc.Col(
                        insight_card(
                            "Decision angle",
                            [
                                "High-influence suppliers deserve closer monitoring because they shape value, volume, or premium pricing exposure.",
                                "Mid-tier suppliers may support stability and optional diversification.",
                                "Niche suppliers can be important for specialty positioning even when their total trade value is small.",
                            ],
                        ),
                        lg=5,
                    ),
                ],
                className="g-3",
            ),
        ]
    )


app.layout = html.Div(
    [
        html.Div(className="bean-bg"),
        dbc.Container(
            [
                html.Div(
                    [
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Span(html.I(className="bi bi-cup-hot-fill me-2")),
                                        html.Span("Coffee Supply Chain Storyboard", className="hero-kicker"),
                                    ],
                                    className="hero-chip",
                                ),
                                html.H1("U.S. Coffee Imports Dashboard", className="hero-title"),
                                html.P(
                                    "An interactive storytelling dashboard built in Dash around concentration, geography, route behavior, and supplier segmentation.",
                                    className="hero-subtitle",
                                ),
                            ],
                            className="hero-copy",
                        ),
                    ],
                    className="hero-banner",
                ),
                dbc.Row(
                    [
                        dbc.Col(
                            dbc.Card(
                                dbc.CardBody(
                                    [
                                        html.H4([html.I(className="bi bi-funnel-fill me-2"), "Filters"], className="filter-title"),
                                        html.P(
                                            "Use the controls to focus the stories on specific regions, price bands, or supplier size.",
                                            className="filter-subtitle",
                                        ),
                                        html.Label("Region", className="filter-label"),
                                        dcc.Dropdown(
                                            id="region-filter",
                                            options=[{"label": r, "value": r} for r in sorted(df["Region"].dropna().unique())],
                                            value=[],
                                            multi=True,
                                            placeholder="All regions",
                                            className="dash-dropdown",
                                        ),
                                        html.Br(),
                                        html.Label("Price per kg range", className="filter-label"),
                                        dcc.RangeSlider(
                                            id="price-filter",
                                            min=0,
                                            max=float(math.ceil(df["price_per_kg"].quantile(0.98))),
                                            step=0.5,
                                            value=[0, float(math.ceil(df["price_per_kg"].quantile(0.98)))],
                                            tooltip={"placement": "bottom", "always_visible": False},
                                        ),
                                        html.Div(id="price-range-label", className="range-label"),
                                        html.Br(),
                                        html.Label("Minimum trade value", className="filter-label"),
                                        dcc.Slider(
                                            id="trade-filter",
                                            min=0,
                                            max=float(df["Trade Value"].quantile(0.95)),
                                            step=1000000,
                                            value=0,
                                            tooltip={"placement": "bottom", "always_visible": False},
                                        ),
                                        html.Div(id="trade-range-label", className="range-label"),
                                        html.Hr(),
                                        html.Div(
                                            [
                                                html.Div([html.I(className="bi bi-info-circle-fill me-2"), "Story logic"], className="mini-title"),
                                                html.P(
                                                    "Each tab tells a different business story using the same cleaned coffee dataset. The text cards update with the filter context.",
                                                    className="mini-text",
                                                ),
                                            ]
                                        ),
                                    ]
                                ),
                                className="glass-card sticky-panel",
                            ),
                            lg=3,
                        ),
                        dbc.Col(
                            [
                                dcc.Tabs(
                                    id="story-tabs",
                                    value="story-1",
                                    className="custom-tabs",
                                    children=[
                                        dcc.Tab(label="1. Concentration", value="story-1", className="custom-tab", selected_className="custom-tab--selected"),
                                        dcc.Tab(label="2. Geography", value="story-2", className="custom-tab", selected_className="custom-tab--selected"),
                                        dcc.Tab(label="3. Price & Route", value="story-3", className="custom-tab", selected_className="custom-tab--selected"),
                                        dcc.Tab(label="4. Segmentation", value="story-4", className="custom-tab", selected_className="custom-tab--selected"),
                                    ],
                                ),
                                html.Div(id="story-content", className="story-content"),
                            ],
                            lg=9,
                        ),
                    ],
                    className="g-4",
                ),
            ],
            fluid=True,
            className="page-shell",
        ),
    ]
)


@app.callback(
    Output("price-range-label", "children"),
    Output("trade-range-label", "children"),
    Output("story-content", "children"),
    Input("story-tabs", "value"),
    Input("region-filter", "value"),
    Input("price-filter", "value"),
    Input("trade-filter", "value"),
)
def update_story(tab, region_values, price_range, min_trade):
    frame = filter_frame(region_values, price_range, min_trade)
    if frame.empty:
        content = dbc.Alert(
            "No countries match the current filters. Broaden the price range or lower the minimum trade value.",
            color="warning",
            className="mt-3",
        )
    else:
        if tab == "story-1":
            content = story_one(frame)
        elif tab == "story-2":
            content = story_two(frame)
        elif tab == "story-3":
            content = story_three(frame)
        else:
            content = story_four(frame)

    return (
        f"Current range: ${price_range[0]:.1f} to ${price_range[1]:.1f} per kg",
        f"Showing suppliers with at least {money(min_trade)} in trade value",
        content,
    )


if __name__ == "__main__":
    app.run(debug=True)
