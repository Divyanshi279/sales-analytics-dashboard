# Sales Analytics Dashboard

Hi, I'm Divyanshi, a final-year B.Tech student. I built this project to
practise the full flow of a data analytics task — cleaning messy data,
writing SQL for KPIs, and turning the results into charts and simple
findings. I wanted to understand things like: which regions and categories
actually make money, when do sales peak, and which customers are worth
focusing on?

One honest note first: the data is **synthetic**. I generated it with
`src/generate_data.py` (fixed seed 42), so it is not any real company's
data and I'm not claiming any business impact. I added a little mess on
purpose — duplicate rows, some missing region/channel values, and
inconsistent capitalisation — so the cleaning step had real work to do.
Because the seed is fixed, anyone who runs this gets exactly the same
numbers I have written below.

## Main numbers

| KPI | Value |
|---|---|
| Clean transactions analysed | 12,500 orders (1 Jan 2024 – 31 Dec 2025) |
| Unique customers | 5,554 |
| Total revenue (net of discount) | ₹9.95 crore (₹99,549,733) |
| Total profit | ₹3.33 crore (₹33,283,239) |
| Overall profit margin | 33.43% |
| Average order value | ₹7,964 |
| Average discount | 8.17% |
| Revenue growth 2024 → 2025 | +12.0% (₹4.70 cr → ₹5.26 cr) |

## Charts

![Monthly revenue and profit](outputs/monthly_revenue_profit.svg)

![Revenue by region](outputs/revenue_by_region.svg)

![Revenue vs profit by category](outputs/revenue_profit_by_category.svg)

![Seasonality](outputs/seasonality.svg)

## What I found

1. **Sales grow, with a festive peak.** Revenue went up 12.0% year over
   year (₹4.70 cr in 2024 → ₹5.26 cr in 2025) on 10.9% more orders, and
   margin stayed almost the same (33.37% → 33.49%). October is the
   strongest month (average ₹53.1 lakh across the two years), about 57%
   above February (₹33.8 lakh), and there is a dip in June (₹34.6 lakh).
   If this were a real business, I would plan stock and campaigns mainly
   for Sep–Dec.

2. **Three regions bring most of the revenue.** North (29.7%), South
   (26.3%) and West (20.3%) together make 76.3% of revenue. Margins are
   similar everywhere (33.2–34.2%), so this is a volume difference, not a
   pricing difference.

3. **Electronics brings revenue, Beauty brings margin.** Electronics is
   44.6% of revenue (₹4.44 cr) but has the lowest margin of the major
   categories at 28.4%. Beauty is only 7.2% of revenue but earns a 54.8%
   margin, and Apparel has the second-highest revenue (₹2.11 cr) with a
   39.7% margin. So growing Beauty/Apparel while protecting Electronics
   volume looks like the best margin lever in this data.

4. **Top product:** Smart Watch alone is ₹1.48 cr revenue (744 orders,
   30.6% margin), then Mechanical Keyboard (₹1.04 cr) and Air Fryer
   (₹1.03 cr, but only 21.8% margin — high revenue, thin profit).

5. **Online is half the business.** Online is ₹5.00 cr (50.2% of revenue)
   with a slightly lower average order value (₹7,729) than Retail Store
   (₹8,236) and Wholesale (₹8,225).

6. **Business customers order less but spend much more.** SMB customers
   placed only 2,517 orders vs 7,632 Consumer orders, yet made slightly
   more revenue (₹3.43 cr vs ₹3.42 cr) because their average order value
   is about 3× higher (₹13,617 vs ₹4,487). Corporate is similar
   (₹13,197 AOV). Keeping SMB/Corporate customers happy matters a lot
   here.

7. **Early customers came back — with a caveat.** 84.4% of customers
   first seen in 2024Q1 ordered again in the window, worth ₹22,124
   revenue per customer. Later groups look lower mainly because they had
   less time to come back before the data ends, so I should not compare
   cohorts directly without a fixed time window.

## How the project works

`src/generate_data.py` creates the raw file (12,575 rows including the
mess). `src/pipeline.py` then cleans it with pandas, loads it into SQLite
(`data/sales.db`), runs the queries in `sql/queries.sql`, and saves
summary CSVs and charts in `outputs/`.

Cleaning I actually did: removed 75 duplicate orders, fixed
category/region/channel text (case and extra spaces), filled 125 missing
regions and 101 missing channels with an `Unknown` label so revenue is
not silently dropped, parsed dates, checked quantity/price are positive,
and calculated `revenue`, `cost` and `profit` for each order. The whole
pipeline takes about 2 seconds on my laptop.

## KPI definitions

- **Revenue** = `quantity × unit_price × (1 − discount_pct)`
- **Cost** = `quantity × unit_cost`
- **Profit** = `revenue − cost`
- **Profit margin %** = `SUM(profit) / SUM(revenue) × 100`
- **Average order value** = `SUM(revenue) / COUNT(orders)`
- **Repeat rate** = share of a first-order-quarter group that ordered
  more than once in the full window
- **Seasonality** = average monthly revenue by calendar month across the
  two years

## How to run

```bash
pip install -r requirements.txt
python src/generate_data.py   # creates data/raw_sales.csv
python src/pipeline.py        # cleans, loads SQLite, writes outputs/
```

The summary CSVs in `outputs/` can also be used to rebuild the same views
in Power BI or Tableau.

## Files

```
src/generate_data.py   # creates the synthetic data
src/pipeline.py        # cleaning + SQL analysis + charts
sql/queries.sql        # all the KPI queries
data/                  # raw data and the SQLite database
outputs/               # summary CSVs and charts
```

## What I learned

- Cleaning is not a small step. Duplicates and missing values changed
  the numbers, so I learned to check them first instead of jumping
  straight to charts.
- Writing KPI logic in SQL (GROUP BY, subqueries, CASE) instead of only
  in pandas made the definitions clearer and easier to reuse.
- Revenue and profit can tell different stories — Electronics vs Beauty
  taught me to always look at margin, not just sales.
- Cohort numbers can mislead if groups have different amounts of time.
  I learned to note that instead of just reporting the percentage.

## Limitations

The data is synthetic, so the patterns are ones I put into the generator
(seasonality, regional mix, segment behaviour). The findings show my
method, not real market truth. With real data I would first check
returns, cancellations and how discounts/tax are recorded, report the
`Unknown` values back to the source team instead of filling them, add
RFM segmentation, and build these KPIs into a proper Power BI dashboard.
I would also test ideas (like promoting Beauty/Apparel) before
recommending them as decisions.
