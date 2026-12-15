# IST356 Project
# Bank Call Center Analytics Pipeline (Streamlit)

![Power BI executive summary](assets/executive_summary.png)
*The Power BI executive summary this project is based on.*

## Project description

This project is a data pipeline and interactive Streamlit dashboard for a bank operations call center. It reads 3,000 call records from a CSV file, cleans and validates them with pandas, saves an analysis-ready file, and feeds a dashboard with dropdown filters and Plotly and Seaborn charts covering resolution rate, wait time, customer sentiment, call volume and agent performance. I first analysed this data set in Power BI for an internship technical interview; I rebuilt it in Python because I'd rather pick a measure and a grouping from dropdown menus and see a chart than dig through Excel, and so the analysis is repeatable and tested. It is meant for a call center manager or executive who needs quick answers about how the center is performing.

## What the dashboard shows

| Tab | Contents |
|---|---|
| Executive Summary | KPI cards; weekly resolution, wait and sentiment trends; sentiment donut; call outcomes by quarter; Tier Resolution Index (peak vs off-peak); quarter-end volume vs productivity; insights re-written for the current filters |
| Operational Metrics | Calls by channel and call type, wait-time buckets, sentiment scores, calls per day and per month |
| Agent Performance | Wait vs sentiment scatter, sentiment and escalation by agent, agent table |
| Explorer | Dropdowns for **Measure**, **By**, **Split by** and chart type, plus a data table and CSV download |
| Data & Pipeline | Data-quality checks and the filtered data |

Sidebar dropdown filters: date range, year, quarter, channel, agent skill tier, and under *More filters*: call type, customer segment, language, queue, shift, traffic, agent.


## Data source

`data/raw/BPPR_CallCenter_Challenge_Data.csv` has 3,000 call records (Jan 1 to Dec 31, 2024) and 23 columns: call type, channel, wait time and duration, resolution status and outcome, agent ID and skill tier, customer segment and language, queue, shift, peak/billing-cycle/system-issue flags, callback offers, and customer sentiment. It was provided to me as part of a technical interview challenge for a bank call center internship. The pipeline reads the file with code (`extract()` in `code/pipeline.py`); nothing needs to be downloaded and no API keys or secrets are used.

## How the pipeline works

```
code/app.py
    │ load_data() [Streamlit cache]
    ▼
pipeline.get_data()
    │
    ├─ processed file missing or older than raw CSV:
    │      data/raw/BPPR_CallCenter_Challenge_Data.csv
    │          └─► extract ─► transform ─► validate ─► load
    │                                                   │
    │                                                   ▼
    │                                        cache/calls_clean.csv
    │
    └─ processed file is current:
           read cache/calls_clean.csv
                    │
                    ▼
             filtered DataFrame
                    │
          ┌─────────┴─────────┐
          ▼                   ▼
    code/metrics.py     code/charts.py
          └─────────┬─────────┘
                    ▼
             dashboard display
```

| Stage | What it does |
|---|---|
| Extract | Reads the CSV; raises a clear error if the file is missing, unreadable, or lacks required columns |
| Transform | Parses dates and times, converts Yes/No text to booleans, converts wait seconds to minutes, buckets wait times, adds week/month/quarter fields and outcome flags |
| Validate | Checks unique IDs, no nulls, valid ranges, parsed dates, and flags constant columns |
| Load | Saves the clean data to `cache/calls_clean.csv` for the dashboard |

## Project structure

```
code/
  pipeline.py      ETL: extract, transform, validate, load
  metrics.py       measure and grouping definitions (no UI code, so it is testable)
  charts.py        Plotly and Seaborn chart builders
  app.py           Streamlit interface
data/raw/          original CSV
cache/             pipeline output (rebuilt automatically)
tests/             pytest unit and smoke tests
assets/            screenshot of the Power BI report
```

### Development history

- **Power BI analysis:** I began by exploring the call records and building the original Power BI summary. Its reported figures became reference checks for the Python version, including Tier 1 resolution changing from 79.0% off-peak to 73.7% at peak and complaints rising from 2.0% in Q1 to 4.2% in Q3.
- **Reusable data pipeline:** I added the source CSV at `data/raw/` and implemented `code/pipeline.py` to clean and derive fields, validate data quality, and write `cache/calls_clean.csv`.
- **Metrics and dashboard:** I separated calculations into `code/metrics.py`, chart creation into `code/charts.py`, and assembled the interactive filters, tabs, and Explorer in `code/app.py`.
- **Testing and integration:** I added pipeline, metric, and chart tests, made the metrics test module discoverable by pytest, and converted the wait-time and sentiment-score distributions to Seaborn.

### Metric definitions

| Metric | Definition |
|---|---|
| Resolution Rate | Share of calls with outcome *Issue Resolved* |
| First-Contact Resolution | Share with status *Resolved - First Contact* |
| Escalation Rate | Share with status *Escalated to Supervisor* |
| Complaint Rate | Share with outcome *Complaint Logged* |
| Tier Resolution Index | A tier's resolution rate ÷ the center-wide resolution rate (1.00 = average) |
| Calls per agent-day | Calls per day ÷ distinct agents who took calls that day |
| Quarter | Calendar quarter |

## Techniques used in this project

| Technique | Where | Why it fits |
|---|---|---|
| CSV input/output and pipeline stages | `extract()`, `load()` in `code/pipeline.py` | Reads the supplied CSV, transforms and validates it, then writes the processed file |
| Date and time handling (`to_datetime`, `.dt` accessors, periods) | `transform()` in `code/pipeline.py` | Parses raw dates and creates week, month and quarter fields for trend analysis |
| Data cleaning and type conversion | `transform()` in `code/pipeline.py` | Strips text whitespace and converts Yes/No fields to booleans |
| Derived columns and conditional logic | `transform()` in `code/pipeline.py` | Adds calendar fields, outcome flags and a peak/off-peak label |
| Binning (`pd.cut`) | `transform()` in `code/pipeline.py` | Groups wait times into buckets for the distribution chart |
| Data validation | `validate()` in `code/pipeline.py`; Data & Pipeline tab in `code/app.py` | Checks IDs, missing values, ranges, outcomes and parsed dates, then displays the results |
| Grouping and aggregation (`groupby`/`agg`), reshaping (`unstack`) | `code/metrics.py` | Calculates measures for different groupings and compares resolution rates by tier |
| Filtering with boolean masks | Sidebar filters in `code/app.py` | Applies selected dates, years, quarters, channels and other dimensions to the displayed calls |
| Streamlit widgets, tabs and caching | `code/app.py` | Provides interactive filters and dashboard tabs, and caches the loaded data |
| Seaborn and Matplotlib charts | `wait_bins()` and `sentiment_score_distribution()` in `code/charts.py`; `st.pyplot()` in `code/app.py` | Creates static bar charts for wait-time and sentiment-score distributions |
| Plotly visualizations (`px`, `graph_objects`, secondary axes) | `code/charts.py` | Builds interactive charts, including trends and a dual-axis productivity chart |
| Pytest tests, fixtures and smoke testing | `tests/` | Checks metrics against Power BI figures and verifies pipeline output and chart creation |

## Limitations and next steps

- One year of data, so no year-over-year comparison.
- `AbandonedFlag` is "No" on every row, so abandonment can't be analysed; the validator flags this.
- The Power BI report's 13-week forecasts and target lines are not recreated.
- `Shift` does not always match the call time (for example, a 20:55 call labelled *Afternoon*); I kept it as provided.
- Each agent has only about 250 calls, so small agent differences are mostly noise.
- The dashboard has no automated UI tests; only the pipeline and metrics are tested.

## AI use statement

I used the VS Chatbox while building this project.

- **What I used it for:** setting up the project structure to fit the course template, working out my Power BI metric definitions from the numbers quoted in my dashboard, and checking the code if it ran ok and everything was smoothly.
- **What I did myself:** chose the data set and the question, built the original Power BI dashboard, decided which charts and filters I wanted, then ran, read and tested the code, scaffoled the code using hashtags and used the Chatbox recommendations (checked them througulhy)
- **A time the AI's output was wrong or needed changing:** * The Chatbox here inside VS Code gives suggestions. These suggestions started of well, but wouldnt exactly get what I was trying to produce, so sometimes I had to individually check each line and coroborate with what I learned in the ourse.

I reviewed all AI-generated code and can explain it.
