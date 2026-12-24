"""Build a small SQLite shop database, and run queries on it safely."""
import sqlite3
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "online_retail.csv.gz"
DB = ROOT / "data" / "shop.db"
NOT_PRODUCTS = ("POST", "D", "M", "BANK CHARGES", "PADS", "DOT", "CRUK", "C2", "AMAZONFEE", "S", "B")

SCHEMA = """products(product_id, name)
orders(order_id, customer_id, country, ordered_at, cancelled)  -- ordered_at is 'YYYY-MM-DD HH:MM:SS'; cancelled is 0 or 1
order_lines(order_id, product_id, quantity, unit_price)  -- quantity is negative on cancelled orders; prices are in GBP"""

PRIVATE_COLUMNS = {("orders", "customer_id")}


class UnsafeQuery(Exception):
    pass


def build(path=DB, raw=RAW):
    df = pd.read_csv(raw, dtype={"InvoiceNo": str, "StockCode": str})
    df.columns = ["order_id", "product_id", "name", "quantity", "ordered_at", "unit_price", "customer_id", "country"]
    df["product_id"] = df["product_id"].str.upper().str.strip()
    df = df[~df["product_id"].isin(NOT_PRODUCTS) & (df["unit_price"] > 0)].drop_duplicates()
    df["ordered_at"] = pd.to_datetime(df["ordered_at"], format="%m/%d/%Y %H:%M").dt.strftime("%Y-%m-%d %H:%M:%S")
    df["customer_id"] = df["customer_id"].astype("Int64")
    df["cancelled"] = df["order_id"].str.startswith("C").astype(int)
    df["name"] = df["name"].str.strip()
    names = df.dropna(subset=["name"]).groupby("product_id")["name"].agg(lambda s: s.mode()[0]).reset_index()
    orders = df.drop_duplicates("order_id")[["order_id", "customer_id", "country", "ordered_at", "cancelled"]]
    Path(path).unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE products(product_id TEXT PRIMARY KEY, name TEXT);
        CREATE TABLE orders(order_id TEXT PRIMARY KEY, customer_id INTEGER, country TEXT, ordered_at TEXT, cancelled INTEGER);
        CREATE TABLE order_lines(order_id TEXT, product_id TEXT, quantity INTEGER, unit_price REAL);""")
    names.to_sql("products", con, if_exists="append", index=False)
    orders.to_sql("orders", con, if_exists="append", index=False)
    df[["order_id", "product_id", "quantity", "unit_price"]].to_sql("order_lines", con, if_exists="append", index=False)
    con.execute("CREATE INDEX line_order ON order_lines(order_id)")
    con.commit()
    con.close()


def run(sql, params=None, path=DB, max_rows=200, seconds=5):
    """Run one read-only query. SQLite itself refuses anything else, whatever the text of the query looks like."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)

    def allow(action, table, column, database, source):
        if action == sqlite3.SQLITE_READ:
            if (table, column) in PRIVATE_COLUMNS and not counting:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK if table in ("products", "orders", "order_lines") else sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_DENY if column == "load_extension" else sqlite3.SQLITE_OK
        return sqlite3.SQLITE_OK if action == sqlite3.SQLITE_SELECT else sqlite3.SQLITE_DENY

    # Customer numbers can be counted but never listed.
    plain = "".join(sql.lower().split())
    counting = plain.count("customer_id") == plain.count("count(distincto.customer_id)") > 0
    deadline = time.monotonic() + seconds
    try:
        con.set_authorizer(allow)
        con.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
        cursor = con.execute(sql, params or {})
        if cursor.description is None:
            raise UnsafeQuery("Only questions that read data are allowed.")
        rows = cursor.fetchmany(max_rows)
        return pd.DataFrame(rows, columns=[c[0] for c in cursor.description])
    except (sqlite3.Error, sqlite3.Warning) as error:
        raise UnsafeQuery(str(error)) from error
    finally:
        con.close()
