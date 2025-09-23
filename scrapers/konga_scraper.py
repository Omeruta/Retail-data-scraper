"""
Konga Scraper (Fixed)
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

            # Wait for product card selector to appear
            try:
                page.wait_for_selector("a.shared_cardContainer___bwem", timeout=20000)
            except Exception:
                logging.warning(f"No products found on page {i}.")
                continue

            cards = page.query_selector_all("a.shared_cardContainer___bwem")
            logging.info(f"Found {len(cards)} product cards on page {i}")

            for card in cards:
                try:
                    # Title
                    title = card.eval_on_selector(
                        "h3.RecommendationsCard_recCardProductName___xN6_",
                        "el => el.textContent"
                    ) if card.query_selector("h3.RecommendationsCard_recCardProductName___xN6_") else None

                    # Price
                    price_raw = card.eval_on_selector(
                        "span.shared_price__gnso_",
                        "el => el.textContent"
                    ) if card.query_selector("span.shared_price__gnso_") else None

                    # Image
                    image = card.eval_on_selector(
                        "img",
                        "el => el.src"
                    ) if card.query_selector("img") else None

                    # Product link
                    link = card.get_attribute("href")

                    price_clean = clean_price(price_raw)

                    if title and price_clean:
                        results.append({
                            "title": title.strip(),
                            "price_raw": price_raw.strip() if price_raw else None,
                            "price": price_clean,
                            "image": image,
                            "link": link  # already full URL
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
