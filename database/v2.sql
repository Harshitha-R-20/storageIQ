CREATE TABLE trends_queries (
    series_id INTEGER NOT NULL REFERENCES search_series(id),
    keyword_id INTEGER NOT NULL REFERENCES keywords(id),
    geography_id INTEGER NOT NULL REFERENCES geographies(id),
    kind TEXT NOT NULL CHECK (kind IN ('TOP', 'RISING')),
    related_term TEXT NOT NULL,
    value INTEGER CHECK (value >= 0),
    qualifier TEXT NOT NULL CHECK (qualifier IN ('EXACT', 'BREAKOUT')),
    CHECK ((qualifier = 'BREAKOUT' AND kind = 'RISING' AND value IS NULL)
           OR (qualifier = 'EXACT' AND value IS NOT NULL AND (kind = 'RISING' OR value <= 100))),
    PRIMARY KEY (series_id, keyword_id, geography_id, kind, related_term)
);
CREATE TABLE refresh_runs (
    id INTEGER PRIMARY KEY,
    dataset TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('SUCCESS', 'FAILED')),
    rows_added INTEGER NOT NULL CHECK (rows_added >= 0),
    detail TEXT NOT NULL
);
