"""Smoke test: the whole pipeline runs end to end and writes its output."""
import pandas as pd
from pathlib import Path

import charts
import pipeline


def test_executive_summary_image_exists():
    image = Path(__file__).resolve().parents[1] / "assets" / "executive_summary.png"
    assert image.is_file()


def test_pipeline_runs_and_writes_output(tmp_path):
    out = tmp_path / "calls_clean.csv"
    df, checks = pipeline.run(out_path=out, verbose=False)
    assert out.exists()
    assert len(pd.read_csv(out)) == len(df) == 3000
    assert sum(ok for _, ok, _ in checks) >= 7


def test_seaborn_charts_render():
    df = pipeline.transform(pipeline.extract())
    figs = [charts.wait_bins(df), charts.sentiment_score_distribution(df)]
    assert all(len(fig.axes) == 1 for fig in figs)

def test_missing_file_gives_clear_error(tmp_path):
    import pytest

    with pytest.raises(FileNotFoundError, match="not found"):
        pipeline.extract(tmp_path / "nope.csv")                             


def test_missing_columns_are_reported(tmp_path):
    import pytest

    bad = tmp_path / "bad.csv"
    bad.write_text("CallID,CallDate\n1,1/1/2024\n")
    with pytest.raises(ValueError, match="missing required columns"):
        pipeline.extract(bad)


def test_bad_date_format_is_reported():
    import pytest

    raw = pipeline.extract()
    raw["CallDate"] = "2024-01-01"  # wrong format on purpose
    with pytest.raises(ValueError, match="Unexpected date/time format"):
        pipeline.transform(raw)
