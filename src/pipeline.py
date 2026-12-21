"""Main pipeline for the sales dashboard project.

What it does, in order:
1. Reads data/raw_sales.csv (synthetic data, see generate_data.py)
2. Cleans it: duplicates, text fields, missing region/channel, dates,
   and adds revenue / cost / profit columns
3. Saves the clean table to SQLite (data/sales.db)
4. Runs the KPI queries in sql/queries.sql and writes summary CSVs
   and charts to outputs/

Run:  python src/pipeline.py
"""

import sqlite3
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw_sales.csv"
DB_PATH = ROOT / "data" / "sales.db"
SQL_PATH = ROOT / "sql" / "queries.sql"
OUTPUTS = ROOT / "outputs"

# --- Chart styling -----------------------------------------------------------
NAVY = "#1f3a5f"
TEAL = "#2a9d8f"
AMBER = "#e9a03b"
CORAL = "#e76f51"
GREY = "#6c757d"
PALETTE = [NAVY, TEAL, AMBER, CORAL, "#7b6d8d"]

plt.rcParams.update(
    {
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "#dee2e6",
        "axes.grid": True,
        "grid.color": "#e9ecef",
        "grid.linewidth": 0.7,
        "font.size": 10,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
    }
)


def inr_lakh(x, _pos=None):
    """Format an INR amount in lakhs for axis labels."""
    return f"₹{x / 100_000:.0f}L"


# --- ETL ---------------------------------------------------------------------
def extract() -> pd.DataFrame:
    return pd.read_csv(RAW_PATH)


def transform(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    report = {"raw_rows": len(df)}

    df = df.drop_duplicates(subset="order_id").copy()
    report["duplicates_removed"] = report["raw_rows"] - len(df)

    # Standardise text fields (fixes the injected case/whitespace mess).
    for col in ["category", "region", "channel", "customer_segment", "product"]:
        df[col] = df[col].astype("string").str.strip().str.title()
    df["customer_segment"] = df["customer_segment"].replace({"Smb": "SMB"})

    # Missing dimensions become an explicit "Unknown" bucket rather than
    # silently dropping revenue from regional/channel cuts.
    report["missing_region_filled"] = int(df["region"].isna().sum())
    report["missing_channel_filled"] = int(df["channel"].isna().sum())
    df["region"] = df["region"].fillna("Unknown")
    df["channel"] = df["channel"].fillna("Unknown")

    df["order_date"] = pd.to_datetime(df["order_date"])
    df = df[(df["quantity"] > 0) & (df["unit_price"] > 0)]

    # Derived money columns. Revenue is net of discount; profit uses the
    # discounted selling price minus unit cost.
    df["revenue"] = (
        df["quantity"] * df["unit_price"] * (1 - df["discount_pct"])
    ).round(2)
    df["cost"] = (df["quantity"] * df["unit_cost"]).round(2)
    df["profit"] = (df["revenue"] - df["cost"]).round(2)

    df["order_month"] = df["order_date"].dt.to_period("M").astype(str)
    df["order_year"] = df["order_date"].dt.year
    df["month_num"] = df["order_date"].dt.month

    report["clean_rows"] = len(df)
    return df.sort_values("order_date").reset_index(drop=True), report


def load(df: pd.DataFrame) -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    df.to_sql("sales", conn, if_exists="replace", index=False)
    conn.commit()
    return conn


# --- Analysis ----------------------------------------------------------------
def run_queries(conn: sqlite3.Connection) -> dict[str, pd.DataFrame]:
    """Run each query in sql/queries.sql and save the result as a CSV."""
    sql_text = SQL_PATH.read_text()
    results = {}
    for block in sql_text.split("-- name:"):
        block = block.strip()
        if not block:
            continue
        name, _, query = block.partition("\n")
        name = name.strip()
        if "SELECT" not in query.upper():  # file header comment block
            continue
        frame = pd.read_sql_query(query.strip().rstrip(";"), conn)
        frame.to_csv(OUTPUTS / f"{name}.csv", index=False)
        results[name] = frame
        print(f"  {name}: {len(frame)} rows -> outputs/{name}.csv")
    return results


def cohort_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """Group customers by the quarter of their first order."""
    first = df.groupby("customer_id")["order_date"].min().rename("first_order")
    merged = df.join(first, on="customer_id")
    merged["cohort"] = merged["first_order"].dt.to_period("Q").astype(str)
    cohort = (
        merged.groupby("cohort")
        .agg(
            customers=("customer_id", "nunique"),
            orders=("order_id", "count"),
            revenue=("revenue", "sum"),
        )
        .reset_index()
    )
    # Share of each cohort that ordered more than once (in the full window).
    order_counts = df.groupby("customer_id")["order_id"].count()
    repeat_ids = set(order_counts[order_counts > 1].index)
    cohort["repeat_customers"] = [
        merged[(merged["cohort"] == c)]["customer_id"].isin(repeat_ids).groupby(
            merged[(merged["cohort"] == c)]["customer_id"]
        ).first().sum()
        for c in cohort["cohort"]
    ]
    cohort["repeat_rate_pct"] = (
        cohort["repeat_customers"] / cohort["customers"] * 100
    ).round(1)
    cohort["revenue_per_customer"] = (
        cohort["revenue"] / cohort["customers"]
    ).round(0)
    cohort.to_csv(OUTPUTS / "cohort_summary.csv", index=False)
    return cohort


# --- Charts ------------------------------------------------------------------
def chart_monthly_trend(monthly: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(10, 4.6))
    x = monthly["order_month"]
    ax.plot(x, monthly["revenue"], color=NAVY, lw=2.4, marker="o", ms=4,
            label="Revenue")
    ax.plot(x, monthly["profit"], color=TEAL, lw=2.2, marker="o", ms=4,
            label="Profit")
    ax.fill_between(x, monthly["revenue"], alpha=0.08, color=NAVY)
    ax.set_title("Monthly Revenue and Profit (Jan 2024 – Dec 2025)")
    ax.set_ylabel("INR")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(inr_lakh))
    ax.tick_params(axis="x", rotation=45)
    for label in ax.get_xticklabels():
        label.set_ha("right")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUTPUTS / "monthly_revenue_profit.png", dpi=200); fig.savefig(OUTPUTS / "monthly_revenue_profit.svg")
    plt.close(fig)


def chart_region(region: pd.DataFrame) -> None:
    region = region[region["region"] != "Unknown"].sort_values(
        "revenue", ascending=True
    )
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    bars = ax.barh(region["region"], region["revenue"],
                   color=PALETTE[: len(region)])
    ax.set_title("Revenue by Region")
    ax.set_xlabel("Revenue (INR)")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(inr_lakh))
    for bar, margin in zip(bars, region["profit_margin_pct"]):
        ax.text(bar.get_width() * 1.01, bar.get_y() + bar.get_height() / 2,
                f"margin {margin:.1f}%", va="center", fontsize=9, color=GREY)
    ax.set_xlim(0, region["revenue"].max() * 1.22)
    fig.tight_layout()
    fig.savefig(OUTPUTS / "revenue_by_region.png", dpi=200); fig.savefig(OUTPUTS / "revenue_by_region.svg")
    plt.close(fig)


def chart_category(category: pd.DataFrame) -> None:
    category = category.sort_values("revenue", ascending=False)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    x = range(len(category))
    ax.bar([i - 0.2 for i in x], category["revenue"], width=0.4,
           color=NAVY, label="Revenue")
    ax.bar([i + 0.2 for i in x], category["profit"], width=0.4,
           color=TEAL, label="Profit")
    ax.set_xticks(list(x))
    ax.set_xticklabels(category["category"])
    ax.set_title("Revenue vs Profit by Category")
    ax.set_ylabel("INR")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(inr_lakh))
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUTPUTS / "revenue_profit_by_category.png", dpi=200); fig.savefig(OUTPUTS / "revenue_profit_by_category.svg")
    plt.close(fig)


def chart_seasonality(seasonal: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(9, 4.4))
    colours = [CORAL if v == seasonal["avg_monthly_revenue"].max() else TEAL
               for v in seasonal["avg_monthly_revenue"]]
    ax.bar(seasonal["month_name"], seasonal["avg_monthly_revenue"],
           color=colours)
    ax.set_title("Seasonality: Average Monthly Revenue by Calendar Month")
    ax.set_ylabel("Avg revenue (INR)")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(inr_lakh))
    ax.tick_params(axis="x", rotation=30)
    for label in ax.get_xticklabels():
        label.set_ha("right")
    fig.tight_layout()
    fig.savefig(OUTPUTS / "seasonality.png", dpi=200); fig.savefig(OUTPUTS / "seasonality.svg")
    plt.close(fig)


# --- Main --------------------------------------------------------------------
def main() -> None:
    started = time.perf_counter()
    OUTPUTS.mkdir(parents=True, exist_ok=True)

    print("Extracting raw data...")
    raw = extract()
    print("Transforming...")
    clean, report = transform(raw)
    clean.to_csv(OUTPUTS / "clean_sales.csv", index=False)
    print(f"  raw rows: {report['raw_rows']:,}")
    print(f"  duplicates removed: {report['duplicates_removed']}")
    print(f"  missing region filled: {report['missing_region_filled']}")
    print(f"  missing channel filled: {report['missing_channel_filled']}")
    print(f"  clean rows: {report['clean_rows']:,}")

    print("Loading to SQLite and running SQL KPI queries...")
    conn = load(clean)
    results = run_queries(conn)
    conn.close()

    print("Running cohort analysis...")
    cohort = cohort_analysis(clean)
    print(cohort.to_string(index=False))

    print("Rendering charts...")
    chart_monthly_trend(results["monthly_trend"])
    chart_region(results["region_performance"])
    chart_category(results["category_performance"])
    chart_seasonality(results["seasonality"])

    elapsed = time.perf_counter() - started
    print(f"\nPipeline finished in {elapsed:.2f} seconds.")
    print(f"Outputs written to {OUTPUTS}")


if __name__ == "__main__":
    main()
