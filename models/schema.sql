-- models/schema.sql
-- Dimensional model for retail price tracker

CREATE SCHEMA IF NOT EXISTS price_tracker;

-- dim_retailer
CREATE TABLE IF NOT EXISTS price_tracker.dim_retailer (
  retailer_id SERIAL PRIMARY KEY,
  retailer_code TEXT NOT NULL UNIQUE, -- e.g. "jumia", "spar"
  retailer_name TEXT NOT NULL,
  base_url TEXT
);

-- dim_product
CREATE TABLE IF NOT EXISTS price_tracker.dim_product (
  product_id SERIAL PRIMARY KEY,
  product_sku TEXT,                 -- optional, if scraped
  normalized_name TEXT NOT NULL,    -- normalized title for matching
  brand TEXT,
  category TEXT,
  canonical_url TEXT UNIQUE,        -- canonical product page (if available)
  inserted_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);

-- dim_date
CREATE TABLE IF NOT EXISTS price_tracker.dim_date (
  date_id DATE PRIMARY KEY,
  year INT,
  month INT,
  day INT,
  weekday INT
);

-- fact_prices
CREATE TABLE IF NOT EXISTS price_tracker.fact_prices (
  price_id BIGSERIAL PRIMARY KEY,
  product_id INT NOT NULL REFERENCES price_tracker.dim_product(product_id),
  retailer_id INT NOT NULL REFERENCES price_tracker.dim_retailer(retailer_id),
  date_id DATE NOT NULL REFERENCES price_tracker.dim_date(date_id),
  scraped_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
  price_cents BIGINT NOT NULL, -- store integer cents (NGN * 100)
  currency TEXT NOT NULL DEFAULT 'NGN',
  url TEXT,
  price_raw TEXT,
  is_available BOOLEAN DEFAULT TRUE,
  UNIQUE(product_id, retailer_id, date_id, url)
);

-- indexes
CREATE INDEX IF NOT EXISTS idx_fact_product_date ON price_tracker.fact_prices(product_id, date_id);
CREATE INDEX IF NOT EXISTS idx_product_name ON price_tracker.dim_product(normalized_name);
