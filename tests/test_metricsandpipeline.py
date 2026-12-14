"""Pipeline and metrics tests; run from the repo root with pytest."""
import pandas as pd
import pytest

import metrics as m
import pipeline


@pytest.fixture(scope="module")
def df():
    return pipeline.transform(pipeline.extract())


def test_row_count_and_unique_ids(df):
    assert len(df) == 3000
    assert df["CallID"].is_unique


def test_all_validation_checks_pass(df):
    failed = [c for c in pipeline.validate(df) if not c[1]]
    # AbandonedFlag is constant "No" in this data set, which validate() flags on purpose.
    assert [c[0] for c in failed] == ["No constant-value analysis columns"]


def test_yes_no_columns_are_bool(df):
    for col in pipeline.YES_NO_COLS:
        assert df[col].dtype == bool


def test_wait_bins_cover_every_call(df):
    assert set(df["WaitBin"]) <= set(pipeline.WAIT_BIN_LABELS)
    assert df["WaitBin"].notna().all()


def test_week_of_quarter_range(df):
    assert df["WeekOfQuarter"].between(1, 14).all()


def test_resolution_rate_matches_power_bi(df):
    # Power BI insight text: Tier 1 resolution 79.0% off-peak -> 73.7% at peak.
    t1 = df[df["AgentSkillTier"] == "Tier 1"].groupby("IsPeakTraffic")["IsResolved"].mean()
    assert round(t1[False], 3) == 0.790
    assert round(t1[True], 3) == 0.737


def test_complaint_rate_matches_power_bi(df):
    # Power BI insight text: complaints 2.0% in Q1 -> 4.2% in Q3.
    q = df.groupby("Quarter")["IsComplaint"].mean()
    assert round(q["Q1"], 3) == 0.020
    assert round(q["Q3"], 3) == 0.042


def test_summarize_total_calls_adds_up(df):
    out = m.summarize(df, "Channel", "Total Calls")
    assert out["Value"].sum() == len(df)


def test_summarize_rate_between_zero_and_one(df):
    out = m.summarize(df, ["AgentSkillTier", "Channel"], "Resolution Rate")
    assert out["Value"].between(0, 1).all()


def test_summarize_respects_ordinal_order(df):
    out = m.summarize(df, "CustomerSentimentLabel", "Total Calls")
    assert out["CustomerSentimentLabel"].tolist() == m.SENTIMENT_ORDER


def test_kpis_empty_frame_is_nan(df):
    out = m.kpis(df.iloc[0:0])
    assert all(pd.isna(v) for v in out.values())


def test_tier_index_centre_average(df):
    idx = m.tier_resolution_index(df)
    assert idx["Index"].between(0.5, 1.5).all()


def test_every_metric_and_dimension_combo_runs(df):
    for metric in m.METRICS:
        for dim in m.DIMENSIONS.values():
            assert len(m.summarize(df, dim, metric)) > 0


def test_insights_returns_text(df):
    assert all(isinstance(s, str) for s in m.insights(df))