# scrapers/jumia_scraper.py
"""
Run:
    .\.venv\Scripts\Activate.ps1
    python scrapers\jumia_scraper.py "https://www.jumia.com.ng/catalog/?q=samsung+galaxy+s22+ultra" --pages 1
"""

import json, time, re, sys, os, argparse, logging
from datetime import datetime
from playwright.sync_api import sync_playwright
from pathlib import Path
from random import uniform

logging.basicConfig(level=logging.INFO)
OUT_DIR = Path("data")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Fallback selectors - inspect Jumia product list markup and update as needed.
SELECTORS = {
    "product_card": "article.c-prd",  # ✅ Updated: matches Jumia product card reliably
    "title": "h3.name",               # ✅ Target the product name specifically
    "price": "div.prc",               # ✅ Price div
    "link": "a.core",                 # ✅ The clickable link with product href
    "pagination_next": "a.pg"         # Leave this as-is for now
}


def parse_price(text):
    if not text:
        return None
    # remove currency symbols, commas, whitespace
    digits = re.sub(r"[^\d.]", "", text)
    try:
        # convert to cents / integer
        return int(float(digits) * 100)
    except:
        return None

def scrape_category(url, pages=1, delay_range=(1.0, 2.5)):
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_extra_http_headers({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        current = url
        for pg in range(pages):
            logging.info(f"Loading page: {current}")
            page.goto(current, timeout=30000)
            page.wait_for_timeout(1000)
            cards = page.query_selector_all(SELECTORS["product_card"])
            logging.info(f"Found {len(cards)} product cards on page {pg+1}")
            for c in cards:
                try:
                    title_el = c.query_selector(SELECTORS["title"])
                    price_el = c.query_selector(SELECTORS["price"])
                    link_el = c.query_selector(SELECTORS["link"])
                    title = title_el.inner_text().strip() if title_el else None
                    price_raw = price_el.inner_text().strip() if price_el else None
                    price_cents = parse_price(price_raw)
                    href = link_el.get_attribute("href") if link_el else None
                    if href and href.startswith("/"):
                        # Jumia might use relative links
                        href = "https://www.jumia.com.ng" + href
                    results.append({
                        "scraped_at": datetime.utcnow().isoformat(),
                        "title": title,
                        "price_raw": price_raw,
                        "price_cents": price_cents,
                        "url": href,
                        "source": "jumia"
                    })
                except Exception as e:
                    logging.exception("error parsing card")
            # find next page link (simple approach)
            try:
                next_btn = page.query_selector(SELECTORS["pagination_next"])
                if not next_btn:
                    break
                next_href = next_btn.get_attribute("href")
                if not next_href:
                    break
                if next_href.startswith("/"):
                    next_href = "https://www.jumia.com.ng" + next_href
                current = next_href
            except:
                break
            time.sleep(uniform(*delay_range))
        browser.close()
    return results

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url", help="category or search URL to scrape")
    parser.add_argument("--pages", type=int, default=1)
    args = parser.parse_args()
    out = scrape_category(args.url, pages=args.pages)
    fname = OUT_DIR / f"jumia_raw_{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}.json"
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("WROTE:", fname)
