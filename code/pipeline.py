from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "BPPR_CallCenter_Challenge_Data.csv"
PROCESSED_PATH = ROOT / "cache" / "calls_clean.csv"

YES_NO_COLS = [
    "IsPeakTraffic",
    "IsBillingCycleWindow",
    "IsSystemIssueDay",
    "CallbackOffered",
    "CallbackAccepted",
    "AbandonedFlag",
]

WAIT_BIN_EDGES = [-1, 30, 60, 90, 120, 300, np.inf]
WAIT_BIN_LABELS = ["0-30s", "31-60s", "61-90s", "91-120s", "2-5 min", "5+ min"]

DATE_COLS = ["CallDate", "CallDateTime", "WeekStart", "MonthStart"]

REQUIRED_RAW_COLUMNS = [
    "CallID",
    "CallDate",
    "CallTime",
    "CallType",
    "Channel",
    "CallDurationMinutes",
    "WaitTimeSeconds",
    "ResolutionStatus",
    "CallOutcome",
    "AgentID",
    "AgentSkillTier",
    "CustomerSegment",
    "CustomerLanguage",
    "QueueName",
    "Shift",
    "IsPeakTraffic",
    "IsBillingCycleWindow",
    "IsSystemIssueDay",
    "CallbackOffered",
    "CallbackAccepted",
    "CustomerSentimentScore",
    "CustomerSentimentLabel",
    "AbandonedFlag",
]


def extract(path: Path = RAW_PATH) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"Raw CSV file not found: {path}")

    df = pd.read_csv(path)
    missing = sorted(set(REQUIRED_RAW_COLUMNS) - set(df.columns))
    if missing:
        raise ValueError(f"CSV is missing required columns: {', '.join(missing)}")
    return df


def transform(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()

    for col in df.columns:
        if not pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].astype(str).str.strip()

    try:
        df["CallDate"] = pd.to_datetime(df["CallDate"], format="%m/%d/%Y")
        call_time = pd.to_datetime(df["CallTime"], format="%H:%M:%S")
    except ValueError as exc:
        raise ValueError(
            "Unexpected date/time format; expected CallDate %m/%d/%Y and "
            "CallTime %H:%M:%S."
        ) from exc
    df["Hour"] = call_time.dt.hour
    df["CallDateTime"] = df["CallDate"] + pd.to_timedelta(
        call_time.dt.hour * 3600 + call_time.dt.minute * 60 + call_time.dt.second, unit="s"
    )

    df["Year"] = df["CallDate"].dt.year
    df["Quarter"] = "Q" + df["CallDate"].dt.quarter.astype(str)
    df["FiscalQuarter"] = df["Year"].astype(str) + "-" + df["Quarter"]
    df["Month"] = df["CallDate"].dt.strftime("%Y-%m")
    df["MonthStart"] = df["CallDate"].dt.to_period("M").dt.to_timestamp()
    df["WeekStart"] = df["CallDate"] - pd.to_timedelta(df["CallDate"].dt.day_of_week, unit="D")
    df["DayOfWeek"] = df["CallDate"].dt.day_name()
    quarter_start = df["CallDate"].dt.to_period("Q").dt.start_time
    df["WeekOfQuarter"] = (df["CallDate"] - quarter_start).dt.days // 7 + 1

    for col in YES_NO_COLS:
        df[col] = df[col].str.lower().eq("yes")

    df["WaitMinutes"] = df["WaitTimeSeconds"] / 60
    df["WaitBin"] = pd.cut(
        df["WaitTimeSeconds"], bins=WAIT_BIN_EDGES, labels=WAIT_BIN_LABELS
    ).astype(str)

    df["IsResolved"] = df["CallOutcome"].eq("Issue Resolved")
    df["IsFirstContactResolution"] = df["ResolutionStatus"].eq("Resolved - First Contact")
    df["IsEscalated"] = df["ResolutionStatus"].eq("Escalated to Supervisor")
    df["IsComplaint"] = df["CallOutcome"].eq("Complaint Logged")
    df["TrafficLabel"] = np.where(df["IsPeakTraffic"], "Peak", "Off-peak")

    return df.sort_values("CallID").reset_index(drop=True)


def validate(df: pd.DataFrame) -> list[tuple[str, bool, str]]:
    checks: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))

    add("CallID is unique", df["CallID"].is_unique)
    add("No missing values", df.isna().sum().sum() == 0, f"{int(df.isna().sum().sum())} nulls")
    add("Wait time is non-negative", (df["WaitTimeSeconds"] >= 0).all())
    add("Call duration is positive", (df["CallDurationMinutes"] > 0).all())
    add("Sentiment score within -2..2", df["CustomerSentimentScore"].between(-2, 2).all())
    add(
        "Every call has an outcome",
        df["CallOutcome"].ne("").all() and df["ResolutionStatus"].ne("").all(),
    )
    add(
        "Dates parsed",
        df["CallDate"].notna().all(),
        f"{df['CallDate'].min():%Y-%m-%d} to {df['CallDate'].max():%Y-%m-%d}",
    )
    constant = [c for c in ["AbandonedFlag"] if df[c].nunique() == 1]
    add(
        "No constant-value analysis columns",
        not constant,
        f"constant: {constant}" if constant else "",
    )
    return checks


def load(df: pd.DataFrame, path: Path = PROCESSED_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path


def run(raw_path: Path = RAW_PATH, out_path: Path = PROCESSED_PATH, verbose: bool = True):
    raw = extract(raw_path)
    df = transform(raw)
    results = validate(df)
    load(df, out_path)
    if verbose:
        print(f"Extracted {len(raw):,} rows x {raw.shape[1]} cols from {raw_path.name}")
        print(f"Transformed to {df.shape[1]} cols")
        for name, ok, detail in results:
            print(f"  [{'PASS' if ok else 'WARN'}] {name} {('- ' + detail) if detail else ''}")
        print(f"Wrote {out_path}")
    return df, results


def read_processed(path: Path = PROCESSED_PATH) -> pd.DataFrame:
    return pd.read_csv(path, parse_dates=DATE_COLS)


def get_data(raw_path: Path = RAW_PATH, processed_path: Path = PROCESSED_PATH) -> pd.DataFrame:
    stale = (not processed_path.exists()) or (
        raw_path.exists() and raw_path.stat().st_mtime > processed_path.stat().st_mtime
    )
    if stale:
        run(raw_path, processed_path, verbose=False)
    return read_processed(processed_path)


if __name__ == "__main__":
    run()