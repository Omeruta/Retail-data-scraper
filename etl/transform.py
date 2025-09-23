# etl/transform.py
import json, argparse, re, logging, glob
from pathlib import Path
from rapidfuzz import fuzz
import pandas as pd
from datetime import datetime
from slugify import slugify

logging.basicConfig(level=logging.INFO)

def normalize_name(s):
    if not s:
        return ""
    s = s.lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()

def load_jsons(paths):
    rows = []
    for p in paths:
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            logging.error(f"Failed to load {p}: {e}")
            continue

        # derive source from filename
        fname = Path(p).name.lower()
        source = "konga" if "konga" in fname else "jumia" if "jumia" in fname else "unknown"

        for row in data:
            row["source"] = source
            # add scraped_at if missing
            row.setdefault("scraped_at", datetime.utcnow().isoformat())
            rows.append(row)

    return pd.DataFrame(rows)

def main(files, out_csv="data/etl_ready.csv"):
    # Expand any wildcards manually so they work on Windows too
    expanded_files = []
    for f in files:
        expanded_files.extend(glob.glob(f))
    if not expanded_files:
        logging.error("No files matched the given patterns.")
        return

    df = load_jsons(expanded_files)
    if df.empty:
        logging.warning("No rows found in input files.")
        return

    df["normalized_name"] = df["title"].fillna("").apply(normalize_name)
    df["price_cents"] = df["price"].fillna(0).apply(lambda x: int(float(x) * 100))
    df = df.drop_duplicates(subset=["url"])
    df["canonical_key"] = df["normalized_name"].apply(lambda s: slugify(s)[:200])
    df["scrape_date"] = pd.to_datetime(df["scraped_at"]).dt.date
    df.to_csv(out_csv, index=False)
    print("✅ WROTE", out_csv)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", help="JSON files or wildcards (e.g. data/jumia_raw_*.json)")
    args = parser.parse_args()
    main(args.files)
    print("TRANSFORM COMPLETE")