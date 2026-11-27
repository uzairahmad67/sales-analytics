"""
Sales Analytics Dashboard
Tech: Python, SQL (SQLite), pandas, matplotlib

What this script does:
1. Generates a sample sales dataset (CSV)
2. Loads it into a SQLite database
3. Answers business questions using SQL queries
4. Does extra analysis with pandas
5. Saves charts and a text report in the /output folder

Run:  python sales_analysis.py
"""

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # lets charts be saved without opening a window
import matplotlib.pyplot as plt
import pandas as pd

OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)
CSV_PATH = OUTPUT_DIR / "sales_data.csv"
DB_PATH = OUTPUT_DIR / "sales.db"

# ---------------------------------------------------------------
# STEP 1: Generate sample data
# ---------------------------------------------------------------
PRODUCTS = {
    "Laptop": ("Electronics", 55000),
    "Smartphone": ("Electronics", 22000),
    "Headphones": ("Electronics", 2500),
    "Office Chair": ("Furniture", 7500),
    "Study Desk": ("Furniture", 9000),
    "Notebook Pack": ("Stationery", 300),
    "Pen Set": ("Stationery", 150),
    "Backpack": ("Accessories", 1800),
    "Water Bottle": ("Accessories", 500),
}
REGIONS = ["North", "South", "East", "West"]


def generate_data(n_rows=1500, seed=42):
    random.seed(seed)
    start = date(2025, 1, 1)
    rows = []
    for order_id in range(1, n_rows + 1):
        product = random.choice(list(PRODUCTS))
        category, price = PRODUCTS[product]
        rows.append(
            {
                "order_id": order_id,
                "order_date": start + timedelta(days=random.randint(0, 364)),
                "customer_id": random.randint(1, 300),
                "product": product,
                "category": category,
                "region": random.choice(REGIONS),
                "quantity": random.randint(1, 5),
                "unit_price": price,
            }
        )
    df = pd.DataFrame(rows)
    df.to_csv(CSV_PATH, index=False)
    print(f"[1/5] Generated {len(df)} rows -> {CSV_PATH}")
    return df


# ---------------------------------------------------------------
# STEP 2: Load into SQLite
# ---------------------------------------------------------------
def load_to_sqlite(df):
    conn = sqlite3.connect(DB_PATH)
    df.to_sql("sales", conn, if_exists="replace", index=False)
    print(f"[2/5] Loaded data into SQLite database -> {DB_PATH}")
    return conn


# ---------------------------------------------------------------
# STEP 3: SQL queries
# ---------------------------------------------------------------
QUERIES = {
    "Total revenue by category": """
        SELECT category,
               SUM(quantity * unit_price) AS revenue
        FROM sales
        GROUP BY category
        ORDER BY revenue DESC;
    """,
    "Top 5 products by revenue": """
        SELECT product,
               SUM(quantity)              AS units_sold,
               SUM(quantity * unit_price) AS revenue
        FROM sales
        GROUP BY product
        ORDER BY revenue DESC
        LIMIT 5;
    """,
    "Revenue by region": """
        SELECT region,
               COUNT(*)                   AS orders,
               SUM(quantity * unit_price) AS revenue
        FROM sales
        GROUP BY region
        ORDER BY revenue DESC;
    """,
    "Top 5 customers": """
        SELECT customer_id,
               COUNT(*)                   AS orders,
               SUM(quantity * unit_price) AS total_spent
        FROM sales
        GROUP BY customer_id
        ORDER BY total_spent DESC
        LIMIT 5;
    """,
    "Monthly revenue": """
        SELECT strftime('%Y-%m', order_date) AS month,
               SUM(quantity * unit_price)    AS revenue
        FROM sales
        GROUP BY month
        ORDER BY month;
    """,
}


def run_queries(conn):
    results = {}
    for title, query in QUERIES.items():
        results[title] = pd.read_sql_query(query, conn)
    print(f"[3/5] Ran {len(QUERIES)} SQL queries")
    return results


# ---------------------------------------------------------------
# STEP 4: Extra analysis with pandas
# ---------------------------------------------------------------
def pandas_analysis(df):
    df = df.copy()
    df["order_date"] = pd.to_datetime(df["order_date"])
    df["revenue"] = df["quantity"] * df["unit_price"]

    # Average order value
    avg_order_value = df["revenue"].mean()

    # Busiest day of the week
    df["weekday"] = df["order_date"].dt.day_name()
    best_weekday = df.groupby("weekday")["revenue"].sum().idxmax()

    # Month-over-month growth
    monthly = df.groupby(df["order_date"].dt.to_period("M"))["revenue"].sum()
    growth = (monthly.pct_change() * 100).round(2)

    # Repeat customers (more than 5 orders)
    orders_per_customer = df.groupby("customer_id").size()
    repeat_customers = int((orders_per_customer > 5).sum())

    print("[4/5] Finished pandas analysis")
    return {
        "avg_order_value": avg_order_value,
        "best_weekday": best_weekday,
        "growth": growth,
        "repeat_customers": repeat_customers,
        "total_customers": int(orders_per_customer.shape[0]),
    }


# ---------------------------------------------------------------
# STEP 5: Charts and report
# ---------------------------------------------------------------
def make_charts(results):
    # Revenue by category (bar)
    cat = results["Total revenue by category"]
    plt.figure(figsize=(7, 4))
    plt.bar(cat["category"], cat["revenue"], color="#4C72B0")
    plt.title("Revenue by Category")
    plt.ylabel("Revenue (INR)")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "revenue_by_category.png", dpi=150)
    plt.close()

    # Monthly revenue (line)
    monthly = results["Monthly revenue"]
    plt.figure(figsize=(9, 4))
    plt.plot(monthly["month"], monthly["revenue"], marker="o", color="#55A868")
    plt.title("Monthly Revenue Trend")
    plt.xticks(rotation=45)
    plt.ylabel("Revenue (INR)")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "monthly_revenue.png", dpi=150)
    plt.close()

    # Revenue by region (pie)
    reg = results["Revenue by region"]
    plt.figure(figsize=(5, 5))
    plt.pie(reg["revenue"], labels=reg["region"], autopct="%1.1f%%")
    plt.title("Revenue Share by Region")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "revenue_by_region.png", dpi=150)
    plt.close()


def write_report(results, stats):
    lines = ["SALES ANALYSIS REPORT", "=" * 40, ""]
    for title, table in results.items():
        lines += [title.upper(), table.to_string(index=False), ""]
    lines += [
        "KEY INSIGHTS (pandas)",
        f"- Average order value: Rs {stats['avg_order_value']:,.2f}",
        f"- Best-selling weekday: {stats['best_weekday']}",
        f"- Repeat customers (>5 orders): {stats['repeat_customers']} "
        f"of {stats['total_customers']}",
        f"- Best month-over-month growth: {stats['growth'].max()}%",
    ]
    report_path = OUTPUT_DIR / "report.txt"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[5/5] Saved charts and report -> {OUTPUT_DIR}/")
    print("\n" + "\n".join(lines))


def main():
    df = generate_data()
    conn = load_to_sqlite(df)
    results = run_queries(conn)
    stats = pandas_analysis(df)
    make_charts(results)
    write_report(results, stats)
    conn.close()


if __name__ == "__main__":
    main()