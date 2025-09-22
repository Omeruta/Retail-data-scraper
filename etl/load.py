# etl/load.py
"""
Usage:
  .\.venv\Scripts\Activate.ps1
  python etl\load.py data\etl_ready.csv
"""

import os, sys, logging
from pathlib import Path
from sqlalchemy import create_engine, text
import pandas as pd
from dotenv import load_dotenv
from datetime import date

load_dotenv()  # reads .env
DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("Set DATABASE_URL in .env")

engine = create_engine(DATABASE_URL, future=True)
logging.basicConfig(level=logging.INFO)

def upsert_retailer(conn, retailer_code, retailer_name, base_url=None):
    sql = text("""
    INSERT INTO price_tracker.dim_retailer(retailer_code, retailer_name, base_url)
    VALUES(:code,:name,:base)
    ON CONFLICT (retailer_code) DO UPDATE SET retailer_name = EXCLUDED.retailer_name
    RETURNING retailer_id
    """)
    r = conn.execute(sql, {"code":retailer_code,"name":retailer_name,"base":base_url})
    return r.scalar()

def upsert_product(conn, canonical_key, normalized_name, brand=None, category=None, canonical_url=None):
    sql = text("""
    INSERT INTO price_tracker.dim_product(product_sku, normalized_name, brand, category, canonical_url)
    VALUES(:sku,:name,:brand,:category,:url)
    ON CONFLICT (canonical_url) DO UPDATE SET normalized_name = EXCLUDED.normalized_name
    RETURNING product_id
    """)
    r = conn.execute(sql, {"sku":None,"name":normalized_name,"brand":brand,"category":category,"url":canonical_url})
    return r.scalar()

def upsert_date(conn, d:date):
    sql = text("""
    INSERT INTO price_tracker.dim_date(date_id, year, month, day, weekday)
    VALUES(:date_id,:yr,:mo,:day,:wd)
    ON CONFLICT (date_id) DO NOTHING
    """)
    conn.execute(sql, {"date_id":d, "yr":d.year,"mo":d.month,"day":d.day,"wd":d.weekday()})
    return d

def insert_fact(conn, product_id, retailer_id, date_id, price_cents, currency, url, price_raw, is_available=True):
    sql = text("""
    INSERT INTO price_tracker.fact_prices(product_id, retailer_id, date_id, price_cents, currency, url, price_raw, is_available)
    VALUES(:p,:r,:d,:pc,:cur,:url,:raw,:avail)
    ON CONFLICT DO NOTHING
    """)
    conn.execute(sql, {"p":product_id,"r":retailer_id,"d":date_id,"pc":price_cents,"cur":currency,"url":url,"raw":price_raw,"avail":is_available})

def main(csv_path):
    df = pd.read_csv(csv_path)
    with engine.begin() as conn:
        # ensure retailers exist
        retailers = df["source"].unique()
        retailer_map = {}
        for r in retailers:
            rid = upsert_retailer(conn, r, r.capitalize(), base_url=None)
            retailer_map[r] = rid
        for _, row in df.iterrows():
            d = pd.to_datetime(row["scrape_date"]).date()
            upsert_date(conn, d)
            # product: we'll use canonical_url as unique key if present else insert new
            product_id = None
            try:
                product_id = upsert_product(conn, row.get("canonical_key"), row.get("normalized_name"), None, None, row.get("url"))
            except Exception as e:
                logging.exception("product upsert failed")
                continue
            insert_fact(conn, product_id, retailer_map[row["source"]], d, int(row["price_cents"]) if not pd.isna(row["price_cents"]) else 0, "NGN", row.get("url"), row.get("price_raw"))
    print("LOAD COMPLETE")

if __name__ == "__main__":
    csv = sys.argv[1]
    main(csv)
