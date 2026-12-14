from pathlib import Path

import pandas as pd
import streamlit as st

import charts
import metrics as m
import pipeline

st.set_page_config(page_title="Call Center Analytics", page_icon="📞", layout="wide")


@st.cache_data(show_spinner="Running data pipeline...")
def load_data() -> pd.DataFrame:
    return pipeline.get_data()


try:
    df_all = load_data()
except (FileNotFoundError, ValueError) as err:
    st.error(f"Could not load the data: {err}")
    st.stop()


def multi(label: str, column: str, order: list[str] | None = None, container=st.sidebar):
    options = sorted(df_all[column].unique().tolist())
    if order:
        options = [o for o in order if o in options]
    return container.multiselect(label, options, default=options)


st.sidebar.title("Filters")
dmin, dmax = df_all["CallDate"].min().date(), df_all["CallDate"].max().date()
date_range = st.sidebar.date_input("Date range", (dmin, dmax), min_value=dmin, max_value=dmax)

years = multi("Year", "Year")
quarters = multi("Quarter", "Quarter")
channels = multi("Channel", "Channel")
tiers = multi("Agent skill tier", "AgentSkillTier", m.TIER_ORDER)

with st.sidebar.expander("More filters"):
    call_types = multi("Call type", "CallType", container=st)
    segments = multi("Customer segment", "CustomerSegment", container=st)
    languages = multi("Customer language", "CustomerLanguage", container=st)
    queues = multi("Queue", "QueueName", container=st)
    shifts = multi("Shift", "Shift", m.SHIFT_ORDER, container=st)
    traffic = multi("Traffic", "TrafficLabel", container=st)
    agents = multi("Agent", "AgentID", container=st)

if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = date_range
else:
    start = end = date_range[0] if isinstance(date_range, tuple) else date_range

mask = (
    df_all["CallDate"].between(pd.Timestamp(start), pd.Timestamp(end))
    & df_all["Year"].isin(years)
    & df_all["Quarter"].isin(quarters)
    & df_all["Channel"].isin(channels)
    & df_all["AgentSkillTier"].isin(tiers)
    & df_all["CallType"].isin(call_types)
    & df_all["CustomerSegment"].isin(segments)
    & df_all["CustomerLanguage"].isin(languages)
    & df_all["QueueName"].isin(queues)
    & df_all["Shift"].isin(shifts)
    & df_all["TrafficLabel"].isin(traffic)
    & df_all["AgentID"].isin(agents)
)
df = df_all[mask]

st.sidebar.metric("Calls selected", f"{len(df):,} of {len(df_all):,}")


def kpi_row(frame: pd.DataFrame, names: list[str]) -> None:
    values = m.kpis(frame)
    for col, name in zip(st.columns(len(names)), names):
        col.metric(name, m.format_value(name, values[name]))


st.title("📞 Bank Call Center Analytics")
st.caption("Interactive version of my Power BI executive summary. Use the sidebar to filter.")

if df.empty:
    st.warning("No calls match the current filters. Widen the selections in the sidebar.")
    st.stop()

tab_exec, tab_ops, tab_agent, tab_explore, tab_data = st.tabs(
    ["Executive Summary", "Operational Metrics", "Agent Performance", "Explorer", "Data & Pipeline"]
)

with tab_exec:
    kpi_row(df, ["Total Calls", "Resolution Rate", "Avg Sentiment Score",
                 "Avg Wait Time (min)", "Escalation Rate", "Complaint Rate"])

    c1, c2, c3 = st.columns(3)
    c1.plotly_chart(charts.weekly_trend(df, "Resolution Rate"), width="stretch")
    c2.plotly_chart(charts.weekly_trend(df, "Avg Wait Time (min)"), width="stretch")
    c3.plotly_chart(charts.weekly_trend(df, "Avg Sentiment Score"), width="stretch")

    c1, c2 = st.columns(2)
    c1.plotly_chart(charts.sentiment_donut(df), width="stretch")
    c2.plotly_chart(charts.outcomes_by_quarter(df), width="stretch")

    c1, c2 = st.columns(2)
    c1.plotly_chart(charts.tier_index_chart(df), width="stretch")
    c2.plotly_chart(charts.productivity_chart(df), width="stretch")

    st.subheader("What the current selection says")
    for note in m.insights(df):
        st.markdown(f"- {note}")

    with st.expander("Original Power BI executive summary"):
        assets_dir = Path(__file__).resolve().parents[1] / "assets"
        img = assets_dir / "executive_summary.png"
        if not img.exists():
            img = assets_dir / "executive summary.png"
        if img.exists():
            st.image(str(img))
        else:
            st.info("Add your screenshot at assets/executive_summary.png to show it here.")

with tab_ops:
    kpi_row(df, ["Total Calls", "Avg Call Duration (min)", "Avg Wait Time (min)",
                 "Avg Sentiment Score"])
    c1, c2 = st.columns(2)
    c1.plotly_chart(charts.calls_by(df, "Channel"), width="stretch")
    c2.plotly_chart(charts.calltype_treemap(df), width="stretch")

    c1, c2 = st.columns(2)
    c1.pyplot(charts.wait_bins(df), clear_figure=True)
    c2.pyplot(charts.sentiment_score_distribution(df), clear_figure=True)

    st.plotly_chart(charts.daily_calls(df), width="stretch")
    st.plotly_chart(charts.calls_by_month(df), width="stretch")

with tab_agent:
    st.plotly_chart(charts.agent_scatter(df), width="stretch")
    c1, c2 = st.columns(2)
    c1.plotly_chart(charts.agent_bar(df, "AvgSentiment", "Avg sentiment by agent"),
                    width="stretch")
    c2.plotly_chart(charts.agent_bar(df, "EscalationRate", "Escalation rate by agent", pct=True),
                    width="stretch")
    st.subheader("Agent table")
    st.dataframe(
        m.agent_table(df),
        hide_index=True,
        width="stretch",
        column_config={
            "AvgWaitMin": st.column_config.NumberColumn("Avg wait (min)", format="%.2f"),
            "AvgDurationMin": st.column_config.NumberColumn("Avg duration (min)", format="%.1f"),
            "AvgSentiment": st.column_config.NumberColumn("Avg sentiment", format="%.2f"),
            "ResolutionRate": st.column_config.NumberColumn("Resolution", format="percent"),
            "EscalationRate": st.column_config.NumberColumn("Escalation", format="percent"),
        },
    )

with tab_explore:
    st.markdown("Pick **what to measure**, **what to measure it by**, and how to draw it.")
    c1, c2, c3, c4 = st.columns(4)
    metric = c1.selectbox("Measure", list(m.METRICS), index=0)
    dim_label = c2.selectbox("By", list(m.DIMENSIONS), index=0)
    split_label = c3.selectbox("Split by (optional)", ["None", *m.DIMENSIONS], index=0)
    default_kind = 2 if dim_label in m.TIME_DIMENSIONS else 0
    kind = c4.selectbox("Chart", ["Bar", "Horizontal bar", "Line"], index=default_kind)

    fig, table = charts.explorer_chart(df, metric, dim_label, split_label, kind)
    st.plotly_chart(fig, width="stretch")

    with st.expander("Show data table"):
        shown = table.rename(columns={"Value": metric})
        st.dataframe(shown, hide_index=True, width="stretch")
        st.download_button("Download CSV", shown.to_csv(index=False), "explorer_result.csv",
                           "text/csv")

with tab_data:
    st.subheader("Pipeline checks")
    st.caption("Re-run on the raw CSV each time the processed file is rebuilt.")
    raw = pipeline.extract()
    checks = pipeline.validate(pipeline.transform(raw))
    for name, ok, detail in checks:
        st.markdown(f"{'✅' if ok else '⚠️'} **{name}** {('- ' + detail) if detail else ''}")

    st.subheader("Filtered data")
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button("Download filtered data (CSV)", df.to_csv(index=False),
                       "filtered_calls.csv", "text/csv")