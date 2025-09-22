"""
Konga Scraper (Improved)
Scrapes product title, price, image, and link from Konga search results.
"""

import json
import logging
import argparse
import re
from datetime import datetime, UTC
from pathlib import Path
from playwright.sync_api import sync_playwright

logging.basicConfig(level=logging.INFO)

def clean_price(price_text: str):
    """Convert price string like '₦ 1,234' → integer 1234, return None if invalid."""
    if not price_text:
        return None
    try:
        # Remove currency symbols, commas, and spaces
        cleaned = re.sub(r"[^\d]", "", price_text)
        return int(cleaned) if cleaned else None
    except ValueError:
        return None


def scrape_konga(url: str, pages: int = 1):
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        for i in range(1, pages + 1):
            page_url = f"{url}&page={i}" if i > 1 else url
            logging.info(f"Loading page: {page_url}")
            page.goto(page_url, timeout=60000)

            # Wait until product cards appear
            try:
                page.wait_for_selector("a[data-testid='product-card']", timeout=20000)
            except Exception:
                logging.warning(f"No products found on page {i}.")
                continue

            cards = page.query_selector_all("a[data-testid='product-card']")
            logging.info(f"Found {len(cards)} product cards on page {i}")

            for card in cards:
                try:
                    title = card.query_selector_eval("h3", "el => el.textContent") if card.query_selector("h3") else None
                    price_raw = card.query_selector_eval("span[class*='price']", "el => el.textContent") if card.query_selector("span[class*='price']") else None
                    image = card.query_selector_eval("img", "el => el.src") if card.query_selector("img") else None
                    link = card.get_attribute("href")

                    price_clean = clean_price(price_raw)

                    if title and price_clean:
                        results.append({
                            "title": title.strip(),
                            "price_raw": price_raw.strip() if price_raw else None,
                            "price": price_clean,  # integer NGN value
                            "image": image,
                            "link": f"https://www.konga.com{link}" if link and link.startswith("/") else link
                        })
                except Exception as e:
                    logging.warning(f"Failed to parse product card: {e}")
                    continue

        browser.close()

    # Save raw JSON
    Path("data").mkdir(exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    file_path = Path(f"data/konga_raw_{timestamp}.json")
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    logging.info(f"WROTE: {file_path} ({len(results)} products scraped)")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scrape Konga products.")
    parser.add_argument("url", help="Konga search URL")
    parser.add_argument("--pages", type=int, default=1, help="Number of pages to scrape")
    args = parser.parse_args()

    scrape_konga(args.url, args.pages)
    print("SCRAPE COMPLETE")