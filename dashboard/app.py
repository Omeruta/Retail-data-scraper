import os
from dotenv import load_dotenv
import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text
import plotly.express as px

load_dotenv()
DATABASE_URL = os.environ.get("DATABASE_URL")
engine = create_engine(DATABASE_URL, future=True)

st.set_page_config(layout="wide", page_title="Retail Price Comparator (NG)")

st.title("Retail Price Comparator — Jumia vs Konga")

search = st.text_input("Search product (normalized name)")
if st.button("Query") or search:
    # Open connection just for main query
    with engine.connect() as conn:
        q = text("""
        SELECT p.product_id, p.normalized_name,
          MAX(CASE WHEN r.retailer_code='jumia' THEN f.price_cents END) AS jumia_price,
          MAX(CASE WHEN r.retailer_code='konga' THEN f.price_cents END) AS konga_price,
          MAX(CASE WHEN r.retailer_code='jumia' THEN f.url END) AS jumia_url,
          MAX(CASE WHEN r.retailer_code='konga' THEN f.url END) AS konga_url,
          f.date_id
        FROM price_tracker.fact_prices f
        JOIN price_tracker.dim_product p ON p.product_id = f.product_id
        JOIN price_tracker.dim_retailer r ON r.retailer_id = f.retailer_id
        WHERE p.normalized_name ILIKE :like_search
        GROUP BY p.product_id, p.normalized_name, f.date_id
        ORDER BY p.product_id, f.date_id DESC
        LIMIT 200
        """)
        df = pd.read_sql(q, conn, params={"like_search": f"%{search}%"})

    if df.empty:
        st.info("No results")
    else:
        df["jumia_price_ngn"] = df["jumia_price"].fillna(0)/100
        df["konga_price_ngn"] = df["konga_price"].fillna(0)/100
        df["diff_ngn"] = df["konga_price_ngn"] - df["jumia_price_ngn"]
        st.dataframe(df[["product_id","normalized_name","jumia_price_ngn","konga_price_ngn","diff_ngn"]])

        # simple historical chart for first product
        pid = df.iloc[0]["product_id"]
        q2 = text("""SELECT date_id, price_cents, r.retailer_code
        FROM price_tracker.fact_prices f
        JOIN price_tracker.dim_retailer r ON r.retailer_id = f.retailer_id
        WHERE f.product_id = :pid
        ORDER BY date_id""")

        # ✅ FIX: use engine instead of closed conn
        hist = pd.read_sql(q2, engine, params={"pid": pid})

        if not hist.empty:
            hist["price_ngn"] = hist["price_cents"]/100
            fig = px.line(hist, x="date_id", y="price_ngn", color="retailer_code", title="Historical prices")
            st.plotly_chart(fig, use_container_width=True)
