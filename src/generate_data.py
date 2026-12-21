"""Create the synthetic sales data for this project.

This is simulated data for learning, not data from any real company.
I fixed the random seed, so every run makes the same file and the
README numbers can be checked.

I also added some mess on purpose (duplicates, missing region/channel,
mixed capitalisation) so the cleaning step has something to fix.
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_TRANSACTIONS = 12_500
START_DATE = "2024-01-01"
END_DATE = "2025-12-31"

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw_sales.csv"

REGIONS = ["North", "South", "East", "West", "Central"]
REGION_WEIGHTS = [0.30, 0.27, 0.15, 0.20, 0.08]
CHANNELS = ["Online", "Retail Store", "Wholesale"]
CHANNEL_WEIGHTS = [0.52, 0.33, 0.15]
SEGMENTS = ["Consumer", "Corporate", "SMB"]
SEGMENT_WEIGHTS = [0.62, 0.18, 0.20]

# category -> list of (product, typical unit price INR, gross margin %)
CATALOG = {
    "Electronics": [
        ("Wireless Earbuds", 2999, 0.32),
        ("Smart Watch", 5999, 0.36),
        ("Bluetooth Speaker", 3499, 0.30),
        ("Laptop Stand", 1499, 0.42),
        ("Mechanical Keyboard", 4499, 0.34),
    ],
    "Apparel": [
        ("Cotton T-Shirt", 799, 0.48),
        ("Denim Jeans", 1799, 0.44),
        ("Running Shoes", 2799, 0.40),
        ("Winter Jacket", 3499, 0.46),
        ("Yoga Leggings", 1299, 0.50),
    ],
    "Home & Living": [
        ("LED Desk Lamp", 1199, 0.45),
        ("Ceramic Dinner Set", 2499, 0.38),
        ("Cotton Bedsheet Set", 1599, 0.47),
        ("Air Fryer", 6999, 0.28),
        ("Storage Organiser", 899, 0.52),
    ],
    "Beauty": [
        ("Vitamin C Serum", 999, 0.58),
        ("Matte Lipstick", 549, 0.62),
        ("Hair Care Combo", 1299, 0.55),
        ("Sunscreen SPF 50", 699, 0.57),
        ("Perfume 100ml", 2199, 0.60),
    ],
    "Sports": [
        ("Yoga Mat", 999, 0.50),
        ("Dumbbell Set 10kg", 1999, 0.36),
        ("Cricket Bat", 3299, 0.33),
        ("Resistance Bands Set", 649, 0.54),
        ("Insulated Water Bottle", 899, 0.49),
    ],
}
CATEGORY_WEIGHTS = {
    "Electronics": 0.30,
    "Apparel": 0.26,
    "Home & Living": 0.18,
    "Beauty": 0.15,
    "Sports": 0.11,
}

# Seasonal demand index by month (festive peak Oct-Nov, summer dip Jun).
SEASONALITY = {
    1: 0.92, 2: 0.90, 3: 1.02, 4: 1.00, 5: 0.97, 6: 0.88,
    7: 0.94, 8: 1.03, 9: 1.08, 10: 1.28, 11: 1.22, 12: 1.12,
}


def generate() -> pd.DataFrame:
    rng = np.random.default_rng(SEED)

    dates = pd.date_range(START_DATE, END_DATE, freq="D")
    # Weight each day by seasonality, a gentle growth trend and weekends,
    # so the generated series has discoverable patterns.
    day_index = np.arange(len(dates))
    weights = np.array(
        [
            SEASONALITY[d.month]
            * (1 + 0.00035 * i)          # ~13% growth per year
            * (1.18 if d.dayofweek >= 5 else 1.0)
            for i, d in enumerate(dates)
        ]
    )
    weights = weights / weights.sum()
    order_dates = rng.choice(dates, size=N_TRANSACTIONS, p=weights)

    categories = rng.choice(
        list(CATEGORY_WEIGHTS), size=N_TRANSACTIONS,
        p=list(CATEGORY_WEIGHTS.values()),
    )
    products, unit_prices, margins = [], [], []
    for cat in categories:
        name, price, margin = CATALOG[cat][rng.integers(len(CATALOG[cat]))]
        products.append(name)
        # Small price variation around the catalogue price.
        unit_prices.append(round(price * rng.normal(1.0, 0.04), 2))
        margins.append(margin)

    unit_prices = np.array(unit_prices)
    margins = np.array(margins)
    unit_costs = np.round(unit_prices * (1 - margins), 2)

    channels = rng.choice(CHANNELS, size=N_TRANSACTIONS, p=CHANNEL_WEIGHTS)

    # Segment and home region are properties of the customer, not the order,
    # so assign them once per customer and map them onto each transaction.
    n_customers = 6_500
    customer_segment = rng.choice(SEGMENTS, size=n_customers, p=SEGMENT_WEIGHTS)
    customer_region = rng.choice(REGIONS, size=n_customers, p=REGION_WEIGHTS)
    customer_idx = rng.integers(0, n_customers, N_TRANSACTIONS)
    segments = customer_segment[customer_idx]
    regions = customer_region[customer_idx]
    # Corporate/SMB buyers order in larger quantities, more often wholesale.
    quantity = np.where(
        segments == "Consumer",
        rng.integers(1, 4, N_TRANSACTIONS),
        rng.integers(2, 11, N_TRANSACTIONS),
    )
    discount_pct = np.round(
        np.clip(rng.normal(0.08, 0.06, N_TRANSACTIONS), 0, 0.35), 3
    )

    customer_ids = 10001 + customer_idx

    df = pd.DataFrame(
        {
            "order_id": [f"ORD-{i:06d}" for i in range(1, N_TRANSACTIONS + 1)],
            "order_date": pd.to_datetime(order_dates).strftime("%Y-%m-%d"),
            "customer_id": [f"CUST-{c}" for c in customer_ids],
            "customer_segment": segments,
            "region": regions,
            "channel": channels,
            "category": categories,
            "product": products,
            "quantity": quantity,
            "unit_price": unit_prices,
            "unit_cost": unit_costs,
            "discount_pct": discount_pct,
        }
    ).sort_values("order_date").reset_index(drop=True)

    # --- Inject realistic messiness for the ETL step to clean -------------
    messy = df.copy()
    # 0.6% exact duplicate rows
    dupes = messy.sample(frac=0.006, random_state=SEED)
    messy = pd.concat([messy, dupes], ignore_index=True)
    # ~1% missing region, ~0.8% missing channel
    messy.loc[messy.sample(frac=0.010, random_state=SEED + 1).index, "region"] = np.nan
    messy.loc[messy.sample(frac=0.008, random_state=SEED + 2).index, "channel"] = np.nan
    # Inconsistent category capitalisation / whitespace on ~3% of rows
    idx = messy.sample(frac=0.03, random_state=SEED + 3).index
    messy.loc[idx, "category"] = messy.loc[idx, "category"].str.lower().str.strip() + " "

    return messy.sample(frac=1, random_state=SEED).reset_index(drop=True)


def main() -> None:
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    df = generate()
    df.to_csv(RAW_PATH, index=False)
    print(f"Wrote {len(df):,} raw rows to {RAW_PATH}")


if __name__ == "__main__":
    main()
