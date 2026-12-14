from __future__ import annotations

import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import seaborn as sns

import metrics as m

TEMPLATE = "plotly_white"
SENTIMENT_COLORS = {
    "Very Negative": "#b2182b",
    "Negative": "#ef8a62",
    "Neutral": "#bdbdbd",
    "Positive": "#67a9cf",
    "Very Positive": "#2166ac",
}
PRIMARY = "#1f4e79"
ACCENT = "#e07b39"


def _style(fig: go.Figure, height: int = 340, title: str | None = None) -> go.Figure:
    fig.update_layout(
        template=TEMPLATE,
        height=height,
        margin=dict(l=10, r=10, t=50 if title else 20, b=10),
        title=dict(text=title, x=0, font=dict(size=15)) if title else None,
        legend=dict(orientation="h", y=-0.2),
    )
    return fig


def _fmt_axis(fig: go.Figure, metric: str) -> go.Figure:
    if metric in m.RATE_METRICS:
        fig.update_yaxes(tickformat=".0%")
    return fig


def weekly_trend(df: pd.DataFrame, metric: str) -> go.Figure:
    data = m.summarize(df, "WeekStart", metric)
    fig = px.line(data, x="WeekStart", y="Value", markers=False)
    fig.update_traces(line_color=PRIMARY)
    fig.update_xaxes(title=None)
    fig.update_yaxes(title=None)
    _fmt_axis(fig, metric)
    return _style(fig, 260, f"{metric} by week")


def sentiment_donut(df: pd.DataFrame) -> go.Figure:
    data = m.summarize(df, "CustomerSentimentLabel", "Total Calls")
    fig = px.pie(
        data,
        names="CustomerSentimentLabel",
        values="Value",
        hole=0.55,
        color="CustomerSentimentLabel",
        color_discrete_map=SENTIMENT_COLORS,
        category_orders={"CustomerSentimentLabel": m.SENTIMENT_ORDER},
    )
    fig.update_traces(sort=False, textinfo="percent")
    return _style(fig, 340, "Customer sentiment")


def outcomes_by_quarter(df: pd.DataFrame) -> go.Figure:
    data = df.groupby(["FiscalQuarter", "CallOutcome"]).size().reset_index(name="Calls")
    data["Share"] = data["Calls"] / data.groupby("FiscalQuarter")["Calls"].transform("sum")
    fig = px.bar(
        data,
        x="FiscalQuarter",
        y="Share",
        color="CallOutcome",
        text=data["Share"].map("{:.1%}".format),
        barmode="stack",
    )
    fig.update_yaxes(tickformat=".0%", title=None)
    fig.update_xaxes(title=None)
    return _style(fig, 340, "Call outcomes by quarter (share of calls)")


def tier_index_chart(df: pd.DataFrame) -> go.Figure:
    data = m.tier_resolution_index(df)
    fig = px.bar(
        data,
        x="AgentSkillTier",
        y="Index",
        color="TrafficLabel",
        barmode="group",
        color_discrete_map={"Peak": ACCENT, "Off-peak": PRIMARY},
        category_orders={"AgentSkillTier": m.TIER_ORDER},
    )
    fig.add_hline(y=1.0, line_dash="dash", line_color="grey", annotation_text="centre avg = 1.00")
    fig.update_xaxes(title=None)
    fig.update_yaxes(title="Resolution index")
    return _style(fig, 340, "Tier Resolution Index: peak vs off-peak")


def productivity_chart(df: pd.DataFrame) -> go.Figure:
    data = m.productivity_by_week_of_quarter(df)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=data["WeekOfQuarter"], y=data["CallsPerDay"], name="Calls per day",
                marker_color=PRIMARY, secondary_y=False)
    fig.add_scatter(x=data["WeekOfQuarter"], y=data["CallsPerAgentDay"], name="Calls per agent-day",
                    mode="lines+markers", line=dict(color=ACCENT), secondary_y=True)
    fig.update_xaxes(title="Week of quarter", dtick=1)
    fig.update_yaxes(title="Calls per day", secondary_y=False, rangemode="tozero")
    fig.update_yaxes(title="Calls per agent-day", secondary_y=True, rangemode="tozero")
    return _style(fig, 340, "Quarter-end volume vs productivity")


def calls_by(df: pd.DataFrame, dim_label: str, horizontal: bool = True) -> go.Figure:
    col = m.DIMENSIONS[dim_label]
    data = m.summarize(df, col, "Total Calls")
    if horizontal:
        fig = px.bar(data.iloc[::-1], x="Value", y=col, orientation="h", text="Value")
    else:
        fig = px.bar(data, x=col, y="Value", text="Value")
    fig.update_traces(marker_color=PRIMARY, textposition="outside")
    fig.update_xaxes(title=None)
    fig.update_yaxes(title=None)
    return _style(fig, 300, f"Calls by {dim_label.lower()}")


def calltype_treemap(df: pd.DataFrame) -> go.Figure:
    data = m.summarize(df, "CallType", "Total Calls")
    fig = px.treemap(data, path=["CallType"], values="Value", color="Value",
                     color_continuous_scale="Blues")
    fig.update_traces(textinfo="label+value+percent root")
    fig.update_coloraxes(showscale=False)
    return _style(fig, 300, "Calls by call type")


def wait_bins(df: pd.DataFrame) -> Figure:
    data = m.summarize(df, "WaitBin", "Total Calls")
    order = data["WaitBin"].tolist()
    fig, ax = plt.subplots(figsize=(7, 3.5))
    sns.barplot(data=data, x="WaitBin", y="Value", order=order, color=PRIMARY, ax=ax)
    ax.set(title="Calls by wait-time bucket", xlabel="Wait time", ylabel="Calls")
    ax.tick_params(axis="x", rotation=20)
    fig.tight_layout()
    return fig


def daily_calls(df: pd.DataFrame) -> go.Figure:
    data = m.summarize(df, "CallDate", "Total Calls")
    data["7-day average"] = data["Value"].rolling(7, min_periods=1).mean()
    fig = go.Figure()
    fig.add_scatter(x=data["CallDate"], y=data["Value"], name="Calls", mode="lines",
                    line=dict(color="#9ab8d6", width=1))
    fig.add_scatter(x=data["CallDate"], y=data["7-day average"], name="7-day average",
                    mode="lines", line=dict(color=PRIMARY, width=2.5))
    return _style(fig, 300, "Calls per day")


def calls_by_month(df: pd.DataFrame) -> go.Figure:
    data = m.summarize(df, "Month", "Total Calls")
    fig = px.bar(data, x="Month", y="Value", text="Value")
    fig.update_traces(marker_color=PRIMARY, textposition="outside")
    fig.update_xaxes(title=None)
    fig.update_yaxes(title=None)
    return _style(fig, 300, "Calls per month")


def sentiment_score_distribution(df: pd.DataFrame) -> Figure:
    data = (
        df.groupby("CustomerSentimentScore").size().reset_index(name="Calls")
        .sort_values("CustomerSentimentScore")
    )
    data["CustomerSentimentScore"] = data["CustomerSentimentScore"].astype(str)
    order = data["CustomerSentimentScore"].tolist()
    fig, ax = plt.subplots(figsize=(7, 3.5))
    sns.barplot(
        data=data,
        x="CustomerSentimentScore",
        y="Calls",
        order=order,
        color=PRIMARY,
        ax=ax,
    )
    ax.set(title="Calls by sentiment score (-2 to +2)", xlabel="Sentiment score", ylabel="Calls")
    fig.tight_layout()
    return fig


def agent_scatter(df: pd.DataFrame) -> go.Figure:
    data = m.agent_table(df)
    fig = px.scatter(
        data, x="AvgWaitMin", y="AvgSentiment", size="Calls", color="AgentSkillTier",
        hover_name="AgentID", category_orders={"AgentSkillTier": m.TIER_ORDER},
        hover_data={"ResolutionRate": ":.1%", "EscalationRate": ":.1%", "Calls": True},
    )
    fig.update_xaxes(title="Avg wait (min)")
    fig.update_yaxes(title="Avg sentiment")
    return _style(fig, 380, "Wait time vs sentiment, by agent")


def agent_bar(df: pd.DataFrame, column: str, title: str, pct: bool = False) -> go.Figure:
    data = m.agent_table(df).sort_values(column, ascending=True)
    fig = px.bar(data, x=column, y="AgentID", orientation="h", color="AgentSkillTier",
                 category_orders={"AgentSkillTier": m.TIER_ORDER})
    if pct:
        fig.update_xaxes(tickformat=".0%")
    fig.update_xaxes(title=None)
    fig.update_yaxes(title=None)
    return _style(fig, 380, title)


def explorer_chart(
    df: pd.DataFrame, metric: str, dim_label: str, split_label: str | None, kind: str
) -> tuple[go.Figure, pd.DataFrame]:
    dim = m.DIMENSIONS[dim_label]
    by = [dim]
    color = None
    if split_label and split_label != "None" and m.DIMENSIONS[split_label] != dim:
        color = m.DIMENSIONS[split_label]
        by.append(color)
    data = m.summarize(df, by, metric)
    orders = {c: m.CATEGORY_ORDERS[c] for c in by if c in m.CATEGORY_ORDERS}

    if kind == "Line":
        fig = px.line(data, x=dim, y="Value", color=color, markers=True, category_orders=orders)
    elif kind == "Horizontal bar":
        fig = px.bar(data, y=dim, x="Value", color=color, orientation="h",
                     barmode="group", category_orders=orders)
        if metric in m.RATE_METRICS:
            fig.update_xaxes(tickformat=".0%")
    else:
        fig = px.bar(data, x=dim, y="Value", color=color, barmode="group", category_orders=orders)
    fig.update_xaxes(title=None) if kind != "Horizontal bar" else fig.update_yaxes(title=None)
    if kind != "Horizontal bar":
        _fmt_axis(fig, metric)
        fig.update_yaxes(title=metric)
    else:
        fig.update_xaxes(title=metric)
    title = f"{metric} by {dim_label.lower()}" + (f" and {split_label.lower()}" if color else "")
    return _style(fig, 440, title), data