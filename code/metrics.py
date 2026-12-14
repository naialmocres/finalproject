from __future__ import annotations

import numpy as np
import pandas as pd

METRICS: dict[str, tuple[str, str]] = {
    "Total Calls": ("CallID", "count"),
    "Avg Wait Time (min)": ("WaitMinutes", "mean"),
    "Avg Call Duration (min)": ("CallDurationMinutes", "mean"),
    "Avg Sentiment Score": ("CustomerSentimentScore", "mean"),
    "Resolution Rate": ("IsResolved", "mean"),
    "First-Contact Resolution Rate": ("IsFirstContactResolution", "mean"),
    "Escalation Rate": ("IsEscalated", "mean"),
    "Complaint Rate": ("IsComplaint", "mean"),
    "Callback Offer Rate": ("CallbackOffered", "mean"),
    "Callback Accepted Rate": ("CallbackAccepted", "mean"),
}
RATE_METRICS = {m for m, (_, agg) in METRICS.items() if m.endswith("Rate")}

DIMENSIONS: dict[str, str] = {
    "Channel": "Channel",
    "Call Type": "CallType",
    "Agent Skill Tier": "AgentSkillTier",
    "Agent": "AgentID",
    "Customer Segment": "CustomerSegment",
    "Customer Language": "CustomerLanguage",
    "Queue": "QueueName",
    "Shift": "Shift",
    "Peak Traffic": "TrafficLabel",
    "Billing Cycle Window": "IsBillingCycleWindow",
    "System Issue Day": "IsSystemIssueDay",
    "Sentiment Label": "CustomerSentimentLabel",
    "Resolution Status": "ResolutionStatus",
    "Call Outcome": "CallOutcome",
    "Wait Time Bin": "WaitBin",
    "Month": "Month",
    "Quarter": "FiscalQuarter",
    "Week (starting Monday)": "WeekStart",
    "Day": "CallDate",
    "Day of Week": "DayOfWeek",
    "Hour of Day": "Hour",
}
TIME_DIMENSIONS = {"Month", "Quarter", "Week (starting Monday)", "Day", "Hour of Day"}

SENTIMENT_ORDER = ["Very Negative", "Negative", "Neutral", "Positive", "Very Positive"]
WAIT_BIN_ORDER = ["0-30s", "31-60s", "61-90s", "91-120s", "2-5 min", "5+ min"]
TIER_ORDER = ["Tier 1", "Tier 2", "Tier 3", "Supervisor"]
DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SHIFT_ORDER = ["Morning", "Afternoon", "Night"]
CATEGORY_ORDERS = {
    "CustomerSentimentLabel": SENTIMENT_ORDER,
    "WaitBin": WAIT_BIN_ORDER,
    "AgentSkillTier": TIER_ORDER,
    "DayOfWeek": DAY_ORDER,
    "Shift": SHIFT_ORDER,
}


def format_value(metric: str, value: float) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "-"
    if metric == "Total Calls":
        return f"{value:,.0f}"
    if metric in RATE_METRICS:
        return f"{value:.1%}"
    return f"{value:,.2f}"


def summarize(df: pd.DataFrame, by: str | list[str], metric: str) -> pd.DataFrame:
    col, agg = METRICS[metric]
    by = [by] if isinstance(by, str) else list(by)
    work = df.assign(_v=1.0 if agg == "count" else df[col].astype(float))
    for c in by:
        if work[c].dtype == bool:
            work[c] = work[c].map({True: "Yes", False: "No"})
    out = (
        work.groupby(by, observed=True)
        .agg(Value=("_v", "sum" if agg == "count" else "mean"), Calls=("CallID", "size"))
        .reset_index()
    )
    return sort_for_display(out, by)


def sort_for_display(out: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    first = by[0]
    if first in CATEGORY_ORDERS:
        order = {v: i for i, v in enumerate(CATEGORY_ORDERS[first])}
        return out.assign(_k=out[first].map(order)).sort_values(["_k", *by[1:]]).drop(columns="_k")
    if first in {"Month", "FiscalQuarter", "WeekStart", "CallDate", "Hour", "MonthStart"}:
        return out.sort_values(by)
    return out.sort_values("Value", ascending=False)


def kpis(df: pd.DataFrame) -> dict[str, float]:
    n = len(df)
    if n == 0:
        return {m: float("nan") for m in METRICS}
    out = {}
    for name, (col, agg) in METRICS.items():
        out[name] = float(n) if agg == "count" else float(df[col].astype(float).mean())
    return out


def tier_resolution_index(df: pd.DataFrame, split: str = "TrafficLabel") -> pd.DataFrame:
    overall = df["IsResolved"].mean()
    out = (
        df.groupby(["AgentSkillTier", split], observed=True)["IsResolved"]
        .mean()
        .div(overall)
        .rename("Index")
        .reset_index()
    )
    return sort_for_display(out, ["AgentSkillTier", split])


def productivity_by_week_of_quarter(df: pd.DataFrame) -> pd.DataFrame:
    daily = df.groupby("CallDate").agg(
        Calls=("CallID", "size"),
        Agents=("AgentID", "nunique"),
        WeekOfQuarter=("WeekOfQuarter", "first"),
    )
    daily["PerAgent"] = daily["Calls"] / daily["Agents"]
    return (
        daily.groupby("WeekOfQuarter")
        .agg(CallsPerDay=("Calls", "mean"), CallsPerAgentDay=("PerAgent", "mean"))
        .reset_index()
    )


def agent_table(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.groupby(["AgentID", "AgentSkillTier"], observed=True)
        .agg(
            Calls=("CallID", "size"),
            AvgWaitMin=("WaitMinutes", "mean"),
            AvgDurationMin=("CallDurationMinutes", "mean"),
            AvgSentiment=("CustomerSentimentScore", "mean"),
            ResolutionRate=("IsResolved", "mean"),
            EscalationRate=("IsEscalated", "mean"),
        )
        .reset_index()
        .sort_values("AgentID")
    )


def insights(df: pd.DataFrame) -> list[str]:
    notes: list[str] = []
    if len(df) < 30:
        return ["Too few calls selected for reliable insights - widen the filters."]

    q = df.groupby("FiscalQuarter")["IsComplaint"].mean().sort_index()
    if len(q) >= 2:
        notes.append(
            f"Complaint rate moved from {q.iloc[0]:.1%} ({q.index[0]}) to "
            f"{q.iloc[-1]:.1%} ({q.index[-1]})."
        )

    t = df.groupby(["AgentSkillTier", "IsPeakTraffic"], observed=True)["IsResolved"].mean().unstack()
    if {True, False} <= set(t.columns):
        drop = (t[True] - t[False]).dropna()
        if len(drop):
            tier = drop.idxmin()
            notes.append(
                f"{tier} loses the most resolution at peak traffic "
                f"({t.loc[tier, False]:.1%} off-peak -> {t.loc[tier, True]:.1%} peak)."
            )

    unresolved = df[~df["IsResolved"]]
    if len(unresolved):
        share = (unresolved["CustomerSentimentScore"] <= 0).mean()
        notes.append(f"{share:.0%} of unresolved calls end with neutral or negative sentiment.")

    wait = df.groupby("QueueName")["WaitMinutes"].mean()
    notes.append(f"Longest average wait: {wait.idxmax()} queue ({wait.max():.2f} min).")
    
    agent_perf = df.groupby("AgentID")["IsResolved"].mean()
    if len(agent_perf) >= 2:
        best = agent_perf.idxmax()
        worst = agent_perf.idxmin()
        notes.append(
            f"Best performing agent: {best} ({agent_perf[best]:.1%} resolution rate)."
        )
        notes.append(
            f"Worst performing agent: {worst} ({agent_perf[worst]:.1%} resolution rate)."
        )

    return notes