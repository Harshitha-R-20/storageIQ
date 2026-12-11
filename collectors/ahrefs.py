"""Import uploaded Ahrefs thresholds without converting them to point estimates."""

import argparse
import csv
import hashlib
import json
import re
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path

from collectors.trends import log_run
from database.init_db import database_path, initialize_database, make_engine

SOURCE = "Ahrefs Free Keyword Generator"
URL = "https://ahrefs.com/keyword-generator"
FIELDS = ("keyword", "seed_keyword", "volume_reported", "keyword_difficulty",
          "updated_as_reported", "country", "source", "source_url")
METHODOLOGY = (
    "User-supplied Ahrefs Free Keyword Generator CSV. Preserve vendor volume thresholds, "
    "difficulty labels, seed terms and reported update strings. Reporting period and geographic scope are unverified. "
    "Keyword categories are rule-based tags, not measurements of customer behavior."
)

BRANDS = {
    "Samsung": r"samsung|(?:portable ssd )?t[579]\b",
    "SanDisk": r"sandisk|san disk",
    "Crucial": r"crucial",
    "Kingston": r"kingston|xs1000|xs2000",
    "WD": r"western digital|wd|my passport",
    "Lexar": r"lexar",
    "Seagate": r"seagate",
    "ADATA": r"adata|xpg",
    "Transcend": r"transcend",
    "PNY": r"pny",
    "HP": r"hp",
    "EVM": r"evm",
    "Toshiba": r"toshiba",
}

MODELS = {
    "T7 Shield": r"t7 shield", "T7 Touch": r"t7 touch", "T5": r"t5", "T7": r"t7(?! (?:shield|touch))",
    "T9": r"t9", "Extreme PRO": r"extreme pro", "Extreme Go": r"extreme go",
    "Extreme": r"extreme(?! (?:pro|go))", "X6": r"x6", "X9 Pro": r"x9 pro", "X9": r"x9(?! pro)",
    "X10 Pro": r"x10 pro", "XS1000": r"xs1000", "XS2000": r"xs2000", "My Passport": r"my passport",
    "Professional Go": r"professional go", "Muse Ultra Slim": r"muse ultra slim", "RP60": r"rp60",
}


def normalise(value):
    return " ".join(unicodedata.normalize("NFKC", value).split())


def tags(keyword):
    text = normalise(keyword).casefold()
    capacities = dict.fromkeys(
        f"{value} {unit.upper()}" for value, unit in re.findall(r"\b(\d+(?:\.\d+)?)\s*(tb|gb)\b", text)
    )

    def matches(options):
        return "; ".join(name for name, pattern in options.items() if re.search(rf"\b(?:{pattern})\b", text))

    intent = matches({
        "Transactional": r"buy|price|deal|discount|sale|amazon|flipkart|where to buy",
        "Comparison/research": r"review|best|vs|versus|comparison|compare|benchmark",
    })
    use = matches({
        "Gaming": r"gaming|ps5|xbox|playstation|steam deck",
        "Mobile": r"iphone|android|magsafe|ipad|mobile|smartphone",
        "Creative workflow": r"video|editing|photography|camera|prores",
        "Backup/storage": r"backup|time machine|storage",
        "Computer/platform": r"mac|macbook|windows|laptop|pc|linux",
    })
    return "; ".join(capacities), matches(BRANDS), matches(MODELS), intent or "Unspecified", use or "Unspecified"


def import_ahrefs(path, csv_path, collected):
    initialize_database(path)
    engine = make_engine(path)
    started = datetime.now(timezone.utc).isoformat()
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            count = write_rows(connection, csv_path, collected)
            log_run(connection, "Ahrefs keyword thresholds", started, "SUCCESS", count, METHODOLOGY)
    except Exception as error:
        with engine.begin() as connection:
            log_run(connection, "Ahrefs keyword thresholds", started, "FAILED", 0, type(error).__name__)
        raise
    finally:
        engine.dispose()
    return count


def write_rows(connection, csv_path, collected):
    if collected > date.today():
        raise ValueError("Collection date cannot be in the future")
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("Unexpected Ahrefs CSV headers")
        rows = list(reader)
    if not rows:
        raise ValueError("No Ahrefs observations to import")
    connection.exec_driver_sql(
        "INSERT OR IGNORE INTO sources (name,homepage_url) VALUES (?,?)", (SOURCE, URL)
    )
    source = connection.exec_driver_sql("SELECT id FROM sources WHERE name = ?", (SOURCE,)).scalar_one()
    added = 0
    for number, row in enumerate(rows, start=2):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Malformed Ahrefs row {number}")
        keyword, seeds, threshold, difficulty, updated, country, publisher, url = (
            normalise(row[field]) for field in FIELDS
        )
        if (not keyword or not seeds or threshold not in {">1000", ">100", "<100"}
                or (publisher, url) != (SOURCE, URL)):
            raise ValueError(f"Invalid Ahrefs observation at row {number}")
        canonical_seeds = sorted({normalise(seed).casefold() for seed in seeds.split(";") if seed.strip()})
        identity = [keyword.casefold(), canonical_seeds, threshold, difficulty, updated, country, url]
        fingerprint = hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()
        result = connection.exec_driver_sql(
            """INSERT INTO ahrefs_keyword_observations
            (keyword,seed_keywords,threshold,difficulty,updated_as_reported,country_as_reported,geographic_scope,
             source_id,source_url,collected_on,classification,capacity,brand,model,purchase_intent,use_case,fingerprint)
             VALUES (?,?,?,?,?,?,'UNVERIFIED',?,?,?,'ESTIMATE',?,?,?,?,?,?)
             ON CONFLICT(fingerprint) DO NOTHING""",
            (keyword, seeds, threshold, difficulty or None, updated or None, country or None,
             source, url, collected.isoformat(), *tags(keyword), fingerprint),
        )
        added += result.rowcount
    return added


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--db", type=Path, default=database_path())
    parser.add_argument("--collected", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    print(f"Imported {import_ahrefs(args.db, args.file, args.collected)} Ahrefs observations")


if __name__ == "__main__":
    main()
