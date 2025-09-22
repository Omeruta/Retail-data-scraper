# etl/transform.py
"""
Usage:
  .\.venv\Scripts\Activate.ps1
  python etl\transform.py --input data\jumia_raw_2025....json data\spar_raw_...
This script reads raw JSON files, normalizes product names, tries to map products between retailers, and writes a single CSV for load.py
"""

import json, argparse, re, logging
from pathlib import Path
from rapidfuzz import fuzz
import pandas as pd
from datetime import datetime
from slugify import slugify

logging.basicConfig(level=logging.INFO)

def normalize_name(s):
    if not s: return ""
    s = s.lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s)
    s = s.strip()
    return s

def load_jsons(paths):
    rows = []
    for p in paths:
        r = json.load(open(p, encoding="utf-8"))
        rows.extend(r)
    return pd.DataFrame(rows)

def map_between(df_a, df_b, threshold=85):
    # simple best-match mapping: for each product in A find best match in B
    matches = []
    for i, row in df_a.iterrows():
        best = None
        best_score = 0
        for j, r2 in df_b.iterrows():
            score = fuzz.token_set_ratio(row["normalized_name"], r2["normalized_name"])
            if score > best_score:
                best_score = score
                best = r2
        if best_score >= threshold:
            matches.append((i, best["url"], best_score))
    return matches

def main(files, out_csv="data/etl_ready.csv"):
    df = load_jsons(files)
    df["normalized_name"] = df["title"].fillna("").apply(normalize_name)
    # dedupe by url
    df = df.drop_duplicates(subset=["url"])
    # create product canonical id candidate by normalized_name slug
    df["canonical_key"] = df["normalized_name"].apply(lambda s: slugify(s)[:200])
    # simple export — load step will upsert dims and insert facts
    df["scrape_date"] = pd.to_datetime(df["scraped_at"]).dt.date
    df.to_csv(out_csv, index=False)
    print("WROTE", out_csv)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    main(args.files)
