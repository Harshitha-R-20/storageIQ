CREATE TABLE sources (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    homepage_url TEXT NOT NULL CHECK (homepage_url LIKE 'https://%' OR homepage_url LIKE 'http://%')
);

CREATE TABLE evidence (
    id INTEGER PRIMARY KEY,
    source_id INTEGER REFERENCES sources(id),
    source_url TEXT CHECK (source_url LIKE 'https://%' OR source_url LIKE 'http://%'),
    collected_on TEXT CHECK (date(collected_on, '+0 days') IS collected_on AND length(collected_on) = 10),
    period_start TEXT NOT NULL CHECK (date(period_start, '+0 days') IS period_start AND length(period_start) = 10),
    period_end TEXT NOT NULL CHECK (date(period_end, '+0 days') IS period_end AND length(period_end) = 10),
    methodology TEXT NOT NULL CHECK (length(trim(methodology)) > 0),
    classification TEXT NOT NULL CHECK (classification IN
        ('ACTUAL', 'ESTIMATE', 'PROXY', 'FORECAST', 'ASSUMPTION', 'UNAVAILABLE')),
    UNIQUE (id, source_id),
    CHECK (period_start <= period_end),
    CHECK ((source_id IS NULL AND source_url IS NULL AND collected_on IS NULL
            AND classification IN ('ASSUMPTION', 'UNAVAILABLE'))
        OR (source_id IS NOT NULL AND source_url IS NOT NULL AND collected_on IS NOT NULL))
);

CREATE TABLE brands (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
    evidence_id INTEGER NOT NULL REFERENCES evidence(id)
);

CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    brand_id INTEGER NOT NULL REFERENCES brands(id),
    sku TEXT NOT NULL COLLATE NOCASE CHECK (length(trim(sku)) > 0),
    model TEXT NOT NULL,
    capacity_gb INTEGER NOT NULL CHECK (capacity_gb > 0),
    interface TEXT,
    read_mbps INTEGER CHECK (read_mbps > 0),
    write_mbps INTEGER CHECK (write_mbps > 0),
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    UNIQUE (brand_id, sku)
);

CREATE TABLE retailers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE
);

CREATE TABLE retail_observations (
    id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(id),
    retailer_id INTEGER NOT NULL REFERENCES retailers(id),
    seller TEXT NOT NULL DEFAULT '',
    price_paise INTEGER NOT NULL CHECK (typeof(price_paise) = 'integer' AND price_paise >= 0),
    gst_basis TEXT NOT NULL CHECK (gst_basis IN ('INCLUSIVE', 'EXCLUSIVE', 'UNKNOWN')),
    availability TEXT NOT NULL CHECK (availability IN ('IN_STOCK', 'OUT_OF_STOCK', 'UNKNOWN')),
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    UNIQUE (product_id, retailer_id, seller, evidence_id)
);

CREATE TABLE keywords (
    id INTEGER PRIMARY KEY,
    term TEXT NOT NULL CHECK (length(trim(term)) > 0),
    language_tag TEXT NOT NULL,
    UNIQUE (term, language_tag)
);

CREATE TABLE geographies (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    level TEXT NOT NULL CHECK (level IN ('COUNTRY', 'STATE_UT', 'CITY')),
    parent_id INTEGER REFERENCES geographies(id),
    CHECK (parent_id IS NULL OR parent_id <> id)
);

CREATE TABLE search_series (
    id INTEGER PRIMARY KEY,
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    metric TEXT NOT NULL CHECK (metric IN ('INTEREST_INDEX', 'SEARCH_COUNT')),
    settings TEXT NOT NULL CHECK (length(trim(settings)) > 0),
    UNIQUE (id, metric)
);

CREATE TABLE search_demand (
    series_id INTEGER NOT NULL,
    metric TEXT NOT NULL,
    keyword_id INTEGER NOT NULL REFERENCES keywords(id),
    geography_id INTEGER NOT NULL REFERENCES geographies(id),
    interval_start TEXT NOT NULL CHECK (date(interval_start, '+0 days') IS interval_start AND length(interval_start) = 10),
    interval_end TEXT NOT NULL CHECK (date(interval_end, '+0 days') IS interval_end AND length(interval_end) = 10),
    value REAL CHECK (value >= 0),
    PRIMARY KEY (series_id, keyword_id, geography_id, interval_start, interval_end),
    FOREIGN KEY (series_id, metric) REFERENCES search_series(id, metric),
    CHECK (interval_start <= interval_end),
    CHECK (metric <> 'INTEREST_INDEX' OR value <= 100)
);

CREATE VIEW geographical_demand AS
SELECT demand.*, geography.code, geography.name, geography.level
FROM search_demand AS demand JOIN geographies AS geography ON demand.geography_id = geography.id;

CREATE TABLE reviews (
    id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(id),
    source_id INTEGER NOT NULL REFERENCES sources(id),
    external_review_id TEXT NOT NULL,
    rating REAL CHECK (rating BETWEEN 1 AND 5),
    review_text TEXT,
    published_on TEXT CHECK (date(published_on, '+0 days') IS published_on AND length(published_on) = 10),
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    FOREIGN KEY (evidence_id, source_id) REFERENCES evidence(id, source_id),
    CHECK (rating IS NOT NULL OR length(trim(coalesce(review_text, ''))) > 0),
    UNIQUE (source_id, external_review_id)
);

CREATE TABLE market_estimates (
    id INTEGER PRIMARY KEY,
    geography_id INTEGER NOT NULL REFERENCES geographies(id),
    segment TEXT NOT NULL,
    metric TEXT NOT NULL CHECK (metric IN ('UNITS', 'REVENUE_INR_PAISE')),
    value INTEGER CHECK (typeof(value) = 'integer' AND value >= 0),
    gst_basis TEXT CHECK (gst_basis IN ('INCLUSIVE', 'EXCLUSIVE', 'UNKNOWN')),
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    CHECK ((metric = 'UNITS' AND gst_basis IS NULL)
        OR (metric = 'REVENUE_INR_PAISE' AND gst_basis IS NOT NULL)),
    UNIQUE (geography_id, segment, metric, evidence_id)
);

CREATE TABLE suppliers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE,
    country_code TEXT NOT NULL CHECK (length(country_code) = 2),
    website_url TEXT,
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    UNIQUE (name, country_code)
);

CREATE TABLE supplier_offerings (
    id INTEGER PRIMARY KEY,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    product_id INTEGER REFERENCES products(id),
    description TEXT NOT NULL,
    minimum_order_quantity INTEGER CHECK (minimum_order_quantity > 0),
    unit_price_paise INTEGER CHECK (typeof(unit_price_paise) = 'integer' AND unit_price_paise >= 0),
    gst_basis TEXT CHECK (gst_basis IN ('INCLUSIVE', 'EXCLUSIVE', 'UNKNOWN')),
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    CHECK ((unit_price_paise IS NULL) = (gst_basis IS NULL))
);

CREATE TABLE financial_scenarios (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL
);

CREATE TABLE financial_assumptions (
    id INTEGER PRIMARY KEY,
    scenario_id INTEGER NOT NULL REFERENCES financial_scenarios(id),
    metric TEXT NOT NULL,
    unit TEXT NOT NULL CHECK (unit IN ('INR_PAISE', 'UNITS', 'FRACTION', 'MONTHS')),
    value REAL,
    gst_basis TEXT CHECK (gst_basis IN ('INCLUSIVE', 'EXCLUSIVE', 'UNKNOWN')),
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    CHECK ((unit = 'INR_PAISE') = (gst_basis IS NOT NULL)),
    CHECK (unit <> 'INR_PAISE' OR value = CAST(value AS INTEGER)),
    UNIQUE (scenario_id, metric, evidence_id)
);
