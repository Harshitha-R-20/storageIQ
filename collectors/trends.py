"""Import native Google Trends CSV exports with explicit query provenance."""

import argparse
import calendar
import csv
import hashlib
import io
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from database.init_db import database_path, initialize_database, make_engine

START = "2022-01-01"
KEYWORD_GROUPS = (
    ("portable SSD", "external SSD", "1TB SSD", "2TB SSD"),
    ("portable SSD", "Samsung T7", "SanDisk Extreme SSD", "Crucial X9", "Kingston XS1000"),
)


def trends_link(keywords, end=None, geo="IN"):
    return "https://trends.google.com/trends/explore?" + urlencode({
        "date": f"{START} {end or min(date.today(), date(2026, 12, 31)).isoformat()}",
        "geo": geo, "q": ",".join(keywords), "hl": "en",
    })


def parse_index(raw, percentage=False):
    value = raw.strip()
    if not value or value == "<1":
        return None  # Censored. The export is retained separately.
    if percentage and not value.endswith("%"):
        raise ValueError("Comparison shares must include a percentage sign")
    value = value.removesuffix("%") if percentage else value
    if value.isdecimal() and 0 <= int(value) <= 100:
        return int(value)
    raise ValueError("Interest indices must be integers 0–100 or <1")


def read_export(data):
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig")))
    return [[cell.strip() for cell in row] for row in rows if any(cell.strip() for cell in row)]


def row_date(raw, frequency):
    if frequency == "month":
        start = date.fromisoformat(raw + "-01" if len(raw) == 7 else raw)
        if start.day != 1:
            raise ValueError("Monthly intervals must begin on the first day")
        return start, start.replace(day=calendar.monthrange(start.year, start.month)[1])
    start = date.fromisoformat(raw)
    return start, start + timedelta(days=6 if frequency == "week" else 0)


def parse_export(data, kind, keywords, frequency, period_start, period_end, geography):
    rows = read_export(data)
    if kind == "related":
        group = None
        for row in rows:
            if row[0] in {"TOP", "RISING"} and not any(row[1:]):
                group = row[0]
            elif group:
                if len(row) != 2 or not row[0]:
                    raise ValueError("Invalid related query row")
                raw = row[1].replace(",", "").removesuffix("%")
                breakout = raw.casefold() == "breakout"
                value = None if breakout else (parse_index(raw) if group == "TOP" else int(raw))
                if (value is None and not breakout) or (value is not None and value < 0):
                    raise ValueError("Invalid related query value")
                yield (group, row[0], value, "BREAKOUT" if breakout else "EXACT")
        return

    labels = {"time": {"month", "week", "day", "date"},
              "state": {"region", "subregion"}, "region-share": {"region", "subregion"}, "city": {"city"}}[kind]
    header = next((i for i, row in enumerate(rows) if row[0].casefold() in labels), None)
    if header is None:
        raise ValueError("Export header does not match selected format")
    if kind == "time" and rows[header][0].casefold() not in {"date", frequency}:
        raise ValueError("Time export header does not match selected interval")
    columns = [re.sub(r": \([^)]*\)$", "", cell) for cell in rows[header][1:]]
    if columns != keywords:
        raise ValueError("Export keyword columns must match the requested keywords in order")
    for row in rows[header + 1:]:
        if len(row) != len(keywords) + 1 or not row[0]:
            raise ValueError("Unexpected Google Trends row shape")
        if kind == "time":
            start, end = row_date(row[0], frequency)
            start, end = max(start, period_start), min(end, period_end)
            if start > end:
                raise ValueError("Time row outside declared reporting period")
            place = geography
        else:
            start, end, place = period_start, period_end, row[0]
        for term, raw in zip(keywords, row[1:], strict=True):
            yield (term, place, start.isoformat(), end.isoformat(), parse_index(raw, percentage=kind == "region-share"))


def insert_geo(connection, code, name, level, parent=None):
    connection.exec_driver_sql(
        "INSERT OR IGNORE INTO geographies (code,name,level,parent_id) VALUES (?,?,?,?)",
        (code, name, level, parent),
    )
    record = connection.exec_driver_sql(
        "SELECT id, name, level, parent_id FROM geographies WHERE code = ?", (code,)
    ).one()
    if tuple(record[1:]) != (name, level, parent):
        raise ValueError("Geography conflicts with an existing code")
    return record.id


def import_trends(path, csv_path, args):
    initialize_database(path)
    started = datetime.now(timezone.utc).isoformat()
    engine = make_engine(path)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            added = write_rows(connection, csv_path, args)
            log_run(connection, f"Google Trends {args.kind}", started, "SUCCESS", added, "Google Trends CSV")
    except Exception as error:
        with engine.begin() as connection:
            log_run(connection, f"Google Trends {args.kind}", started, "FAILED", 0, type(error).__name__)
        raise
    finally:
        engine.dispose()
    return added


def log_run(connection, dataset, started, status, count, detail):
    connection.exec_driver_sql(
        "INSERT INTO refresh_runs (dataset,started_at,finished_at,status,rows_added,detail) VALUES (?,?,?,?,?,?)",
        (dataset, started, datetime.now(timezone.utc).isoformat(), status, count, detail),
    )


def write_rows(connection, csv_path, args):
    data = csv_path.read_bytes()
    url = urlsplit(args.url)
    if (url.scheme, url.netloc, url.path) != ("https", "trends.google.com", "/trends/explore") or not url.query:
        raise ValueError("Provide the exact HTTPS Google Trends Explore query URL")
    if len(set(args.keyword)) != len(args.keyword) or any(not word.strip() for word in args.keyword):
        raise ValueError("Keywords must be unique and nonempty")
    if args.start > args.end or args.end > args.collected or args.collected > date.today():
        raise ValueError("Invalid reporting or collection dates")
    if args.kind == "related" and len(args.keyword) != 1:
        raise ValueError("Related queries must be exported for one seed keyword")
    geography = args.geography
    query = parse_qs(url.query)
    if (query.get("geo") != [geography] or query.get("q") != [",".join(args.keyword)]
            or query.get("date") != [f"{args.start} {args.end}"]):
        raise ValueError("Query URL must match the declared keywords, geography and date interval")
    crosswalk = json.loads(args.crosswalk.read_text()) if args.crosswalk else getattr(args, "crosswalk_data", {})
    if not isinstance(crosswalk, dict) or any(
        not isinstance(code, str) or not code.startswith("IN-") for code in crosswalk.values()
    ):
        raise ValueError("Use a JSON object mapping export labels to canonical IN- geography codes")
    rows = list(parse_export(data, args.kind, args.keyword, args.frequency, args.start, args.end, geography))
    if not rows:
        raise ValueError("Google Trends export has no supported observations")
    metadata = {"kind": args.kind, "frequency": args.frequency, "url": args.url,
                "period": [str(args.start), str(args.end)], "geo": geography, "keywords": args.keyword,
                "crosswalk": crosswalk, "sha256": hashlib.sha256(data).hexdigest()}
    settings = json.dumps(metadata, sort_keys=True)
    share = args.kind == "region-share"
    series_table = "trends_region_series" if share else "search_series"
    existing = connection.exec_driver_sql(
        f"SELECT id FROM {series_table} WHERE settings = ?", (settings,)
    ).first()
    if existing:
        return 0
    connection.exec_driver_sql(
        "INSERT OR IGNORE INTO sources (name,homepage_url) VALUES ('Google Trends','https://trends.google.com')"
    )
    source = connection.exec_driver_sql("SELECT id FROM sources WHERE name = 'Google Trends'").scalar_one()
    methodology = (
        "User-supplied Google Trends Explore CSV. Query URL reconstructed from export metadata. "
        "Collection date is receipt date. Original download timestamp is unavailable. "
        "Null cells preserve missing or censored (<1) values. "
    ) + ("Percentage shares within each state and comparison basket." if share else
         "Relative indices, related-query rank, or growth within the original export.")
    evidence = connection.exec_driver_sql(
        """INSERT INTO evidence (source_id,source_url,collected_on,period_start,period_end,methodology,classification)
        VALUES (?,?,?,?,?,?,'PROXY')""",
        (source, args.url, str(args.collected), str(args.start), str(args.end),
         methodology),
    ).lastrowid
    series_sql = (
        "INSERT INTO trends_region_series (evidence_id,settings) VALUES (?,?)"
        if share else "INSERT INTO search_series (evidence_id,metric,settings) VALUES (?,'INTEREST_INDEX',?)"
    )
    series = connection.exec_driver_sql(series_sql, (evidence, settings)).lastrowid
    keyword_ids = {}
    for word in args.keyword:
        connection.exec_driver_sql("INSERT OR IGNORE INTO keywords (term,language_tag) VALUES (?,'en-IN')", (word,))
        keyword_ids[word] = connection.exec_driver_sql(
            "SELECT id FROM keywords WHERE term = ? AND language_tag = 'en-IN'", (word,)
        ).scalar_one()
    india = insert_geo(connection, "IN", "India", "COUNTRY")
    parent = india
    if geography != "IN":
        state = connection.exec_driver_sql(
            "SELECT id FROM geographies WHERE code = ? AND level = 'STATE_UT' AND parent_id = ?",
            (geography, india),
        ).first()
        if state is None:
            raise ValueError("Register the state code and name using a state export crosswalk first")
        parent = state.id
    if args.kind in {"state", "region-share"} and geography != "IN":
        raise ValueError("State exports require national scope")
    if args.kind == "related":
        connection.exec_driver_sql(
            "INSERT INTO trends_queries VALUES (?,?,?,?,?,?,?)",
            [(series, keyword_ids[args.keyword[0]], parent, *row) for row in rows],
        )
    else:
        for word, place, start, end, value in rows:
            geo = parent
            if args.kind in {"state", "region-share", "city"}:
                if place not in crosswalk:
                    raise ValueError(f"Crosswalk missing geography: {place}")
                level = "STATE_UT" if args.kind in {"state", "region-share"} else "CITY"
                geo = insert_geo(connection, crosswalk[place], place, level, parent)
            if share:
                connection.exec_driver_sql(
                    "INSERT INTO trends_region_shares VALUES (?,?,?,?)", (series, keyword_ids[word], geo, value)
                )
            else:
                connection.exec_driver_sql(
                    "INSERT INTO search_demand VALUES (?,'INTEREST_INDEX',?,?,?,?,?)",
                    (series, keyword_ids[word], geo, start, end, value),
                )
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--db", type=Path, default=database_path())
    parser.add_argument("--kind", choices=("time", "state", "region-share", "city", "related"), required=True)
    parser.add_argument("--keyword", action="append", required=True)
    parser.add_argument("--frequency", choices=("month", "week", "day"), default="month")
    parser.add_argument("--geography", default="IN")
    parser.add_argument("--crosswalk", type=Path)
    parser.add_argument("--url", required=True)
    for name in ("start", "end", "collected"):
        parser.add_argument(f"--{name}", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    print(f"Imported {import_trends(args.db, args.file, args)} rows")


if __name__ == "__main__":
    main()
