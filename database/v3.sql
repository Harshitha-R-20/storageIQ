CREATE TABLE trends_region_series (
    id INTEGER PRIMARY KEY,
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    settings TEXT NOT NULL UNIQUE
);
CREATE TABLE trends_region_shares (
    series_id INTEGER NOT NULL REFERENCES trends_region_series(id),
    keyword_id INTEGER NOT NULL REFERENCES keywords(id),
    geography_id INTEGER NOT NULL REFERENCES geographies(id),
    value INTEGER CHECK (value BETWEEN 0 AND 100),
    PRIMARY KEY (series_id, keyword_id, geography_id)
);
CREATE TABLE ahrefs_keyword_observations (
    id INTEGER PRIMARY KEY,
    keyword TEXT NOT NULL,
    seed_keywords TEXT NOT NULL,
    threshold TEXT NOT NULL CHECK (threshold IN ('>1000', '>100', '<100')),
    difficulty TEXT,
    updated_as_reported TEXT,
    country_as_reported TEXT,
    geographic_scope TEXT NOT NULL CHECK (geographic_scope = 'UNVERIFIED'),
    source_id INTEGER NOT NULL REFERENCES sources(id),
    source_url TEXT NOT NULL,
    collected_on TEXT NOT NULL,
    classification TEXT NOT NULL CHECK (classification = 'ESTIMATE'),
    capacity TEXT NOT NULL,
    brand TEXT NOT NULL,
    model TEXT NOT NULL,
    purchase_intent TEXT NOT NULL,
    use_case TEXT NOT NULL,
    fingerprint TEXT NOT NULL UNIQUE
);
