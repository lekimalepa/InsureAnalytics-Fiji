from datetime import datetime
from pathlib import Path
import sqlite3

import pandas as pd

# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data" / "synthetic"

DB_DIR = PROJECT_ROOT / "database"
DB_DIR.mkdir(exist_ok=True)

DATABASE_FILE = DB_DIR / "insureanalytics.db"

# --------------------------------------------------
# LOAD CSV FILES
# --------------------------------------------------

print("Loading CSV files...")

customers_df = pd.read_csv(
    DATA_DIR / "customers.csv"
)

products_df = pd.read_csv(
    DATA_DIR / "products.csv"
)

policies_df = pd.read_csv(
    DATA_DIR / "policies.csv"
)

payments_df = pd.read_csv(
    DATA_DIR / "premium_payments.csv"
)

claims_df = pd.read_csv(
    DATA_DIR / "claims.csv"
)

# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

conn = sqlite3.connect(
    DATABASE_FILE
)

cursor = conn.cursor()

# --------------------------------------------------
# CREATE ETL LOG TABLE
# --------------------------------------------------

cursor.execute("""
CREATE TABLE IF NOT EXISTS etl_log (

    load_id INTEGER PRIMARY KEY AUTOINCREMENT,

    load_timestamp TEXT NOT NULL,

    customers_loaded INTEGER,

    policies_loaded INTEGER,

    payments_loaded INTEGER,

    claims_loaded INTEGER
)
""")

etl_log_columns = {
    row[1]
    for row in cursor.execute("PRAGMA table_info(etl_log)").fetchall()
}

for column in (
    "customers_loaded",
    "policies_loaded",
    "payments_loaded",
    "claims_loaded",
):
    if column not in etl_log_columns:
        cursor.execute(
            f"ALTER TABLE etl_log ADD COLUMN {column} INTEGER"
        )

# --------------------------------------------------
# DROP EXISTING TABLES
# --------------------------------------------------

cursor.execute(
    "DROP TABLE IF EXISTS claims"
)

cursor.execute(
    "DROP TABLE IF EXISTS premium_payments"
)

cursor.execute(
    "DROP TABLE IF EXISTS policies"
)

cursor.execute(
    "DROP TABLE IF EXISTS products"
)

cursor.execute(
    "DROP TABLE IF EXISTS customers"
)

# --------------------------------------------------
# CREATE CUSTOMERS TABLE
# --------------------------------------------------

cursor.execute("""
CREATE TABLE customers (

    customer_id TEXT PRIMARY KEY,

    first_name TEXT,
    last_name TEXT,

    age INTEGER,

    gender TEXT,

    region TEXT,

    district TEXT,

    customer_since DATE,

    customer_tenure_years REAL,

    income_band TEXT,

    estimated_annual_income REAL
)
""")

# --------------------------------------------------
# CREATE PRODUCTS TABLE
# --------------------------------------------------

cursor.execute("""
CREATE TABLE products (

    product_id TEXT PRIMARY KEY,

    product_name TEXT,

    product_category TEXT,

    annual_base_premium REAL
)
""")

# --------------------------------------------------
# CREATE POLICIES TABLE
# --------------------------------------------------

cursor.execute("""
CREATE TABLE policies (

    policy_id TEXT PRIMARY KEY,

    customer_id TEXT,

    product_id TEXT,

    product_name TEXT,

    product_category TEXT,

    payment_frequency TEXT,

    annual_premium REAL,

    premium_income_ratio REAL,

    history_due_payments INTEGER,

    paid_payments INTEGER,

    missed_payments INTEGER,

    payment_compliance_rate REAL,

    risk_score INTEGER,

    risk_band TEXT,

    policy_status TEXT,

    customer_region TEXT,

    FOREIGN KEY(customer_id)
        REFERENCES customers(customer_id),

    FOREIGN KEY(product_id)
        REFERENCES products(product_id)
)
""")

# --------------------------------------------------
# CREATE PREMIUM PAYMENTS TABLE
# --------------------------------------------------

cursor.execute("""
CREATE TABLE premium_payments (

    payment_id TEXT PRIMARY KEY,

    policy_id TEXT,

    customer_id TEXT,

    payment_frequency TEXT,

    due_amount REAL,

    paid_amount REAL,

    payment_status TEXT,

    due_date DATE,

    payment_date DATE,

    FOREIGN KEY(policy_id)
        REFERENCES policies(policy_id),

    FOREIGN KEY(customer_id)
        REFERENCES customers(customer_id)
)
""")

# --------------------------------------------------
# CREATE CLAIMS TABLE
# --------------------------------------------------

cursor.execute("""
CREATE TABLE claims (

    claim_id TEXT PRIMARY KEY,

    claim_date DATE,

    policy_id TEXT,

    customer_id TEXT,

    claim_category TEXT,

    claim_amount REAL,

    claim_status TEXT,

    amount_paid REAL,

    FOREIGN KEY(policy_id)
        REFERENCES policies(policy_id),

    FOREIGN KEY(customer_id)
        REFERENCES customers(customer_id)
)
""")

# --------------------------------------------------
# LOAD DATA INTO TABLES
# --------------------------------------------------

print("Loading customers...")

customers_df.to_sql(
    "customers",
    conn,
    if_exists="append",
    index=False
)

print("Loading products...")

products_df.to_sql(
    "products",
    conn,
    if_exists="append",
    index=False
)

print("Loading policies...")

policies_df.to_sql(
    "policies",
    conn,
    if_exists="append",
    index=False
)

print("Loading payments...")

payments_df.to_sql(
    "premium_payments",
    conn,
    if_exists="append",
    index=False
)

print("Loading claims...")

claims_df.to_sql(
    "claims",
    conn,
    if_exists="append",
    index=False
)

# --------------------------------------------------
# VALIDATION CHECKS
# --------------------------------------------------

customer_count = pd.read_sql(
    "SELECT COUNT(*) AS count FROM customers",
    conn
)

policy_count = pd.read_sql(
    "SELECT COUNT(*) AS count FROM policies",
    conn
)

payment_count = pd.read_sql(
    "SELECT COUNT(*) AS count FROM premium_payments",
    conn
)

claim_count = pd.read_sql(
    "SELECT COUNT(*) AS count FROM claims",
    conn
)

customer_total = int(customer_count.iloc[0]["count"])
policy_total = int(policy_count.iloc[0]["count"])
payment_total = int(payment_count.iloc[0]["count"])
claim_total = int(claim_count.iloc[0]["count"])

load_timestamp = datetime.now().astimezone().isoformat(
    timespec="seconds"
)

cursor.execute(
    """
    INSERT INTO etl_log (
        load_timestamp,
        customers_loaded,
        policies_loaded,
        payments_loaded,
        claims_loaded
    )
    VALUES (?, ?, ?, ?, ?)
    """,
    (
        load_timestamp,
        customer_total,
        policy_total,
        payment_total,
        claim_total,
    )
)

print("\n" + "=" * 60)
print("DATABASE LOADED SUCCESSFULLY")
print("=" * 60)

print(f"Customers: {customer_total:,}")
print(f"Policies: {policy_total:,}")
print(f"Payments: {payment_total:,}")
print(f"Claims: {claim_total:,}")

print(f"Load timestamp: {load_timestamp}")

conn.commit()
conn.close()

print(f"\nDatabase location:\n{DATABASE_FILE}")